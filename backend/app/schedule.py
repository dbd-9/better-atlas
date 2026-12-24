"""Calendar projection, custom time-boxed session planning, and step-by-step coaching."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, time, timedelta
from typing import Any

from .db import get_setting, now_iso, set_setting
from .planner import (
    ACTIVITIES,
    ANCHOR,
    RECALL_MINUTES,
    SCENARIOS,
    UNIT_NAMES,
    _calendar,
    _done_today,
    _evidence,
    _history,
    _paused,
    _phase,
    _recall_count,
    _select,
    _unit4_share,
    continue_learning,
    day_caps,
    exam_sessions,
)

# ---------------------------------------------------------------------------
# Step-by-step coaching guides per activity
# ---------------------------------------------------------------------------

ACTIVITY_GUIDES: dict[str, dict[str, Any]] = {
    "recall": {
        "goal": "Warm up your memory with active recall before diving into problem-solving.",
        "steps": [
            "Read the front of each card and say or type your answer before flipping.",
            "Compare your answer with the model answer — focus on exact terminology.",
            "Rate honestly (Again / Hard / Good / Easy) so Atlas spaces weak cards sooner.",
        ],
        "done_criteria": "All due cards in this warm-up set reviewed.",
    },
    "flowchart": {
        "goal": "Turn the scenario into a clear, valid BCS flowchart with zero dead ends.",
        "steps": [
            "Read the scenario brief and list every input, calculation, decision, and output.",
            "Start with a Start terminal, then add Input/Output parallelograms and Process boxes.",
            "Use Decision diamonds for every condition and label both Yes and No branches.",
            "Trace every branch to a Stop terminal, then click Check my work and read the feedback.",
        ],
        "done_criteria": "Flowchart built, checked, and #1 feedback point fixed.",
    },
    "pseudocode": {
        "goal": "Write structured, exam-ready pseudocode that matches the scenario requirements.",
        "steps": [
            "Identify the required inputs, validation rules, loops, and outputs from the brief.",
            "Declare variables clearly and structure selection (IF/ELSE) and iteration (FOR/WHILE).",
            "Handle invalid or boundary inputs explicitly — examiners always look for validation.",
            "Submit for band marking, read the quoted feedback, and refine one weak area.",
        ],
        "done_criteria": "Pseudocode submitted and band feedback reviewed.",
    },
    "testplan": {
        "goal": "Cover Normal, Abnormal, and Extreme test cases with exact expected results.",
        "steps": [
            "List every input field and rule from the scenario brief.",
            "Add at least 2 Normal cases, 2 Abnormal (invalid) cases, and 2 Extreme/Boundary cases.",
            "Write specific test data values and exact expected outputs (never just 'it works').",
            "Run the check and add any missing boundary or error-handling cases.",
        ],
        "done_criteria": "All three test types covered and checked.",
    },
    "code": {
        "goal": "Write, run, and verify working Python code for the scenario.",
        "steps": [
            "Read the scenario requirements and break the program into small functions or sections.",
            "Write the input + validation logic first, then run it to confirm it handles bad input.",
            "Implement the core calculation/processing and formatted output.",
            "Run your code against normal, boundary, and invalid inputs, then click Check my work.",
        ],
        "done_criteria": "Python solution runs cleanly and passes scenario checks.",
    },
    "testing": {
        "goal": "Write clear testing evidence explaining what passed, failed, and how you fixed it.",
        "steps": [
            "State the exact test case, input used, expected result, and actual result.",
            "Explain any error or mismatch clearly — don't skip failed tests.",
            "Describe the specific code fix you made and confirm the re-test passed.",
            "Submit for band marking and check if your evidence is specific enough.",
        ],
        "done_criteria": "Testing evidence submitted and feedback reviewed.",
    },
    "evaluation": {
        "goal": "Evaluate the solution against client requirements with specific strengths and improvements.",
        "steps": [
            "Check each original requirement from the brief and state whether it was met.",
            "Give concrete strengths backed by evidence from your code/testing.",
            "Propose realistic, specific improvements (not vague 'make it faster').",
            "Submit for band marking and tighten any generic statements.",
        ],
        "done_criteria": "Evaluation submitted and band feedback reviewed.",
    },
    "u3-pid": {
        "goal": "Draft a complete Project Initiation Document covering scope, objectives, and risks.",
        "steps": [
            "Extract the client, problem, budget, and deadline from the Unit 3 scenario.",
            "Write SMART objectives, clear scope/constraints, and key deliverables.",
            "Identify stakeholders, roles, and top project risks with realistic mitigations.",
            "Check your draft against the mark scheme criteria.",
        ],
        "done_criteria": "PID sections drafted and checked.",
    },
    "u3-plans": {
        "goal": "Build an accurate schedule, resource allocation, and cost breakdown.",
        "steps": [
            "List all project tasks in logical order with realistic durations and dependencies.",
            "Assign staff/resources without double-booking or exceeding availability.",
            "Calculate labour, hardware/software, and contingency costs accurately.",
            "Verify totals against the budget constraint and run the checker.",
        ],
        "done_criteria": "Schedule and costings verified with no budget/resource clashes.",
    },
    "u3-checkpoint": {
        "goal": "Write a concise checkpoint report tracking progress, slippage, and updated actions.",
        "steps": [
            "Compare planned vs actual progress for each task in the scenario.",
            "Log new issues/delays and explain their impact on the critical path or budget.",
            "Propose practical corrective actions to get back on track.",
            "Review against the Part B marking criteria.",
        ],
        "done_criteria": "Checkpoint report completed and reviewed.",
    },
    "u3-email": {
        "goal": "Write a professional sponsor email with clear recommendations and trade-offs.",
        "steps": [
            "Open with a clear, professional summary of current project status.",
            "Address every question or issue raised by the sponsor in the brief.",
            "Present clear options/recommendations with cost, time, and quality trade-offs.",
            "End with concrete next steps and check tone and completeness.",
        ],
        "done_criteria": "Sponsor email drafted and checked.",
    },
    "mock-unit4": {
        "goal": "Practise under timed exam conditions to build speed and stamina for Unit 4.",
        "steps": [
            "Clear distractions and treat this like the real exam room.",
            "Read the entire scenario brief once before writing anything.",
            "Watch the timer and move on if a section stalls — pick up easy marks everywhere.",
            "Submit when time is up and review every band comment.",
        ],
        "done_criteria": "Mock submitted and mark breakdown reviewed.",
    },
    "mock-unit3": {
        "goal": "Practise Unit 3 Part A/B decision-making and documentation under timed conditions.",
        "steps": [
            "Skim the scenario and highlight constraints: budget, deadline, staff, client needs.",
            "Plan your structure before writing so every mark-scheme heading is covered.",
            "Keep an eye on the clock and leave 5 minutes at the end to check calculations.",
            "Submit and review the feedback.",
        ],
        "done_criteria": "Mock submitted and feedback reviewed.",
    },
    "traps": {
        "goal": "Spot common examiner traps so you stop losing easy marks.",
        "steps": [
            "Read each question carefully — look for the subtle detail most students miss.",
            "Commit to an answer before checking the explanation.",
            "Note any trap you got wrong so you recognise it in the exam.",
        ],
        "done_criteria": "Completed a quick set of examiner trap questions.",
    },
    "learn": {
        "goal": "Build solid understanding of a core topic before practising it.",
        "steps": [
            "Read through the module cards steadily — don't skim examples.",
            "Answer any check-in questions at the end of the module.",
            "Summarise the key rule or formula in your own words before moving on.",
        ],
        "done_criteria": "Module cards completed.",
    },
    "break": {
        "goal": "Reset your focus so the second half of your session stays sharp.",
        "steps": [
            "Step away from the screen, stand up, and stretch.",
            "Grab water — avoid starting a distracting video or social feed.",
            "Come back as soon as the timer ends to keep momentum.",
        ],
        "done_criteria": "5-minute breather taken.",
    },
    "wrapup": {
        "goal": "Lock in what you learned and set up your next session cleanly.",
        "steps": [
            "Look at what you scored or finished today — note 1 thing that clicked.",
            "Write down or mentally flag 1 weak spot to tackle next time.",
            "End the session cleanly so your progress and streak are saved.",
        ],
        "done_criteria": "Session reviewed and wrapped up.",
    },
}


def _guide_for(activity: str) -> dict[str, Any]:
    return ACTIVITY_GUIDES.get(activity, {
        "goal": "Work steadily through this task and check your work at the end.",
        "steps": [
            "Read the prompt carefully and identify what is being asked.",
            "Complete the task step-by-step without rushing.",
            "Check your work and review the feedback.",
        ],
        "done_criteria": "Task completed and checked.",
    })


def _parse_start_time(raw: str | None, fallback: time | None = None) -> time:
    if raw:
        try:
            parts = raw.strip().split(":")
            return time(int(parts[0]), int(parts[1]))
        except Exception:
            pass
    return fallback or time(17, 0)


def _format_clock(base: datetime, offset_min: int) -> str:
    return (base + timedelta(minutes=offset_min)).strftime("%H:%M")


def _route_for_activity(activity: str, used: dict[str, int], light: bool = False) -> str:
    ids = SCENARIOS.get(activity)
    if ids:
        tab = "python" if activity == "code" else activity
        return f"/practice?tab={tab}&scenario={ids[used.get(activity, 0) % len(ids)]}"
    if activity in ("pseudocode", "testing", "evaluation"):
        return f"/practice?tab=writing&task={activity}"
    if activity == "u3-plans" and used.get(activity, 0) % 2 == 0:
        return "/practice?tab=costing"
    return f"/practice?tab=unit3&task={activity}"


def _enrich_task(task: dict[str, Any], activity_key: str, offset: int, base_dt: datetime) -> dict[str, Any]:
    guide = _guide_for(activity_key)
    mins = int(task["minutes"])
    return {
        **task,
        "activity": activity_key,
        "start_offset": offset,
        "end_offset": offset + mins,
        "start_clock": _format_clock(base_dt, offset),
        "end_clock": _format_clock(base_dt, offset + mins),
        "goal": guide["goal"],
        "steps": guide["steps"],
        "done_criteria": guide["done_criteria"],
    }


def _activity_from_task(task: dict[str, Any]) -> str:
    if task.get("activity"):
        return str(task["activity"])
    kind = task.get("kind")
    if kind == "recall":
        return "recall"
    if kind == "break":
        return "break"
    if kind == "wrapup":
        return "wrapup"
    if kind == "learn":
        return "learn"
    route = str(task.get("route") or "")
    if route.startswith("/mock"):
        return "mock-unit3" if "unit3" in route else "mock-unit4"
    if "tab=flowchart" in route:
        return "flowchart"
    if "tab=python" in route:
        return "code"
    if "tab=testplan" in route:
        return "testplan"
    if "tab=costing" in route:
        return "u3-plans"
    if "tab=traps" in route:
        return "traps"
    for key in ("pseudocode", "testing", "evaluation", "u3-pid", "u3-plans", "u3-checkpoint", "u3-email"):
        if key in route:
            return key
    return "learn"


# ---------------------------------------------------------------------------
# Schedule preferences (stored in settings)
# ---------------------------------------------------------------------------

def get_schedule_prefs(conn: sqlite3.Connection) -> dict[str, Any]:
    prefs = get_setting(conn, "schedule_prefs", {}) or {}
    if not isinstance(prefs, dict):
        prefs = {}
    day_overrides = prefs.get("day_minutes", {})
    if not isinstance(day_overrides, dict):
        day_overrides = {}
    return {
        "preferred_start_time": str(prefs.get("preferred_start_time") or "17:00"),
        "day_minutes": {str(k): int(v) for k, v in day_overrides.items() if isinstance(v, (int, float))},
    }


def update_schedule_prefs(conn: sqlite3.Connection, preferred_start_time: str | None = None, day_minutes: dict[str, int] | None = None) -> dict[str, Any]:
    prefs = get_schedule_prefs(conn)
    if preferred_start_time is not None:
        t = _parse_start_time(preferred_start_time)
        prefs["preferred_start_time"] = t.strftime("%H:%M")
    if day_minutes is not None:
        merged = dict(prefs["day_minutes"])
        for d, m in day_minutes.items():
            if m is None or int(m) <= 0:
                merged.pop(str(d), None)
            else:
                merged[str(d)] = max(15, min(240, int(m)))
        prefs["day_minutes"] = merged
    set_setting(conn, "schedule_prefs", prefs)
    return prefs


# ---------------------------------------------------------------------------
# Multi-day Calendar & Detailed Day Schedule
# ---------------------------------------------------------------------------

def build_calendar(
    conn: sqlite3.Connection,
    start_date_str: str | None = None,
    days: int = 35,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Project a detailed day-by-day study schedule & exam calendar."""
    now = now or datetime.now()
    today = now.date()
    start_d = date.fromisoformat(start_date_str) if start_date_str else today
    days = max(7, min(90, int(days)))

    sessions = exam_sessions(conn)
    cal = _calendar(sessions)
    sessions_by_day: dict[str, list[dict[str, Any]]] = {}
    for s in sessions:
        sessions_by_day.setdefault(s["date"], []).append(s)

    prefs = get_schedule_prefs(conn)
    cap_for, default_cap, day_overrides = day_caps(conn)
    pref_time = _parse_start_time(prefs["preferred_start_time"])

    scores, mocks = _history(conn)
    marks = {(r["unit_id"], r["key"]): r["value"] for r in conn.execute("SELECT unit_id, key, value FROM unit_marks")}
    done_routes_today = _done_today(conn, today.isoformat())

    # Replay from ANCHOR up to end_d so spacing matches build_plan() on every day.
    end_d = start_d + timedelta(days=days - 1)
    replay_start = min(ANCHOR, start_d, today)

    previous: set[str] = set()
    used: dict[str, int] = {}
    calendar_days: list[dict[str, Any]] = []

    step = replay_start
    while step <= end_d:
        iso = step.isoformat()
        cap = cap_for(step)
        paused = _paused(conn, iso)
        phase, phase_label = _phase(cal, step)

        picks = [] if paused or not cap else _select(step, cap, cal, scores, mocks, marks, previous, used)

        if step >= start_d:
            tasks: list[dict[str, Any]] = []
            base_dt = datetime.combine(step, pref_time)
            offset = 0

            if paused or not cap:
                pass
            elif phase == "post":
                t = {
                    "key": "review:post",
                    "slot": "review",
                    "title": "Review your completed Units 3 & 4 work",
                    "unit_id": "unit4",
                    "minutes": 10,
                    "route": "/grades",
                    "detail": "Look back at what you achieved",
                    "kind": "learn",
                    "date": iso,
                    "done": False,
                }
                tasks.append(_enrich_task(t, "wrapup", offset, base_dt))
            else:
                recall_unit = "unit4" if _unit4_share(cal, step) > 0 else "unit3"
                cards = min(6, _recall_count(conn, recall_unit, today.isoformat())) if step == today else 6
                if cards:
                    t = {
                        "key": f"{recall_unit[0]}{recall_unit[-1]}-recall:cards",
                        "slot": f"{recall_unit[0]}{recall_unit[-1]}-recall",
                        "title": f"Recall: {cards} {UNIT_NAMES[recall_unit]} flashcards",
                        "unit_id": recall_unit,
                        "minutes": RECALL_MINUTES,
                        "route": f"/practice?tab=flashcards&unit={recall_unit}",
                        "detail": "Quick recall of cards that are due",
                        "kind": "recall",
                        "date": iso,
                        "done": False,
                    }
                    tasks.append(_enrich_task(t, "recall", offset, base_dt))
                    offset += RECALL_MINUTES

                for p in picks:
                    prefix = "u4" if p["unit"] == "unit4" else "u3"
                    slot = f"{prefix}-{'mock' if p['route'].startswith('/mock') else 'practice'}"
                    t = {
                        "key": f"{slot}:{p['route']}",
                        "slot": slot,
                        "title": p["title"],
                        "unit_id": p["unit"],
                        "minutes": p["minutes"],
                        "route": p["route"],
                        "detail": p["why"],
                        "kind": "practice",
                        "date": iso,
                        "done": False,
                    }
                    act_key = _activity_from_task({**t, "activity": p["activity"]})
                    tasks.append(_enrich_task(t, act_key, offset, base_dt))
                    offset += int(p["minutes"])

            done_keys = {r["task_key"] for r in conn.execute("SELECT task_key FROM plan_completions WHERE date=?", (iso,))}
            for t in tasks:
                route_done = iso == today.isoformat() and t["route"].removesuffix("&short=1") in done_routes_today
                t["done"] = t["key"] in done_keys or route_done

            total_minutes = sum(t["minutes"] for t in tasks)
            work = [t for t in tasks if t["kind"] == "practice"] or tasks
            u4_pct = round(100 * sum(t["minutes"] for t in work if t["unit_id"] == "unit4") / (sum(t["minutes"] for t in work) or 1))
            if paused:
                split = "Paused"
            elif not cap:
                split = "Rest day"
            elif phase == "post":
                split = "Review"
            else:
                split = "100% Unit 4" if u4_pct == 100 else "100% Unit 3" if u4_pct == 0 else f"{u4_pct}% Unit 4 · {100 - u4_pct}% Unit 3"

            calendar_days.append({
                "date": iso,
                "weekday": step.strftime("%a"),
                "day_num": step.day,
                "month_label": step.strftime("%b %Y"),
                "is_today": step == today,
                "is_past": step < today,
                "phase": phase,
                "phase_label": phase_label,
                "paused": paused,
                "rest_day": not cap,
                "daily_cap": cap,
                "has_custom_cap": iso in day_overrides,
                "preferred_start_time": prefs["preferred_start_time"],
                "exams": sessions_by_day.get(iso, []),
                "tasks": tasks,
                "total_minutes": total_minutes,
                "done_minutes": sum(t["minutes"] for t in tasks if t["done"]),
                "task_count": len(tasks),
                "completed_count": sum(1 for t in tasks if t["done"]),
                "all_done": bool(tasks) and all(t["done"] for t in tasks),
                "split_label": split,
            })

        # Same bookkeeping as build_plan: a paused day had no picks, so it resets spacing.
        previous = {p["activity"] for p in picks}
        for a in previous:
            used[a] = used.get(a, 0) + 1
        step += timedelta(days=1)

    return {
        "today": today.isoformat(),
        "start_date": start_d.isoformat(),
        "end_date": end_d.isoformat(),
        "default_daily_minutes": default_cap,
        "prefs": prefs,
        "sessions": sessions,
        "days": calendar_days,
    }


# ---------------------------------------------------------------------------
# Custom Time-Boxed Session Planner ("I have X minutes right now")
# ---------------------------------------------------------------------------

def plan_custom_session(
    conn: sqlite3.Connection,
    minutes: int,
    focus: str = "auto",
    energy: str = "normal",
    start_time_str: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Build a detailed, hand-held study session for the user's exact available time."""
    now = now or datetime.now()
    cap = max(10, min(240, int(minutes)))
    focus = focus if focus in ("auto", "unit4", "unit3") else "auto"
    energy = energy if energy in ("normal", "light") else "normal"

    if start_time_str:
        t = _parse_start_time(start_time_str, now.time())
        base_dt = datetime.combine(now.date(), t)
    else:
        # Round up to nearest minute cleanly.
        base_dt = now.replace(second=0, microsecond=0)

    today = now.date()
    cal = _calendar(exam_sessions(conn))
    phase, phase_label = _phase(cal, today)
    scores, mocks = _history(conn)
    marks = {(r["unit_id"], r["key"]): r["value"] for r in conn.execute("SELECT unit_id, key, value FROM unit_marks")}

    if focus == "unit4":
        shares = {"unit4": 1.0}
    elif focus == "unit3":
        shares = {"unit3": 1.0}
    else:
        s4 = _unit4_share(cal, today)
        if phase == "post":
            s4 = 0.5
        shares = {u: s for u, s in (("unit4", s4), ("unit3", 1 - s4)) if s > 0}

    priority_unit = "unit4" if "unit4" in shares and shares.get("unit4", 0) >= shares.get("unit3", 0) else "unit3"

    blocks: list[dict[str, Any]] = []
    offset = 0
    remaining = cap

    def add_block(
        title: str,
        unit_id: str,
        mins: int,
        route: str,
        detail: str,
        kind: str,
        activity_key: str,
    ) -> None:
        nonlocal offset, remaining
        if mins <= 0:
            return
        guide = _guide_for(activity_key)
        blocks.append({
            "step_index": len(blocks),
            "title": title,
            "unit_id": unit_id,
            "minutes": mins,
            "route": route,
            "detail": detail,
            "kind": kind,
            "activity": activity_key,
            "start_offset": offset,
            "end_offset": offset + mins,
            "start_clock": _format_clock(base_dt, offset),
            "end_clock": _format_clock(base_dt, offset + mins),
            "goal": guide["goal"],
            "steps": guide["steps"],
            "done_criteria": guide["done_criteria"],
            "done": False,
        })
        offset += mins
        remaining -= mins

    # Reserve wrap-up time (2-3 min) for sessions >= 20 min, and a 5-min break for >= 60 min.
    wrapup_mins = 3 if cap >= 30 else (2 if cap >= 20 else 0)
    break_mins = 5 if cap >= 60 else 0
    work_budget = remaining - wrapup_mins - break_mins

    # 1. Warm-up recall (5 min if work_budget >= 15, else skip for ultra-short 10-min sprints)
    if work_budget >= 15:
        cards = min(6, _recall_count(conn, priority_unit, today.isoformat())) or 5
        recall_mins = 5
        add_block(
            title=f"Warm-up recall: {cards} {UNIT_NAMES[priority_unit]} cards",
            unit_id=priority_unit,
            mins=recall_mins,
            route=f"/practice?tab=flashcards&unit={priority_unit}",
            detail="Activate key terms before problem solving",
            kind="recall",
            activity_key="recall",
        )
        work_budget -= recall_mins

    # 2. If light energy or user has incomplete priority lessons, include a guided module first
    if energy == "light" and work_budget >= 10:
        lessons = [l for l in continue_learning(conn, limit=6) if l["unit_id"] in shares]
        if lessons:
            lesson = lessons[0]
            l_mins = min(int(lesson.get("minutes") or 10), max(10, work_budget // 2))
            add_block(
                title=f"Module: {lesson['title']}",
                unit_id=lesson["unit_id"],
                mins=l_mins,
                route=f"/learn/{lesson['id']}",
                detail="Guided reading & check-in questions",
                kind="learn",
                activity_key="learn",
            )
            work_budget -= l_mins

    # 3. Ranked practice activities from weakest/untried areas
    pool: list[dict[str, Any]] = []
    for activity, (unit, top, default_mins, _, name) in ACTIVITIES.items():
        if unit not in shares:
            continue
        mastery, last, why = _evidence(activity, today, scores, marks)
        pool.append({
            "activity": activity,
            "unit": unit,
            "minutes": default_mins,
            "why": why,
            "name": name,
            "value": top * (1 - mastery) / default_mins,
        })
    pool.sort(key=lambda c: -c["value"])

    # Optional mock if user has >= 120m and normal energy
    if energy == "normal" and cap >= 120:
        for unit in shares:
            sat = [d for d, u in mocks if u == unit and d < today.isoformat()]
            mock_mins = min(120 if unit == "unit4" else 150, max(45, work_budget - 15))
            if work_budget >= 60:
                add_block(
                    title=f"Timed mock: {UNIT_NAMES[unit]}",
                    unit_id=unit,
                    mins=mock_mins,
                    route=f"/mock?unit={unit}",
                    detail="No recent mock — build exam timing" if sat else "First timed mock for this unit",
                    kind="practice",
                    activity_key=f"mock-{unit}",
                )
                work_budget -= mock_mins
                break

    spent = {u: 0.0 for u in shares}
    halfway_inserted = False
    used_idx = 0

    while work_budget >= 8 and pool:
        if break_mins > 0 and not halfway_inserted and offset >= cap // 2:
            add_block(
                title="Guided 5-minute breather",
                unit_id=priority_unit,
                mins=break_mins,
                route="",
                detail="Step away, stretch, and hydrate",
                kind="break",
                activity_key="break",
            )
            halfway_inserted = True
            # remaining was reduced by add_block; work_budget doesn't include break_mins

        unit = min(shares, key=lambda u: spent[u] / shares[u])
        choice = next((c for c in pool if c["unit"] == unit), pool[0])
        pool.remove(choice)

        target_mins = choice["minutes"] if energy == "normal" else min(15, choice["minutes"])
        if work_budget <= target_mins + 6:
            alloc = work_budget
        else:
            alloc = min(target_mins, work_budget)

        route = _route_for_activity(choice["activity"], {choice["activity"]: used_idx}, light=(energy == "light"))
        used_idx += 1
        add_block(
            title=f"{choice['name']}: focused drill",
            unit_id=choice["unit"],
            mins=alloc,
            route=route,
            detail=choice["why"],
            kind="practice",
            activity_key=choice["activity"],
        )
        spent[choice["unit"]] += alloc
        work_budget -= alloc

    # If break was budgeted but not yet inserted (e.g. a single large mock), insert before wrap-up
    if break_mins > 0 and not halfway_inserted and remaining >= break_mins + wrapup_mins:
        add_block(
            title="Guided 5-minute breather",
            unit_id=priority_unit,
            mins=break_mins,
            route="",
            detail="Step away and reset before wrapping up",
            kind="break",
            activity_key="break",
        )

    # If there's still >= 8 min left (e.g. long session after mock), add Examiner Traps
    if remaining - wrapup_mins >= 8:
        trap_mins = remaining - wrapup_mins
        add_block(
            title=f"Examiner traps: {UNIT_NAMES[priority_unit]}",
            unit_id=priority_unit,
            mins=trap_mins,
            route=f"/practice?tab=traps&unit={priority_unit}",
            detail="Quick-fire traps to catch easy lost marks",
            kind="practice",
            activity_key="traps",
        )

    # Final wrap-up block
    if wrapup_mins > 0 and remaining >= wrapup_mins:
        add_block(
            title="Session wrap-up & next-step note",
            unit_id=priority_unit,
            mins=remaining,
            route="/",
            detail="Review what clicked and flag one focus for next time",
            kind="wrapup",
            activity_key="wrapup",
        )

    return {
        "id": f"session-{int(now.timestamp())}",
        "total_minutes": sum(b["minutes"] for b in blocks),
        "requested_minutes": cap,
        "focus": focus,
        "energy": energy,
        "phase": phase,
        "phase_label": phase_label,
        "start_clock": _format_clock(base_dt, 0),
        "end_clock": _format_clock(base_dt, sum(b["minutes"] for b in blocks)),
        "blocks": blocks,
    }


# ---------------------------------------------------------------------------
# Active Guided Session Persistence
# ---------------------------------------------------------------------------

def get_active_session(conn: sqlite3.Connection) -> dict[str, Any] | None:
    raw = get_setting(conn, "active_guided_session", None)
    if not raw or not isinstance(raw, dict):
        return None
    if raw.get("status") in ("completed", "ended"):
        return None
    return raw


def start_guided_session(conn: sqlite3.Connection, plan: dict[str, Any]) -> dict[str, Any]:
    blocks = plan.get("blocks") or []
    if not blocks:
        raise ValueError("Session must contain at least one block")
    now = now_iso()
    # Skip work that is already finished (e.g. today's plan with a task ticked earlier).
    start_index = next((i for i, b in enumerate(blocks) if not b.get("done")), 0)
    session = {
        "id": str(plan.get("id") or f"session-{int(datetime.now().timestamp())}"),
        "title": str(plan.get("title") or f"{plan.get('total_minutes', 0)}-min Guided Session"),
        "source": str(plan.get("source") or "custom"),
        "total_minutes": int(plan.get("total_minutes") or sum(int(b.get("minutes", 0)) for b in blocks)),
        "focus": str(plan.get("focus") or "auto"),
        "energy": str(plan.get("energy") or "normal"),
        "started_at": now,
        "updated_at": now,
        "current_index": start_index,
        "paused": False,
        "status": "active",
        "step_seconds_left": int(blocks[start_index].get("minutes", 5)) * 60,
        "checked_steps": {},
        "blocks": blocks,
    }
    set_setting(conn, "active_guided_session", session)
    return session


def update_guided_session(conn: sqlite3.Connection, patch: dict[str, Any]) -> dict[str, Any] | None:
    current = get_active_session(conn)
    if not current:
        return None
    for key in ("current_index", "paused", "status", "step_seconds_left", "checked_steps", "blocks"):
        if key in patch:
            current[key] = patch[key]
    current["updated_at"] = now_iso()
    set_setting(conn, "active_guided_session", current)
    return current


def end_guided_session(conn: sqlite3.Connection, status: str = "ended") -> dict[str, Any] | None:
    raw = get_setting(conn, "active_guided_session", None)
    if not raw or not isinstance(raw, dict):
        return None
    raw["status"] = status if status in ("completed", "ended") else "ended"
    raw["ended_at"] = now_iso()
    set_setting(conn, "active_guided_session", raw)
    return raw
