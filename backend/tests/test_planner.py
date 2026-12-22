from __future__ import annotations

import json
import sqlite3
from datetime import datetime

import pytest

from app import db, progress
from app.db import get_content, set_setting
from app.planner import build_plan
from app.seed import seed_content_items, seed_exam_sessions

NOW = datetime(2026, 12, 22, 10, 0)


@pytest.fixture()
def conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.executescript(db.SCHEMA)
    seed_content_items(c)
    seed_exam_sessions(c)
    yield c
    c.close()


def attempt(c, tool, scenario, score, when="2026-12-21T12:00:00", feedback=None):
    c.execute("INSERT INTO attempts(tool, scenario_id, score, payload, feedback, created_at) VALUES(?,?,?,?,?,?)",
              (tool, scenario, score, "{}", json.dumps(feedback or {}), when))


def drills(plan):
    return [t for t in plan["tasks"] if t["route"].startswith("/practice") and t["kind"] == "practice"]


def mocks(plan):
    return [t for t in plan["tasks"] if t["route"].startswith("/mock")]


def test_untried_first_and_weak_beats_strong(conn):
    plan = build_plan(conn, NOW)
    assert plan["tasks"][0]["kind"] == "recall" and plan["tasks"][0]["minutes"] == 5
    assert "not tried yet" in drills(plan)[0]["detail"]
    assert len({t["route"] for t in drills(plan)}) == len(drills(plan))
    assert all(len(t["detail"].split()) < 12 for t in plan["tasks"])
    set_setting(conn, "daily_minutes", 45)
    for unit in ("unit4", "unit3"):
        attempt(conn, "mock", unit, 5)
    for tool in ("pseudocode", "testplan", "python", "testing", "evaluation"):
        attempt(conn, tool, "x", 10, "2026-12-18T12:00:00")
    attempt(conn, "flowchart", "solar-quote", 1)
    first = drills(build_plan(conn, NOW))[0]
    assert "tab=flowchart" in first["route"] and first["detail"] == "Last score 1/10"


def test_same_day_is_stable_and_days_are_spaced(conn):
    before = build_plan(conn, NOW)
    attempt(conn, "evaluation", "x", 2, NOW.isoformat())
    for card in get_content(conn, "flashcards"):
        conn.execute("INSERT INTO flashcard_reviews(card_id, due, updated_at) VALUES(?,?,?)", (card["id"], "2027-02-01T00:00:00", NOW.isoformat()))
    after = build_plan(conn, NOW.replace(hour=22))
    assert [t["key"] for t in after["tasks"]] == [t["key"] for t in before["tasks"]]
    yesterday = {t["title"] for t in drills(build_plan(conn, NOW.replace(day=20)))}
    today = {t["title"] for t in drills(build_plan(conn, NOW.replace(day=21)))}
    assert not yesterday & today


def test_cap_and_split(conn):
    for cap, expected in ((5, 15), (60, 60), (240, 240), (999, 240)):
        set_setting(conn, "daily_minutes", cap)
        plan = build_plan(conn, NOW)
        assert plan["daily_cap"] == expected and plan["total_minutes"] <= expected
    set_setting(conn, "daily_minutes", 240)
    plan = build_plan(conn, NOW)
    assert "Unit 4" in plan["split_label"] and "Unit 3" in plan["split_label"]
    assert build_plan(conn, datetime(2027, 1, 2, 9))["split_label"] == "100% Unit 4"
    assert build_plan(conn, datetime(2027, 1, 8, 9))["split_label"] == "100% Unit 3"


def test_exam_week_is_light(conn):
    set_setting(conn, "daily_minutes", 240)
    for day in (datetime(2027, 1, 4, 9), datetime(2027, 1, 6, 9), datetime(2027, 1, 11, 9), datetime(2027, 1, 13, 9)):
        plan = build_plan(conn, day)
        assert [t["kind"] for t in plan["tasks"]] == ["recall", "practice"], day
        assert not mocks(plan) and plan["total_minutes"] <= 20


def test_mock_rules(conn):
    short = mocks(build_plan(conn, NOW))[0]
    assert short["route"] == "/mock?unit=unit4&short=1" and short["title"].startswith("Short") and short["minutes"] < 60
    set_setting(conn, "daily_minutes", 180)
    assert mocks(build_plan(conn, NOW))[0]["minutes"] == 120
    attempt(conn, "mock", "unit4", 5)
    assert [t["route"] for t in mocks(build_plan(conn, NOW))] == ["/mock?unit=unit3"]
    attempt(conn, "mock", "unit3", 5)
    assert not mocks(build_plan(conn, NOW))
    assert mocks(build_plan(conn, datetime(2026, 12, 29, 9)))
    assert not mocks(build_plan(conn, datetime(2027, 1, 3, 9)))


def test_mock_feedback_counts_as_evidence(conn):
    attempt(conn, "mock", "unit4", 5, feedback={"activities": [{"id": "u4-code", "mark": 3, "max": 24}], "junk": [None, "x"]})
    code = [t for t in drills(build_plan(conn, NOW)) if "tab=python" in t["route"]]
    assert code and code[0]["detail"] == "Last score 1.25/10"


@pytest.mark.parametrize("tool,route,target", [
    ("pseudocode", "/practice?tab=writing&task=pseudocode", "x"),
    ("testing", "/practice?tab=writing&task=testing", "x"),
    ("evaluation", "/practice?tab=writing&task=evaluation", "x"),
    ("costing", "/practice?tab=costing", "x"),
    ("mock", "/mock?unit=unit4", "unit4"),
])
def test_auto_tick(conn, monkeypatch, tool, route, target):
    plan = {"date": "2026-12-22", "tasks": [{"key": "k", "title": "t", "unit_id": "unit4", "route": route, "kind": "practice"}]}
    monkeypatch.setattr(progress, "build_plan", lambda _c: plan)
    assert [t["key"] for t in progress.complete_for_check(conn, tool, target, 4)] == ["k"]


def test_saved_attempt_marks_task_done_without_writing(conn):
    set_setting(conn, "daily_minutes", 240)
    for unit in ("unit4", "unit3"):
        attempt(conn, "mock", unit, 5)
    task = next(t for t in build_plan(conn, NOW)["tasks"] if "tab=writing" in t["route"])
    attempt(conn, task["route"].rsplit("=", 1)[1], "x", 3, NOW.isoformat())
    changes = conn.total_changes
    assert next(t for t in build_plan(conn, NOW)["tasks"] if t["key"] == task["key"])["done"]
    assert conn.total_changes == changes


def test_reseed_is_idempotent_and_solar_cards_are_gone(conn):
    conn.execute("INSERT INTO content_items(kind, id, sort, data) VALUES('flow_scenarios','gen-mine',99,'{\"id\":\"gen-mine\"}')")
    conn.execute("INSERT INTO content_items(kind, id, sort, data) VALUES('flashcards','f4',99,'{\"id\":\"f4\"}')")
    conn.execute("INSERT INTO flashcard_reviews(card_id, due, updated_at) VALUES('f4','2027-01-01','2026-12-01')")
    seed_content_items(conn)
    count = conn.execute("SELECT COUNT(*) FROM content_items").fetchone()[0]
    seed_content_items(conn)
    assert conn.execute("SELECT COUNT(*) FROM content_items").fetchone()[0] == count
    ids = {c["id"] for c in get_content(conn, "flashcards")}
    assert not ids & {"f4", "f5", "f6", "f9"} and {"f-boundary", "f-worked", "f-lookup", "f-validation"} <= ids
    assert {"gen-mine", "solar-quote", "past-pizza-flow"} <= {s["id"] for s in get_content(conn, "flow_scenarios")}
    assert len(get_content(conn, "python_scenarios")) == 10
    assert conn.execute("SELECT COUNT(*) FROM flashcard_reviews").fetchone()[0] == 1
