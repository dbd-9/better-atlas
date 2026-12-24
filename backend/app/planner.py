from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta
from typing import Any

from .db import get_content, get_setting
from .preferences import WEEKDAYS, daily_target_for_date, get_preferences
from .seed_content import PAST_TOPICS, U4_COMPONENTS, UNITS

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


def local_date(iso: str | None) -> str:
    if not iso:
        return ""
    try:
        dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.astimezone()
        return dt.date().isoformat()
    except Exception:
        return str(iso)[:10]


# id: (unit, max marks, drill minutes, unit_marks key, name)
ACTIVITIES: dict[str, tuple[str, int, int, str, str]] = {
    "flowchart": ("unit4", 10, 20, "flowchart", "Flowchart"),
    "pseudocode": ("unit4", 10, 20, "pseudocode", "Pseudocode"),
    "testplan": ("unit4", 6, 15, "test_plan", "Test plan"),
    "code": ("unit4", 24, 35, "program", "Program"),
    "testing": ("unit4", 6, 15, "testing", "Testing evidence"),
    "evaluation": ("unit4", 12, 25, "evaluation", "Evaluation"),
    "u3-pid": ("unit3", 22, 30, "part_a", "PID"),
    "u3-plans": ("unit3", 14, 25, "part_a", "Plans and costs"),
    "u3-checkpoint": ("unit3", 8, 15, "part_b", "Checkpoint report"),
    "u3-email": ("unit3", 22, 30, "part_b", "Sponsor email"),
}
TOOL_ACTIVITY = {"flowchart": "flowchart", "pseudocode": "pseudocode", "testplan": "testplan", "python": "code", "testing": "testing", "evaluation": "evaluation", "costing": "u3-plans"}
SCENARIOS = {
    "flowchart": [f"past-{t}-flow" for t in PAST_TOPICS] + ["solar-quote"],
    "testplan": [f"past-{t}-testplan" for t in PAST_TOPICS] + ["solar-quote-testplan"],
    "code": [f"past-{t}-python" for t in PAST_TOPICS] + ["py-full"],
}
PRIOR = 0.4
ANCHOR = date(2026, 12, 1)  # spacing is replayed from here, so a day's list never depends on ticks
RECALL_MINUTES = 5
UNIT_NAMES = {"unit3": "Unit 3", "unit4": "Unit 4"}


def _json(raw: Any) -> Any:
    try:
        return json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        return None


def mock_unit(*values: Any) -> str:
    """Which unit a mock belongs to, from its id, payload or feedback."""
    for v in values:
        if isinstance(v, dict):
            v = v.get("unit_id") or v.get("unit")
        text = str(v or "").lower()
        if "unit3" in text or "u3" in text:
            return "unit3"
        if "unit4" in text or "u4" in text:
            return "unit4"
    return "unit4"


def _mock_marks(node: Any, key: str = "") -> list[tuple[str, float]]:
    """Find per-activity totals anywhere in a mock's feedback, as scores out of 10."""
    ids = {"u4-code": "code", **{f"u4-{a}": a for a in ACTIVITIES}, **{a: a for a in ACTIVITIES}}
    if isinstance(node, list):
        return [hit for item in node for hit in _mock_marks(item)]
    if not isinstance(node, dict):
        return []
    name = next((str(node[k]) for k in ("activity_id", "activity", "id") if str(node.get(k)) in ids), key)
    mark = node.get("mark", node.get("marks"))
    if name in ids and isinstance(mark, (int, float)):
        top = node.get("max") or ACTIVITIES[ids[name]][1]
        if isinstance(top, (int, float)) and top > 0:
            return [(ids[name], max(0.0, min(10.0, mark / top * 10)))]
    return [hit for k, v in node.items() for hit in _mock_marks(v, str(k))]


def _history(conn: sqlite3.Connection) -> tuple[list[tuple[str, str, float]], list[tuple[str, str]]]:
    """Scored evidence as (day, activity, score/10) and mocks as (day, unit), oldest first."""
    scores: list[tuple[str, str, float]] = []
    mocks: list[tuple[str, str]] = []
    for r in conn.execute("SELECT tool, scenario_id, score, payload, feedback, created_at FROM attempts ORDER BY created_at, id"):
        day = local_date(r["created_at"])
        if r["tool"] == "mock":
            feedback = _json(r["feedback"])
            mocks.append((day, mock_unit(r["scenario_id"], _json(r["payload"]), feedback)))
            scores.extend((day, a, s) for a, s in _mock_marks(feedback))
            continue
        activity = r["scenario_id"] if r["tool"] == "u3" else TOOL_ACTIVITY.get(r["tool"])
        if activity in ACTIVITIES:
            scores.append((day, activity, float(r["score"])))
    return scores, mocks


def _evidence(activity: str, day: date, scores: list, marks: dict) -> tuple[float, float | None, str]:
    """Mastery (0-1), last score out of 10 and the reason to show, from work before `day`."""
    unit, top, _, key, _ = ACTIVITIES[activity]
    recent = [(d, s) for d, a, s in scores if a == activity and d < day.isoformat()][-3:][::-1]
    if recent:
        weights = [0.6 ** i * 0.97 ** (day - date.fromisoformat(d)).days for i, (d, _) in enumerate(recent)]
        mean = sum(w * s for w, (_, s) in zip(weights, recent)) / sum(weights) / 10
        # A lone old result counts for less: drift back towards the neutral guess.
        trust = max(0.6, 1 - (day - date.fromisoformat(recent[0][0])).days / 100)
        last = recent[0][1]
        return PRIOR + (mean - PRIOR) * trust, last, f"Last score {last:g}/10"
    mark = marks.get((unit, key))
    if mark is not None:
        whole = next(f["max"] for f in MARK_FIELDS[unit] if f["key"] == key)
        label = {"part_a": "Part A", "part_b": "Part B"}.get(key, "This activity")
        return max(0.0, min(1.0, mark / whole)), None, f"{label} marked {mark:g}/{whole} so far"
    return PRIOR, None, f"Worth {top} marks and not tried yet"


def _calendar(sessions: list[dict[str, Any]]) -> dict[str, tuple[date, date]]:
    out: dict[str, tuple[date, date]] = {}
    for s in sessions:
        d = date.fromisoformat(s["date"])
        first, last = out.get(s["unit_id"], (d, d))
        out[s["unit_id"]] = (min(first, d), max(last, d))
    return out


def _phase(cal: dict[str, tuple[date, date]], day: date) -> tuple[str, str]:
    u4, u3 = cal.get("unit4"), cal.get("unit3")
    if not cal or (u4 and day < u4[0]):
        return "pre", "Unit 4 first · Unit 3 alongside"
    if u4 and day <= u4[1]:
        return "u4_exam", "Unit 4 exam week"
    if u3 and day < u3[0]:
        return "u3_focus", "Unit 3 sprint"
    if u3 and day <= u3[1]:
        return "u3_exam", "Unit 3 exam week"
    return "post", "Assessments complete"


def _unit4_share(cal: dict[str, tuple[date, date]], day: date) -> float:
    u4 = cal.get("unit4")
    if not cal:
        return 0.7
    if not u4 or day > u4[1]:
        return 0.0
    left = (u4[0] - day).days
    return 1.0 if left <= 3 else {4: 0.9, 5: 0.8}.get(left, 0.7)


def _select(day: date, cap: int, cal: dict, scores: list, mocks: list, marks: dict, previous: set[str], used: dict[str, int]) -> list[dict[str, Any]]:
    """Today's drills and mock, without the recall task."""
    phase = _phase(cal, day)[0]
    if phase == "post":
        return []
    light = phase in ("u4_exam", "u3_exam") or any(day + timedelta(days=1) in (first, last) for first, last in cal.values())
    share4 = _unit4_share(cal, day)
    if light:
        upcoming = sorted((first, unit) for unit, (first, last) in cal.items() if last >= day)
        share4 = 1.0 if upcoming[0][1] == "unit4" else 0.0
    shares = {u: s for u, s in (("unit4", share4), ("unit3", 1 - share4)) if s > 0}

    pool: list[dict[str, Any]] = []
    for activity, (unit, top, minutes, _, name) in ACTIVITIES.items():
        if unit not in shares:
            continue
        mastery, last, why = _evidence(activity, day, scores, marks)
        pool.append({"activity": activity, "unit": unit, "minutes": minutes, "why": why, "name": name,
                     "value": top * (1 - mastery) / minutes, "spaced": activity not in previous or (last is not None and last < 5)})
    pool.sort(key=lambda c: -c["value"])
    fresh = [c for c in pool if c["spaced"]] or pool

    budget = cap - RECALL_MINUTES
    mock = None
    if not light:
        for unit in shares:
            first = cal.get(unit, (None, None))[0]
            if first and (first - day).days <= 2:
                continue
            sat = [d for d, u in mocks if u == unit and d < day.isoformat()]
            gap = (day - date.fromisoformat(sat[-1])).days if sat else None
            full = cap >= 120 and (gap is None or gap >= 7)
            if not full and (sat or cap < 30):
                continue
            minutes = min(180 if unit == "unit3" and cap >= 185 else 120, budget) if full else min(40, budget - 10)
            why = "No full mock in the last week" if sat else "You have not sat a mock yet"
            mock = {"activity": f"mock-{unit}", "unit": unit, "minutes": minutes, "why": why,
                    "title": f"{'Mock' if full else 'Short mock'}: {UNIT_NAMES[unit]}", "route": f"/mock?unit={unit}{'' if full else '&short=1'}"}
            budget -= minutes
            break

    picked: list[dict[str, Any]] = []
    spent = {u: 0.0 for u in shares}
    if mock:
        spent[mock["unit"]] += mock["minutes"]
    left = budget
    while left >= 10 and fresh:
        unit = min(shares, key=lambda u: spent[u] / shares[u])
        choice = next((c for c in fresh if c["unit"] == unit), fresh[0])
        fresh.remove(choice)
        minutes = min(choice["minutes"], left)
        if light:
            minutes = min(15, left)
        elif not picked and not mock and left >= 20:
            minutes = min(minutes, left - 10)  # leave room for a second activity
        picked.append({**choice, "minutes": minutes})
        spent[choice["unit"]] += minutes
        left -= minutes
        if light:
            break

    for task in picked:
        activity = task["activity"]
        ids = SCENARIOS.get(activity)
        if ids:
            tab = "python" if activity == "code" else activity
            route = f"/practice?tab={tab}&scenario={ids[used.get(activity, 0) % len(ids)]}"
        elif activity in ("pseudocode", "testing", "evaluation"):
            route = f"/practice?tab=writing&task={activity}"
        elif activity == "u3-plans" and used.get(activity, 0) % 2 == 0:
            route = "/practice?tab=costing"
        else:
            route = f"/practice?tab=unit3&task={activity}"
        task.update(route=route, title=f"{task['name']}: {'short drill' if light else 'practice'}")
        if light:
            task["why"] = "One short drill before your exam"
    return picked + ([mock] if mock else [])


def _recall_count(conn: sqlite3.Connection, unit: str, today: str) -> int:
    """Cards new or due today. Cards rated today still count, so the task stays put."""
    reviews = {r["card_id"]: r for r in conn.execute("SELECT card_id, due, updated_at FROM flashcard_reviews")}
    n = 0
    for card in get_content(conn, "flashcards"):
        r = reviews.get(card["id"])
        if card.get("unit_id") == unit and (not r or local_date(r["due"]) <= today or local_date(r["updated_at"]) == today):
            n += 1
    return n


def _done_today(conn: sqlite3.Connection, today: str) -> set[str]:
    """Routes that a saved attempt today has finished, so a read never has to write."""
    done: set[str] = set()
    for r in conn.execute("SELECT tool, scenario_id, payload, feedback, created_at FROM attempts WHERE tool IN ('pseudocode','testing','evaluation','costing','mock')"):
        if local_date(r["created_at"]) != today:
            continue
        feedback = _json(r["feedback"])
        if r["tool"] == "mock":
            if not (isinstance(feedback, dict) and feedback.get("status") == "running"):
                done.add(f"/mock?unit={mock_unit(r['scenario_id'], _json(r['payload']), feedback)}")
        elif r["tool"] == "costing":
            done.add("/practice?tab=costing")
        else:
            done.add(f"/practice?tab=writing&task={r['tool']}")
    return done


def day_caps(conn: sqlite3.Connection):
    """Minutes for a given day: the Schedule page's own figure for that date, else the weekly target.

    A rest day has no minutes, unless the Schedule page gives that date some.
    """
    study = get_preferences(conn)["study_schedule"]
    default = int(study["default_minutes"])
    prefs = get_setting(conn, "schedule_prefs", {}) or {}
    raw = prefs.get("day_minutes", {}) if isinstance(prefs, dict) else {}
    overrides = {str(k): max(15, min(240, int(v))) for k, v in (raw if isinstance(raw, dict) else {}).items()
                 if isinstance(v, (int, float)) and not isinstance(v, bool)}

    def cap_for(d: date) -> int:
        weekday = WEEKDAYS[d.weekday()]
        target = 0 if weekday in study["rest_days"] else int(study["weekdays"].get(weekday, default))
        return overrides.get(d.isoformat(), target)
    return cap_for, default, overrides


def build_plan(conn: sqlite3.Connection, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now()
    day = now.date()
    today = day.isoformat()
    cal = _calendar(exam_sessions(conn))
    phase, phase_label = _phase(cal, day)
    paused = _paused(conn, today)
    cap_for, _, _ = day_caps(conn)
    cap = cap_for(day)
    rest_day = cap == 0
    target = daily_target_for_date(conn, today)
    tasks: list[dict[str, Any]] = []

    def add(slot: str, title: str, unit_id: str, minutes: int, route: str, detail: str, kind: str, ref: str) -> None:
        tasks.append({
            "key": f"{slot}:{ref}", "slot": slot, "title": title, "unit_id": unit_id,
            "minutes": minutes, "route": route, "detail": detail, "kind": kind,
        })

    if paused or rest_day:
        pass
    elif phase == "post":
        add("review", "Review your completed Units 3 & 4 work", "unit4", 10, "/grades", "Look back at what you achieved", "learn", "post")
    else:
        scores, mocks = _history(conn)
        marks = {(r["unit_id"], r["key"]): r["value"] for r in conn.execute("SELECT unit_id, key, value FROM unit_marks")}
        previous: set[str] = set()
        used: dict[str, int] = {}
        step = min(ANCHOR, day)
        while True:
            picks = [] if step < day and _paused(conn, step.isoformat()) else _select(step, cap_for(step), cal, scores, mocks, marks, previous, used)
            if step >= day:
                break
            previous = {p["activity"] for p in picks}
            for a in previous:
                used[a] = used.get(a, 0) + 1
            step += timedelta(days=1)

        recall_unit = "unit4" if _unit4_share(cal, day) > 0 else "unit3"
        cards = min(6, _recall_count(conn, recall_unit, today))
        if cards:
            add(f"{recall_unit[0]}{recall_unit[-1]}-recall", f"Recall: {cards} {UNIT_NAMES[recall_unit]} flashcards", recall_unit, RECALL_MINUTES,
                f"/practice?tab=flashcards&unit={recall_unit}", "Quick recall of cards that are due", "recall", "cards")
        for p in picks:
            prefix = "u4" if p["unit"] == "unit4" else "u3"
            slot = f"{prefix}-{'mock' if p['route'].startswith('/mock') else 'practice'}"
            add(slot, p["title"], p["unit"], p["minutes"], p["route"], p["why"], "practice", p["route"])

    done_keys = {r["task_key"] for r in conn.execute("SELECT task_key FROM plan_completions WHERE date=?", (today,))}
    done_routes = _done_today(conn, today)
    for t in tasks:
        t["done"] = t["key"] in done_keys or t["route"].removesuffix("&short=1") in done_routes
        t["date"] = today

    total_minutes = sum(t["minutes"] for t in tasks)
    work = [t for t in tasks if t["kind"] == "practice"] or tasks
    u4_pct = round(100 * sum(t["minutes"] for t in work if t["unit_id"] == "unit4") / (sum(t["minutes"] for t in work) or 1))
    if paused:
        split = "Paused"
    elif phase == "post":
        split = "Review"
    else:
        split = "100% Unit 4" if u4_pct == 100 else "100% Unit 3" if u4_pct == 0 else f"{u4_pct}% Unit 4 · {100 - u4_pct}% Unit 3"
    return {
        "date": today,
        "phase": phase,
        "phase_label": phase_label,
        "paused": paused,
        "rest_day": rest_day,
        "rest_day_reason": "Rest day: nothing is planned. Change it in Settings → Study plan." if rest_day else "",
        "daily_cap": cap,
        "target_source": target["source"],
        "weekday": target["weekday"],
        "weekly_targets": target["schedule"],
        "tasks": tasks,
        "total_minutes": total_minutes,
        "done_minutes": sum(t["minutes"] for t in tasks if t["done"]),
        "completed_count": sum(1 for t in tasks if t["done"]),
        "task_count": len(tasks),
        "all_done": bool(tasks) and all(t["done"] for t in tasks),
        "split_label": split,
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
