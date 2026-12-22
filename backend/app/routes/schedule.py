"""Calendar, detailed schedule, custom session planning and guided session routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, HTTPException

from ..db import get_db, log_activity
from ..planner import build_plan
from ..progress import _insert_plan_done
from ..schedule import (
    build_calendar,
    end_guided_session,
    get_active_session,
    plan_custom_session,
    start_guided_session,
    update_guided_session,
    update_schedule_prefs,
)

router = APIRouter()


@router.get("/api/schedule/calendar")
def get_calendar(start_date: str | None = None, days: int = 35) -> dict[str, Any]:
    with get_db() as conn:
        return build_calendar(conn, start_date_str=start_date, days=days)


@router.patch("/api/schedule/prefs")
def patch_schedule_prefs(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    with get_db() as conn:
        prefs = update_schedule_prefs(
            conn,
            preferred_start_time=body.get("preferred_start_time"),
            day_minutes=body.get("day_minutes"),
        )
        return {"prefs": prefs}


@router.post("/api/schedule/session/plan")
def create_session_plan(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    try:
        minutes = int(body.get("minutes", 45))
    except (TypeError, ValueError):
        raise HTTPException(400, "minutes must be a number")
    focus = str(body.get("focus") or "auto")
    energy = str(body.get("energy") or "normal")
    start_time = body.get("start_time")
    with get_db() as conn:
        return plan_custom_session(
            conn,
            minutes=minutes,
            focus=focus,
            energy=energy,
            start_time_str=str(start_time) if start_time else None,
        )


@router.post("/api/schedule/plan/complete")
def complete_plan_task(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    """Tick a task in today's plan. Unlike /api/plan/toggle this never un-ticks."""
    key = str(body.get("task_key") or "")
    if not key:
        raise HTTPException(400, "task_key required")
    with get_db() as conn:
        plan = build_plan(conn)
        completed = _insert_plan_done(conn, plan, [key])
        return {"completed": completed, "plan": build_plan(conn)}


@router.get("/api/schedule/session/active")
def active_session() -> dict[str, Any]:
    with get_db() as conn:
        return {"session": get_active_session(conn)}


@router.post("/api/schedule/session/start")
def start_session(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    plan = body.get("plan") if isinstance(body.get("plan"), dict) else body
    with get_db() as conn:
        try:
            session = start_guided_session(conn, plan)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        return {"session": session}


@router.patch("/api/schedule/session/active")
def patch_active_session(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    with get_db() as conn:
        session = update_guided_session(conn, body)
        if not session:
            raise HTTPException(404, "No active guided session")
        return {"session": session}


@router.post("/api/schedule/session/end")
def finish_active_session(body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    status = str(body.get("status") or "ended")
    with get_db() as conn:
        session = end_guided_session(conn, status=status)
        if session and status == "completed":
            log_activity(conn, "guided_session", f"{session.get('title', 'Guided session')} ({session.get('total_minutes', 0)} min)", "")
        return {"session": session}
