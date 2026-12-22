from __future__ import annotations

import pytest

from app import ai, marking, mocks
from app.db import get_db


@pytest.fixture()
def clock(client, monkeypatch):
    """A clock the test moves, with no mocks, attempts or log rows left behind in the shared database."""
    at = [1_000_000.0]
    monkeypatch.setattr(mocks, "now", lambda: at[0])
    with get_db() as conn:
        conn.execute("DELETE FROM mocks")
        last = conn.execute("SELECT COALESCE(MAX(id), 0) FROM activity_log").fetchone()[0]
    yield at
    with get_db() as conn:
        conn.execute("DELETE FROM mocks")
        conn.execute("DELETE FROM activity_log WHERE id>?", (last,))
        conn.execute("DELETE FROM attempts WHERE tool='mock'")


def make(client, unit="unit4", start=True, **extra):
    mock = client.post("/api/mocks", json={"unit": unit, **extra}).json()
    return client.post(f"/api/mocks/{mock['id']}/start").json() if start else mock


def save(client, mock, activity, text, rev):
    return client.put(f"/api/mocks/{mock['id']}/answers", json={"activity": activity, "text": text, "rev": rev})


def finish(client, mock, sitting):
    return client.post(f"/api/mocks/{mock['id']}/finish", json={"sitting": sitting}).json()


def test_clock_expiry_and_grace(client, clock):
    mock = make(client)
    assert mock["status"] == "running" and mock["seconds_left"] == 7200 and mock["paper"]["total_marks"] == 68
    with get_db() as conn:
        assert mocks.active_sitting(conn)["mock_id"] == mock["id"]
    clock[0] += 7200 + mocks.GRACE - 1
    with get_db() as conn:
        assert mocks.active_sitting(conn) is None
    assert save(client, mock, "u4-code", "last autosave", 1).status_code == 200
    clock[0] += 2
    assert save(client, mock, "u4-code", "too late", 2).status_code == 409
    after = client.get(f"/api/mocks/{mock['id']}").json()
    assert after["status"] == "ready" and after["sitting"] == 1 and "paper" not in after and "activities" not in after


def test_short_version_finish_early_and_next_sitting(client, clock):
    mock = make(client, short=True)
    assert mock["seconds_left"] == 2400
    assert finish(client, mock, 0)["status"] == "ready"
    assert save(client, mock, "u4-code", "after finishing", 1).status_code == 409
    clock[0] += 86_400
    assert client.post(f"/api/mocks/{mock['id']}/start").json()["seconds_left"] == 2400
    assert finish(client, mock, 0)["status"] == "running"  # a repeated finish leaves sitting 2 alone


def test_part_b_is_hidden_until_it_starts(client, clock):
    mock = make(client, "unit3")
    assert [p["part"] for p in mock["paper"]["parts"]] == ["Part A"]
    assert [a["id"] for a in mock["activities"]] == ["u3-pid", "u3-plans"]
    assert save(client, mock, "u3-pid", "my pid", 1).status_code == 200
    assert save(client, mock, "u3-email", "early", 1).status_code == 409
    between = finish(client, mock, 0)
    assert "paper" not in between
    second = client.post(f"/api/mocks/{mock['id']}/start").json()
    assert len(second["paper"]["parts"]) == 2
    first = second["activities"][0]
    assert first["answer"]["text"] == "my pid" and not first["writable"]
    assert save(client, mock, "u3-pid", "changed", 2).status_code == 409


def test_older_text_never_replaces_newer(client, clock):
    mock = make(client)
    assert save(client, mock, "u4-code", "newer", 10).json()["saved"]
    stale = save(client, mock, "u4-code", "older", 9).json()
    assert not stale["saved"] and stale["answer"]["text"] == "newer"


def test_bad_requests(client, clock):
    assert client.get("/api/mocks/nope").status_code == 404
    assert client.post("/api/mocks/nope/start").status_code == 404
    assert client.post("/api/mocks/nope/mark", json={"activity": "u4-code"}).status_code == 404
    assert client.post("/api/mocks", json={"unit": "unit4", "paper_id": "nope"}).status_code == 404
    mock = make(client)
    assert save(client, mock, "u3-pid", "wrong unit", 1).status_code == 404
    assert save(client, mock, "u4-code", "x" * (mocks.MAX_ANSWER + 1), 1).status_code == 400
    assert client.post(f"/api/mocks/{mock['id']}/mark", json={"activity": "u4-code"}).status_code == 409
    other = make(client, "unit3", start=False)
    assert client.post(f"/api/mocks/{other['id']}/start").status_code == 409


def test_sat_papers_drop_to_the_back(client, clock):
    mock = make(client)
    listed = client.get("/api/mocks/papers?unit=unit4").json()["papers"]
    assert not listed[0]["seen"] and listed[-1]["seen"]
    assert make(client, start=False)["title"] != mock["title"]


def test_marking_retry_and_one_attempt(client, clock, monkeypatch):
    mock = make(client, "unit3")
    save(client, mock, "u3-pid", "one two three four five six seven eight nine", 1)
    finish(client, mock, 0)
    client.post(f"/api/mocks/{mock['id']}/start")
    finish(client, mock, 1)

    def fake(activity, answer, scenario=""):
        if not answer:
            return marking._unmarked(marking.ACTIVITIES[activity], "short", "")
        assert scenario
        return marking._unmarked(marking.ACTIVITIES[activity], "error", "Timed out")

    monkeypatch.setattr(ai, "ai_configured", lambda: True)
    monkeypatch.setattr(marking, "mark", fake)

    def post(activity, **extra):
        return client.post(f"/api/mocks/{mock['id']}/mark", json={"activity": activity, **extra})

    assert post("u3-plans", marks={"gantt": 1, "costs": 1}).status_code == 400
    assert post("u3-pid").json()["result"]["reason"] == "error"
    criteria = marking.self_mark("u3-pid", {"document": 8, "risk": 4, "communication": 3})["criteria"]
    monkeypatch.setattr(marking, "mark", lambda *a: marking.result(marking.ACTIVITIES["u3-pid"], criteria, "", "ai"))
    assert post("u3-pid").json()["result"]["mark"] == 15
    monkeypatch.setattr(marking, "mark", fake)
    post("u3-plans")
    post("u3-checkpoint")
    last = post("u3-email").json()
    assert last["reward"] and last["mock"]["status"] == "done"
    totals = last["mock"]["totals"]
    assert totals["max"] == 66 and totals["mark"] == 15 and totals["low"] < totals["high"]
    assert totals["activities"][0]["lost"] >= totals["activities"][-1]["lost"]
    assert "reward" not in post("u3-email").json()
    with get_db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM attempts WHERE tool='mock'").fetchone()[0] == 1
