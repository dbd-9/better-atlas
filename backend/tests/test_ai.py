from __future__ import annotations

import json

from app import ai, study_policy


def test_ai_classification_refines_pending_file(client, monkeypatch):
    monkeypatch.setattr(ai, "ai_configured", lambda: True)
    monkeypatch.setattr(ai, "WEB_ENABLED", False)
    monkeypatch.setattr(ai, "OPENCODE_MODEL", "test-model")

    pack = client.post("/api/library/packs", json={"name": "Unsorted notes", "kind": "upload"}).json()["pack"]
    body = b"Some ambiguous notes about validate loop and decision symbols."
    up = client.post(
        f"/api/library/packs/{pack['id']}/files",
        files={"file": ("notes_unknown.txt", body, "text/plain")},
        data={"rel_path": "notes_unknown.txt"},
    ).json()
    fid = up["files"][0]["id"]
    assert up["files"][0]["unit_id"] == "inbox"

    captured = {}

    def fake_chat(messages, temperature=0.2, max_tokens=900):
        captured["messages"] = messages
        return json.dumps([{
            "id": fid, "unit_id": "unit4", "assignment": "Activity 4 · Program",
            "topic": "Python", "doc_type": "Lesson notes", "confidence": 0.91,
            "reason": "Validation and decision loop notes",
        }])

    monkeypatch.setattr(ai, "chat_completion", fake_chat)
    fin = client.post(f"/api/library/packs/{pack['id']}/finalize").json()
    assert fin["ai_updated"] == 1
    f = client.get(f"/api/library/files/{fid}").json()["file"]
    assert f["unit_id"] == "unit4"
    assert f["assignment"] == "Activity 4 · Program"
    assert f["sort_status"] == "pending"
    assert f["sort_reason"].startswith("Atlas AI:")
    assert f["confidence"] == 0.91
    assert "notes_unknown.txt" in captured["messages"][1]["content"]
    assert study_policy.RULES in captured["messages"][0]["content"]
    client.delete(f"/api/library/files/{fid}")


def test_tutor_ai_path_and_failure_fallback(client, monkeypatch):
    monkeypatch.setattr(ai, "ai_configured", lambda: True)
    monkeypatch.setattr(ai, "WEB_ENABLED", True)
    monkeypatch.setattr(ai, "web_search", lambda q, max_results=3: ([], True))
    seen = {}

    def fake_chat(messages, temperature=0.2, max_tokens=900):
        seen["messages"] = messages
        return "**Short answer** — use specific expected results [S1]."

    monkeypatch.setattr(ai, "chat_completion", fake_chat)
    r = client.post("/api/tutor/chat", json={"message": "What makes a good test plan?", "use_web": True, "unit_filter": "unit4"}).json()
    assert r["used_ai"] is True
    assert r["ai_error"] is None
    assert r["message"]["content"].startswith("**Short answer**")
    assert "[S1]" in r["answer"]
    assert r["message"]["sources"]
    assert all(s.get("unit_id") in (None, "unit4") for s in r["message"]["sources"])
    prompt = seen["messages"][-1]["content"]
    assert "Student question: What makes a good test plan?" in prompt
    assert "SOURCES" in prompt
    assert "cite" in prompt.lower() or "citations" in prompt.lower()
    cid = r["conversation_id"]

    # Provider failure still gives a usable lesson, with status at the end.
    def failing_chat(*args, **kwargs):
        raise ai.AIError("upstream boom")

    monkeypatch.setattr(ai, "chat_completion", failing_chat)
    r2 = client.post("/api/tutor/chat", json={"message": "Explain flowcharts", "conversation_id": cid, "use_web": True}).json()
    assert r2["used_ai"] is False
    assert "upstream boom" in (r2["ai_error"] or "")
    assert "AI provider unavailable" in r2["answer"]
    assert r2["answer"].index("**Try it**") < r2["answer"].index("AI provider unavailable")


def test_tutor_offline_when_web_unavailable(client, monkeypatch):
    monkeypatch.setattr(ai, "ai_configured", lambda: False)
    monkeypatch.setattr(ai, "WEB_ENABLED", True)
    monkeypatch.setattr(ai, "web_search", lambda q, max_results=3: ([], False))
    r = client.post("/api/tutor/chat", json={"message": "Explain validation loops", "use_web": True}).json()
    assert r["online"] is False
    assert r["web_used"] is False
    assert "No internet access detected" in r["answer"]
    assert r["used_ai"] is False


def test_revision_guide_skill_loaded_and_bans_defeatist_openers():
    prompt = ai.load_revision_skill()
    assert prompt == ai.SYSTEM_PROMPT
    assert not prompt.startswith("---")
    assert "Quick check first" in prompt
    assert "What your sources confirm" in prompt
    assert "One question at a time" in prompt
    assert "worked mini-example" in prompt
    assert ai._tutor_max_tokens("default") >= 2200
    assert ai._tutor_max_tokens("high") >= 4096
    assert ai._tutor_max_tokens("max") >= 6144


def test_tutor_followup_inherits_context_and_scales_max_tokens(client, monkeypatch):
    monkeypatch.setattr(ai, "ai_configured", lambda: True)
    monkeypatch.setattr(ai, "WEB_ENABLED", True)
    monkeypatch.setitem(ai._RUNTIME, "effort", "high")
    web_calls = []
    monkeypatch.setattr(ai, "web_search", lambda q, max_results=3: (web_calls.append(q) or ([], True)))
    seen = {}

    def fake_chat(messages, temperature=0.2, max_tokens=900):
        seen["messages"] = messages
        seen["max_tokens"] = max_tokens
        return "## How to write your PID\n\nStart with the business purpose [S1]. Ready to draft your first SMART objective?"

    monkeypatch.setattr(ai, "chat_completion", fake_chat)

    history = [
        {"role": "user", "content": "What is expected of my PID?"},
        {"role": "assistant", "content": "Your Unit 3 PID (22 marks) proves the project is worth doing."},
    ]
    from app import db

    with db.get_db() as conn:
        res = ai.tutor_reply(
            conn,
            "Break it down a bit more, What do I write up",
            history,
            use_web=True,
            unit_filter="all",
        )
    assert res["used_ai"] is True
    assert seen["max_tokens"] >= 4096
    assert web_calls == [], f"Expected no web search on local-grounded follow-up, got {web_calls}"
    # Every unit-specific source must stay in Unit 3 (never hijacked by Unit 4 examiner reports)
    assert res["sources"]
    assert all(s.get("unit_id") in (None, "unit3") for s in res["sources"]), res["sources"]
    assert "Never open with 'Quick check first'" in seen["messages"][-1]["content"]
    assert seen["messages"][0]["content"] == ai.SYSTEM_PROMPT


def test_btec_acronym_expansion_and_wikipedia_query(monkeypatch):
    expanded = ai._expand_btec_acronyms("What is expected of my PID?")
    assert "Project Initiation Document" in expanded

    captured_params = []

    class FakeResp:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url, params=None):
            captured_params.append(params or {})
            if params and params.get("list") == "search":
                return FakeResp({
                    "query": {
                        "search": [{
                            "title": "Project initiation documentation",
                            "snippet": "A document describing project scope and objectives.",
                        }]
                    }
                })
            return FakeResp({"query": {"pages": {"1": {"extract": "A PID defines scope, deliverables, and governance."}}}})

    monkeypatch.setattr(ai.httpx, "Client", FakeClient)
    items = ai._web_wikipedia("BTEC Computing What is expected of my PID?", max_results=3)
    assert items
    assert items[0]["title"] == "Project initiation documentation"
    first_search = next(p["srsearch"] for p in captured_params if p.get("list") == "search")
    assert first_search.lower() == "project initiation documentation"


def test_tutor_skips_web_on_strong_local_match_but_allows_explicit_url(client, monkeypatch):
    monkeypatch.setattr(ai, "ai_configured", lambda: True)
    monkeypatch.setattr(ai, "WEB_ENABLED", True)
    web_calls = []
    monkeypatch.setattr(ai, "web_search", lambda q, max_results=3: (web_calls.append(q) or ([], True)))
    monkeypatch.setattr(ai, "chat_completion", lambda *args, **kwargs: "Here is how your PID works [S1].")

    from app import db

    with db.get_db() as conn:
        # Turn 1 with strong built-in Unit 3 PID lesson/insight sources should skip web fallback
        res = ai.tutor_reply(conn, "What is expected of my PID?", [], use_web=True, unit_filter="unit3")
        assert res["used_ai"] is True
        assert len(res["sources"]) >= 3
        assert web_calls == [], f"Expected web search to be skipped on strong local match, got {web_calls}"

        # Weak/unknown topic still calls web search with expanded acronyms
        ai.tutor_reply(conn, "Explain xyzzyunknownterm123 with WBS", [], use_web=True, unit_filter="all")
        assert len(web_calls) == 1
        assert "Work Breakdown Structure" in web_calls[0]

        # Explicit URL always triggers web_search with original URL intact
        ai.tutor_reply(conn, "Summarise https://example.com/btec-pid for my PID", [], use_web=True, unit_filter="unit3")
        assert len(web_calls) == 2
        assert "https://example.com/btec-pid" in web_calls[1]
