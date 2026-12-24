from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from app import ai, db, providers, study_policy
from app.db import get_db
from tests.test_setup import fresh  # noqa: F401  (isolated database and AI runtime fixture)


@pytest.mark.parametrize(("protocol", "status", "payload"), [
    ("chat", 200, {"choices": [{"message": {"refusal": "provider text", "content": None}}]}),
    ("chat", 200, {"choices": [{"finish_reason": "content_filter"}]}),
    ("responses", 200, {"output": [{"type": "message", "content": [
        {"type": "refusal", "refusal": "provider text"}]}]}),
    ("responses", 200, {"incomplete_details": {"reason": "content_filter"}}),
    ("json", 200, {"refusal": "provider text"}),
    ("chat", 400, {"error": {"code": "content_policy_violation", "message": "provider text"}}),
])
def test_structured_refusal_cannot_fall_back_to_a_lesson(fresh, monkeypatch, protocol, status, payload):
    result = fresh.put("/api/settings/ai", json={
        "mode": "online", "provider": "custom", "base_url": "https://example.org/v1", "model": "m",
        "protocol": protocol, "template": providers.JSON_EXAMPLE,
    })
    assert result.status_code == 200
    monkeypatch.setattr(ai.httpx.Client, "post", lambda *args, **kwargs: httpx.Response(status, json=payload))
    with get_db() as conn:
        ai.reload_runtime(conn)
        answer = ai.tutor_reply(conn, "Explain my PID", [], use_web=False)
    assert answer["answer"] == study_policy.REFUSAL
    assert not answer["sources"] and not answer["reasoning"] and not answer["ai_error"]


def test_local_model_does_not_render_thinking_as_teaching():
    data = {"choices": [{"message": {"content": "<think>Internal notes.</think>\nTry a boundary value."}}]}
    assert providers.parse_response(data, {"provider": "ollama", "protocol": "chat"}) == ("Try a boundary value.", "")


@pytest.mark.parametrize(("provider", "model", "endpoint"), [
    ("opencode", "gpt-5.3-codex", "https://opencode.ai/inference/openai/v1/responses"),
    ("openai", "gpt-5.3-codex", "https://api.openai.com/v1/responses"),
    ("deepseek", "deepseek-flash", "https://api.deepseek.com/chat/completions"),
    ("zai", "glm-5.4", "https://api.z.ai/api/paas/v4/chat/completions"),
    ("gemini", "gemini-helium", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"),
    ("ollama", "qwen3:8b", "http://localhost:11434/v1/chat/completions"),
    ("custom", "my-model", "https://example.org/chat/completions"),
])
def test_provider_routes_and_payloads(fresh, monkeypatch, provider, model, endpoint):
    secret = "test-only-no-real-key"
    config = {"mode": "online", "provider": provider, "model": model}
    if provider != "ollama":
        config["api_key"] = secret
    if provider == "custom":
        config["base_url"] = endpoint  # full URL also accepted
    if provider == "opencode":
        config["base_url"] = ai.OPENCODE_API_BASE_URL
    if endpoint.endswith("/responses"):
        config["effort"] = "max"
    response = fresh.put("/api/settings/ai", json=config)
    assert response.status_code == 200 and secret not in response.text
    with get_db() as conn:
        ai.reload_runtime(conn)
    assert ai.ai_configured()
    calls = []

    def reply(_client, url, headers, json):
        calls.append(url)
        assert study_policy.RULES in (json.get("input") or json["messages"])[0]["content"]
        assert json["model"] == model
        if provider == "ollama":
            assert "Authorization" not in headers
        else:
            assert headers["Authorization"] == "Bearer " + secret
        assert ("x-opencode-session" in headers) == (provider == "opencode")
        if endpoint.endswith("/responses"):
            assert json["input"][-1]["content"] and "messages" not in json
            assert json["reasoning"] == {"effort": "xhigh"} and json["store"] is False
            return httpx.Response(200, json={"output": [
                {"type": "reasoning"},
                {"type": "message", "content": [{"type": "output_text", "text": "OK"}]},
            ]})
        assert json["messages"][-1]["content"] and "input" not in json
        return httpx.Response(200, json={"choices": [{"message": {"content": "OK"}}]})

    monkeypatch.setattr(ai.httpx.Client, "post", reply)
    outcome = ai.test_connection()
    assert outcome["ok"] and outcome["reply"] == "OK" and calls == [endpoint]


def test_key_is_bound_to_provider_and_endpoint(fresh, monkeypatch):
    monkeypatch.setattr(ai, "OPENCODE_API_KEY", "test-environment-value")
    secret = "sensitive-dummy-key"
    fresh.put("/api/settings/ai", json={"mode": "online", "api_key": secret})
    settings = fresh.put("/api/settings/ai", json={"provider": "openai"}).json()["ai"]
    assert not settings["has_key"] and not settings["configured"]
    custom = {"provider": "custom", "base_url": "https://example.org/v1", "api_key": secret, "model": "a"}
    assert fresh.put("/api/settings/ai", json=custom).json()["ai"]["has_key"]
    settings = fresh.put("/api/settings/ai", json={"base_url": "https://other.example.org/v1"}).json()["ai"]
    assert not settings["has_key"]
    assert ai.alternate_base_url("https://opencode.ai.example.org/go/v1") is None
    assert ai.alternate_base_url("https://example.org/opencode.ai/go/v1") is None
    assert secret not in fresh.get("/api/settings").text
    assert secret not in fresh.get("/api/health").text
    assert fresh.put("/api/settings/ai", json={"provider": "opencode"}).json()["ai"]["key_source"] == "env"


def test_invalid_config_and_error_redaction(fresh, monkeypatch):
    for bad in ("file:///tmp/data", "https://example.org/route?token=secret", "https://abc:pass@example.org",
                "https://", "http://example.org:99999", "http://example.org/path#key"):
        assert fresh.put("/api/settings/ai", json={"provider": "custom", "base_url": bad, "model": "m"}).status_code == 400
    config = {"mode": "online", "provider": "custom", "base_url": "https://example.org/ai",
              "model": "custom", "protocol": "json", "api_key": "test-private-value"}
    for template in ([], {}, {"body": {}}, {**providers.JSON_EXAMPLE, "key_header": "Host"},
                     {**providers.JSON_EXAMPLE, "body": {"prompt": "$prompt", "api_key": "secret"}}):
        assert fresh.put("/api/settings/ai", json={**config, "template": template}).status_code == 400
    assert fresh.get("/api/settings").json()["ai"]["mode"] == "offline"
    fresh.put("/api/settings/ai", json={**config, "template": providers.JSON_EXAMPLE})
    monkeypatch.setattr(ai.httpx.Client, "post", lambda *a, **kw: httpx.Response(401, text="Echo test-private-value"))
    with pytest.raises(ai.AIError) as err:
        ai.test_connection()
    assert "401" in str(err.value) and "test-private-value" not in str(err.value)


def test_masked_or_saved_key_never_follows_a_new_endpoint(fresh, monkeypatch):
    monkeypatch.setattr(ai, "OPENCODE_API_KEY", "env-secret-value")
    saved = fresh.put("/api/settings/ai", json={
        "mode": "online", "provider": "custom", "base_url": "https://a.example/v1",
        "model": "m", "protocol": "chat", "api_key": "typed-secret-value",
    }).json()["ai"]
    assert saved["has_key"] and saved["key_hint"].startswith("typ")
    # A masked placeholder sent with another host clears the saved key instead of storing or reusing it.
    moved = fresh.put("/api/settings/ai", json={
        "base_url": "https://b.example/v1", "api_key": saved["key_hint"],
    }).json()["ai"]
    assert not moved["has_key"] and moved["base_url"] == "https://b.example/v1"
    with get_db() as conn:
        ai.reload_runtime(conn)
    headers = ai._provider_headers(ai.runtime_config())
    assert "Authorization" not in headers
    # OpenCode lookalike hosts never receive the OpenCode headers, env key fallback or auto-switch.
    lookalike = fresh.put("/api/settings/ai", json={
        "provider": "opencode", "base_url": "https://opencode.ai.evil.example/go/v1",
        "model": "deepseek-v4.1-flash", "api_key": "oc_sk_new_secret_1234",
    })
    assert lookalike.status_code == 200
    with get_db() as conn:
        ai.reload_runtime(conn)
    cfg = ai.runtime_config()
    assert ai.alternate_base_url(cfg["base_url"]) is None
    headers = ai._provider_headers(cfg)
    assert "x-opencode-session" not in headers and headers["Authorization"].endswith("1234")
    # Switching back to the official provider without a new key does not resurrect the removed secret.
    back = fresh.put("/api/settings/ai", json={"provider": "opencode", "base_url": ai.OPENCODE_BASE_URL}).json()["ai"]
    assert back["key_source"] == "env" and back["key_hint"] == "env••••alue"
    with get_db() as conn:
        ai.reload_runtime(conn)
    assert ai.runtime_config()["base_url"] == ai.OPENCODE_BASE_URL


def test_corrupt_stored_config_falls_back_safely(fresh):
    with get_db() as conn:
        for key, value in {
            "ai_provider": "mystery", "ai_mode": "warp", "ai_effort": "ultra",
            "ai_model": "bad model", "ai_protocol": "json", "ai_template": {"bad": True},
            "ai_base_url": "javascript:alert(1)",
        }.items():
            db.set_setting(conn, key, value)
    with get_db() as conn:
        ai.reload_runtime(conn)
    cfg = ai.runtime_config()
    assert cfg["provider"] == "opencode" and cfg["mode"] == "online"
    assert cfg["effort"] == "default" and cfg["model"] == "deepseek-v4.1-flash"
    assert cfg["protocol"] == "auto" and cfg["template"] == {}
    assert cfg["base_url"] == ai.OPENCODE_BASE_URL
    with get_db() as conn:
        db.set_setting(conn, "ai_provider", "custom")
        db.set_setting(conn, "ai_protocol", "json")
        db.set_setting(conn, "ai_template", {"body": {"q": "$prompt"}, "response_path": "answer"})
        db.set_setting(conn, "ai_base_url", "http://127.0.0.1:11434/custom")
        ai.reload_runtime(conn)
    cfg = ai.runtime_config()
    assert cfg["provider"] == "custom" and cfg["protocol"] == "json"
    assert cfg["template"]["response_path"] == "answer"


def test_custom_endpoint_live_local_transport(fresh):
    calls = []

    class Stub(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append((self.path, self.headers.get("X-API-Key"), body))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"result":[{"answer":"OK"}]}')

    with ThreadingHTTPServer(("127.0.0.1", 0), Stub) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            endpoint = f"http://127.0.0.1:{server.server_port}/ask"
            template = {
                "body": {"question": "$prompt", "engine": "$model", "params": {"limit": "$max_tokens"}},
                "key_header": "X-API-Key", "key_prefix": "", "response_path": "result.0.answer",
            }
            result = fresh.put("/api/settings/ai", json={
                "mode": "online", "provider": "custom", "base_url": endpoint, "api_key": "private-dummy-token",
                "model": "school", "protocol": "json", "template": template,
            })
            assert result.status_code == 200 and "private-dummy-token" not in result.text
            check = fresh.post("/api/settings/ai/test").json()
            assert check["ok"] and check["reply"] == "OK"
            chat = fresh.post("/api/tutor/chat", json={"message": "Explain a PID", "use_web": False}).json()
            assert chat["used_ai"] and chat["answer"] == "OK"
            assert len(calls) == 2
            path, token, body = calls[1]
            assert path == "/ask" and token == "private-dummy-token"
            assert body["engine"] == "school" and body["params"]["limit"] == 2200
            assert "Explain a PID" in body["question"] and "private-dummy-token" not in str(body)
            assert study_policy.RULES in body["question"]
            fresh.patch("/api/settings", json={"ai_mode": "offline"})
            assert not fresh.post("/api/settings/ai/test").json()["ok"]
            assert len(calls) == 2
        finally:
            server.shutdown()
            thread.join(timeout=3)
