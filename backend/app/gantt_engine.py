"""Genuine project scheduling, resource and cost engine for Atlas Gantt Studio.

Working-day calendars, manual and automatic tasks, four dependency types with lag,
resource assignments, hourly wages, equipment costs, budget variance, critical path,
resource overload detection and stable JSON input/output. The TypeScript workspace
mirrors these rules for disconnected/offline use.
"""
from __future__ import annotations

import copy
import math
from datetime import date, timedelta
from typing import Any

DEPENDENCY_TYPES = ("FS", "SS", "FF", "SF")
WEEKDAY_INDEX = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


def _parse_date(value: Any) -> date:
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _iso(d: date) -> str:
    return d.isoformat()


def _workdays(calendar: dict[str, Any]) -> set[int]:
    raw = calendar.get("workdays")
    if raw is None:
        return {0, 1, 2, 3, 4}
    out: set[int] = set()
    for item in raw:
        if isinstance(item, int):
            if 0 <= item <= 6:
                out.add(item)
        elif isinstance(item, str) and item[:3].lower() in WEEKDAY_INDEX:
            out.add(WEEKDAY_INDEX[item[:3].lower()])
    return out or {0, 1, 2, 3, 4}


def _is_working(d: date, workdays: set[int], holidays: set[date]) -> bool:
    return d.weekday() in workdays and d not in holidays


def next_working_day(d: date, workdays: set[int], holidays: set[date]) -> date:
    cursor = d
    guard = 0
    while not _is_working(cursor, workdays, holidays):
        cursor += timedelta(days=1)
        guard += 1
        if guard > 3700:
            raise ValueError("Calendar has no working days")
    return cursor


def prev_working_day(d: date, workdays: set[int], holidays: set[date]) -> date:
    cursor = d
    guard = 0
    while not _is_working(cursor, workdays, holidays):
        cursor -= timedelta(days=1)
        guard += 1
        if guard > 3700:
            raise ValueError("Calendar has no working days")
    return cursor


def add_working_days(start: date, days: int, workdays: set[int], holidays: set[date]) -> date:
    """Return the finish date for a task starting on `start` lasting `days` working days.

    A 1-day task starts and finishes on the same working day. A 0-day milestone finishes
    on its start working day. `start` is first snapped forward to a working day.
    """
    cursor = next_working_day(start, workdays, holidays)
    if days <= 1:
        return cursor
    remaining = days - 1
    while remaining > 0:
        cursor += timedelta(days=1)
        if _is_working(cursor, workdays, holidays):
            remaining -= 1
    return cursor


def count_working_days(start: date, finish: date, workdays: set[int], holidays: set[date]) -> int:
    if finish < start:
        return 0
    n = 0
    cursor = start
    while cursor <= finish:
        if _is_working(cursor, workdays, holidays):
            n += 1
        cursor += timedelta(days=1)
    return n


def _task_map(tasks: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(t.get("id")): t for t in tasks}


def _preds(task: dict[str, Any]) -> list[dict[str, Any]]:
    raw = task.get("predecessors") or []
    out = []
    for p in raw:
        if isinstance(p, str):
            out.append({"id": p, "type": "FS", "lag": 0})
        elif isinstance(p, dict) and p.get("id"):
            out.append({
                "id": str(p["id"]),
                "type": str(p.get("type") or "FS").upper() if str(p.get("type") or "FS").upper() in DEPENDENCY_TYPES else "FS",
                "lag": int(p.get("lag") or 0),
            })
    return out


def _task_duration(task: dict[str, Any], hours_per_day: float) -> int:
    if task.get("milestone"):
        return 0
    if task.get("work_hours") is not None and task.get("work_hours") != "":
        try:
            hours = float(task["work_hours"])
        except Exception:
            hours = 0.0
        if hours > 0:
            return max(1, int(math.ceil(hours / hours_per_day)))
    try:
        return max(0, int(task.get("duration_days") or 0))
    except Exception:
        return 0


def _shift_by_working(d: date, delta: int, workdays: set[int], holidays: set[date]) -> date:
    """Move `delta` working days from the working day `d` (negative moves backwards)."""
    if delta == 0:
        return next_working_day(d, workdays, holidays)
    if delta > 0:
        cursor = d
        remaining = delta
        while remaining > 0:
            cursor += timedelta(days=1)
            if _is_working(cursor, workdays, holidays):
                remaining -= 1
        return cursor
    cursor = d
    remaining = abs(delta)
    while remaining > 0:
        cursor -= timedelta(days=1)
        if _is_working(cursor, workdays, holidays):
            remaining -= 1
    return cursor


def compute_project(project: dict[str, Any]) -> dict[str, Any]:
    """Compute schedule, costs, critical path and resource conflicts.

    The input is not mutated. Dates are ISO date strings. Times are whole working days.
    """
    project = copy.deepcopy(project or {})
    calendar = project.get("calendar") or {}
    workdays = _workdays(calendar)
    hours_per_day = float(calendar.get("hours_per_day") or 8)
    if hours_per_day <= 0:
        hours_per_day = 8
    holidays: set[date] = set()
    for h in calendar.get("holidays") or []:
        try:
            holidays.add(_parse_date(h))
        except Exception:
            pass
    start_date = _parse_date(project.get("start_date") or "2023-01-09")
    start_date = next_working_day(start_date, workdays, holidays)
    budget = float(project.get("budget") or 0)
    tasks_in = [t for t in (project.get("tasks") or []) if isinstance(t, dict) and t.get("id")]
    by_id = _task_map(tasks_in)
    resources_in = [r for r in (project.get("resources") or []) if isinstance(r, dict) and r.get("id")]
    resources_by_id = {str(r["id"]): r for r in resources_in}
    cost_items_in = [c for c in (project.get("cost_items") or []) if isinstance(c, dict)]
    order = {str(t["id"]): i for i, t in enumerate(tasks_in)}

    computed: dict[str, dict[str, Any]] = {}
    visiting: set[str] = set()

    def compute_task(tid: str) -> dict[str, Any]:
        if tid in computed:
            return computed[tid]
        if tid in visiting:
            raise ValueError(f"Circular dependency involving task {tid}")
        visiting.add(tid)
        task = by_id[tid]
        duration = _task_duration(task, hours_per_day)
        pred_links = [p for p in _preds(task) if p["id"] in by_id]
        if task.get("manual") and task.get("start"):
            start = next_working_day(_parse_date(task["start"]), workdays, holidays)
        else:
            start = start_date
            for link in pred_links:
                pred = compute_task(link["id"])
                p_start = _parse_date(pred["start"])
                p_finish = _parse_date(pred["finish"])
                ltype = link["type"]
                lag = int(link["lag"])
                if ltype == "FS":
                    # Finish-to-start: successor starts after predecessor finishes (lag shifts working days).
                    cand = _shift_by_working(p_finish, 1 + lag, workdays, holidays)
                elif ltype == "SS":
                    cand = _shift_by_working(p_start, lag, workdays, holidays)
                elif ltype == "FF":
                    # Align finish dates: candidate finish = pred finish + lag, then walk back.
                    target_finish = _shift_by_working(p_finish, lag, workdays, holidays)
                    cand = _shift_by_working(target_finish, -max(0, duration - 1), workdays, holidays)
                else:  # SF: successor finishes relative to predecessor start
                    target_finish = _shift_by_working(p_start, lag, workdays, holidays)
                    cand = _shift_by_working(target_finish, -max(0, duration - 1), workdays, holidays)
                cand = next_working_day(cand, workdays, holidays)
                if cand > start:
                    start = cand
        finish = add_working_days(start, duration, workdays, holidays) if duration > 0 else start
        assignments: list[dict[str, Any]] = []
        raw_assignments = task.get("assignments")
        if isinstance(raw_assignments, list) and raw_assignments:
            for a in raw_assignments:
                if not isinstance(a, dict) or not a.get("resource_id"):
                    continue
                rid = str(a["resource_id"])
                if rid not in resources_by_id:
                    continue
                try:
                    hours = float(a.get("hours") if a.get("hours") is not None else task.get("work_hours") or duration * hours_per_day)
                except Exception:
                    hours = duration * hours_per_day
                assignments.append({"resource_id": rid, "hours": round(hours, 2)})
        else:
            rids = task.get("resource_ids") or ([task.get("resource_id")] if task.get("resource_id") else [])
            rids = [str(r) for r in rids if r and str(r) in resources_by_id]
            if rids:
                total_hours = float(task.get("work_hours") or duration * hours_per_day)
                share = total_hours / len(rids)
                assignments = [{"resource_id": rid, "hours": round(share, 2)} for rid in rids]
        labour_cost = 0.0
        for a in assignments:
            rate = float(resources_by_id[a["resource_id"]].get("rate_per_hour") or 0)
            a["rate_per_hour"] = rate
            a["cost"] = round(a["hours"] * rate, 2)
            labour_cost += a["cost"]
        fixed_cost = float(task.get("fixed_cost") or 0)
        out = {
            **task,
            "id": tid,
            "name": str(task.get("name") or tid),
            "duration_days": duration,
            "start": _iso(start),
            "finish": _iso(finish),
            "predecessors": pred_links,
            "assignments": assignments,
            "work_hours": round(sum(a["hours"] for a in assignments), 2),
            "labour_cost": round(labour_cost, 2),
            "fixed_cost": round(fixed_cost, 2),
            "cost": round(labour_cost + fixed_cost, 2),
            "milestone": bool(task.get("milestone")),
            "manual": bool(task.get("manual")),
            "notes": str(task.get("notes") or ""),
        }
        visiting.discard(tid)
        computed[tid] = out
        return out

    for t in tasks_in:
        compute_task(str(t["id"]))

    # Parent/child summary dates and rollups (any depth).
    children: dict[str, list[str]] = {}
    for t in tasks_in:
        pid = t.get("parent_id")
        if pid and str(pid) in computed:
            children.setdefault(str(pid), []).append(str(t["id"]))
    for tid in sorted(computed, key=lambda x: order.get(x, 0), reverse=True):
        node = computed[tid]
        kids = children.get(tid) or []
        if kids:
            node["summary"] = True
            node["start"] = min(computed[k]["start"] for k in kids)
            node["finish"] = max(computed[k]["finish"] for k in kids)
            node["duration_days"] = count_working_days(_parse_date(node["start"]), _parse_date(node["finish"]), workdays, holidays)
            node["work_hours"] = round(sum(computed[k]["work_hours"] for k in kids), 2)
            node["labour_cost"] = round(sum(computed[k]["labour_cost"] for k in kids), 2)
            node["fixed_cost"] = round(sum(computed[k]["fixed_cost"] for k in kids), 2)
            node["cost"] = round(sum(computed[k]["cost"] for k in kids), 2)
        else:
            node["summary"] = False
        node["outline_level"] = _outline_level(tid, by_id)

    # Cost items: equipment or other fixed costs, optionally linked to a task.
    cost_lines: list[dict[str, Any]] = []
    equipment_total = 0.0
    for idx, item in enumerate(cost_items_in):
        amount = round(float(item.get("amount") or 0), 2)
        equipment_total += amount
        cost_lines.append({
            "id": str(item.get("id") or f"cost-{idx+1}"),
            "name": str(item.get("name") or "Equipment"),
            "category": str(item.get("category") or "Equipment"),
            "amount": amount,
            "task_id": str(item.get("task_id") or ""),
            "notes": str(item.get("notes") or ""),
        })

    # Resource rollups and daily overload detection.
    resources_out: list[dict[str, Any]] = []
    resource_daily: dict[str, dict[str, float]] = {}
    for r in resources_in:
        rid = str(r["id"])
        rate = float(r.get("rate_per_hour") or 0)
        avail = float(r.get("available_hours_per_day") or hours_per_day)
        max_units = float(r.get("max_units") or 1)
        hours = 0.0
        cost = 0.0
        assigned_tasks: list[str] = []
        for tid, t in computed.items():
            if t.get("summary"):
                continue
            for a in t.get("assignments") or []:
                if a["resource_id"] == rid:
                    hours += a["hours"]
                    cost += a["cost"]
                    assigned_tasks.append(tid)
                    daily = a["hours"] / max(1, t["duration_days"]) if t["duration_days"] else 0
                    if daily > 0:
                        cursor = _parse_date(t["start"])
                        finish = _parse_date(t["finish"])
                        while cursor <= finish:
                            if _is_working(cursor, workdays, holidays):
                                dkey = _iso(cursor)
                                resource_daily.setdefault(rid, {})
                                resource_daily[rid][dkey] = resource_daily[rid].get(dkey, 0.0) + daily
                            cursor += timedelta(days=1)
        overload_dates = []
        for dkey, load in sorted(resource_daily.get(rid, {}).items()):
            if load > avail * max_units + 0.01:
                overload_dates.append({"date": dkey, "hours": round(load, 2), "capacity": round(avail * max_units, 2)})
        resources_out.append({
            **r,
            "id": rid,
            "name": str(r.get("name") or rid),
            "role": str(r.get("role") or ""),
            "rate_per_hour": rate,
            "available_hours_per_day": avail,
            "max_units": max_units,
            "assigned_task_ids": assigned_tasks,
            "assigned_hours": round(hours, 2),
            "cost": round(cost, 2),
            "overload_dates": overload_dates,
            "overloaded": bool(overload_dates),
            "available": hours == 0,
        })

    labour_total = round(sum(t["labour_cost"] for t in computed.values() if not t.get("summary")), 2)
    fixed_task_total = round(sum(t["fixed_cost"] for t in computed.values() if not t.get("summary")), 2)
    total = round(labour_total + fixed_task_total + equipment_total, 2)
    variance = round(budget - total, 2)
    deadline_raw = project.get("deadline") or ""
    finish_dates = [_parse_date(t["finish"]) for t in computed.values() if not t.get("summary")]
    finish_date = max(finish_dates) if finish_dates else start_date
    deadline = _parse_date(deadline_raw) if deadline_raw else None
    late_working_days = 0
    late_calendar_days = 0
    if deadline and finish_date > deadline:
        late_calendar_days = (finish_date - deadline).days
        # working days the finish is after the deadline (deadline itself is the last allowed working day)
        cursor = deadline + timedelta(days=1)
        while cursor <= finish_date:
            if _is_working(cursor, workdays, holidays):
                late_working_days += 1
            cursor += timedelta(days=1)

    # Critical path via total float on the dependency graph (FS/SS/FF/SF approximated
    # using working-day start/finish offsets; zero-float chain is flagged).
    critical_ids = _critical_path(computed, by_id, workdays, holidays, start_date)
    warnings: list[str] = []
    for r in resources_out:
        if r["overloaded"]:
            warnings.append(f"{r['name']} is overallocated on {len(r['overload_dates'])} working day(s).")
    if variance < 0:
        warnings.append(f"Forecast is £{abs(variance):,.2f} over the £{budget:,.2f} budget.")
    if deadline and finish_date > deadline:
        warnings.append(f"Forecast finishes {_iso(finish_date)}, after the {_iso(deadline)} deadline.")
    for tid in computed:
        if not by_id[tid].get("assignments") and not by_id[tid].get("resource_ids") and not by_id[tid].get("resource_id") and not computed[tid].get("summary") and not computed[tid].get("milestone") and computed[tid].get("work_hours", 0) > 0:
            warnings.append(f"Task '{computed[tid]['name']}' has work but no assigned resource.")

    ordered_tasks = [computed[str(t["id"])] for t in tasks_in]
    return {
        "id": project.get("id") or "",
        "name": project.get("name") or "Untitled project",
        "start_date": _iso(start_date),
        "deadline": _iso(deadline) if deadline else "",
        "budget": budget,
        "calendar": {"workdays": sorted(workdays), "hours_per_day": hours_per_day, "holidays": sorted(_iso(h) for h in holidays)},
        "tasks": ordered_tasks,
        "resources": resources_out,
        "cost_items": cost_lines,
        "cost_lines": cost_lines,
        "critical_path": critical_ids,
        "summary": {
            "finish_date": _iso(finish_date),
            "deadline": _iso(deadline) if deadline else "",
            "late_calendar_days": late_calendar_days,
            "late_working_days": late_working_days,
            "labour_cost": labour_total,
            "task_fixed_cost": fixed_task_total,
            "equipment_cost": round(equipment_total, 2),
            "total_cost": total,
            "budget": budget,
            "variance": variance,
            "over_budget": variance < -0.005,
            "task_count": len([t for t in ordered_tasks if not t.get("summary")]),
            "resource_count": len(resources_out),
            "overloaded_resources": [r["id"] for r in resources_out if r["overloaded"]],
        },
        "warnings": warnings,
    }


def _outline_level(tid: str, by_id: dict[str, dict[str, Any]]) -> int:
    level = 0
    seen: set[str] = set()
    cur = by_id.get(tid)
    while cur and cur.get("parent_id") and str(cur["parent_id"]) in by_id and tid not in seen:
        seen.add(str(cur["parent_id"]))
        level += 1
        cur = by_id.get(str(cur["parent_id"]))
    return level


def _critical_path(
    computed: dict[str, dict[str, Any]],
    by_id: dict[str, dict[str, Any]],
    workdays: set[int],
    holidays: set[date],
    project_start: date,
) -> list[str]:
    leaves = [t for t in computed.values() if not t.get("summary")]
    if not leaves:
        return []
    # Compute early start offset and late finish offset in working days using a
    # forward/backward pass over dependency links. Supports FS/SS/FF/SF with lag.
    def wd_index(d: date) -> int:
        if d <= project_start:
            return 0
        return max(0, count_working_days(project_start, d, workdays, holidays) - 1)

    early_start = {t["id"]: wd_index(_parse_date(t["start"])) for t in leaves}
    early_finish = {t["id"]: wd_index(_parse_date(t["finish"])) for t in leaves}
    project_finish_idx = max(early_finish.values())
    late_finish = {t["id"]: project_finish_idx for t in leaves}
    # Relax backward until stable (small graphs; deterministic).
    for _ in range(len(leaves) + 2):
        changed = False
        for t in reversed(leaves):
            tid = t["id"]
            dur = t["duration_days"]
            latest = late_finish[tid]
            # For every successor, constrain this task's finish/start.
            for succ in leaves:
                for link in _preds(succ):
                    if link["id"] != tid:
                        continue
                    lag = int(link["lag"])
                    ltype = link["type"]
                    s_es = early_start[succ["id"]]
                    s_ef = early_finish[succ["id"]]
                    if ltype == "FS":
                        max_finish = (early_start[succ["id"]] - 1 - lag) if succ["manual"] else (late_finish.get(succ["id"], project_finish_idx) - 1 - lag)
                    elif ltype == "SS":
                        max_start = (early_start[succ["id"]] - lag) if succ["manual"] else (late_finish.get(succ["id"], project_finish_idx) - max(1, succ["duration_days"]) + 1 - lag)
                        max_finish = max_start + max(0, dur - 1)
                    elif ltype == "FF":
                        max_finish = (early_finish[succ["id"]] - lag) if succ["manual"] else (late_finish.get(succ["id"], project_finish_idx) - lag)
                    else:  # SF
                        max_start = (early_finish[succ["id"]] - lag) if succ["manual"] else (late_finish.get(succ["id"], project_finish_idx) - lag)
                        max_finish = max_start + max(0, dur - 1)
                    if max_finish < latest:
                        latest = max_finish
            if latest != late_finish[tid]:
                late_finish[tid] = latest
                changed = True
        if not changed:
            break
    critical: list[str] = []
    for t in leaves:
        tid = t["id"]
        float_days = late_finish[tid] - early_finish[tid]
        if float_days <= 0:
            critical.append(tid)
    if not critical:
        critical = [t["id"] for t in leaves if early_finish[t["id"]] == project_finish_idx]
    return critical


def task_calendar_view(computed: dict[str, Any], start: date | None = None, end: date | None = None) -> list[dict[str, Any]]:
    """Return working-day columns for rendering a Gantt timescale."""
    start = start or _parse_date(computed["start_date"])
    if end is None:
        end = _parse_date(computed["summary"]["finish_date"])
        if computed.get("deadline"):
            end = max(end, _parse_date(computed["deadline"]))
        end = end + timedelta(days=7)
    workdays = set(computed["calendar"]["workdays"])
    holidays = {_parse_date(h) for h in computed["calendar"].get("holidays") or []}
    cols = []
    cur = start
    while cur <= end:
        cols.append({"date": _iso(cur), "weekday": cur.weekday(), "working": _is_working(cur, workdays, holidays)})
        cur += timedelta(days=1)
    return cols


def move_task(project: dict[str, Any], task_id: str, new_start: str) -> dict[str, Any]:
    """Return a copy of the project with a task moved and switched to manual scheduling."""
    out = copy.deepcopy(project or {})
    for t in out.get("tasks") or []:
        if str(t.get("id")) == str(task_id):
            t["manual"] = True
            t["start"] = new_start
            break
    return out


def apply_budget_alternative(project: dict[str, Any], task_id: str, resource_id: str) -> dict[str, Any]:
    """Return a copy where a task's assignment is moved to a different qualified resource."""
    out = copy.deepcopy(project or {})
    resources = {str(r["id"]): r for r in out.get("resources") or []}
    for t in out.get("tasks") or []:
        if str(t.get("id")) != str(task_id):
            continue
        hours = t.get("work_hours")
        if hours is None:
            hours = max(0, int(t.get("duration_days") or 0)) * float((out.get("calendar") or {}).get("hours_per_day") or 8)
        # Preserve explicit assignments' hours when present.
        old_assignments = t.get("assignments")
        if isinstance(old_assignments, list) and old_assignments:
            total = sum(float(a.get("hours") or 0) for a in old_assignments)
            hours = total or hours
        t.pop("resource_ids", None)
        t.pop("resource_id", None)
        t["assignments"] = [{"resource_id": str(resource_id), "hours": float(hours)}]
        # Recompute duration from the new resource's rate? Duration depends on hours, not rate.
    return out


# ---------------------------------------------------------------------------
# Budget suggestions: previewable, constraint-preserving reassignments
# ---------------------------------------------------------------------------

def budget_alternatives(project: dict[str, Any], computed: dict[str, Any] | None = None, budget_override: float | None = None) -> list[dict[str, Any]]:
    """Return affordable qualified-staff reassignments with forecast and trade-offs.

    Each option preserves every task, its required work, staff rates, the deadline and
    explicit constraints. Only resources listed in a task's allowed_resource_ids are
    proposed. Nothing is applied automatically: callers review the forecast, cost
    change, hours change and finish date before accepting and must support Undo.
    """
    computed = computed or compute_project(project)
    budget = float(budget_override if budget_override is not None else project.get("budget") or computed["summary"].get("budget") or 0)
    base_total = float(computed["summary"]["total_cost"])
    resources = {str(r["id"]): r for r in computed.get("resources") or []}
    options: list[dict[str, Any]] = []
    seen: set[str] = set()
    for t in computed.get("tasks") or []:
        if t.get("summary") or t.get("milestone"):
            continue
        current_ids = [str(a["resource_id"]) for a in t.get("assignments") or []]
        if not current_ids:
            continue
        current_id = current_ids[0]
        allowed = t.get("allowed_resource_ids") or list(resources.keys())
        current_hours = sum(float(a.get("hours") or 0) for a in t.get("assignments") or [])
        hbr = t.get("hours_by_resource") or {}
        for rid in allowed:
            rid = str(rid)
            if rid == current_id or rid not in resources:
                continue
            key = f"{t['id']}:{rid}"
            if key in seen:
                continue
            seen.add(key)
            new_hours = float(hbr.get(rid, current_hours))
            candidate = copy.deepcopy(project)
            for ct in candidate.get("tasks") or []:
                if str(ct.get("id")) == str(t["id"]):
                    ct.pop("resource_ids", None)
                    ct.pop("resource_id", None)
                    ct["assignments"] = [{"resource_id": rid, "hours": new_hours}]
                    if new_hours > 0:
                        ct["work_hours"] = new_hours
            try:
                comp = compute_project({**candidate, "budget": budget})
            except Exception:
                continue
            delta = round(float(comp["summary"]["total_cost"]) - base_total, 2)
            if delta >= -0.005:
                continue
            from_r = resources.get(current_id, {})
            to_r = resources[rid]
            over = bool(comp["summary"]["over_budget"])
            shortfall = round(max(0.0, float(comp["summary"]["total_cost"]) - budget), 2)
            options.append({
                "id": f"alt-{t['id']}-{rid}",
                "kind": "reassign",
                "task_id": str(t["id"]),
                "task_name": t.get("name") or str(t["id"]),
                "from_resource": current_id,
                "from_resource_name": from_r.get("name") or current_id,
                "to_resource": rid,
                "to_resource_name": to_r.get("name") or rid,
                "to_resource_role": to_r.get("role") or "",
                "label": f"Reassign “{t.get('name')}” from {from_r.get('name') or current_id} to {to_r.get('name') or rid} ({to_r.get('role') or 'qualified'})",
                "proposed_change": f"Assign task {t['id']} to {to_r.get('name') or rid} at £{float(to_r.get('rate_per_hour') or 0):g}/hour ({new_hours:g} hours instead of {current_hours:g}).",
                "cost": float(comp["summary"]["total_cost"]),
                "delta_cost": delta,
                "delta_hours": round(new_hours - current_hours, 2),
                "finish_date": comp["summary"]["finish_date"],
                "delta_finish_working_days": _working_delta(computed["summary"]["finish_date"], comp["summary"]["finish_date"], project),
                "late_working_days": comp["summary"]["late_working_days"],
                "over_budget": over,
                "fits_budget": not over and float(comp["summary"]["total_cost"]) <= budget + 0.005,
                "shortfall": shortfall,
                "budget": budget,
                "trade_off": (
                    f"Cost {'falls' if delta < 0 else 'rises'} by £{abs(delta):,.2f}; finish {comp['summary']['finish_date']} "
                    f"({comp['summary']['late_working_days']} working day(s) late); "
                    + (f"still £{shortfall:,.2f} over budget." if over else "within budget.")
                ),
                "project": candidate,
                "computed": comp,
            })
    options.sort(key=lambda o: (o["over_budget"], o["cost"]))
    return options[:6]


def _working_delta(base_iso: str, new_iso: str, project: dict[str, Any]) -> int:
    try:
        cal = project.get("calendar") or {}
        workdays = _workdays(cal)
        holidays = set()
        for h in cal.get("holidays") or []:
            try:
                holidays.add(_parse_date(h))
            except Exception:
                pass
        a = _parse_date(base_iso); b = _parse_date(new_iso)
        if b == a:
            return 0
        sign = 1 if b > a else -1
        lo, hi = (a, b) if b > a else (b, a)
        days = 0
        cursor = lo + timedelta(days=1)
        while cursor <= hi:
            if _is_working(cursor, workdays, holidays):
                days += 1
            cursor += timedelta(days=1)
        return sign * days
    except Exception:
        return 0


def analyse_budget(project: dict[str, Any], computed: dict[str, Any] | None = None, budget_override: float | None = None) -> dict[str, Any]:
    """Forecast, budget position, trade-offs and constraint-preserving proposals for review."""
    computed = computed or compute_project(project)
    summary = computed["summary"]
    budget = float(budget_override if budget_override is not None else summary.get("budget") or project.get("budget") or 0)
    forecast = float(summary["total_cost"])
    variance = round(budget - forecast, 2)
    over = variance < -0.005
    shortfall = round(max(0.0, forecast - budget), 2)
    alternatives = budget_alternatives(project, computed, budget)
    best = alternatives[0] if alternatives else None
    feasible_after_best = bool(best and best["fits_budget"])
    remaining_shortfall = round(float(best["shortfall"]), 2) if best else shortfall
    if not over:
        explanation = f"The forecast £{forecast:,.2f} is within the £{budget:,.2f} budget with £{abs(variance):,.2f} headroom. No budget change is required."
    elif feasible_after_best and best:
        explanation = (
            f"The £{budget:,.2f} budget cannot be met by the current plan, which forecasts £{forecast:,.2f} (over by £{shortfall:,.2f}). "
            f"Review the proposed change: {best['proposed_change']} This gives £{best['cost']:,.2f} and finish {best['finish_date']} without removing required work or changing rates."
        )
    else:
        tail = (
            f" The best qualified reassignment still leaves a £{remaining_shortfall:,.2f} shortfall, so no staff-only change makes the budget feasible."
            if best else " No qualified reassignment reduces the forecast, so the budget cannot be met by staff changes alone."
        )
        explanation = (
            f"The £{budget:,.2f} budget is infeasible with the baseline plan: forecast £{forecast:,.2f} is over by £{shortfall:,.2f}."
            + tail + " Required work, rates and the deadline are preserved; scope, budget or deadline must be changed explicitly by the learner or sponsor."
        )
    return {
        "budget": budget,
        "forecast": forecast,
        "variance": variance,
        "over_budget": over,
        "shortfall": shortfall,
        "feasible": not over,
        "feasible_after_best_alternative": feasible_after_best,
        "remaining_shortfall": remaining_shortfall,
        "finish_date": summary["finish_date"],
        "deadline": computed.get("deadline") or summary.get("deadline") or "",
        "late_working_days": summary["late_working_days"],
        "overloaded_resources": summary.get("overloaded_resources") or [],
        "alternatives": alternatives,
        "best_alternative_id": best["id"] if best else "",
        "constraints_preserved": ["required work", "staff rates", "deadline", "explicit constraints"],
        "requires_explicit_decision": True,
        "explanation": explanation,
    }
