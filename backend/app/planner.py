from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta
from typing import Any

from .db import get_content, get_setting
from .seed_content import U4_COMPONENTS, UNITS

U3_PARTS = [
    {"key": "part_a", "name": "Part A · PID + planning docs", "max": 36},
    {"key": "part_b", "name": "Part B · Checkpoint report + email", "max": 30},
]
MARK_FIELDS = {"unit3": U3_PARTS, "unit4": U4_COMPONENTS}


def _unit(unit_id: str) -> dict[str, Any]:
    for u in UNITS:
        if u["id"] == unit_id:
            return u
    raise KeyError(unit_id)


def grade_for(unit_id: str, total: float | None, boundary_index: int = 0) -> str | None:
    if total is None:
        return None
    unit = _unit(unit_id)
    b = unit["boundaries"][boundary_index]
    if total >= b["D"]:
        return "D"
    if total >= b["M"]:
        return "M"
    if total >= b["P"]:
        return "P"
    if total >= b["N"]:
        return "Near Pass"
    return "U"


def _mark_summary(conn: sqlite3.Connection, unit_id: str) -> dict[str, Any]:
    unit = _unit(unit_id)
    marks = dict(conn.execute("SELECT key, value FROM unit_marks WHERE unit_id=?", (unit_id,)))
    fields = []
    for field in MARK_FIELDS[unit_id]:
        mark = marks.get(field["key"])
        fields.append({
            **field, "mark": mark,
            "lost": round(field["max"] - mark, 1) if mark is not None else None,
            "pct": round(mark / field["max"] * 100, 1) if mark is not None else 0,
        })
    # A reported total is an alternative to the breakdown. Never invent component marks.
    direct = marks.get("total")
    values = [f["mark"] for f in fields if f["mark"] is not None]
    complete = direct is not None or len(values) == len(fields)
    total = direct if direct is not None else round(sum(values), 1) if values else None
    dates = [date.fromisoformat(s["date"]).strftime("%d %b %Y").lstrip("0")
             for s in exam_sessions(conn) if s["unit_id"] == unit_id]
    return {
        **unit, "exam_window": " · ".join(dates),
        "parts" if unit_id == "unit3" else "components": fields,
        "total": total, "mark": total, "total_override": direct, "complete": complete,
        "grade": grade_for(unit_id, total) if complete else None,
        "target_gap": round(max(0.0, unit["target_distinction"] - (total or 0)), 1),
        "pct": round((total or 0) / unit["max_marks"] * 100, 1),
        "has_marks": total is not None,
    }


def unit4_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    return _mark_summary(conn, "unit4")


def unit3_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    return _mark_summary(conn, "unit3")


def grades_payload(conn: sqlite3.Connection) -> dict[str, Any]:
    return {
        "units": [unit4_summary(conn), unit3_summary(conn)],
        "sessions": exam_sessions(conn),
        "boundary_sources": {
            "unit4": "Pearson BTEC L3 Computing grade boundaries (Jan/Jun 2026, Jun 2025)",
            "unit3": "Pearson BTEC L3 Computing grade boundaries (Jan/Jun 2026, Jun 2024)",
        },
        "note": "Distinction targets use a safety buffer above the latest boundary: Unit 4 = 55/68, Unit 3 = 46/66. Grade labels use the latest (June 2026) boundary.",
    }


# ---------------------------------------------------------------------------
# Exam sessions & calendar helpers
# ---------------------------------------------------------------------------

def exam_sessions(conn: sqlite3.Connection, include_empty: bool = False) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM exam_sessions ORDER BY sort ASC" if include_empty else "SELECT * FROM exam_sessions ORDER BY date, start_time, sort").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["code"] = _unit(d["unit_id"])["code"]
        if not d["date"]:
            if include_empty:
                out.append({**d, "start_iso": "", "end_iso": ""})
            continue
        start_dt = datetime.fromisoformat(f"{d['date']}T{d['start_time']}:00")
        end_dt = datetime.fromisoformat(f"{d['date']}T{d['end_time']}:00")
        d["start_iso"] = start_dt.isoformat()
        d["end_iso"] = end_dt.isoformat()
        out.append(d)
    return out


def _paused(conn: sqlite3.Connection, day: str) -> bool:
    paused = get_setting(conn, "paused_dates", []) or []
    return day in paused


def _phase(conn: sqlite3.Connection, now: datetime) -> tuple[str, str]:
    sessions = exam_sessions(conn)
    if not sessions:
        return "pre", "Units 3 & 4"
    u4 = [s for s in sessions if s["unit_id"] == "unit4"]
    u3 = [s for s in sessions if s["unit_id"] == "unit3"]
    first_u4 = datetime.fromisoformat(u4[0]["start_iso"]) if u4 else None
    last_u4 = datetime.fromisoformat(u4[-1]["end_iso"]) if u4 else None
    first_u3 = datetime.fromisoformat(u3[0]["start_iso"]) if u3 else None
    last_u3 = datetime.fromisoformat(u3[-1]["end_iso"]) if u3 else None
    if first_u4 and now < first_u4:
        return "pre", "Unit 4 first · Unit 3 alongside"
    if last_u4 and now <= last_u4:
        return "u4_exam", "Unit 4 exam week — between sessions"
    if first_u3 and now < first_u3:
        return "u3_focus", "Unit 3 sprint — all focus on Part A & B"
    if last_u3 and now <= last_u3:
        return "u3_exam", "Unit 3 exam week — quick recall only"
    return "post", "Assessments complete"


U4_LESSON_ROTATION = ["u4-flowchart-symbols", "u4-testplans", "u4-flowchart-logic", "u4-python", "u4-testing", "u4-evaluation", "u4-pseudocode"]
U3_LESSON_ROTATION = ["u3-pid", "u3-mission", "u3-plans", "u3-checkpoint", "u3-risk-quality", "u3-email"]
U4_PRACTICE_ROTATION = [
    {"title": "Flowchart lab: solar quotation", "minutes": 20, "route": "/practice?tab=flowchart&scenario=solar-quote", "detail": "Build the flow and press Check my work."},
    {"title": "Test Plan lab: solar quotation", "minutes": 20, "route": "/practice?tab=testplan&scenario=solar-quote-testplan", "detail": "Cover normal, abnormal and extreme data."},
    {"title": "Python lab: validate roof length", "minutes": 20, "route": "/practice?tab=python&scenario=py-length", "detail": "Loops + ValueError. Score 8+ before moving on."},
    {"title": "Python lab: quote bands", "minutes": 20, "route": "/practice?tab=python&scenario=py-bands", "detail": "One band, one quote, correct total."},
    {"title": "Python lab: full solar quote", "minutes": 20, "route": "/practice?tab=python&scenario=py-full", "detail": "Exam-style challenge: validation + quote + save."},
    {"title": "Flowchart lab: validate length & width", "minutes": 20, "route": "/practice?tab=flowchart&scenario=solar-quote", "detail": "Focus on retry loops and Yes/No labels."},
]
U3_PRACTICE_ROTATION = [
    {"title": "Unit 3 traps: PID & planning", "minutes": 10, "route": "/practice?tab=traps&unit=unit3", "detail": "Quick examiner-trap questions."},
    {"title": "Unit 3 workspace: PID objectives", "minutes": 10, "route": "/practice?tab=unit3&task=u3-pid", "detail": "Draft 3 SMART objectives, then Check my work."},
    {"title": "Unit 3 workspace: issues log", "minutes": 10, "route": "/practice?tab=unit3&task=u3-checkpoint", "detail": "Write a tight issues log from the Part B brief."},
    {"title": "Unit 3 workspace: Gantt & costs", "minutes": 10, "route": "/practice?tab=unit3&task=u3-plans", "detail": "List 8 lifecycle tasks with resources."},
    {"title": "Unit 3 traps: checkpoint & email", "minutes": 10, "route": "/practice?tab=traps&unit=unit3", "detail": "Test the examiner-report warnings."},
    {"title": "Unit 3 workspace: sponsor email", "minutes": 10, "route": "/practice?tab=unit3&task=u3-email", "detail": "Evaluate two success criteria with evidence."},
]


def _lesson_title(conn: sqlite3.Connection, lesson_id: str) -> str:
    row = conn.execute("SELECT data FROM content_items WHERE kind='lessons' AND id=?", (lesson_id,)).fetchone()
    if not row:
        return "Lesson"
    return json.loads(row["data"]).get("title", "Lesson")


def build_plan(conn: sqlite3.Connection, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now()
    today = now.strftime("%Y-%m-%d")
    phase, phase_label = _phase(conn, now)
    paused = _paused(conn, today)
    daily_cap = int(get_setting(conn, "daily_minutes", 60) or 60)
    daily_cap = max(15, min(60, daily_cap))
    day_index = (now.date() - date(2026, 12, 19)).days
    day_index = max(0, day_index)
    tasks: list[dict[str, Any]] = []

    def add(slot: str, title: str, unit_id: str, minutes: int, route: str, detail: str, kind: str, ref: str) -> None:
        tasks.append({
            "key": f"{slot}:{ref}", "slot": slot, "title": title, "unit_id": unit_id,
            "minutes": minutes, "route": route, "detail": detail, "kind": kind,
        })

    if paused:
        tasks = []
    elif phase == "pre":
        u4_lesson = U4_LESSON_ROTATION[day_index % len(U4_LESSON_ROTATION)]
        u4_prac = U4_PRACTICE_ROTATION[day_index % len(U4_PRACTICE_ROTATION)]
        u3_lesson = U3_LESSON_ROTATION[day_index % len(U3_LESSON_ROTATION)]
        u3_prac = U3_PRACTICE_ROTATION[day_index % len(U3_PRACTICE_ROTATION)]
        add("u4-learn", f"Learn: {_lesson_title(conn, u4_lesson)}", "unit4", 8, f"/learn/{u4_lesson}", "One short module, then its quick checks.", "learn", u4_lesson)
        add("u4-practice", f"Practice: {u4_prac['title']}", "unit4", min(20, u4_prac["minutes"]), u4_prac["route"], u4_prac["detail"], "practice", u4_prac["route"])
        add("u4-recall", "Recall: 6 Unit 4 flashcards" if day_index % 2 == 0 else "Examiner traps: Unit 4", "unit4", 5, "/practice?tab=flashcards&unit=unit4" if day_index % 2 == 0 else "/practice?tab=traps&unit=unit4", "Short active recall — no notes.", "recall", f"u4-{day_index % 2}")
        add("u3-learn", f"Relearn: {_lesson_title(conn, u3_lesson)}", "unit3", 12, f"/learn/{u3_lesson}", "Scenario-first explanations, not long reading.", "learn", u3_lesson)
        add("u3-practice", u3_prac["title"], "unit3", min(10, u3_prac["minutes"]), u3_prac["route"], u3_prac["detail"], "practice", u3_prac["route"])
    elif phase == "u4_exam":
        u4_lesson = ["u4-flowchart-logic", "u4-testplans", "u4-evaluation", "u4-testing", "u4-flowchart-symbols"][day_index % 5]
        add("u4-recap", f"Quick recap: {_lesson_title(conn, u4_lesson)}", "unit4", 8, f"/learn/{u4_lesson}", "Skim the cards and do the quick checks.", "learn", u4_lesson)
        add("u4-drill", "Flowchart or test plan spot-check", "unit4", 15, "/practice?tab=flowchart&scenario=solar-quote", "Rehearse the exact checks before your next session.", "practice", "exam-flow")
        add("u4-recall", "Exam-day recall: 5 cards", "unit4", 5, "/practice?tab=flashcards&unit=unit4", "Confidence builder only — no cramming.", "recall", "exam-cards")
    elif phase == "u3_focus":
        u3_lesson = U3_LESSON_ROTATION[day_index % len(U3_LESSON_ROTATION)]
        u3_task = ["u3-pid", "u3-plans", "u3-checkpoint", "u3-email"][day_index % 4]
        u3_task_names = {"u3-pid": "PID workspace", "u3-plans": "Gantt & cost workspace", "u3-checkpoint": "Checkpoint report workspace", "u3-email": "Sponsor email workspace"}
        add("u3-learn", f"Relearn: {_lesson_title(conn, u3_lesson)}", "unit3", 15, f"/learn/{u3_lesson}", "Exam-week reminder of the marks examiners look for.", "learn", u3_lesson)
        add("u3-workspace", f"{u3_task_names[u3_task]} — Check my work", "unit3", 25, f"/practice?tab=unit3&task={u3_task}", "Draft under timed conditions, then use Check my work.", "practice", u3_task)
        add("u3-recall", "Unit 3 traps", "unit3", 10, "/practice?tab=traps&unit=unit3", "Examiner-report warnings as quick questions.", "recall", "u3-traps")
    elif phase == "u3_exam":
        add("u3-recap", "5-minute Unit 3 recap", "unit3", 5, "/learn/u3-mission", "Exam-day calm: only the structure and top traps.", "learn", "u3-mission")
        add("u3-recall", "Unit 3 flashcards", "unit3", 5, "/practice?tab=flashcards&unit=unit3", "Light recall only.", "recall", "u3-cards")
    else:
        add("review", "Review your completed Units 3 & 4 work", "unit4", 10, "/grades", "Look back at what you achieved.", "learn", "post")

    # Enforce daily cap (round down from highest-minute tasks if needed)
    while tasks and sum(t["minutes"] for t in tasks) > daily_cap:
        if len(tasks) == 1:
            tasks[0]["minutes"] = daily_cap
            break
        tasks.pop()

    done_rows = conn.execute("SELECT task_key FROM plan_completions WHERE date=?", (today,)).fetchall()
    done_keys = {r["task_key"] for r in done_rows}
    for t in tasks:
        t["done"] = t["key"] in done_keys
        t["date"] = today

    total_minutes = sum(t["minutes"] for t in tasks)
    done_minutes = sum(t["minutes"] for t in tasks if t["done"])
    return {
        "date": today,
        "phase": phase,
        "phase_label": phase_label,
        "paused": paused,
        "daily_cap": daily_cap,
        "tasks": tasks,
        "total_minutes": total_minutes,
        "done_minutes": done_minutes,
        "completed_count": sum(1 for t in tasks if t["done"]),
        "task_count": len(tasks),
        "all_done": bool(tasks) and all(t["done"] for t in tasks),
        "split_label": "60% Unit 4 · 40% Unit 3" if phase == "pre" else ("100% Unit 4" if phase in ("u4_exam",) else ("100% Unit 3" if phase in ("u3_focus", "u3_exam") else "Review")),
    }


def next_session(conn: sqlite3.Connection, now: datetime | None = None) -> dict[str, Any] | None:
    now = now or datetime.now()
    for s in exam_sessions(conn):
        start = datetime.fromisoformat(s["start_iso"])
        end = datetime.fromisoformat(s["end_iso"])
        if now <= end:
            s = dict(s)
            s["starts_in_seconds"] = max(0, int((start - now).total_seconds()))
            s["is_live"] = start <= now <= end
            return s
    return None


def study_streak(conn: sqlite3.Connection) -> int:
    dates: set[str] = {r["date"] for r in conn.execute("SELECT DISTINCT date FROM plan_completions").fetchall()}
    for r in conn.execute("SELECT created_at FROM activity_log").fetchall():
        try:
            dt = datetime.fromisoformat(r["created_at"]).astimezone()
            dates.add(dt.strftime("%Y-%m-%d"))
        except Exception:
            continue
    today = date.today()
    streak = 0
    cursor = today if today.isoformat() in dates else today - timedelta(days=1)
    while cursor.isoformat() in dates:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def lesson_progress_map(conn: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    rows = conn.execute("SELECT * FROM lesson_progress").fetchall()
    return {r["lesson_id"]: dict(r) for r in rows}


def continue_learning(conn: sqlite3.Connection, limit: int = 3) -> list[dict[str, Any]]:
    prog = lesson_progress_map(conn)
    lessons = get_content(conn, "lessons")
    lessons_sorted = sorted(lessons, key=lambda l: (0 if l.get("priority") else 1, 0 if l.get("unit_id") == "unit4" else 1, l.get("id", "")))
    out = []
    for lesson in lessons_sorted:
        p = prog.get(lesson["id"])
        if p and p.get("completed"):
            continue
        cards = lesson.get("cards", [])
        out.append({
            "id": lesson["id"], "title": lesson["title"], "subtitle": lesson.get("subtitle", ""),
            "unit_id": lesson["unit_id"], "minutes": lesson.get("minutes", 8), "icon": lesson.get("icon", "BookOpen"),
            "cards_total": len(cards), "cards_done": int(p["cards_done"]) if p else 0,
        })
        if len(out) >= limit:
            break
    return out
