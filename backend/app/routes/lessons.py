"""Lessons and examiner-insight routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, HTTPException

from ..db import (
    get_content,
    get_db,
    log_activity,
    now_iso,
)
from ..game import latest_reward
from ..planner import (
    lesson_progress_map,
)
from ..progress import (
    complete_for_lesson,
)
from .common import _content_item

router = APIRouter()


# ---------------------------------------------------------------------------
# Lessons & examiner insights
# ---------------------------------------------------------------------------

@router.get("/api/lessons")
def list_lessons(unit: str | None = None) -> dict[str, Any]:
    with get_db() as conn:
        lessons = get_content(conn, "lessons")
        prog = lesson_progress_map(conn)
        out = []
        for lesson in lessons:
            if unit and lesson["unit_id"] != unit:
                continue
            p = prog.get(lesson["id"], {})
            cards = lesson.get("cards", [])
            out.append({
                "id": lesson["id"], "unit_id": lesson["unit_id"], "title": lesson["title"],
                "subtitle": lesson.get("subtitle", ""), "minutes": lesson.get("minutes", 8),
                "priority": bool(lesson.get("priority")), "icon": lesson.get("icon", "BookOpen"),
                "source": lesson.get("source", ""), "cards_total": len(cards),
                "cards_done": int(p.get("cards_done", 0) or 0), "completed": bool(p.get("completed", 0)),
                "quiz_correct": int(p.get("quiz_correct", 0) or 0), "quiz_total": int(p.get("quiz_total", 0) or 0),
                "practice": lesson.get("practice"),
            })
        return {"lessons": out}


@router.get("/api/lessons/{lesson_id}")
def get_lesson(lesson_id: str) -> dict[str, Any]:
    with get_db() as conn:
        lesson = _content_item(conn, "lessons", lesson_id)
        if not lesson:
            raise HTTPException(404, "Lesson not found")
        p = conn.execute("SELECT * FROM lesson_progress WHERE lesson_id=?", (lesson_id,)).fetchone()
        progress = dict(p) if p else {"lesson_id": lesson_id, "cards_done": 0, "completed": 0, "quiz_correct": 0, "quiz_total": 0}
        return {"lesson": lesson, "progress": progress}


@router.post("/api/lessons/{lesson_id}/progress")
def update_lesson_progress(lesson_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    with get_db() as conn:
        lesson = _content_item(conn, "lessons", lesson_id)
        if not lesson:
            raise HTTPException(404, "Lesson not found")
        cards_total = len(lesson.get("cards", []))
        existing = conn.execute("SELECT * FROM lesson_progress WHERE lesson_id=?", (lesson_id,)).fetchone()
        prev_done = int(existing["cards_done"]) if existing else 0
        prev_completed = bool(existing["completed"]) if existing else False
        try:
            cards_done = int(body.get("cards_done", prev_done))
        except Exception:
            cards_done = prev_done
        cards_done = max(prev_done, max(0, min(cards_total, cards_done)))
        prev_qc = int(existing["quiz_correct"]) if existing else 0
        prev_qt = int(existing["quiz_total"]) if existing else 0
        try:
            quiz_correct = max(0, int(body.get("quiz_correct", prev_qc) or 0))
        except Exception:
            quiz_correct = prev_qc
        try:
            quiz_total = max(0, int(body.get("quiz_total", prev_qt) or 0))
        except Exception:
            quiz_total = prev_qt
        completed = bool(prev_completed or body.get("completed") or (cards_total > 0 and cards_done >= cards_total))
        if completed and cards_total > 0:
            cards_done = max(cards_done, cards_total)
        conn.execute(
            """INSERT INTO lesson_progress(lesson_id, cards_done, completed, quiz_correct, quiz_total, updated_at)
               VALUES(?,?,?,?,?,?)
               ON CONFLICT(lesson_id) DO UPDATE SET cards_done=excluded.cards_done, completed=excluded.completed,
                 quiz_correct=excluded.quiz_correct, quiz_total=excluded.quiz_total, updated_at=excluded.updated_at""",
            (lesson_id, cards_done, int(completed), max(quiz_correct, prev_qc), max(quiz_total, prev_qt), now_iso()),
        )
        if completed and not prev_completed:
            log_activity(conn, "lesson_completed", lesson["title"], lesson["unit_id"])
        plan_completed = complete_for_lesson(conn, lesson_id) if completed else []
        row = conn.execute("SELECT * FROM lesson_progress WHERE lesson_id=?", (lesson_id,)).fetchone()
        reward = latest_reward(conn) if completed and not prev_completed else None
        return {"progress": dict(row), "plan_completed": plan_completed, "reward": reward}


@router.get("/api/insights")
def list_insights(unit: str | None = None) -> dict[str, Any]:
    with get_db() as conn:
        items = [i for i in get_content(conn, "insights") if not unit or i["unit_id"] == unit]
        return {"insights": items}
