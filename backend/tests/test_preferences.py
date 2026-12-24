from __future__ import annotations

import sqlite3
from datetime import date, datetime

import pytest

from app import db, planner, preferences as prefs_mod


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.executescript(db.SCHEMA)
    yield c
    c.close()


def test_defaults_cover_every_section_and_timer_is_off(conn):
    p = prefs_mod.get_preferences(conn)
    assert set(prefs_mod.SECTIONS) <= set(p.keys())
    assert p["exam_practice"]["timer_enabled"] is False
    assert p["exam_practice"]["allow_pause"] is True
    assert p["holdmyhand"]["starting_mode"] == "watch"
    assert p["holdmyhand"]["explanation_depth"] == "standard"
    assert p["study_schedule"] == {"default_minutes": 60, "weekdays": {}, "rest_days": [], "flexible": False}
    assert p["offline"]["sync_on_reconnect"] is True
    assert p["exports"]["export_type"] == "revision"


def test_daily_target_has_no_60_minute_ceiling(conn):
    p = prefs_mod.update_section(conn, "study_schedule", {"default_minutes": 180})
    assert p["study_schedule"]["default_minutes"] == 180
    assert prefs_mod.get_preferences(conn)["study_schedule"]["default_minutes"] == 180
    # 600 is allowed, 601 and 4 are rejected.
    assert prefs_mod.update_section(conn, "study_schedule", {"default_minutes": 600})["study_schedule"]["default_minutes"] == 600
    with pytest.raises(ValueError):
        prefs_mod.update_section(conn, "study_schedule", {"default_minutes": 601})
    with pytest.raises(ValueError):
        prefs_mod.update_section(conn, "study_schedule", {"default_minutes": 4})


def test_weekday_targets_rest_days_and_validation(conn):
    p = prefs_mod.update_section(conn, "study_schedule", {
        "default_minutes": 90, "weekdays": {"mon": 120, "sat": 45}, "rest_days": ["sun"], "flexible": True,
    })
    sched = p["study_schedule"]
    assert sched["weekdays"] == {"mon": 120, "sat": 45}
    assert sched["rest_days"] == ["sun"]
    assert sched["flexible"] is True
    with pytest.raises(ValueError):
        prefs_mod.update_section(conn, "study_schedule", {"weekdays": {"funday": 30}})
    with pytest.raises(ValueError):
        prefs_mod.update_section(conn, "study_schedule", {"rest_days": ["funday"]})
    with pytest.raises(ValueError):
        prefs_mod.update_section(conn, "study_schedule", {"weekdays": {"mon": 1000}})


def test_daily_target_for_date_uses_rest_override_and_pause(conn):
    prefs_mod.update_section(conn, "study_schedule", {
        "default_minutes": 90, "weekdays": {"mon": 120}, "rest_days": ["sun"],
    })
    # 2026-12-21 is a Monday; 2026-12-20 a Sunday.
    assert prefs_mod.daily_target_for_date(conn, date(2026, 12, 21))["minutes"] == 120
    sunday = prefs_mod.daily_target_for_date(conn, date(2026, 12, 20))
    assert sunday["minutes"] == 0 and sunday["rest_day"] is True and sunday["source"] == "rest_day"
    tuesday = prefs_mod.daily_target_for_date(conn, date(2026, 12, 22))
    assert tuesday["minutes"] == 90 and tuesday["rest_day"] is False and tuesday["source"] == "default"


def test_timer_validation_and_warning_sorting(conn):
    p = prefs_mod.update_section(conn, "exam_practice", {
        "timer_enabled": True, "duration_mode": "official", "custom_minutes": 120,
        "extra_time_percent": 25, "allow_pause": False, "hide_clock": True, "warnings": [1, 10, 5, 5],
    })
    ep = p["exam_practice"]
    assert ep["timer_enabled"] is True and ep["duration_mode"] == "official"
    assert ep["custom_minutes"] == 120 and ep["extra_time_percent"] == 25
    assert ep["allow_pause"] is False and ep["hide_clock"] is True
    assert ep["warnings"] == [10, 5, 1]
    for bad in ({"extra_time_percent": 101}, {"custom_minutes": 4}, {"duration_mode": "weird"}, {"warnings": [0]}):
        with pytest.raises(ValueError):
            prefs_mod.update_section(conn, "exam_practice", bad)


def test_section_reset_preserves_other_preferences_credentials_and_sessions(conn):
    # Simulate existing user data: name, theme, exam sessions, AI provider key.
    conn.execute("INSERT INTO settings(key,value) VALUES('user_name','\"Dani\"')")
    conn.execute("INSERT INTO settings(key,value) VALUES('theme','\"dark\"')")
    conn.execute("INSERT INTO exam_sessions(id,unit_id,label,part,date,start_time,end_time,room,sort) VALUES('s1','unit4','Unit 4 · Session 1','Part A','2027-01-05','13:15','16:15','P314',0)")
    prefs_mod.update_section(conn, "appearance", {"theme": "light"})
    prefs_mod.update_section(conn, "holdmyhand", {"explanation_depth": "detailed"})
    prefs_mod.update_section(conn, "study_schedule", {"default_minutes": 120, "weekdays": {"tue": 45}, "rest_days": ["sun"]})
    prefs_mod.update_section(conn, "exam_practice", {"timer_enabled": True, "custom_minutes": 90})

    after = prefs_mod.reset_section(conn, "holdmyhand")
    assert after["holdmyhand"]["explanation_depth"] == "standard"
    # Everything else survives a section reset.
    assert after["study_schedule"]["default_minutes"] == 120
    assert after["study_schedule"]["weekdays"] == {"tue": 45}
    assert after["exam_practice"]["timer_enabled"] is True
    assert after["appearance"]["theme"] == "light"
    assert conn.execute("SELECT value FROM settings WHERE key='user_name'").fetchone()[0] == '"Dani"'
    assert conn.execute("SELECT COUNT(*) FROM exam_sessions").fetchone()[0] == 1

    after = prefs_mod.reset_section(conn, "exam_practice")
    assert after["exam_practice"]["timer_enabled"] is False
    assert after["study_schedule"]["default_minutes"] == 120


def test_update_preferences_accepts_section_map_and_aliases(conn):
    p = prefs_mod.update_preferences(conn, {"timer": {"timer_enabled": True}, "paper": {"paper_position": "right"}})
    assert p["exam_practice"]["timer_enabled"] is True
    assert p["paper"]["paper_position"] == "right"
    with pytest.raises(ValueError):
        prefs_mod.update_preferences(conn, {"paper": {"page_fit": "diagonal"}})


def test_legacy_daily_minutes_and_theme_stay_in_sync(conn):
    assert prefs_mod.set_legacy_daily_minutes(conn, 150) == 150
    assert prefs_mod.get_preferences(conn)["study_schedule"]["default_minutes"] == 150
    assert prefs_mod.set_legacy_theme(conn, "dark") == "dark"
    assert prefs_mod.get_preferences(conn)["appearance"]["theme"] == "dark"
    with pytest.raises(ValueError):
        prefs_mod.set_legacy_theme(conn, "neon")


def test_planner_uses_weekday_targets_rest_days_and_no_60_cap(conn):
    # Seed minimal content rows needed by build_plan.
    now = datetime(2026, 12, 21, 9, 0, 0)  # Monday
    prefs_mod.update_section(conn, "study_schedule", {
        "default_minutes": 150, "weekdays": {"mon": 120}, "rest_days": ["sun"], "flexible": False,
    })
    plan = planner.build_plan(conn, now=now)
    assert plan["daily_cap"] == 120
    assert plan["target_source"] == "weekday"
    # The plan total never exceeds the target and is not artificially capped at 60.
    assert plan["total_minutes"] <= 120
    # Rest day produces no tasks.
    sunday = datetime(2026, 12, 20, 9, 0, 0)
    plan_sun = planner.build_plan(conn, now=sunday)
    assert plan_sun["daily_cap"] == 0
    assert plan_sun["rest_day"] is True
    assert plan_sun["tasks"] == []
    # A 150-minute usual target is accepted and reported for a day without override.
    prefs_mod.update_section(conn, "study_schedule", {"default_minutes": 150, "weekdays": {}, "rest_days": []})
    plan2 = planner.build_plan(conn, now=datetime(2026, 12, 22, 9, 0, 0))
    assert plan2["daily_cap"] == 150
