"""Progress logging helpers.

Everything a learner does is written to SQLite immediately (lessons, flashcards,
traps, checks, reviews, plan ticks). This module keeps the derived numbers used
by the dashboard, the Learn/Practice pages and automatic daily-plan ticks in one
place so progress never lives only in browser memory.
"""
from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import parse_qs, urlparse

from .db import get_content, log_activity, now_iso, today_local
from .planner import build_plan, local_date, mock_unit


def _route(route: str) -> dict[str, str]:
    """Parse an internal route like /practice?tab=unit3&task=u3-pid or /learn/u4-python."""
    parsed = urlparse(route or "")
    path = parsed.path or ""
    query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
    return {"path": path, **query}


def _insert_plan_done(conn: sqlite3.Connection, plan: dict[str, Any], keys: list[str]) -> list[dict[str, Any]]:
    today = plan["date"]
    by_key = {t["key"]: t for t in plan["tasks"]}
    completed: list[dict[str, Any]] = []
    for key in keys:
        task = by_key.get(key)
        if not task:
            continue
        cur = conn.execute(
            "INSERT OR IGNORE INTO plan_completions(date, task_key, completed_at) VALUES(?,?,?)",
            (today, key, now_iso()),
        )
        if cur.rowcount:
            log_activity(conn, "plan_task", task["title"], task["unit_id"])
            completed.append({"key": key, "title": task["title"], "unit_id": task["unit_id"]})
    return completed


def complete_for_lesson(conn: sqlite3.Connection, lesson_id: str) -> list[dict[str, Any]]:
    plan = build_plan(conn)
    keys = [
        t["key"] for t in plan["tasks"]
        if t["kind"] == "learn" and (t["route"] == f"/learn/{lesson_id}" or t["key"].endswith(f":{lesson_id}"))
    ]
    return _insert_plan_done(conn, plan, keys)


def complete_for_check(conn: sqlite3.Connection, tool: str, target_id: str, score: float) -> list[dict[str, Any]]:
    """Tick today's matching practice task once the check passes (6+, Python 8+)."""
    threshold = 8.0 if tool == "python" else 6.0
    if tool in ("pseudocode", "testing", "evaluation", "costing", "mock"):
        threshold = 0.0  # saved work counts, matching build_plan
    tab = {"flowchart": "flowchart", "testplan": "testplan", "python": "python", "u3": "unit3", "costing": "costing",
           "pseudocode": "writing", "testing": "writing", "evaluation": "writing", "mock": "mock"}.get(tool)
    if not tab or float(score) < threshold:
        return []
    plan = build_plan(conn)
    keys: list[str] = []
    for t in plan["tasks"]:
        if t["kind"] != "practice":
            continue
        r = _route(t["route"])
        if tab == "mock":
            if r["path"] == "/mock" and r.get("unit") == mock_unit(target_id):
                keys.append(t["key"])
            continue
        if r.get("tab") != tab:
            continue
        if tab == "writing":
            if r.get("task") != tool:
                continue
        elif tab == "unit3":
            if r.get("task") != target_id:
                continue
        elif r.get("scenario") and r["scenario"] != target_id:
            continue
        keys.append(t["key"])
    return _insert_plan_done(conn, plan, keys)


def _today_activity(conn: sqlite3.Connection, kind: str, today: str) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT kind, detail, unit_id, created_at FROM activity_log WHERE kind=?", (kind,)).fetchall()
    return [dict(r) for r in rows if local_date(r["created_at"]) == today]


def complete_for_flashcards(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Tick a “Recall: N flashcards” task once N cards have been rated today."""
    today = today_local()
    counts = {"unit3": 0, "unit4": 0, "all": 0}
    for a in _today_activity(conn, "flashcard", today):
        counts["all"] += 1
        if a["unit_id"] in ("unit3", "unit4"):
            counts[a["unit_id"]] += 1
    plan = build_plan(conn)
    keys: list[str] = []
    for t in plan["tasks"]:
        if t["kind"] != "recall":
            continue
        r = _route(t["route"])
        if r.get("tab") != "flashcards":
            continue
        m = re.search(r"(\d+)\s+(?:Unit\s*\d+\s+)?(?:flashcards?|cards?)", t["title"])
        target = int(m.group(1)) if m else 3
        unit = r.get("unit") or "all"
        if counts.get(unit, counts["all"]) >= target:
            keys.append(t["key"])
    return _insert_plan_done(conn, plan, keys)


def complete_for_traps(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Tick a traps task after 3 correct answers today in the matching unit."""
    today = today_local()
    counts = {"unit3": 0, "unit4": 0, "all": 0}
    for a in _today_activity(conn, "trap", today):
        if not (a["detail"] or "").endswith(" · correct"):
            continue
        counts["all"] += 1
        if a["unit_id"] in ("unit3", "unit4"):
            counts[a["unit_id"]] += 1
    plan = build_plan(conn)
    keys: list[str] = []
    for t in plan["tasks"]:
        if t["kind"] not in ("practice", "recall"):
            continue
        r = _route(t["route"])
        if r.get("tab") != "traps":
            continue
        m = re.search(r"(\d+)\s+(?:correct|questions?|traps?)", t["title"])
        target = int(m.group(1)) if m else 3
        unit = r.get("unit") or "all"
        if counts.get(unit, counts["all"]) >= target:
            keys.append(t["key"])
    return _insert_plan_done(conn, plan, keys)


def flashcard_stats(conn: sqlite3.Connection) -> dict[str, int]:
    today = today_local()
    reviewed_total = conn.execute("SELECT COUNT(*) AS n FROM flashcard_reviews").fetchone()["n"]
    reviewed_today = len(_today_activity(conn, "flashcard", today))
    cards = get_content(conn, "flashcards")
    reviews = {r["card_id"]: dict(r) for r in conn.execute("SELECT * FROM flashcard_reviews").fetchall()}
    now = now_iso()
    fresh = due = later = 0
    for c in cards:
        r = reviews.get(c["id"])
        if not r:
            fresh += 1
        elif r["due"] <= now:
            due += 1
        else:
            later += 1
    return {
        "reviewed_total": int(reviewed_total), "reviewed_today": int(reviewed_today),
        "fresh": fresh, "due": due, "later": later, "total_cards": len(cards),
    }


def progress_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    today = today_local()
    lessons = get_content(conn, "lessons")
    lesson_prog = {r["lesson_id"]: dict(r) for r in conn.execute("SELECT * FROM lesson_progress").fetchall()}
    lessons_completed = sum(1 for l in lessons if lesson_prog.get(l["id"], {}).get("completed"))
    cards_total = sum(len(l.get("cards", [])) for l in lessons)
    cards_done = sum(min(len(l.get("cards", [])), int(lesson_prog.get(l["id"], {}).get("cards_done", 0) or 0)) for l in lessons)

    fc = flashcard_stats(conn)
    attempts_total = conn.execute("SELECT COUNT(*) AS n FROM attempts").fetchone()["n"]
    avg_row = conn.execute("SELECT COALESCE(AVG(score), 0) AS a FROM attempts WHERE score > 0").fetchone()
    traps = get_content(conn, "traps")
    trap_prog = {r["trap_id"]: dict(r) for r in conn.execute("SELECT * FROM trap_answers").fetchall()}
    traps_mastered = sum(1 for t in traps if trap_prog.get(t["id"], {}).get("correct"))

    recent_rows = [dict(r) for r in conn.execute(
        "SELECT id, kind, detail, unit_id, created_at FROM activity_log ORDER BY id DESC LIMIT 15"
    ).fetchall()]
    # Query a 48h UTC window so local-day counts stay exact even if >120 actions happen today.
    cutoff = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(timespec="seconds")
    window_rows = [dict(r) for r in conn.execute(
        "SELECT kind, detail, unit_id, created_at FROM activity_log WHERE created_at >= ?",
        (cutoff,),
    ).fetchall()]
    today_acts = [a for a in window_rows if local_date(a["created_at"]) == today]
    attempts_today = sum(1 for a in today_acts if a["kind"].startswith("attempt:"))
    lessons_today = sum(1 for a in today_acts if a["kind"] == "lesson_completed")
    traps_today = sum(1 for a in today_acts if a["kind"] == "trap")
    plan_done_today = conn.execute("SELECT COUNT(*) AS n FROM plan_completions WHERE date=?", (today,)).fetchone()["n"]

    return {
        "date": today,
        "lessons_completed": lessons_completed,
        "lessons_total": len(lessons),
        "cards_done": cards_done,
        "cards_total": cards_total,
        "lessons_today": lessons_today,
        "flashcards_reviewed": fc["reviewed_total"],
        "flashcards_today": fc["reviewed_today"],
        "flashcards_due": fc["due"],
        "flashcards_fresh": fc["fresh"],
        "flashcards_later": fc["later"],
        "flashcards_total_cards": fc["total_cards"],
        "attempts": int(attempts_total),
        "attempts_today": attempts_today,
        "avg_score": round(float(avg_row["a"] or 0), 1),
        "traps_mastered": traps_mastered,
        "traps_total": len(traps),
        "traps_today": traps_today,
        "plan_completed_today": int(plan_done_today),
        "recent_activity": recent_rows,
        "lesson_progress": [
            {
                "lesson_id": lid,
                "cards_done": int(p.get("cards_done", 0) or 0),
                "completed": bool(p.get("completed", 0)),
                "quiz_correct": int(p.get("quiz_correct", 0) or 0),
                "quiz_total": int(p.get("quiz_total", 0) or 0),
                "updated_at": p.get("updated_at", ""),
            }
            for lid, p in lesson_prog.items()
        ],
    }
