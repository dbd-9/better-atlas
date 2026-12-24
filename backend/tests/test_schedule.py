from __future__ import annotations

import sqlite3
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import db
from app.db import set_setting
from app.main import app
from app.planner import build_plan
from app.schedule import (
    build_calendar,
    end_guided_session,
    get_active_session,
    plan_custom_session,
    start_guided_session,
    update_guided_session,
    update_schedule_prefs,
)
from app.seed import seed_content_items, seed_exam_sessions

NOW = datetime(2026, 12, 22, 16, 30)


@pytest.fixture()
def conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.executescript(db.SCHEMA)
    seed_content_items(c)
    seed_exam_sessions(c)
    yield c
    c.close()


def test_calendar_projects_days_and_exams(conn):
    cal = build_calendar(conn, start_date_str="2026-12-22", days=28, now=NOW)
    assert len(cal["days"]) == 28
    assert cal["days"][0]["date"] == "2026-12-22"
    assert cal["days"][0]["is_today"] is True
    assert all("tasks" in d and "exams" in d for d in cal["days"])

    exam_days = [d for d in cal["days"] if d["exams"]]
    assert len(exam_days) >= 1
    for d in cal["days"]:
        for t in d["tasks"]:
            assert t["goal"]
            assert len(t["steps"]) >= 3
            assert t["start_clock"] and t["end_clock"]


def test_calendar_today_matches_daily_plan(conn):
    """Guided steps tick the daily plan by key, so today's calendar must use the same keys."""
    def keys_match():
        today = build_calendar(conn, start_date_str="2026-12-22", days=7, now=NOW)["days"][0]
        plan = build_plan(conn, NOW)
        assert [t["key"] for t in today["tasks"]] == [t["key"] for t in plan["tasks"]]
        assert today["daily_cap"] == plan["daily_cap"]

    keys_match()
    update_schedule_prefs(conn, day_minutes={"2026-12-20": 30, "2026-12-22": 150})
    keys_match()
    assert build_plan(conn, NOW)["daily_cap"] == 150
    set_setting(conn, "paused_dates", ["2026-12-21"])
    keys_match()


def test_custom_session_respects_time_budget_and_focus(conn):
    for mins in (15, 30, 45, 60, 90, 120):
        plan = plan_custom_session(conn, minutes=mins, focus="auto", energy="normal", now=NOW)
        assert plan["total_minutes"] == mins, f"Expected {mins}, got {plan['total_minutes']}"
        assert len(plan["blocks"]) >= 1
        for b in plan["blocks"]:
            assert b["steps"] and b["goal"] and b["done_criteria"]

    u3_plan = plan_custom_session(conn, minutes=45, focus="unit3", energy="normal", now=NOW)
    assert all(b["unit_id"] == "unit3" for b in u3_plan["blocks"])

    light_plan = plan_custom_session(conn, minutes=60, focus="unit4", energy="light", now=NOW)
    assert any(b["kind"] == "break" for b in light_plan["blocks"])


def test_guided_session_lifecycle(conn):
    assert get_active_session(conn) is None
    plan = plan_custom_session(conn, minutes=30, focus="unit4", energy="normal", now=NOW)
    session = start_guided_session(conn, plan)
    assert session["status"] == "active"
    assert session["current_index"] == 0

    updated = update_guided_session(conn, {"current_index": 1, "paused": True, "checked_steps": {"0": [0, 1]}})
    assert updated is not None
    assert updated["current_index"] == 1
    assert updated["paused"] is True
    assert updated["checked_steps"] == {"0": [0, 1]}

    ended = end_guided_session(conn, status="completed")
    assert ended is not None and ended["status"] == "completed"
    assert get_active_session(conn) is None

    # Finished blocks are skipped when a session starts (today's plan with ticked tasks).
    plan["blocks"][0]["done"] = True
    resumed = start_guided_session(conn, plan)
    assert resumed["current_index"] == 1
    assert resumed["step_seconds_left"] == plan["blocks"][1]["minutes"] * 60


def test_schedule_api_endpoints(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    with TestClient(app) as client:
        cal_res = client.get("/api/schedule/calendar?days=14")
        assert cal_res.status_code == 200
        assert len(cal_res.json()["days"]) == 14

        prefs_res = client.patch("/api/schedule/prefs", json={"preferred_start_time": "18:30", "day_minutes": {"2026-12-23": 90}})
        assert prefs_res.status_code == 200
        assert prefs_res.json()["prefs"]["preferred_start_time"] == "18:30"

        plan_res = client.post("/api/schedule/session/plan", json={"minutes": 45, "focus": "auto", "energy": "normal"})
        assert plan_res.status_code == 200
        plan = plan_res.json()
        assert plan["total_minutes"] == 45

        start_res = client.post("/api/schedule/session/start", json={"plan": plan})
        assert start_res.status_code == 200
        assert start_res.json()["session"]["status"] == "active"

        active_res = client.get("/api/schedule/session/active")
        assert active_res.status_code == 200
        assert active_res.json()["session"]["id"] == plan["id"]

        patch_res = client.patch("/api/schedule/session/active", json={"current_index": 1})
        assert patch_res.status_code == 200
        assert patch_res.json()["session"]["current_index"] == 1

        end_res = client.post("/api/schedule/session/end", json={"status": "completed"})
        assert end_res.status_code == 200
        assert client.get("/api/schedule/session/active").json()["session"] is None

        today_key = client.get("/api/dashboard").json()["plan"]["tasks"][0]["key"]
        first = client.post("/api/schedule/plan/complete", json={"task_key": today_key}).json()
        assert [c["key"] for c in first["completed"]] == [today_key]
        again = client.post("/api/schedule/plan/complete", json={"task_key": today_key}).json()
        assert again["completed"] == []
        assert next(t for t in again["plan"]["tasks"] if t["key"] == today_key)["done"] is True


def test_rest_day_plans_nothing_unless_the_date_has_its_own_minutes(conn):
    from app.preferences import update_section

    update_section(conn, "study_schedule", {"rest_days": ["sun"]})
    sunday, monday = build_calendar(conn, start_date_str="2026-12-27", days=2, now=NOW)["days"][:2]
    assert sunday["rest_day"] and sunday["tasks"] == [] and sunday["split_label"] == "Rest day"
    assert not monday["rest_day"] and monday["tasks"]
    plan = build_plan(conn, datetime(2026, 12, 27, 9))
    assert plan["rest_day"] and plan["tasks"] == []

    update_schedule_prefs(conn, day_minutes={"2026-12-27": 45})
    sunday = build_calendar(conn, start_date_str="2026-12-27", days=1, now=NOW)["days"][0]
    assert not sunday["rest_day"] and sunday["tasks"]
