from __future__ import annotations

import json

import pytest

from app import ai


@pytest.fixture
def restore_ai(client):
    yield
    client.put("/api/settings/ai", json={
        "mode": "online", "model": "deepseek-v4.1-flash", "effort": "default",
        "clear_key": True, "base_url": "",
    })


def test_ai_defaults_and_settings_roundtrip(client, restore_ai):
    s = client.get("/api/settings").json()
    info = s["ai"]
    assert info["mode"] == "online" and info["configured"] is False
    assert info["model"] == "deepseek-v4.1-flash" and info["model_label"] == "DeepSeek V4.1 Flash 1214"
    assert info["effort"] == "default" and info["status"] == "needs-key"
    assert info["key_source"] == "none" and info["key_hint"] == ""
    assert info["efforts"] == ["default", "low", "high", "max"]
    assert any(m["id"] == "deepseek-v4.1-flash" for m in info["models"])
    # Go subscription endpoint is the default; both OpenCode billing endpoints are exposed for the UI.
    assert info["base_url"] == "https://opencode.ai/inference/go/openai/v1"
    assert info["endpoint_kind"] == "go"
    presets = {p["id"]: p["url"] for p in info["endpoint_presets"]}
    assert presets == {
        "go": "https://opencode.ai/inference/go/openai/v1",
        "api": "https://opencode.ai/inference/openai/v1",
    }
    switched = client.put("/api/settings/ai", json={"base_url": presets["api"]}).json()["ai"]
    assert switched["endpoint_kind"] == "api" and switched["base_url"] == presets["api"]
    client.put("/api/settings/ai", json={"base_url": presets["go"]})

    secret = "oc_sk_test_1234567890"
    r = client.put("/api/settings/ai", json={"mode": "online", "model": "deepseek-v4.1-flash", "effort": "high", "api_key": secret})
    assert r.status_code == 200
    body = r.json()
    assert secret not in json.dumps(body) and secret not in r.text
    a = body["ai"]
    assert a["configured"] is True and a["has_key"] is True and a["key_source"] == "settings"
    assert a["status"] == "online" and a["effort"] == "high" and a["key_hint"].endswith("7890")
    assert "123456" not in a["key_hint"]

    # Saving without a key keeps the stored key; a masked placeholder also keeps it.
    r = client.put("/api/settings/ai", json={"effort": "max", "api_key": ""}).json()
    assert r["ai"]["has_key"] is True and r["ai"]["effort"] == "max"
    r = client.put("/api/settings/ai", json={"api_key": "oc_••••7890", "model": "custom-model-x"}).json()
    assert r["ai"]["has_key"] is True and r["ai"]["key_source"] == "settings"
    assert r["ai"]["model"] == "custom-model-x" and r["ai"]["model_label"] == "custom-model-x"

    # Settings response never leaks the raw key
    dump = client.get("/api/settings").text
    assert secret not in dump and "has_key" in dump

    # Mode toggle through PATCH /api/settings and offline chat makes no network calls
    off = client.patch("/api/settings", json={"ai_mode": "offline"}).json()
    assert off["ai"]["mode"] == "offline" and off["ai"]["configured"] is False
    assert off["ai"]["has_key"] is True and off["ai"]["status"] == "offline"
    assert client.get("/api/health").json()["ai"]["configured"] is False

    def _no_network(*a, **k):
        raise AssertionError("offline mode must not search the web or call the AI")

    monkey = pytest.MonkeyPatch()
    monkey.setattr(ai, "web_search", _no_network)
    try:
        chat = client.post("/api/tutor/chat", json={"message": "Explain validation loops", "use_web": True}).json()
        assert chat["used_ai"] is False and chat["web_used"] is False
        assert chat["mode"] == "offline" and chat["online"] is False
        assert "Offline mode" in chat["answer"]
        assert "no internet" not in chat["answer"].lower()
        analysed = client.post("/api/review/rev-u4-flowchart/analyse", json={"notes": "Ignored while offline"}).json()
        assert analysed["analysed"] == 0 and analysed["ai_required"] is True and analysed.get("offline") is True
        assert "Offline mode" in analysed["message"]
    finally:
        monkey.undo()

    # Back online -> key still there and AI is available again
    on = client.patch("/api/settings", json={"ai_mode": "online"}).json()
    assert on["ai"]["configured"] is True and on["ai"]["status"] == "online"

    # Clear key -> needs-key state
    cleared = client.put("/api/settings/ai", json={"clear_key": True}).json()
    assert cleared["ai"]["has_key"] is False and cleared["ai"]["configured"] is False
    assert cleared["ai"]["status"] == "needs-key"

    # Validation
    assert client.put("/api/settings/ai", json={"effort": "medium"}).status_code == 400
    assert client.put("/api/settings/ai", json={"mode": "turbo"}).status_code == 400
    assert client.put("/api/settings/ai", json={"model": "bad model"}).status_code == 400
    assert client.put("/api/settings/ai", json={"api_key": "has space"}).status_code == 400
    assert client.put("/api/settings/ai", json={"base_url": "ftp://example.com"}).status_code == 400
    assert client.patch("/api/settings", json={"ai_mode": "turbo"}).status_code == 400


def test_chat_payload_and_test_connection_with_mocked_provider(client, monkeypatch, restore_ai):
    monkeypatch.setattr(ai, "WEB_ENABLED", True)
    # Default effort omits reasoning_effort; explicit efforts send low/high/max.
    client.put("/api/settings/ai", json={"mode": "online", "model": "deepseek-v4.1-flash", "effort": "default", "api_key": "oc_sk_secret_abcdefgh"})
    base = ai.build_chat_payload([{"role": "user", "content": "hi"}])
    assert base["model"] == "deepseek-v4.1-flash" and "reasoning_effort" not in base
    for effort in ("low", "high", "max"):
        client.put("/api/settings/ai", json={"effort": effort})
        payload = ai.build_chat_payload([{"role": "user", "content": "hi"}])
        assert payload["reasoning_effort"] == effort and payload["model"] == "deepseek-v4.1-flash"

    captured: dict = {}

    class FakeResponse:
        def __init__(self, status_code: int, body: dict):
            self.status_code = status_code
            self._body = body
            self.text = json.dumps(body)

        def json(self):
            return self._body

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, headers=None, json=None):
            captured["url"] = url
            captured["headers"] = headers
            captured["json"] = json
            if captured.get("fail"):
                return FakeResponse(401, {"error": "invalid api key"})
            return FakeResponse(200, {"choices": [{"message": {"content": "OK"}}]})

    monkeypatch.setattr(ai.httpx, "Client", FakeClient)

    # Offline mode refuses before any network call
    client.put("/api/settings/ai", json={"mode": "offline"})
    off = client.post("/api/settings/ai/test").json()
    assert off["ok"] is False and "Offline mode" in off["error"]
    assert "url" not in captured

    client.put("/api/settings/ai", json={"mode": "online", "effort": "max"})
    ok = client.post("/api/settings/ai/test").json()
    assert ok["ok"] is True and ok["reply"] == "OK" and ok["effort"] == "max"
    assert ok["model_label"] == "DeepSeek V4.1 Flash 1214"
    assert ok["endpoint_kind"] == "go" and ok["base_url"] == "https://opencode.ai/inference/go/openai/v1"
    assert captured["url"] == "https://opencode.ai/inference/go/openai/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer oc_sk_secret_abcdefgh"
    assert captured["headers"]["x-opencode-session"] == "atlas-study-hub"
    assert "AtlasStudyHub" in captured["headers"]["User-Agent"]
    assert captured["json"]["reasoning_effort"] == "max"
    assert captured["json"]["model"] == "deepseek-v4.1-flash"
    assert "secret" not in json.dumps(ok)

    # Provider errors come back as a readable result, not a 500
    captured["fail"] = True
    bad = client.post("/api/settings/ai/test").json()
    assert bad["ok"] is False and "HTTP 401" in bad["error"]

    # No key -> helpful error, no call
    captured.pop("url", None)
    captured.pop("fail", None)
    client.put("/api/settings/ai", json={"clear_key": True})
    nokey = client.post("/api/settings/ai/test").json()
    assert nokey["ok"] is False and "Settings" in nokey["error"]
    assert "url" not in captured


def test_test_connection_auto_switches_go_and_balance_endpoints(client, monkeypatch, restore_ai):
    """The same key works on Go and API-balance endpoints; billing 402/403 errors auto-switch."""
    calls: list[dict] = []
    mode = {"plan": "go_only"}

    class FakeResponse:
        def __init__(self, status_code: int, body: dict):
            self.status_code = status_code
            self._body = body
            self.text = json.dumps(body)

        def json(self):
            return self._body

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, headers=None, json=None):
            calls.append({"url": url, "headers": headers or {}, "json": json or {}})
            is_go = "/go/" in url
            plan = mode["plan"]
            if plan == "both_fail":
                if is_go:
                    return FakeResponse(403, {"type": "error", "error": {"type": "EntitlementError", "message": "OpenCode Go subscription required."}})
                return FakeResponse(402, {"error": {"type": "invalid_request_error", "message": "This model is from OpenCode API, which is billed from your balance, not your Go subscription. Your balance is empty."}})
            if plan == "go_only":
                if not is_go:
                    return FakeResponse(402, {"error": {"type": "invalid_request_error", "message": "This model is from OpenCode API, which is billed from your balance, not your Go subscription. Your balance is empty. Switch to an OpenCode Go model, or add balance: https://opencode.ai/console"}})
                return FakeResponse(200, {"choices": [{"message": {"content": "OK", "reasoning_content": "r"}}]})
            if plan == "balance_only":
                if is_go:
                    return FakeResponse(403, {"type": "error", "error": {"type": "EntitlementError", "message": "OpenCode Go subscription required."}})
                return FakeResponse(200, {"choices": [{"message": {"content": "OK"}}]})
            return FakeResponse(500, {"error": "other"})

    monkeypatch.setattr(ai.httpx, "Client", FakeClient)
    go_url = "https://opencode.ai/inference/go/openai/v1"
    api_url = "https://opencode.ai/inference/openai/v1"

    # Key is on Go, but settings point at the pay-as-you-go API endpoint → test switches and persists Go.
    client.put("/api/settings/ai", json={
        "mode": "online", "model": "deepseek-v4.1-flash", "effort": "high",
        "api_key": "oc_sk_go_key_12345678", "base_url": api_url,
    })
    r = client.post("/api/settings/ai/test").json()
    assert r["ok"] is True and r["endpoint_kind"] == "go" and r["base_url"] == go_url
    assert r["switched_base_url"] == go_url and "Go subscription" in r["note"]
    assert r["ai"]["base_url"] == go_url and r["ai"]["endpoint_kind"] == "go"
    assert [c["url"] for c in calls] == [f"{api_url}/chat/completions", f"{go_url}/chat/completions"]
    for c in calls:
        assert c["headers"]["x-opencode-session"] == "atlas-study-hub"
        assert "AtlasStudyHub" in c["headers"]["User-Agent"]
        assert c["headers"]["Authorization"] == "Bearer oc_sk_go_key_12345678"
    saved = client.get("/api/settings").json()["ai"]
    assert saved["base_url"] == go_url and saved["endpoint_kind"] == "go"
    assert "go_key" not in json.dumps(r)

    # Reverse: key is pay-as-you-go balance, settings point at Go → test switches and persists API balance.
    calls.clear(); mode["plan"] = "balance_only"
    client.put("/api/settings/ai", json={"base_url": go_url, "api_key": "oc_sk_balance_key_87654321"})
    r2 = client.post("/api/settings/ai/test").json()
    assert r2["ok"] is True and r2["endpoint_kind"] == "api" and r2["switched_base_url"] == api_url
    assert "API balance" in r2["note"] and r2["ai"]["base_url"] == api_url
    assert [c["url"] for c in calls] == [f"{go_url}/chat/completions", f"{api_url}/chat/completions"]

    # Neither endpoint accepts the key → readable error with hint, no switch persisted.
    calls.clear(); mode["plan"] = "both_fail"
    client.put("/api/settings/ai", json={"base_url": api_url, "api_key": "oc_sk_bad_key_00000000"})
    r3 = client.post("/api/settings/ai/test").json()
    assert r3["ok"] is False and "Settings → AI & mode" in r3["error"]
    assert [c["url"] for c in calls] == [f"{api_url}/chat/completions", f"{go_url}/chat/completions"]
    assert client.get("/api/settings").json()["ai"]["base_url"] == api_url

    # Normal calls also auto-switch in memory so Tutor/review work even before pressing Test connection.
    calls.clear(); mode["plan"] = "go_only"
    client.put("/api/settings/ai", json={"mode": "online", "base_url": api_url, "api_key": "oc_sk_go_key_12345678"})
    reply = ai.chat_completion([{"role": "user", "content": "hi"}], max_tokens=20)
    assert reply == "OK"
    assert len(calls) == 2 and calls[0]["url"].startswith(api_url) and calls[1]["url"].startswith(go_url)
    assert client.get("/api/settings").json()["ai"]["base_url"] == go_url
    assert ai.last_switched_base_url() == go_url


def test_tutor_passes_reasoning_content_back_on_follow_up(client, monkeypatch, restore_ai):
    client.put("/api/settings/ai", json={"mode": "online", "model": "deepseek-v4.1-flash", "effort": "high", "api_key": "oc_sk_test_abcdefgh"})
    calls = []

    def fake_chat(messages, temperature=0.2, max_tokens=900):
        calls.append(messages)
        ai._LOCAL.last = {"reasoning": f"reason-{len(calls)}"}
        return f"Answer {len(calls)}"

    monkeypatch.setattr(ai, "chat_completion", fake_chat)
    r1 = client.post("/api/tutor/chat", json={"message": "First question about test plans", "use_web": False}).json()
    cid = r1["conversation_id"]
    try:
        assert r1["used_ai"] is True and r1["mode"] == "online"
        r2 = client.post("/api/tutor/chat", json={"message": "Follow up about abnormal tests", "conversation_id": cid, "use_web": False}).json()
        assert r2["used_ai"] is True
        prior = [m for m in calls[1] if m["role"] == "assistant"]
        assert prior and prior[-1]["content"] == "Answer 1"
        assert prior[-1]["reasoning_content"] == "reason-1"
        msgs = client.get(f"/api/tutor/conversations/{cid}").json()["messages"]
        assert msgs[-1]["role"] == "assistant"
        assert all("reasoning" not in m for m in [r1["message"], r2["message"], *msgs])
    finally:
        client.delete(f"/api/tutor/conversations/{cid}")


@pytest.mark.parametrize("formatted", [False, True])
def test_online_review_analysis_uses_second_person_prompt(client, monkeypatch, restore_ai, formatted):
    seen = {}

    def fake_chat(messages, temperature=0.2, max_tokens=900):
        seen["prompt"] = messages[-1]["content"]
        feedback = json.dumps([{
            "topic": "Validation", "question": "Your loop never re-asks",
            "what_happened": "You sent the error straight to END.",
            "why_lost": "Invalid input is never re-asked.", "fix": "Loop back to INPUT length.",
            "marks_lost": 1, "severity": "high",
            "practice_route": "/practice?tab=flowchart&scenario=solar-quote",
            "practice_label": "Loop practice", "lesson_id": "u4-flowchart-symbols",
        }], indent=2 if formatted else None)
        return f"```json\n{feedback}\n```" if formatted else feedback

    monkeypatch.setattr(ai, "chat_completion", fake_chat)
    client.put("/api/settings/ai", json={"mode": "online", "effort": "high", "api_key": "oc_sk_test_abcdefgh"})
    res = client.post("/api/review/rev-u4-flowchart/analyse", json={"notes": "I forgot to loop back."}).json()
    assert res["analysed"] == 1 and res["ai_required"] is False
    prompt = seen["prompt"]
    assert "second person" in prompt.lower() and "You wrote" in prompt
    assert "I forgot to loop back." in prompt  # student notes included
    assert "Number and" in prompt and "3 <= length" in prompt  # uploaded PDF text included
    created = [m for m in res["payload"]["reviews"][0]["mistakes"] if m["source"] == "AI analysis"]
    try:
        assert created and created[-1]["question"] == "Your loop never re-asks"
    finally:
        for m in created:
            client.delete(f"/api/review/mistakes/{m['id']}")
