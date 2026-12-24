"""Health, settings, dashboard, daily plan, grades and setup routes."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Body, HTTPException

from .. import ai
from .. import preferences as pref_store
from ..config import (
    APP_VERSION,
    DATA_DIR,
    MATERIALS_DIR,
)
from ..db import (
    get_db,
    get_setting,
    log_activity,
    now_iso,
    set_setting,
    today_local,
)
from ..game import game_state
from ..planner import (
    MARK_FIELDS,
    build_plan,
    continue_learning,
    exam_sessions,
    grades_payload,
    next_session,
    unit3_summary,
    unit4_summary,
)
from ..progress import (
    progress_summary,
)
from ..setup_imports import setup_files
from .common import _attempt_payload, _storage_info

router = APIRouter()


# ---------------------------------------------------------------------------
# Health, settings, dashboard
# ---------------------------------------------------------------------------

@router.get("/api/health")
def health() -> dict[str, Any]:
    with get_db() as conn:
        s = _storage_info(conn)
    return {
        "ok": True, "version": APP_VERSION, "ai": ai.ai_info(),
        "storage": s, "today": today_local(), "now": now_iso(),
        "paths": {"data": str(DATA_DIR), "inbox": str(MATERIALS_DIR)},
    }


@router.get("/api/settings")
def get_settings() -> dict[str, Any]:
    with get_db() as conn:
        prefs = pref_store.get_preferences(conn)
        return {
            "setup_complete": get_setting(conn, "setup_complete", True),
            "user_name": get_setting(conn, "user_name", ""),
            "daily_minutes": int(prefs["study_schedule"]["default_minutes"]),
            "theme": prefs["appearance"]["theme"],
            "paused_dates": get_setting(conn, "paused_dates", []) or [],
            "sessions": exam_sessions(conn, include_empty=True),
            "ai": ai.ai_info(),
            "storage": _storage_info(conn),
            "paths": {"data": str(DATA_DIR), "inbox": str(MATERIALS_DIR)},
            "version": APP_VERSION,
            **pref_store.public_preferences(conn),
        }


@router.patch("/api/settings")
def patch_settings(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    with get_db() as conn:
        if "user_name" in body:
            name = str(body["user_name"]).strip()[:40]
            set_setting(conn, "user_name", name)
        if "daily_minutes" in body:
            try:
                pref_store.set_legacy_daily_minutes(conn, body["daily_minutes"])
            except ValueError as exc:
                raise HTTPException(400, str(exc))
        if "theme" in body and body["theme"] in ("light", "dark", "system"):
            pref_store.set_legacy_theme(conn, body["theme"])
        try:
            if "preferences" in body:
                pref_store.update_preferences(conn, body["preferences"])
            for key, value in body.items():
                if key in pref_store.SECTION_ALIASES:  # a single section can be sent on its own
                    pref_store.update_section(conn, key, value)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        if "ai_mode" in body:
            if body["ai_mode"] not in ("online", "offline"):
                raise HTTPException(400, "ai_mode must be online or offline")
            set_setting(conn, "ai_mode", body["ai_mode"])
            ai.reload_runtime(conn)
        if "paused_dates" in body and isinstance(body["paused_dates"], list):
            clean = sorted({str(d) for d in body["paused_dates"] if isinstance(d, str) and len(d) == 10})
            set_setting(conn, "paused_dates", clean)
        if "sessions" in body and isinstance(body["sessions"], list):
            for s in body["sessions"]:
                if not isinstance(s, dict) or "id" not in s:
                    continue
                existing = conn.execute("SELECT * FROM exam_sessions WHERE id=?", (s["id"],)).fetchone()
                if not existing:
                    continue
                date_v = str(s.get("date", existing["date"]))
                start_v = str(s.get("start_time", existing["start_time"]))
                end_v = str(s.get("end_time", existing["end_time"]))
                room_v = str(s.get("room", existing["room"]))[:30]
                try:
                    # A blank date leaves this slot unscheduled.
                    start = datetime.fromisoformat(f"{date_v or '2000-01-01'}T{start_v}:00")
                    end = datetime.fromisoformat(f"{date_v or '2000-01-01'}T{end_v}:00")
                    if end <= start:
                        raise ValueError("End must follow start")
                except Exception:
                    raise HTTPException(400, f"Invalid date/time for session {s['id']}")
                conn.execute("UPDATE exam_sessions SET date=?, start_time=?, end_time=?, room=? WHERE id=?", (date_v, start_v, end_v, room_v, s["id"]))
    return get_settings()


@router.post("/api/settings/reset")
def reset_settings_section(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    """Reset one preferences section only. Papers, work, grades, sessions and keys are left alone."""
    with get_db() as conn:
        try:
            pref_store.reset_section(conn, str(body.get("section") or ""))
        except ValueError as exc:
            raise HTTPException(400, str(exc))
    return get_settings()


@router.put("/api/settings/ai")
def put_ai_settings(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    with get_db() as conn:
        try:
            ai.save_config(conn, body)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        conn.commit()
        ai.reload_runtime(conn)
        return {"saved": True, "ai": ai.ai_info()}


@router.get("/api/settings/ai/models")
def ai_models(provider: str) -> dict[str, Any]:
    try:
        return {"provider": provider, "models": ai.list_models(provider)}
    except ValueError as exc:
        raise HTTPException(404, str(exc))


@router.post("/api/settings/ai/test")
def test_ai_settings() -> dict[str, Any]:
    try:
        res = ai.test_connection()
    except ai.AIError as exc:
        return {"ok": False, "error": str(exc)}
    except Exception as exc:
        return {"ok": False, "error": f"Could not reach the provider ({type(exc).__name__})."}
    # If the key belongs to the other OpenCode billing channel (Go ↔ API balance), persist the
    # endpoint that actually worked so Tutor, sorting and review analysis use it immediately.
    if res.get("switched_base_url"):
        with get_db() as conn:
            set_setting(conn, "ai_base_url", res["switched_base_url"])
            ai.reload_runtime(conn)
    res["ai"] = ai.ai_info()
    return res


@router.post("/api/plan/pause")
def pause_today(body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    with get_db() as conn:
        day = str(body.get("date") or today_local())
        paused = bool(body.get("paused", True))
        dates = set(get_setting(conn, "paused_dates", []) or [])
        if paused:
            dates.add(day)
        else:
            dates.discard(day)
        set_setting(conn, "paused_dates", sorted(dates))
        return build_plan(conn)


@router.get("/api/dashboard")
def dashboard() -> dict[str, Any]:
    now = datetime.now()
    with get_db() as conn:
        storage = _storage_info(conn)
        recent_files = [
            dict(r) for r in conn.execute(
                "SELECT id, name, ext, unit_id, assignment, topic, doc_type, sort_status, preview_type, created_at, size FROM files ORDER BY created_at DESC, rowid DESC LIMIT 5"
            ).fetchall()
        ]
        last_activity = conn.execute("SELECT kind, detail, unit_id, created_at FROM activity_log ORDER BY id DESC LIMIT 1").fetchone()
        ps = progress_summary(conn)
        return {
            "user_name": get_setting(conn, "user_name", ""),
            "now": now.isoformat(timespec="seconds"),
            "today": now.strftime("%Y-%m-%d"),
            "next_session": next_session(conn, now),
            "sessions": exam_sessions(conn),
            "plan": build_plan(conn, now),
            "units": [unit4_summary(conn), unit3_summary(conn)],
            "continue_learning": continue_learning(conn, 3),
            "stats": {
                "lessons_completed": ps["lessons_completed"],
                "lessons_total": ps["lessons_total"],
                "cards_done": ps["cards_done"],
                "cards_total": ps["cards_total"],
                "attempts": ps["attempts"],
                "avg_score": ps["avg_score"],
                "flashcards_reviewed": ps["flashcards_reviewed"],
                "flashcards_today": ps["flashcards_today"],
                "attempts_today": ps["attempts_today"],
                "lessons_today": ps["lessons_today"],
                "traps_mastered": ps["traps_mastered"],
            },
            "game": game_state(conn),
            "progress": ps,
            "recent_activity": ps["recent_activity"],
            "recent_files": recent_files,
            "recent_attempts": [_attempt_payload(r) for r in conn.execute("SELECT * FROM attempts ORDER BY id DESC LIMIT 4").fetchall()],
            "last_activity": dict(last_activity) if last_activity else None,
            "storage": storage,
            "ai": ai.ai_info(),
        }


@router.get("/api/progress")
def get_progress() -> dict[str, Any]:
    """Persistent study log + derived progress counters."""
    with get_db() as conn:
        return progress_summary(conn)


@router.get("/api/game")
def get_game() -> dict[str, Any]:
    """XP, streak, quests and badges, replayed from the study log."""
    with get_db() as conn:
        return game_state(conn)


# ---------------------------------------------------------------------------
# Plan
# ---------------------------------------------------------------------------

@router.post("/api/plan/toggle")
def toggle_plan(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    day = str(body.get("date") or today_local())
    key = str(body.get("task_key") or "")
    if not key:
        raise HTTPException(400, "task_key required")
    with get_db() as conn:
        plan = build_plan(conn)
        if day != plan["date"]:
            raise HTTPException(400, "Can only tick off today's plan")
        valid = {t["key"] for t in plan["tasks"]}
        if key not in valid:
            raise HTTPException(404, "Task not in today's plan")
        existing = conn.execute("SELECT 1 FROM plan_completions WHERE date=? AND task_key=?", (day, key)).fetchone()
        if existing:
            conn.execute("DELETE FROM plan_completions WHERE date=? AND task_key=?", (day, key))
        else:
            conn.execute("INSERT INTO plan_completions(date, task_key, completed_at) VALUES(?,?,?)", (day, key, now_iso()))
            task = next(t for t in plan["tasks"] if t["key"] == key)
            log_activity(conn, "plan_task", task["title"], task["unit_id"])
        return build_plan(conn)


# ---------------------------------------------------------------------------
# Grades (Units 3 & 4 only)
# ---------------------------------------------------------------------------

@router.get("/api/grades")
def get_grades() -> dict[str, Any]:
    with get_db() as conn:
        return grades_payload(conn)


def save_marks(conn: sqlite3.Connection, unit: str, values: dict[str, Any], *, strict: bool = False) -> None:
    """Save a reported total or update individual scores. Blank and zero are different."""
    import math

    if unit not in MARK_FIELDS or not isinstance(values, dict):
        raise HTTPException(400, "Invalid unit or marks")
    limits = {field["key"]: field["max"] for field in MARK_FIELDS[unit]}
    limits["total"] = sum(limits.values())
    if not values or not values.keys() <= limits.keys():
        raise HTTPException(400, "Unknown mark field")
    if "total" in values and len(values) != 1:
        raise HTTPException(400, "Choose a total or a breakdown")
    if "total" not in values:
        values = {**values, "total": None}
    for key, val in values.items():
        num = None
        if val is not None and val != "":
            try:
                num = float(val)
            except (ValueError, TypeError, OverflowError):
                raise HTTPException(400, f"Invalid mark for {key}")
            if isinstance(val, bool) or not math.isfinite(num) or (strict and not 0 <= num <= limits[key]):
                raise HTTPException(400, f"Enter a mark between 0 and {limits[key]} for {key}")
            num = max(0.0, min(float(limits[key]), num))
        conn.execute(
            "INSERT INTO unit_marks(unit_id,key,value,updated_at) VALUES(?,?,?,?) "
            "ON CONFLICT(unit_id,key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (unit, key, num, now_iso()),
        )


@router.get("/api/setup/imports")
def get_setup_imports() -> dict[str, Any]:
    with get_db() as conn:
        return setup_files(conn)


@router.post("/api/setup/finish")
def finish_setup(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    """Only finish after every ambiguous file has an explicit destination."""
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute(
            """SELECT 1 FROM files f JOIN source_packs p ON p.id=f.pack_id
               WHERE p.kind='setup' AND f.sort_status='pending' LIMIT 1"""
        ).fetchone():
            raise HTTPException(409, "Confirm the remaining files before finishing setup.")
        marks = body.get("marks", {})
        if not isinstance(marks, dict):
            raise HTTPException(400, "Invalid marks")
        for unit, values in marks.items():
            save_marks(conn, unit, values, strict=True)
        conn.execute("UPDATE source_packs SET kind='upload', status='ready' WHERE kind='setup'")
        set_setting(conn, "setup_complete", True)
    return {"setup_complete": True}


@router.put("/api/grades/unit4")
def update_unit4(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    with get_db() as conn:
        save_marks(conn, "unit4", body if "total" in body else body.get("components"))
        return grades_payload(conn)


@router.put("/api/grades/unit3")
def update_unit3(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    with get_db() as conn:
        save_marks(conn, "unit3", body)
        return grades_payload(conn)
