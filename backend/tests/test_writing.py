from __future__ import annotations

import json

import pytest

from app import ai
from app.db import get_db

ANSWER = "BEGIN input the amount then check it is between zero and the limit then output the total END"
BODY = {"task": "evaluation", "scenario_id": "currency-exchange", "answer": ANSWER, "code": "print('total')"}


def _last_id() -> int:
    with get_db() as conn:
        return conn.execute("SELECT COALESCE(MAX(id), 0) FROM attempts").fetchone()[0]


@pytest.fixture()
def clean(client):
    """The database is shared by the whole run, so leave no attempts behind."""
    attempts = _last_id()
    with get_db() as conn:
        log = conn.execute("SELECT COALESCE(MAX(id), 0) FROM activity_log").fetchone()[0]
    yield client
    with get_db() as conn:
        conn.execute("DELETE FROM attempts WHERE id>?", (attempts,))
        conn.execute("DELETE FROM activity_log WHERE id>?", (log,))


def test_lists_tasks_and_scenarios(clean):
    data = clean.get("/api/practice/writing").json()
    assert [t["id"] for t in data["tasks"]] == ["pseudocode", "testing", "evaluation"]
    assert data["rubrics"]["evaluation"]["max"] == 12
    assert any(s["id"] == "currency-exchange" and s["key_facts"] for s in data["scenarios"])


def test_marked_answer_is_saved_and_rewarded(clean, monkeypatch):
    prompts = []

    def reply(messages, **_):
        prompts.append(messages[-1]["content"])
        return json.dumps({"criteria": [{"id": "evaluation", "mark": 6, "points": []}], "next_fix": "Add evidence."})

    monkeypatch.setattr(ai, "ai_configured", lambda: True)
    monkeypatch.setattr(ai, "chat_completion", reply)
    before = _last_id()
    res = clean.post("/api/practice/writing/mark", json=BODY).json()
    assert res["status"] == "marked" and res["score"] == 5.0 and "reward" in res
    assert "context only, do not mark it" in prompts[0] and "print('total')" in prompts[0]
    with get_db() as conn:
        rows = conn.execute("SELECT tool, scenario_id, score FROM attempts WHERE id>?", (before,)).fetchall()
    assert [tuple(r) for r in rows] == [("evaluation", "currency-exchange", 5.0)]
    assert clean.get("/api/practice/writing").json()["latest"]["evaluation"]["score"] == 5.0


def test_unmarked_answer_saves_nothing(clean, monkeypatch):
    monkeypatch.setattr(ai, "ai_configured", lambda: False)
    before = _last_id()
    res = clean.post("/api/practice/writing/mark", json=BODY).json()
    assert res["status"] == "unmarked" and res["reason"] == "off" and "reward" not in res
    assert _last_id() == before


@pytest.mark.parametrize("change,status", [
    ({"task": "flowchart"}, 400), ({"scenario_id": "nope"}, 404), ({"answer": 5}, 400),
    ({"answer": "a " * 13_000}, 400), ({"code": "x" * 10_000}, 400),
])
def test_bad_input_is_rejected(clean, change, status):
    assert clean.post("/api/practice/writing/mark", json={**BODY, **change}).status_code == status
