"""Microsoft Project XML import/export and genuine MPP import via MPXJ (when Java is available)."""
from __future__ import annotations

import io
import math
import os
import re
import tempfile
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from typing import Any

from .gantt_engine import compute_project

NS = "http://schemas.microsoft.com/project"
TYPE_TO_XML = {"FF": 0, "FS": 1, "SF": 2, "SS": 3}
XML_TO_TYPE = {0: "FF", 1: "FS", 2: "SF", 3: "SS"}


def _local(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _text(node: ET.Element, name: str, default: str = "") -> str:
    for child in node:
        if _local(child.tag) == name:
            return (child.text or "").strip()
    return default


def _num(value: Any, default: float = 0.0) -> float:
    try:
        return float(str(value).strip())
    except Exception:
        return default


def _parse_iso_datetime(value: str) -> tuple[date | None, str]:
    if not value:
        return None, ""
    s = value.strip().replace("Z", "")
    try:
        dt = datetime.fromisoformat(s)
        return dt.date(), dt.strftime("%H:%M")
    except Exception:
        try:
            return date.fromisoformat(s[:10]), "08:00"
        except Exception:
            return None, ""


def _parse_xml_duration(value: str) -> float:
    """Convert an XML duration such as PT80H0M0S into days (8-hour day)."""
    if not value:
        return 0.0
    m = re.match(r"P(?:(\d+)D)?(?:T(?:(\d+(?:\.\d+)?)H)?(?:(\d+(?:\.\d+)?)M)?(?:(\d+(?:\.\d+)?)S)?)?", value.strip())
    if not m:
        return _num(value.replace("d", ""), 0.0)
    days = _num(m.group(1), 0.0)
    hours = _num(m.group(2), 0.0)
    minutes = _num(m.group(3), 0.0)
    seconds = _num(m.group(4), 0.0)
    total_hours = days * 8 + hours + minutes / 60 + seconds / 3600
    return total_hours / 8.0


def _parse_duration_text(value: Any) -> float:
    s = str(value or "").strip().lower()
    if not s:
        return 0.0
    m = re.match(r"(-?\d+(?:\.\d+)?)\s*([a-z]+)", s)
    if not m:
        return 0.0
    n = float(m.group(1))
    unit = m.group(2)
    if unit.startswith("d"):
        return n
    if unit.startswith("h"):
        return n / 8.0
    if unit.startswith("m"):
        return n / 480.0
    if unit.startswith("w"):
        return n * 5
    return n


def _parse_rate_text(value: Any) -> float:
    s = str(value or "").strip()
    if not s:
        return 0.0
    # MPXJ Rate.toString() looks like "35.0/h" or "35.0/hr".
    m = re.match(r"(-?\d+(?:\.\d+)?)", s)
    if not m:
        return 0.0
    n = float(m.group(1))
    if "/h" in s or "/hr" in s:
        return n
    if "/d" in s or "/day" in s:
        return n / 8.0
    return n


def import_project_xml(data: bytes | str) -> dict[str, Any]:
    """Import Microsoft Project XML into the editable Atlas project model."""
    if isinstance(data, bytes):
        data = data.decode("utf-8-sig", errors="replace")
    root = ET.fromstring(data)
    if _local(root.tag).lower() != "project":
        raise ValueError("Not a Microsoft Project XML file (root element must be Project).")
    name = _text(root, "Name") or _text(root, "Title") or "Imported Project XML"
    start_raw = _text(root, "StartDate") or ""
    finish_raw = _text(root, "FinishDate") or ""
    prop_start, _ = _parse_iso_datetime(start_raw)
    if not prop_start:
        # Fall back to earliest task start.
        starts = []
        for node in root:
            if _local(node.tag) == "Tasks":
                for t in node:
                    if _local(t.tag) != "Task":
                        continue
                    d, _ = _parse_iso_datetime(_text(t, "Start"))
                    if d:
                        starts.append(d)
        prop_start = min(starts) if starts else date.today()

    # Calendar: parse working days from Standard calendar if present.
    workdays = [0, 1, 2, 3, 4]
    hours_per_day = 8.0
    for cals in root:
        if _local(cals.tag) != "Calendars":
            continue
        for cal in cals:
            if _local(cal.tag) != "Calendar":
                continue
            if _text(cal, "Name").lower() not in ("standard", "atlas", ""):
                continue
            wd = []
            for wds in cal:
                if _local(wds.tag) != "WeekDays":
                    continue
                for day in wds:
                    if _local(day.tag) != "WeekDay":
                        continue
                    day_type = _text(day, "DayType")
                    working = _text(day, "DayWorking").lower() == "1"
                    if working and day_type.isdigit():
                        # MSP DayType 1=Sunday, 2=Monday, ... 7=Saturday
                        idx = int(day_type) - 1
                        if idx == 0:
                            idx = 6
                        else:
                            idx -= 1
                        if 0 <= idx <= 6 and idx not in wd:
                            wd.append(idx)
            if wd:
                workdays = sorted(wd)
            break
        break

    resources: list[dict[str, Any]] = []
    for node in root:
        if _local(node.tag) != "Resources":
            continue
        for r in node:
            if _local(r.tag) != "Resource":
                continue
            uid = _text(r, "UID") or _text(r, "ID")
            rname = _text(r, "Name")
            if not rname:
                continue
            rate = _num(_text(r, "StandardRate"), 0.0)
            if rate == 0:
                rate = _parse_rate_text(_text(r, "StandardRate"))
            max_units = _num(_text(r, "MaxUnits"), 1.0)
            if max_units > 10:
                max_units = max_units / 100.0
            resources.append({
                "id": f"r-{uid}", "uid": int(_num(uid, len(resources) + 1)),
                "name": rname, "role": _text(r, "Group") or _text(r, "Code") or "Resource",
                "rate_per_hour": round(rate, 2), "max_units": round(max_units, 2),
                "available_hours_per_day": round(hours_per_day * max_units, 2),
            })

    # Assignments keyed by task UID.
    assignments_by_task: dict[str, list[dict[str, Any]]] = {}
    for node in root:
        if _local(node.tag) != "Assignments":
            continue
        for a in node:
            if _local(a.tag) != "Assignment":
                continue
            tuid = _text(a, "TaskUID")
            ruid = _text(a, "ResourceUID")
            if not tuid or not ruid:
                continue
            work_days = _parse_xml_duration(_text(a, "Work"))
            hours = work_days * hours_per_day
            if hours <= 0:
                units = _num(_text(a, "Units"), 1.0)
                hours = max(0.0, units * hours_per_day)
            assignments_by_task.setdefault(tuid, []).append({"resource_id": f"r-{ruid}", "hours": round(hours, 2)})

    tasks: list[dict[str, Any]] = []
    task_uid_to_id: dict[str, str] = {}
    raw_tasks: list[dict[str, Any]] = []
    for node in root:
        if _local(node.tag) != "Tasks":
            continue
        for t in node:
            if _local(t.tag) != "Task":
                continue
            uid = _text(t, "UID") or _text(t, "ID")
            tid = f"task-{uid}"
            is_summary = _text(t, "Summary").lower() in ("1", "true")
            outline = int(_num(_text(t, "OutlineLevel"), 1))
            if uid in ("0", "") and (is_summary or outline == 0):
                # Top-level Microsoft Project summary row; not an editable work task.
                continue
            raw_tasks.append({
                "uid": uid, "id": tid, "name": _text(t, "Name") or f"Task {uid}",
                "outline": outline,
                "summary": is_summary,
                "milestone": _text(t, "Milestone").lower() in ("1", "true"),
                "manual": _text(t, "Manual").lower() in ("1", "true"),
                "start": _text(t, "Start"), "finish": _text(t, "Finish"),
                "duration_days": _parse_xml_duration(_text(t, "Duration")),
                "work_days": _parse_xml_duration(_text(t, "Work")),
                "fixed_cost": _num(_text(t, "FixedCost"), 0.0),
                "notes": _text(t, "Notes"),
                "predecessors": [], "assignments": assignments_by_task.get(uid, []),
                "node": t,
            })
    # Build hierarchy from outline levels.
    stack: list[tuple[int, str]] = []
    for rt in raw_tasks:
        tid = rt["id"]
        task_uid_to_id[rt["uid"]] = tid
        level = rt["outline"]
        while stack and stack[-1][0] >= level:
            stack.pop()
        parent_id = stack[-1][1] if stack else ""
        # Predecessor links.
        preds = []
        for child in rt["node"]:
            if _local(child.tag) != "PredecessorLink":
                continue
            puid = _text(child, "PredecessorUID")
            if not puid:
                continue
            ltype = XML_TO_TYPE.get(int(_num(_text(child, "Type"), 1)), "FS")
            # LinkLag in MSP XML is tenths of a minute; 1 working day (8h) = 4800.
            lag_raw = _num(_text(child, "LinkLag"), 0.0)
            lag_days = int(round(lag_raw / 4800.0))
            preds.append({"id": f"task-{puid}", "type": ltype, "lag": lag_days})
        task: dict[str, Any] = {
            "id": tid, "uid": int(_num(rt["uid"], len(tasks) + 1)), "name": rt["name"],
            "outline_level": level, "parent_id": parent_id or None,
            "summary": bool(rt["summary"]),
            "milestone": bool(rt["milestone"]),
            "manual": bool(rt["manual"]),
            "duration_days": max(0, int(round(rt["duration_days"]))),
            "predecessors": preds,
            "fixed_cost": round(rt["fixed_cost"], 2),
            "notes": rt["notes"],
            "assignments": rt["assignments"],
            "imported_start": rt["start"][:10] if rt["start"] else "",
        }
        if task["manual"] and task["imported_start"]:
            task["start"] = task["imported_start"]
        if task["assignments"]:
            task["work_hours"] = round(sum(a["hours"] for a in task["assignments"]), 2)
        elif rt["work_days"] > 0:
            task["work_hours"] = round(rt["work_days"] * hours_per_day, 2)
        if rt["summary"]:
            task["duration_days"] = 0
        tasks.append(task)
        stack.append((level, tid))

    # Equipment / fixed cost lines exported in Project Notes are restored as separate cost items.
    cost_items: list[dict[str, Any]] = []
    project_notes = _text(root, "Notes")
    if project_notes:
        for line in project_notes.splitlines():
            m = re.match(r"-\s*(.+?):\s*£([\d,]+(?:\.\d+)?)", line.strip())
            if m:
                cost_items.append({
                    "id": f"xml-cost-{len(cost_items) + 1}", "name": m.group(1).strip(),
                    "category": "Equipment", "amount": float(m.group(2).replace(",", "")),
                    "task_id": "", "notes": "Restored from imported Project XML notes",
                })
    # Move summary tasks' start/finish not needed; engine rolls up children.
    project = {
        "id": "imported-project-xml",
        "name": name,
        "start_date": prop_start.isoformat(),
        "deadline": finish_raw[:10] if finish_raw else "",
        "budget": 0.0,
        "calendar": {"workdays": workdays, "hours_per_day": hours_per_day, "holidays": []},
        "resources": resources,
        "tasks": tasks,
        "cost_items": cost_items,
        "imported": {"format": "Microsoft Project XML", "source_name": name, "notes": "Imported as an editable Atlas copy. Original file is preserved in the Library."},
    }
    return project


def export_project_xml(project: dict[str, Any], computed: dict[str, Any] | None = None) -> bytes:
    """Export an Atlas project as Microsoft Project XML (Project 2007+ compatible schema)."""
    computed = computed or compute_project(project)
    project = computed if computed else project
    tasks = computed.get("tasks") or []
    resources = computed.get("resources") or []
    cost_items = computed.get("cost_items") or []
    leaf_tasks = [t for t in tasks if not t.get("summary")]
    total_work = sum(float(t.get("work_hours") or 0) for t in leaf_tasks)
    total_cost = float((computed.get("summary") or {}).get("total_cost") or 0)

    def sub(parent: ET.Element, tag: str, text: Any = None) -> ET.Element:
        el = ET.SubElement(parent, f"{{{NS}}}{tag}")
        if text is not None:
            el.text = str(text)
        return el

    root = ET.Element(f"{{{NS}}}Project")
    for tag, val in [
        ("SaveVersion", 14), ("Name", computed.get("name", "Atlas Project")), ("Title", computed.get("name", "Atlas Project")),
        ("Subject", "Atlas Gantt Studio export"), ("Author", "Atlas"), ("CreationDate", datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")),
        ("ScheduleFromStart", 1), ("StartDate", f"{computed.get('start_date', '')}T08:00:00"),
        ("FinishDate", f"{computed.get('summary', {}).get('finish_date', computed.get('start_date', ''))}T17:00:00"),
        ("CurrencyDigits", 2), ("CurrencySymbol", "£"), ("CurrencyCode", "GBP"), ("CalendarUID", 1),
        ("DefaultStartTime", "08:00:00"), ("DefaultFinishTime", "17:00:00"), ("MinutesPerDay", 480),
        ("MinutesPerWeek", 2400), ("DaysPerMonth", 20), ("DurationFormat", 7), ("WorkFormat", 2),
    ]:
        sub(root, tag, val)

    cals = sub(root, "Calendars")
    cal = sub(cals, "Calendar")
    sub(cal, "UID", 1); sub(cal, "Name", "Standard"); sub(cal, "IsBaseCalendar", 1); sub(cal, "BaseCalendarUID", -1)
    weekdays = sub(cal, "WeekDays")
    workdays = set((computed.get("calendar") or {}).get("workdays") or [0, 1, 2, 3, 4])
    for day_type in range(1, 8):
        wd = sub(weekdays, "WeekDay")
        sub(wd, "DayType", day_type)
        # MSP DayType: 1=Sunday, 2=Monday, ..., 7=Saturday
        idx = 6 if day_type == 1 else day_type - 2
        working = idx in workdays
        sub(wd, "DayWorking", 1 if working else 0)
        if working:
            wt = sub(wd, "WorkingTimes")
            for from_t, to_t in (("08:00:00", "12:00:00"), ("13:00:00", "17:00:00")):
                w = sub(wt, "WorkingTime")
                sub(w, "FromTime", from_t); sub(w, "ToTime", to_t)

    tasks_el = sub(root, "Tasks")
    # Project summary task UID 0.
    try:
        _sd = date.fromisoformat(computed.get("start_date", ""))
        _fd = date.fromisoformat(computed.get("summary", {}).get("finish_date", computed.get("start_date", "")))
        _psum_hours = max(0, (_fd - _sd).days + 1) * 8
    except Exception:
        _psum_hours = 0
    psum = sub(tasks_el, "Task")
    for tag, val in [
        ("UID", 0), ("ID", 0), ("Name", computed.get("name", "Atlas Project")), ("Type", 1), ("IsNull", 0),
        ("WBS", "0"), ("OutlineNumber", "0"), ("OutlineLevel", 0), ("Start", f"{computed.get('start_date', '')}T08:00:00"),
        ("Finish", f"{computed.get('summary', {}).get('finish_date', computed.get('start_date', ''))}T17:00:00"),
        ("Duration", f"PT{int(_psum_hours)}H0M0S"),
        ("DurationFormat", 7), ("Work", f"PT{int(round(total_work))}H0M0S"), ("ResumeValid", 0), ("EffortDriven", 0),
        ("Recurring", 0), ("OverAllocated", 0), ("Estimated", 0), ("Milestone", 0), ("Summary", 1), ("Critical", 0),
        ("FixedCost", 0), ("Cost", round(total_cost, 2)),
    ]:
        sub(psum, tag, val)

    id_by_task: dict[str, int] = {}
    for idx, t in enumerate(tasks, 1):
        uid = idx
        id_by_task[t["id"]] = uid
        el = sub(tasks_el, "Task")
        start_s = f"{t.get('start', computed.get('start_date', ''))}T08:00:00"
        finish_s = f"{t.get('finish', computed.get('summary', {}).get('finish_date', ''))}T17:00:00"
        fixed = float(t.get("fixed_cost") or 0)
        # Equipment linked to this task is included in the task Cost in the exported project.
        linked_equipment = sum(float(c.get("amount") or 0) for c in cost_items if c.get("task_id") == t["id"])
        fields = [
            ("UID", uid), ("ID", idx), ("Name", t["name"]), ("Type", 1), ("IsNull", 0),
            ("CreateDate", datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")),
            ("WBS", str(idx)), ("OutlineNumber", str(idx)),
            ("OutlineLevel", max(1, int(t.get("outline_level") or 1) + 1 if t.get("parent_id") else 1)),
            ("Priority", 500), ("Start", start_s), ("Finish", finish_s),
            ("Duration", f"PT{int(round(float(t.get('duration_days') or 0) * 8))}H0M0S"),
            ("DurationFormat", 7),
            ("Work", f"PT{int(round(float(t.get('work_hours') or 0)))}H0M0S"),
            ("Stop", start_s), ("Resume", start_s), ("ResumeValid", 0), ("EffortDriven", 0), ("Recurring", 0),
            ("OverAllocated", 0), ("Estimated", 0), ("Milestone", 1 if t.get("milestone") else 0),
            ("Summary", 1 if t.get("summary") else 0), ("Critical", 1 if t["id"] in (computed.get("critical_path") or []) else 0),
            ("EarlyStart", start_s), ("EarlyFinish", finish_s), ("LateStart", start_s), ("LateFinish", finish_s),
            ("FreeSlack", 0), ("TotalSlack", 0), ("FixedCost", round(fixed, 2)),
            ("FixedCostAccrual", 3), ("Cost", round(float(t.get("cost") or 0) + fixed + linked_equipment, 2)),
            ("Notes", t.get("notes") or ""), ("Manual", 1 if t.get("manual") else 0),
        ]
        for tag, val in fields:
            sub(el, tag, val)
        for p in t.get("predecessors") or []:
            p_uid = id_by_task.get(p.get("id"))
            if not p_uid:
                continue
            pl = sub(el, "PredecessorLink")
            sub(pl, "PredecessorUID", p_uid)
            sub(pl, "Type", TYPE_TO_XML.get(str(p.get("type") or "FS").upper(), 1))
            sub(pl, "CrossProject", 0)
            sub(pl, "LinkLag", int(round(int(p.get("lag") or 0) * 4800)))
            sub(pl, "LagFormat", 7)

    resources_el = sub(root, "Resources")
    r_uid: dict[str, int] = {}
    for idx, r in enumerate(resources, 1):
        r_uid[r["id"]] = idx
        el = sub(resources_el, "Resource")
        for tag, val in [
            ("UID", idx), ("ID", idx), ("Name", r["name"]), ("Type", 1), ("IsNull", 0),
            ("Initials", "".join(part[0] for part in str(r["name"]).split()[:3]).upper()),
            ("Group", r.get("role") or ""), ("MaxUnits", float(r.get("max_units") or 1.0)),
            ("PeakUnits", float(r.get("max_units") or 1.0)), ("StandardRate", round(float(r.get("rate_per_hour") or 0), 2)),
            ("StandardRateFormat", 2), ("OvertimeRate", round(float(r.get("rate_per_hour") or 0) * 1.5, 2)),
            ("OvertimeRateFormat", 2), ("CostPerUse", 0), ("AccrueAt", 3), ("CalendarUID", 1),
            ("Notes", r.get("role") or ""),
        ]:
            sub(el, tag, val)

    assign_el = sub(root, "Assignments")
    a_uid = 1
    for t in tasks:
        for a in t.get("assignments") or []:
            rid = r_uid.get(a.get("resource_id"))
            if not rid:
                continue
            el = sub(assign_el, "Assignment")
            for tag, val in [
                ("UID", a_uid), ("TaskUID", id_by_task.get(t["id"], 0)), ("ResourceUID", rid),
                ("PercentWorkComplete", 0), ("ActualWork", "PT0H0M0S"), ("RemainingWork", f"PT{int(round(float(a.get('hours') or 0)))}H0M0S"),
                ("Start", f"{t.get('start', computed.get('start_date', ''))}T08:00:00"),
                ("Finish", f"{t.get('finish', computed.get('summary', {}).get('finish_date', ''))}T17:00:00"),
                ("Units", 1.0), ("Work", f"PT{int(round(float(a.get('hours') or 0)))}H0M0S"),
                ("Cost", round(float(a.get("cost") or 0), 2)),
            ]:
                sub(el, tag, val)
            a_uid += 1

    # Equipment / fixed cost lines as tasks would distort the schedule; encode as Project notes.
    if cost_items:
        notes = "Atlas equipment / other cost items (kept separately from labour):\n" + "\n".join(
            f"- {c['name']}: £{float(c['amount']):,.2f}" + (f" (linked to task {c.get('task_id')})" if c.get("task_id") else "")
            for c in cost_items
        )
        sub(root, "Notes", notes)

    ET.register_namespace("", NS)
    ET.indent(root, space="  ")
    xml_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    return xml_bytes


def import_mpp(data: bytes, source_name: str = "Imported.mpp") -> dict[str, Any]:
    """Import a genuine Microsoft Project .mpp file using MPXJ (requires Java)."""
    try:
        import mpxj  # noqa: F401
        import jpype
    except Exception as exc:
        raise ValueError(
            "MPP import needs the optional MPXJ/JPype runtime with Java installed on this machine. "
            "Export your project as Microsoft Project XML from Project and import that file instead."
        ) from exc
    if not data or data[:8] != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        raise ValueError("This is not a Microsoft Project .mpp (OLE compound) file. Use Project XML import for .xml files.")
    jars = [os.path.join(os.path.dirname(mpxj.__file__), "lib", name) for name in os.listdir(os.path.join(os.path.dirname(mpxj.__file__), "lib")) if name.endswith(".jar")]
    try:
        if not jpype.isJVMStarted():
            jpype.startJVM(classpath=jars)
        from org.mpxj.reader import UniversalProjectReader
    except Exception as exc:
        raise ValueError(f"Java/MPXJ could not start for MPP import ({type(exc).__name__}: {exc}). Export Project XML instead.") from exc
    with tempfile.NamedTemporaryFile(prefix="atlas_import_", suffix=".mpp", delete=False) as fh:
        fh.write(data)
        tmp = fh.name
    try:
        try:
            proj = UniversalProjectReader().read(tmp)
        except Exception as exc:
            raise ValueError(f"MPXJ could not read this MPP file: {type(exc).__name__}: {exc}") from exc
        props = proj.getProjectProperties()
        name = str(props.getName() or props.getProjectTitle() or source_name.rsplit(".", 1)[0] or "Imported MPP")
        start_dt = props.getStartDate()
        finish_dt = props.getFinishDate()
        start_date = str(start_dt)[:10] if start_dt else ""
        finish_date = str(finish_dt)[:10] if finish_dt else ""

        # Resources
        resources: list[dict[str, Any]] = []
        res_uid_map: dict[str, str] = {}
        for r in list(proj.getResources()):
            rid = r.getID()
            rname = str(r.getName() or "").strip()
            if rid is None or rid == 0 or not rname:
                continue
            try:
                rate = _parse_rate_text(r.getStandardRate())
            except Exception:
                rate = 0.0
            try:
                max_units = float(r.getMaxUnits())
            except Exception:
                max_units = 1.0
            if max_units > 10:
                max_units /= 100.0
            role = ""
            try:
                role = str(r.getGroup() or "")
            except Exception:
                role = ""
            rid_str = f"r-{rid}"
            res_uid_map[str(rid)] = rid_str
            resources.append({
                "id": rid_str, "uid": int(rid), "name": rname, "role": role or "Resource",
                "rate_per_hour": round(rate, 2), "max_units": round(max_units, 2),
                "available_hours_per_day": round(8.0 * max_units, 2),
            })

        # Assignments grouped by task ID.
        assigns: dict[str, list[dict[str, Any]]] = {}
        for a in list(proj.getResourceAssignments()):
            try:
                task = a.getTask()
                resource = a.getResource()
                if not task or not resource:
                    continue
                tid = str(task.getID())
                rid = str(resource.getID())
                if rid not in res_uid_map:
                    continue
                work_days = _parse_duration_text(a.getWork())
                hours = work_days * 8.0
                if hours <= 0:
                    try:
                        hours = float(a.getUnits()) / 100.0 * 8.0
                    except Exception:
                        hours = 0.0
                assigns.setdefault(tid, []).append({"resource_id": res_uid_map[rid], "hours": round(hours, 2)})
            except Exception:
                continue

        raw_tasks = []
        for t in list(proj.getTasks()):
            tid_raw = t.getID()
            if tid_raw is None:
                continue
            tname = str(t.getName() or "").strip()
            if not tname and tid_raw == 0:
                continue
            # Skip the top-level project summary task when it wraps everything (UID 0 / ID 0).
            summary = False
            try:
                summary = bool(t.getSummary())
            except Exception:
                summary = False
            milestone = False
            try:
                milestone = bool(t.getMilestone())
            except Exception:
                milestone = False
            manual = False
            try:
                manual = bool(t.getManual())
            except Exception:
                manual = False
            outline = 1
            try:
                outline = int(t.getOutlineLevel() or 1)
            except Exception:
                outline = 1
            duration_days = 0
            if not summary and not milestone:
                try:
                    duration_days = max(1, int(round(_parse_duration_text(t.getDuration()))))
                except Exception:
                    duration_days = 0
            start_raw = str(t.getStart() or "")
            finish_raw = str(t.getFinish() or "")
            preds = []
            try:
                for pr in list(t.getPredecessors() or []):
                    pt = pr.getPredecessorTask()
                    if not pt:
                        continue
                    preds.append({
                        "id": f"task-{pt.getID()}",
                        "type": str(pr.getType() or "FS").upper(),
                        "lag": int(round(_parse_duration_text(pr.getLag()))),
                    })
            except Exception:
                pass
            raw_tasks.append({
                "uid": int(tid_raw), "id": f"task-{tid_raw}", "name": tname or f"Task {tid_raw}",
                "outline": outline, "summary": summary, "milestone": milestone, "manual": manual,
                "duration_days": duration_days, "start": start_raw[:10] if start_raw else "",
                "finish": finish_raw[:10] if finish_raw else "",
                "fixed_cost": 0.0, "notes": str(t.getNotes() or ""),
                "predecessors": preds, "assignments": assigns.get(str(tid_raw), []),
            })

        # Drop the outermost project summary row (ID 0 or a single root summary matching project name).
        if raw_tasks and (raw_tasks[0]["uid"] == 0 or raw_tasks[0]["outline"] == 0):
            raw_tasks = raw_tasks[1:]
        # Build hierarchy.
        tasks = []
        stack: list[tuple[int, str]] = []
        for rt in raw_tasks:
            level = rt["outline"]
            while stack and stack[-1][0] >= level:
                stack.pop()
            parent_id = stack[-1][1] if stack else ""
            task: dict[str, Any] = {
                "id": rt["id"], "uid": rt["uid"], "name": rt["name"],
                "outline_level": level, "parent_id": parent_id or None,
                "summary": rt["summary"], "milestone": rt["milestone"], "manual": rt["manual"],
                "duration_days": 0 if rt["summary"] else rt["duration_days"],
                "predecessors": rt["predecessors"], "fixed_cost": 0.0, "notes": rt["notes"],
                "assignments": rt["assignments"],
            }
            if rt["manual"] and rt["start"]:
                task["start"] = rt["start"]
            if rt["assignments"]:
                task["work_hours"] = round(sum(a["hours"] for a in rt["assignments"]), 2)
            tasks.append(task)
            stack.append((level, rt["id"]))
        if not start_date:
            starts = [t.get("start") for t in tasks if t.get("start")]
            start_date = min(starts) if starts else date.today().isoformat()
        return {
            "id": "imported-project-mpp",
            "name": name,
            "start_date": start_date,
            "deadline": finish_date,
            "budget": 0.0,
            "calendar": {"workdays": [0, 1, 2, 3, 4], "hours_per_day": 8.0, "holidays": []},
            "resources": resources,
            "tasks": tasks,
            "cost_items": [],
            "imported": {
                "format": "Microsoft Project MPP (MPXJ)", "source_name": source_name,
                "notes": "Imported as an editable Atlas copy with tasks, hierarchy, dates, dependencies and resource assignments where present in the file. MPP has no portable budget field; set a budget after import. Original file preserved.",
                "mpp_version": "MPXJ " + str(getattr(mpxj, "__version__", "") or ""),
            },
        }
    finally:
        try:
            os.unlink(tmp)
        except Exception:
            pass


def import_gantt_file(data: bytes, filename: str) -> dict[str, Any]:
    low = (filename or "").lower()
    if low.endswith(".mpp") or data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        return import_mpp(data, filename or "Imported.mpp")
    if low.endswith(".xml") or b"<Project" in data[:500]:
        return import_project_xml(data)
    raise ValueError("Unsupported project file. Import Microsoft Project .mpp or Microsoft Project XML (.xml).")
