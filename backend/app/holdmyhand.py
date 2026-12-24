"""HoldMyHand session store, deterministic feedback, sync, coaching and exports."""
from __future__ import annotations

import copy
import json
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

from . import ai, study_policy
from .db import get_setting, json_load, log_activity, now_iso, set_setting
from .gantt_engine import compute_project
from .hm_lessons import (
    U3_PAPER_ID, U3_REPORT_JAN22_ID, U3_REPORT_JUN22_ID, U3_SAMPLE_ID,
    U4_PAPER_ID, U4_REPORT_ID, U4_SCHEME_ID,
    catalog as base_catalog, get_lesson as build_lesson, variant_id_for,
)
from .pdf_export import export_gantt_pdf, export_holdmyhand_pdf
from .preferences import get_preferences
from .python_runner import grade_python, run_code


def _uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Catalog and lesson enrichment
# ---------------------------------------------------------------------------

def _file_exists(conn: sqlite3.Connection, file_id: str) -> dict[str, Any] | None:
    if not file_id:
        return None
    row = conn.execute("SELECT id, name, unit_id, doc_type, meta, stored_path, sha256 FROM files WHERE id=?", (file_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["meta"] = json_load(d.get("meta"), {}) or {}
    return d


_DOC_FALLBACKS = {
    U4_PAPER_ID: ["w84476a", "31771h-unit-4-jan-2026"],
    U4_SCHEME_ID: ["31771h-unit-4-rms-20260318"],
    U4_REPORT_ID: ["31771h-unit-4-pef-20260318"],
    U3_PAPER_ID: ["31770h-part-a-and-part-b-unit-3-jan-2023", "31770h"],
    "f_e632ca73ed2e440e": ["project_initiation_document.rtf"],
    "f_5377b439b00c4d70": ["project_checkpoint_report.rtf"],
    "f_f66b41438fb4431c": ["email.rtf"],
    U3_REPORT_JAN22_ID: ["unit3_examiner_report_jan2022.pdf"],
    U3_REPORT_JUN22_ID: ["unit3_examiner_report_june2022.pdf"],
    U3_SAMPLE_ID: ["unit-3-external-sample-marked-learner-work"],
}


def _resolve_doc(conn: sqlite3.Connection, doc: dict[str, Any]) -> dict[str, Any] | None:
    fid = doc.get("file_id") or ""
    if fid:
        row = _file_exists(conn, fid)
        if row:
            return row
        needles = _DOC_FALLBACKS.get(fid) or []
        for needle in needles:
            row = conn.execute(
                "SELECT id, name, unit_id, doc_type, meta, stored_path, sha256 FROM files WHERE lower(name) LIKE ? ORDER BY CASE WHEN unit_id='exams' THEN 0 ELSE 1 END, id LIMIT 1",
                (f"%{needle.lower()}%",),
            ).fetchone()
            if row:
                d = dict(row)
                d["meta"] = json_load(d.get("meta"), {}) or {}
                return d
    name = (doc.get("name") or "").strip()
    if name:
        row = conn.execute(
            "SELECT id, name, unit_id, doc_type, meta, stored_path, sha256 FROM files WHERE lower(name)=lower(?) ORDER BY id LIMIT 1",
            (name,),
        ).fetchone()
        if row:
            d = dict(row)
            d["meta"] = json_load(d.get("meta"), {}) or {}
            return d
    return None


def enrich_lesson(conn: sqlite3.Connection, lesson: dict[str, Any]) -> dict[str, Any]:
    lesson = copy.deepcopy(lesson)
    for doc in lesson.get("source_docs") or []:
        fid = doc.get("file_id") or ""
        if fid or doc.get("role") not in ("practice_booklet",):
            row = _resolve_doc(conn, doc)
            if row:
                resolved_id = row["id"]
                doc["resolved_file_id"] = resolved_id
                doc["available"] = True
                doc["library_url"] = f"/library?file={resolved_id}"
                doc["raw_url"] = f"/api/library/files/{resolved_id}/raw"
                doc["download_url"] = f"/api/library/files/{resolved_id}/download"
                doc["unit_id"] = row.get("unit_id")
                doc["sha256"] = row.get("sha256") or ""
                doc["stored_name"] = row.get("name")
                if resolved_id != fid:
                    doc["identity_note"] = "Matched by document identity/name in this profile (portable match)."
            else:
                doc["available"] = False
                doc["library_url"] = ""
                doc["raw_url"] = ""
                if fid:
                    doc["missing_note"] = "Original document not present in this profile. The reviewed offline lesson remains available; source PDF is unavailable."
        else:
            doc["available"] = doc.get("status") == "generated"
            doc["library_url"] = ""
            doc["raw_url"] = ""
    for doc in lesson.get("source_docs") or []:
        if doc.get("resolved_file_id"):
            doc["file_id"] = doc["resolved_file_id"]
            doc.pop("resolved_file_id", None)
    for act in lesson.get("activities") or []:
        if act.get("tool") == "python":
            py = (act.get("worked") or {}).get("python") or {}
            act["runnable"] = bool(py.get("code") and py.get("tests"))
    # Update manifest after resolution.
    lesson["download_manifest"] = {
        "lesson_id": lesson["id"],
        "lesson_version": lesson.get("lesson_version", ""),
        "files": [
            {"role": d.get("role"), "file_id": d.get("file_id", ""), "url": d.get("raw_url", ""), "name": d.get("name", ""), "available": bool(d.get("available"))}
            for d in lesson.get("source_docs") or [] if d.get("file_id") and d.get("available")
        ],
        "python": any(a.get("tool") == "python" and a.get("runnable") for a in lesson.get("activities") or []),
        "generated": lesson.get("source_kind") == "generated",
    }
    return lesson


def catalog(conn: sqlite3.Connection) -> dict[str, Any]:
    data = base_catalog()
    for item in data["lessons"]:
        if item.get("file_id"):
            row = _resolve_doc(conn, {"file_id": item["file_id"], "name": item.get("file_name", "")})
            item["source_available"] = bool(row)
            item["file_id"] = row["id"] if row else item["file_id"]
            item["file_name"] = row["name"] if row else item.get("file_name", "")
            item["library_url"] = f"/library?file={item['file_id']}" if row else ""
        else:
            item["source_available"] = True
    data["progress"] = list_progress(conn)["progress"]
    data["preferences"] = get_preferences(conn)["holdmyhand"]
    data["timer_defaults"] = get_preferences(conn)["exam_practice"]
    return data


def get_lesson(conn: sqlite3.Connection, lesson_id: str) -> dict[str, Any] | None:
    lesson = build_lesson(lesson_id)
    if not lesson:
        return None
    return enrich_lesson(conn, lesson)


# ---------------------------------------------------------------------------
# Timer configuration (optional, reminders only)
# ---------------------------------------------------------------------------

def compute_timer(conn: sqlite3.Connection, lesson: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    prefs = get_preferences(conn)["exam_practice"]
    override = body.get("timer_override") if isinstance(body.get("timer_override"), dict) else None
    cfg = {**prefs, **(override or {})}
    if not cfg.get("timer_enabled"):
        return {
            "enabled": False,
            "label": "Untimed — no deadline",
            "rule": "No timer, no reminders, no automatic submission. Work stays editable until you submit manually.",
        }
    mode = cfg.get("duration_mode") or "custom"
    part = str(body.get("part") or "").strip()
    duration = lesson.get("duration") or {}
    base_minutes: int | None = None
    source_label = ""
    if mode == "official":
        if lesson.get("source_kind") == "generated" or not duration.get("verified"):
            raise ValueError("This booklet has no verified official duration. Choose custom minutes instead.")
        parts = duration.get("parts") or []
        if lesson.get("unit_id") == "unit3":
            want = part or ("Part A" if body.get("activity_id", "").startswith("u3-a1") or body.get("activity_id", "").startswith("u3-a2") else "Part B" if body.get("activity_id") else "")
            if not want:
                raise ValueError("Choose Part A or Part B for this separately timed paper.")
            match = next((p for p in parts if p.get("part", "").lower() == want.lower() or p.get("part", "").lower().endswith(want.lower()[-1:])), None)
            if not match:
                raise ValueError("Select a valid part (Part A or Part B).")
            base_minutes = int(match["minutes"])
            source_label = f"{match.get('part')} · {match.get('label')}"
        else:
            base_minutes = int(duration.get("minutes") or 0)
            source_label = duration.get("label") or "Verified paper duration"
        if not base_minutes:
            raise ValueError("No verified official duration is available for this paper.")
    else:
        try:
            base_minutes = int(cfg.get("custom_minutes") or 0)
        except Exception:
            base_minutes = 0
        if base_minutes < 5 or base_minutes > 600:
            raise ValueError("Custom timer duration must be between 5 and 600 minutes.")
        source_label = f"Custom duration · {base_minutes} minutes"
    extra_pct = int(cfg.get("extra_time_percent") or 0)
    extra_minutes = int(round(base_minutes * extra_pct / 100))
    effective = base_minutes + extra_minutes
    formula = f"{base_minutes} min + {extra_pct}% extra time ({extra_minutes} min) = {effective} min"
    return {
        "enabled": True,
        "duration_mode": mode,
        "source_label": source_label,
        "base_minutes": base_minutes,
        "extra_time_percent": extra_pct,
        "extra_minutes": extra_minutes,
        "effective_minutes": effective,
        "formula": formula,
        "reminders": bool(cfg.get("reminders", True)),
        "sound": bool(cfg.get("sound", False)),
        "allow_pause": bool(cfg.get("allow_pause", True)),
        "hide_clock": bool(cfg.get("hide_clock", False)),
        "warnings": list(cfg.get("warnings") or [5, 1]),
        "started_at": None,
        "paused": False,
        "paused_at": None,
        "paused_seconds": 0,
        "elapsed_seconds": 0,
        "expired": False,
        "expired_reminder_shown": False,
        "rule": "Reminder only. At zero, work remains editable; Atlas never auto-submits, locks work or reveals answers.",
    }


# ---------------------------------------------------------------------------
# Session persistence
# ---------------------------------------------------------------------------

def _session_row(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    d = dict(row)
    for key in ("timer", "state", "result"):
        d[key] = json_load(d.get(key), {}) or {}
    return d


def _get_session_row(conn: sqlite3.Connection, session_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM hm_sessions WHERE id=?", (session_id,)).fetchone()
    if not row:
        raise KeyError("Session not found")
    return _session_row(row)  # type: ignore[return-value]


def create_session(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    lesson_id = str(body.get("lesson_id") or "").strip()
    lesson = get_lesson(conn, lesson_id)
    if not lesson:
        raise ValueError("Unknown lesson")
    mode = str(body.get("mode") or "watch")
    if mode not in ("watch", "guided", "exam"):
        raise ValueError("mode must be watch, guided or exam")
    scope = str(body.get("scope") or "full")
    if scope not in ("full", "focused"):
        raise ValueError("scope must be full or focused")
    activity_id = str(body.get("activity_id") or "").strip()
    activity_ids = [a["id"] for a in lesson["activities"]]
    if scope == "focused":
        if activity_id not in activity_ids:
            raise ValueError("Choose a valid activity for focused practice")
    elif activity_id and activity_id not in activity_ids:
        raise ValueError("Unknown activity")
    timer = compute_timer(conn, lesson, body)
    now = now_iso()
    sid = str(body.get("id") or _uid("hm"))
    device_id = str(body.get("device_id") or "")[:80]
    initial_answers = body.get("answers") if isinstance(body.get("answers"), dict) else {}
    state = {
        "answers": initial_answers,
        "annotations": body.get("annotations") if isinstance(body.get("annotations"), list) else [],
        "active_activity": activity_id or activity_ids[0],
        "step_index": 0,
        "hints_used": 0,
        "hint_level": 0,
        "run_evidence": [],
        "exports": [],
        "transfer_prompted": False,
        "source_pack": body.get("source_pack") if isinstance(body.get("source_pack"), dict) else None,
        "started_offline": bool(body.get("started_offline", False)),
    }
    parent_id = str(body.get("parent_session_id") or "")
    submission_id = str(body.get("submission_id") or _uid("sub"))
    conn.execute(
        """INSERT INTO hm_sessions(id, lesson_id, paper_id, unit_id, mode, scope, activity_id, scenario_id, paper_version, device_id, status, version, timer, state, result, created_at, updated_at, submitted_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            sid, lesson_id, lesson.get("file_id") or lesson.get("paper_code") or "", lesson.get("unit_id", "unit4"),
            mode, scope, activity_id, lesson.get("series", ""), lesson.get("lesson_version", ""), device_id,
            "in_progress", 1, json.dumps(timer, ensure_ascii=False), json.dumps(state, ensure_ascii=False),
            json.dumps({"submission_id": submission_id, **({"parent_session_id": parent_id} if parent_id else {})}, ensure_ascii=False),
            now, now, "",
        ),
    )
    return _get_session_row(conn, sid)


def get_session(conn: sqlite3.Connection, session_id: str) -> dict[str, Any]:
    return _get_session_row(conn, session_id)


def list_sessions(conn: sqlite3.Connection, lesson_id: str | None = None, limit: int = 40) -> list[dict[str, Any]]:
    if lesson_id:
        rows = conn.execute("SELECT * FROM hm_sessions WHERE lesson_id=? ORDER BY updated_at DESC, created_at DESC LIMIT ?", (lesson_id, limit)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM hm_sessions ORDER BY updated_at DESC, created_at DESC LIMIT ?", (limit,)).fetchall()
    return [_session_row(r) for r in rows]  # type: ignore[misc]


def _create_conflict(conn: sqlite3.Connection, existing: dict[str, Any], local_payload: dict[str, Any], device_id: str = "") -> dict[str, Any]:
    cid = _uid("conf")
    now = now_iso()
    conn.execute(
        "INSERT INTO hm_conflicts(id, session_id, device_id, base_version, local_payload, server_payload, created_at, resolved, resolution) VALUES(?,?,?,?,?,?,?,?,?)",
        (cid, existing["id"], device_id, int(local_payload.get("base_version") or 0), json.dumps(local_payload, ensure_ascii=False), json.dumps(existing, ensure_ascii=False), now, 0, ""),
    )
    return {
        "id": cid, "session_id": existing["id"], "device_id": device_id,
        "base_version": int(local_payload.get("base_version") or 0), "server_version": existing["version"],
        "local_payload": local_payload, "server_payload": existing, "created_at": now, "resolved": 0, "resolution": "",
    }


def update_session(conn: sqlite3.Connection, session_id: str, body: dict[str, Any]) -> dict[str, Any]:
    existing = _get_session_row(conn, session_id)
    if existing["status"] == "submitted" and not body.get("allow_correction"):
        raise PermissionError("This attempt has been submitted. Start a correction attempt to keep the original submission separate.")
    base_version = body.get("base_version")
    device_id = str(body.get("device_id") or existing.get("device_id") or "")[:80]
    if base_version is not None:
        try:
            bv = int(base_version)
        except Exception:
            bv = -1
        if bv != int(existing["version"]) and not body.get("force"):
            conflict = _create_conflict(conn, existing, body, device_id)
            return {"conflict": True, "conflict_id": conflict["id"], "server_session": existing, "conflict_record": conflict}
    state = copy.deepcopy(existing.get("state") or {})
    if isinstance(body.get("state"), dict):
        for k, v in body["state"].items():
            if k in ("answers", "source_pack") and isinstance(v, dict) and isinstance(state.get(k), dict):
                state[k] = {**state[k], **v}
            else:
                state[k] = v
    timer = copy.deepcopy(existing.get("timer") or {})
    if isinstance(body.get("timer"), dict):
        timer.update(body["timer"])
    now = now_iso()
    conn.execute(
        "UPDATE hm_sessions SET state=?, timer=?, device_id=?, activity_id=?, version=version+1, updated_at=? WHERE id=?",
        (json.dumps(state, ensure_ascii=False), json.dumps(timer, ensure_ascii=False), device_id,
         str(body.get("activity_id") or existing.get("activity_id") or ""), now, session_id),
    )
    updated = _get_session_row(conn, session_id)
    if body.get("allow_correction") and existing["status"] == "submitted":
        # Caller should create a new session; this branch just guards against accidental edits.
        return {"conflict": True, "server_session": existing, "message": "Start a new correction attempt."}
    return {"conflict": False, "session": updated}


def delete_session(conn: sqlite3.Connection, session_id: str) -> None:
    conn.execute("DELETE FROM hm_sessions WHERE id=?", (session_id,))


# ---------------------------------------------------------------------------
# Deterministic evaluation helpers
# ---------------------------------------------------------------------------

def _check(cid: str, label: str, status: str, detail: str = "", evidence: Any = None) -> dict[str, Any]:
    return {"id": cid, "label": label, "status": status, "detail": detail, "evidence": evidence}


def _has_any(text: str, words: list[str]) -> bool:
    low = text.lower()
    return any(w.lower() in low for w in words)


def _flow_nodes(answer: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    flow = answer.get("flowchart") if isinstance(answer, dict) else None
    if not isinstance(flow, dict):
        flow = answer if isinstance(answer, dict) and ("nodes" in answer or "edges" in answer) else {}
    nodes = [n for n in (flow.get("nodes") or []) if isinstance(n, dict) and n.get("id")]
    edges = [e for e in (flow.get("edges") or []) if isinstance(e, dict) and e.get("from") and e.get("to")]
    return nodes, edges


def _reachable(start_ids: list[str], edges: list[dict[str, Any]]) -> set[str]:
    adj: dict[str, list[str]] = {}
    for e in edges:
        adj.setdefault(str(e["from"]), []).append(str(e["to"]))
    seen = set(start_ids)
    stack = list(start_ids)
    while stack:
        cur = stack.pop()
        for nxt in adj.get(cur, []):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return seen


def _has_cycle(edges: list[dict[str, Any]]) -> bool:
    adj: dict[str, list[str]] = {}
    for e in edges:
        adj.setdefault(str(e["from"]), []).append(str(e["to"]))
    colour: dict[str, int] = {}

    def dfs(n: str) -> bool:
        colour[n] = 1
        for nxt in adj.get(n, []):
            if colour.get(nxt) == 1:
                return True
            if colour.get(nxt, 0) == 0 and dfs(nxt):
                return True
        colour[n] = 2
        return False

    return any(colour.get(n, 0) == 0 and dfs(n) for n in list(adj.keys()))


def _estimate_from_bands(activity: dict[str, Any], checks: list[dict[str, Any]], *, generated: bool) -> dict[str, Any]:
    if generated or not activity.get("mark_bands"):
        return {
            "available": False,
            "kind": "unassessed_against_official_bands",
            "label": "No official band estimate",
            "reason": "Generated practice booklet or no matched scheme — Atlas gives verified feedback only, not a mark estimate.",
        }
    scored = [c for c in checks if c["status"] in ("pass", "partial", "missing")]
    passed = sum(1 for c in scored if c["status"] == "pass")
    partial = sum(1 for c in scored if c["status"] == "partial")
    ratio = (passed + 0.5 * partial) / max(1, len(scored))
    # Find band containing the max mark from published descriptors; only for single-activity original U4.
    if activity["id"] == "u4-a4-program":
        program_ratio = sum(1 for c in scored if c["status"] == "pass") / max(1, len(scored))
        if program_ratio >= 0.95:
            est = {"min": 19, "max": 24, "band": "Program Band 4 (Atlas estimate)", "label": "19–24 / 24 (Atlas practice estimate)"}
        elif program_ratio >= 0.72:
            est = {"min": 13, "max": 18, "band": "Program Band 3 (Atlas estimate)", "label": "13–18 / 24 (Atlas practice estimate)"}
        elif program_ratio >= 0.45:
            est = {"min": 7, "max": 12, "band": "Program Band 2 (Atlas estimate)", "label": "7–12 / 24 (Atlas practice estimate)"}
        elif passed > 0:
            est = {"min": 1, "max": 6, "band": "Program Band 1 (Atlas estimate)", "label": "1–6 / 24 (Atlas practice estimate)"}
        else:
            est = {"min": 0, "max": 0, "band": "Band 0", "label": "0 / 24"}
        return {"available": True, "kind": "atlas_practice_estimate", "label": est["label"], "min": est["min"], "max": est["max"], "band": est["band"], "evidence_ratio": round(program_ratio, 2), "note": "Atlas practice estimate from deterministic checks against the published program descriptors; not an official mark or recorded grade."}
    bands = [b for b in activity["mark_bands"] if b["band"].startswith("Band ") and b["marks"] != "0"]
    if ratio >= 0.86:
        chosen = bands[-1]
    elif ratio >= 0.55:
        chosen = bands[-2] if len(bands) >= 2 else bands[0]
    elif ratio >= 0.25:
        chosen = bands[0]
    else:
        return {"available": True, "kind": "atlas_practice_estimate", "label": "0 (Atlas practice estimate)", "min": 0, "max": 0, "band": "Band 0", "evidence_ratio": round(ratio, 2), "note": "Atlas practice estimate; no marks recorded."}
    nums = re.findall(r"\d+", chosen["marks"])
    mn = int(nums[0]) if nums else 0
    mx = int(nums[-1]) if nums else mn
    return {
        "available": True, "kind": "atlas_practice_estimate",
        "label": f"{chosen['marks']} / {activity['marks']} (Atlas practice estimate)",
        "min": mn, "max": mx, "band": f"{chosen['band']} (Atlas estimate)",
        "evidence_ratio": round(ratio, 2),
        "note": "Atlas practice estimate from deterministic checks and the published band descriptors; it is not an official mark and never changes recorded grades.",
    }


def _evaluate_flowchart(lesson: dict[str, Any], activity: dict[str, Any], answer: dict[str, Any]) -> dict[str, Any]:
    nodes, edges = _flow_nodes(answer or {})
    facts = lesson["facts"]
    min_c, max_c = facts["min_chars"], facts["max_chars"]
    bad_low, bad_high = min_c - 1, max_c + 1
    checks: list[dict[str, Any]] = []
    if not nodes:
        checks.append(_check("has_start_end", "One START and one END oval", "missing", "No flowchart shapes yet."))
        for c in activity.get("checks") or []:
            if c.get("id") == "has_start_end":
                continue
            checks.append(_check(c["id"], c["label"], "missing", "No flowchart to check yet."))
        return {"checks": checks, "first_error": None, "estimate": _estimate_from_bands(activity, checks, generated=lesson["source_kind"] == "generated"), "worked_comparison": "Start with START, two name INPUTs, the count INPUT and a validation loop."}
    by_id = {str(n["id"]): n for n in nodes}
    label = {str(n["id"]): str(n.get("label") or "") for n in nodes}
    types = {str(n["id"]): str(n.get("type") or "").lower() for n in nodes}
    all_text = " ".join(label.values())
    starts = [i for i in by_id if types[i] in ("start", "terminator") and "start" in label[i].lower()]
    ends = [i for i in by_id if types[i] in ("end", "terminator") and "end" in label[i].lower()]
    if not starts:
        starts = [i for i in by_id if types[i] in ("start", "terminator")][:1]
    if not ends:
        ends = [i for i in by_id if types[i] in ("end", "terminator")][-1:]
    has_start_end = bool(starts and ends)
    if has_start_end:
        start_end_detail = "START and END found."
    elif starts and not ends:
        start_end_detail = "START found; add an END oval and link every path to it."
    elif ends and not starts:
        start_end_detail = "END found; add a START oval at the top."
    else:
        start_end_detail = "Add a START oval and an END oval."
    checks.append(_check("has_start_end", "One START and one END oval", "pass" if has_start_end else "missing", start_end_detail, {"nodes": starts + ends}))
    valid_types = {"start", "end", "input", "output", "process", "decision", "terminator"}
    bad_types = [i for i in by_id if types[i] not in valid_types]
    needed_types = {"input", "output", "process", "decision"}
    present = {types[i] for i in by_id}
    if bad_types:
        checks.append(_check("bcs_symbols", "Uses input/output, process, decision and terminator shapes correctly", "partial", f"Unknown shape type on: {', '.join(bad_types[:4])}.", {"nodes": bad_types}))
    elif needed_types <= present and has_start_end:
        checks.append(_check("bcs_symbols", "Uses input/output, process, decision and terminator shapes correctly", "pass", "All required BCS shape categories are present."))
    else:
        missing_types = sorted(needed_types - present)
        checks.append(_check("bcs_symbols", "Uses input/output, process, decision and terminator shapes correctly", "partial", f"Missing shape category: {', '.join(missing_types)}."))
    # Dead ends and reachability.
    out_edges: dict[str, list[dict[str, Any]]] = {}
    in_edges: dict[str, list[dict[str, Any]]] = {}
    for e in edges:
        out_edges.setdefault(str(e["from"]), []).append(e)
        in_edges.setdefault(str(e["to"]), []).append(e)
    dead = [i for i in by_id if i not in ends and not out_edges.get(i)]
    reachable = _reachable(starts, edges) if starts else set()
    unreachable = [i for i in by_id if i not in reachable and i not in starts]
    end_reach = set()
    if ends:
        rev_edges = [{"from": e["to"], "to": e["from"]} for e in edges]
        end_reach = _reachable(ends, rev_edges)
    no_end = [i for i in by_id if i not in end_reach and i not in ends]
    if not dead and not no_end and has_start_end:
        checks.append(_check("dead_ends", "Every path reaches END with no dead ends", "pass", "All shapes have outgoing links and can reach END."))
    else:
        msg = []
        if dead:
            msg.append(f"Dead end at: {', '.join(dead[:3])}")
        if no_end:
            msg.append(f"Cannot reach END from: {', '.join(no_end[:3])}")
        checks.append(_check("dead_ends", "Every path reaches END with no dead ends", "missing" if dead else "partial", "; ".join(msg), {"nodes": list(dict.fromkeys(dead + no_end))[:6]}))
    # Decision labels.
    decisions = [i for i in by_id if types[i] == "decision"]
    unlabeled = []
    for d in decisions:
        outs = out_edges.get(d, [])
        labels_ok = len(outs) == 2 and all(re.search(r"\b(yes|no|true|false|y|n)\b", str(e.get("label") or ""), re.I) for e in outs)
        if not labels_ok:
            unlabeled.append(d)
    if decisions and not unlabeled:
        checks.append(_check("labels", "Every decision has exactly two labelled exits (Yes/No)", "pass", f"{len(decisions)} decision(s) have two labelled exits."))
    elif not decisions:
        checks.append(_check("labels", "Every decision has exactly two labelled exits (Yes/No)", "missing", "No decision diamonds found."))
    else:
        checks.append(_check("labels", "Every decision has exactly two labelled exits (Yes/No)", "partial", f"Check exits/labels on: {', '.join(unlabeled[:3])}.", {"nodes": unlabeled}))
    # Count input node.
    count_nodes = [i for i in by_id if types[i] == "input" and _has_any(label[i], ["numchars", "number of char", "character count", "count", "characters", "length"])]
    first_nodes = [i for i in by_id if types[i] == "input" and _has_any(label[i], ["firstname", "first name", "lastname", "last name"])]
    # Whole-number check.
    whole_nodes = [i for i in by_id if _has_any(label[i], ["whole", "integer", "isnumber", "numeric", "number?", "valid number", "try", "valueerror", "is numeric", "digits"])]
    whole_ok = bool(whole_nodes)
    checks.append(_check("whole_number", "Rejects non-whole-number counts before range comparison", "pass" if whole_ok else "missing", "Whole-number validation found." if whole_ok else "Add a decision/step that rejects non-numeric or decimal counts without crashing.", {"nodes": whole_nodes}))
    # Inclusive range check.
    range_nodes = [i for i in by_id if str(min_c) in label[i] and str(max_c) in label[i]]
    inclusive = False
    strict_problem = False
    if range_nodes:
        txt = " ".join(label[i] for i in range_nodes)
        inclusive = bool(re.search(r"(>=|<=|≥|≤|between|from|inclusive|at least|at most|to)", txt, re.I))
        strict_problem = bool(re.search(rf"(?<![<>!=])>\s*{min_c}\b|<\s*{max_c}\b", txt) and not re.search(rf"(>=|<=|≥|≤)\s*{min_c}|{min_c}\s*(<=|≤)|(>=|<=|≥|≤)\s*{max_c}", txt))
    if range_nodes and inclusive and not strict_problem:
        checks.append(_check("inclusive_range", f"Range check includes {min_c} and {max_c} and rejects {bad_low}/{bad_high}", "pass", f"Range condition includes both {min_c} and {max_c} inclusively.", {"nodes": range_nodes}))
    elif range_nodes:
        checks.append(_check("inclusive_range", f"Range check includes {min_c} and {max_c} and rejects {bad_low}/{bad_high}", "partial", f"The range check mentions the limits but may use strict comparisons. {min_c} and {max_c} must both be accepted; {bad_low} and {bad_high} rejected.", {"nodes": range_nodes}))
    else:
        checks.append(_check("inclusive_range", f"Range check includes {min_c} and {max_c} and rejects {bad_low}/{bad_high}", "missing", f"No decision mentions both limits {min_c} and {max_c}.", {"nodes": count_nodes}))
    # Retry loop: from a range decision No exit reach a count input without START.
    retry_ok = False
    retry_nodes: list[str] = []
    for rn in range_nodes:
        for e in out_edges.get(rn, []):
            if re.search(r"\b(no|false|n)\b", str(e.get("label") or ""), re.I) or _has_any(label.get(str(e["to"]), ""), ["error", "invalid", "retry", "enter"]):
                if str(e["to"]) in count_nodes:
                    retry_ok = True
                seen = {str(e["to"])}
                stack = [str(e["to"])]
                while stack:
                    cur = stack.pop()
                    retry_nodes.append(cur)
                    for ne in out_edges.get(cur, []):
                        nxt = str(ne["to"])
                        if nxt in count_nodes and nxt not in starts:
                            retry_ok = True
                        if nxt not in seen and nxt not in starts:
                            seen.add(nxt)
                            stack.append(nxt)
    if retry_ok:
        checks.append(_check("retry_loop", "Invalid count returns to INPUT numChars with a useful error message", "pass", "The invalid route loops back to the count input.", {"nodes": list(dict.fromkeys(retry_nodes))[:5]}))
    else:
        checks.append(_check("retry_loop", "Invalid count returns to INPUT numChars with a useful error message", "missing", "The invalid count route does not return to the count input (or it loops to START).", {"nodes": count_nodes}))
    # Generation/display/timing/comparison/outputs.
    gen_nodes = [i for i in by_id if _has_any(label[i], ["random", "generate", "target ="]) and _has_any(label[i], ["character", "char", "target", "random", "string"])]
    checks.append(_check("generation", "Generates random characters", "pass" if gen_nodes else "missing", "Random generation found." if gen_nodes else "Add a process to generate the random characters.", {"nodes": gen_nodes}))
    display_nodes = [i for i in by_id if types[i] == "output" and _has_any(label[i], ["target", "characters", "group", "display", "show"]) and not _has_any(label[i], ["error", "invalid", "enter "])]
    checks.append(_check("display", "Displays the generated target", "pass" if display_nodes else "missing", "Target display found." if display_nodes else "Add an OUTPUT that displays the generated target.", {"nodes": display_nodes}))
    timer_start = [i for i in by_id if _has_any(label[i], ["starttime", "start time", "start timer", "timer start", "current_time", "perf_counter", "time.time"])]
    timer_stop = [i for i in by_id if _has_any(label[i], ["stoptime", "stop time", "stop timer", "timer stop", "elapsed", "endtime", "end time"])]
    if timer_start and timer_stop:
        checks.append(_check("timer", "Timing starts after displaying the target and stops after the attempt", "pass", "Start and stop/elapsed steps found.", {"nodes": timer_start + timer_stop}))
    elif timer_start or timer_stop:
        checks.append(_check("timer", "Timing starts after displaying the target and stops after the attempt", "partial", "Only one timing step found. Add both start and stop/elapsed.", {"nodes": timer_start + timer_stop}))
    else:
        checks.append(_check("timer", "Timing starts after displaying the target and stops after the attempt", "missing", "Add timing around the typing attempt.", {"nodes": []}))
    cmp_nodes = [i for i in by_id if _has_any(label[i], ["compare", "match", "correct", "attempt[", "position", "target["])]
    has_loop = _has_cycle(edges)
    if cmp_nodes and has_loop:
        checks.append(_check("comparison", "Compares corresponding positions and accumulates matches", "pass", "Comparison/counter and loop found.", {"nodes": cmp_nodes}))
    elif cmp_nodes:
        checks.append(_check("comparison", "Compares corresponding positions and accumulates matches", "partial", "Comparison found but no loop back to repeat across positions.", {"nodes": cmp_nodes}))
    else:
        checks.append(_check("comparison", "Compares corresponding positions and accumulates matches", "missing", "Add a loop comparing attempt[position] with target[position] and incrementing correct.", {"nodes": []}))
    out_texts = [label[i] for i in by_id if types[i] in ("output", "process") and _has_any(label[i], ["output", "display", "print"])]
    combined_out = " ".join(out_texts)
    out_hits = sum(1 for group in (["name", "full name", "fullname", "firstname"], ["time", "elapsed", "seconds"], ["correct", "accuracy", "match"]) if _has_any(combined_out, group))
    if out_hits >= 3:
        checks.append(_check("outputs", "Outputs full name, elapsed time and correct count before END", "pass", "All three required outputs found."))
    elif out_hits:
        checks.append(_check("outputs", "Outputs full name, elapsed time and correct count before END", "partial", f"Only {out_hits} of 3 required outputs found."))
    else:
        checks.append(_check("outputs", "Outputs full name, elapsed time and correct count before END", "missing", "Add outputs for full name, elapsed time and correct count."))
    first_error = next((c for c in checks if c["status"] in ("missing", "partial")), None)
    return {
        "checks": checks,
        "first_error": {"id": first_error["id"], "label": first_error["label"], "detail": first_error["detail"], "evidence": first_error.get("evidence")} if first_error else None,
        "estimate": _estimate_from_bands(activity, checks, generated=lesson["source_kind"] == "generated"),
        "worked_comparison": "Compare with the reviewed chart: START → names → count → whole-number + inclusive range checks with retry loop → generate/display → timer start → attempt → timer stop → loop comparing positions → outputs → END.",
    }


def _evaluate_pseudocode(lesson: dict[str, Any], activity: dict[str, Any], answer: dict[str, Any]) -> dict[str, Any]:
    raw = answer.get("pseudocode") if isinstance(answer, dict) else answer
    if isinstance(raw, list):
        lines = [str(x.get("text") if isinstance(x, dict) else x) for x in raw]
    else:
        lines = str(raw or "").splitlines()
    text = "\n".join(lines)
    low = text.lower()
    facts = lesson["facts"]
    min_c, max_c = facts["min_chars"], facts["max_chars"]
    checks: list[dict[str, Any]] = []
    if not text.strip():
        for c in activity.get("checks") or []:
            checks.append(_check(c["id"], c["label"], "missing", "No pseudocode yet."))
        return {"checks": checks, "first_error": {"id": "empty", "label": "Write pseudocode", "detail": "The editor is empty."}, "estimate": _estimate_from_bands(activity, checks, generated=lesson["source_kind"] == "generated"), "worked_comparison": "Use the worked pseudocode as a model, then write your own using standard keywords."}
    # Validation loop
    has_loop = bool(re.search(r"\b(repeat|while|do)\b", low))
    count_in_loop = bool(re.search(r"\b(input|read|enter|get)\b[^\n]*(numchars|count|character|number)", low))
    validates = _has_any(text, ["whole", "integer", "isnumber", "isnumeric", "try", "valueerror", "not number", "is a number", "validnumber"])
    if has_loop and count_in_loop and validates:
        checks.append(_check("validation_loop", f"Count validation repeats until a whole number from {min_c} to {max_c} is entered", "pass", "Validation loop asks for the count again and handles non-whole numbers."))
    elif has_loop and validates:
        checks.append(_check("validation_loop", f"Count validation repeats until a whole number from {min_c} to {max_c} is entered", "partial", "A validation loop exists, but INPUT numChars must be inside the loop so the user can enter a new count."))
    else:
        checks.append(_check("validation_loop", f"Count validation repeats until a whole number from {min_c} to {max_c} is entered", "missing", "Add a loop that reads the count again and validates a whole number."))
    # Inclusive bounds
    mentions_limits = str(min_c) in text and str(max_c) in text
    inclusive = bool(re.search(rf"(>=|<=|≥|≤)\s*{min_c}|{min_c}\s*(<=|≤)|(>=|<=|≥|≤)\s*{max_c}|between\s+{min_c}\s+and\s+{max_c}", low)) or (f"{min_c}" in low and f"{max_c}" in low and "between" in low)
    strict = bool(re.search(rf"(?<![<>!=])>\s*{min_c}\b|<\s*{max_c}\b", low))
    if mentions_limits and inclusive and not strict:
        checks.append(_check("inclusive_bounds", f"Uses inclusive bounds {min_c}–{max_c}", "pass", "Both endpoints are included."))
    elif mentions_limits:
        checks.append(_check("inclusive_bounds", f"Uses inclusive bounds {min_c}–{max_c}", "partial", f"Check the comparison: {min_c} and {max_c} must be accepted, {min_c - 1} and {max_c + 1} rejected."))
    else:
        checks.append(_check("inclusive_bounds", f"Uses inclusive bounds {min_c}–{max_c}", "missing", f"Both limits {min_c} and {max_c} must appear in the condition."))
    # Indentation
    indented = sum(1 for ln in lines if ln[:1] in (" ", "\t") and ln.strip())
    if indented >= 3:
        checks.append(_check("indentation", "Blocks are consistently indented", "pass", f"{indented} indented lines show hierarchy."))
    elif indented > 0:
        checks.append(_check("indentation", "Blocks are consistently indented", "partial", "Some indentation exists; indent every line inside loops/IF blocks."))
    else:
        checks.append(_check("indentation", "Blocks are consistently indented", "missing", "Indent lines inside loops and IF blocks."))
    # Generation/display/timing/comparison/outputs
    gen_ok = bool(re.search(r"(generate|random|create).*(character|char|string|target)|random.*choice", low))
    checks.append(_check("generation", "Generates and displays exactly numChars random characters", "pass" if gen_ok and "output" in low and "target" in low else "partial" if gen_ok else "missing", "Generation and display found." if gen_ok and "output" in low else "Generate the target and OUTPUT it before timing."))
    timer_start_pos = low.find("starttime")
    if timer_start_pos < 0:
        timer_start_pos = low.find("start_time")
    attempt_pos = max(low.find("input attempt"), low.find("input typed"), low.find("input usertype"), low.find("input entry"))
    stop_pos = max(low.find("stoptime"), low.find("stop_time"), low.find("endtime"), low.find("end_time"))
    elapsed_ok = bool(re.search(r"(elapsed|time_taken|timetaken)\s*(=|←|<-)\s*(stoptime|stop_time|endtime|end_time)\s*[-−]\s*(starttime|start_time)", low)) or bool(re.search(r"(stoptime|stop_time|endtime|end_time)\s*[-−]\s*(starttime|start_time)", low))
    reversed_sub = bool(re.search(r"(starttime|start_time)\s*[-−]\s*(stoptime|stop_time|endtime|end_time)", low))
    if timer_start_pos >= 0 and stop_pos >= 0 and elapsed_ok and not reversed_sub and (attempt_pos < 0 or (timer_start_pos < attempt_pos < stop_pos)):
        checks.append(_check("timing", "Starts timing after display and stops after input; elapsed = stop − start", "pass", "Timer brackets the typing input and subtracts start from stop."))
    elif reversed_sub:
        checks.append(_check("timing", "Starts timing after display and stops after input; elapsed = stop − start", "partial", "Subtraction is reversed. Use stopTime − startTime."))
    elif timer_start_pos >= 0 or stop_pos >= 0:
        checks.append(_check("timing", "Starts timing after display and stops after input; elapsed = stop − start", "partial", "Show both clock readings around the input and subtract start from stop."))
    else:
        checks.append(_check("timing", "Starts timing after display and stops after input; elapsed = stop − start", "missing", "Add start and stop clock steps around INPUT attempt."))
    compare_ok = bool(re.search(r"(attempt|user|typed)\s*\[[^\]]+\]\s*=\s*(target|random|generated)\s*\[", low)) or bool(re.search(r"(target|random|generated)\s*\[[^\]]+\]\s*=\s*(attempt|user|typed)\s*\[", low)) or "zip(target" in low or "zip(generated" in low
    increments_correct = bool(re.search(r"correct\s*(=|←)\s*correct\s*\+\s*1|correct\s*\+\+", low))
    increments_position = bool(re.search(r"(position|index|i)\s*(=|←)\s*(position|index|i)\s*\+\s*1|position\s*\+\+", low)) or "for position" in low or "for i" in low
    if compare_ok and increments_correct and increments_position:
        checks.append(_check("comparison", "Compares corresponding positions, counts matches and terminates", "pass", "Position comparison, match counter and loop advance are present."))
    elif compare_ok and increments_correct:
        checks.append(_check("comparison", "Compares corresponding positions, counts matches and terminates", "partial", "Comparison and counter found; ensure the position advances every pass so the loop terminates."))
    elif compare_ok:
        checks.append(_check("comparison", "Compares corresponding positions, counts matches and terminates", "partial", "Position comparison found; add a match counter that increments only on equality."))
    else:
        checks.append(_check("comparison", "Compares corresponding positions, counts matches and terminates", "missing", "Compare attempt[position] with target[position] inside a loop and count matches."))
    out_name = bool(re.search(r"(output|print|display).*(firstname|first_name|full name|fullname|first name)", low))
    out_time = bool(re.search(r"(output|print|display).*(elapsed|time)", low))
    out_correct = bool(re.search(r"(output|print|display).*(correct|accuracy)", low))
    if out_name and out_time and out_correct:
        checks.append(_check("outputs", "Outputs full name, elapsed time with units and correct count", "pass", "All three required outputs present."))
    elif out_name or out_time or out_correct:
        checks.append(_check("outputs", "Outputs full name, elapsed time with units and correct count", "partial", "Add the missing output(s): full name, elapsed time with units, correct count."))
    else:
        checks.append(_check("outputs", "Outputs full name, elapsed time with units and correct count", "missing", "Add outputs for full name, elapsed time and correct count."))
    first_error = next((c for c in checks if c["status"] in ("missing", "partial")), None)
    return {
        "checks": checks,
        "first_error": {"id": first_error["id"], "label": first_error["label"], "detail": first_error["detail"]} if first_error else None,
        "estimate": _estimate_from_bands(activity, checks, generated=lesson["source_kind"] == "generated"),
        "worked_comparison": "The worked solution uses REPEAT … UNTIL for validation and a WHILE loop for position-by-position comparison; equivalent loops are accepted.",
    }


def _evaluate_testplan(lesson: dict[str, Any], activity: dict[str, Any], answer: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    rows = []
    if isinstance(answer, dict):
        rows = [r for r in (answer.get("rows") or []) if isinstance(r, dict)]
    elif isinstance(answer, list):
        rows = [r for r in answer if isinstance(r, dict)]
    facts = lesson["facts"]
    min_c, max_c = facts["min_chars"], facts["max_chars"]
    checks: list[dict[str, Any]] = []
    if not rows:
        for c in activity.get("checks") or []:
            checks.append(_check(c["id"], c["label"], "missing", "No test rows yet."))
        return {"checks": checks, "first_error": {"id": "empty", "label": "Add test rows", "detail": "The test plan is empty."}, "estimate": _estimate_from_bands(activity, checks, generated=lesson["source_kind"] == "generated"), "worked_comparison": "Start with a normal test, a partly incorrect accuracy test and boundary tests around the limits."}
    def row_text(r: dict[str, Any]) -> str:
        return " ".join(str(r.get(k) or "") for k in ("purpose", "data", "expected", "actual", "comments", "type", "test_type")).lower()
    types = [str(r.get("type") or r.get("test_type") or "").lower() for r in rows]
    normal = sum(1 for r in rows if "normal" in row_text(r) or "normal" in str(r.get("type", "")).lower())
    abnormal = sum(1 for r in rows if "abnormal" in row_text(r) or "abnormal" in str(r.get("type", "")).lower() or _has_any(row_text(r), ["abc", "non-numeric", "decimal", "blank", "invalid", "digit"]))
    extreme = sum(1 for r in rows if "extreme" in row_text(r) or "boundary" in row_text(r) or _has_any(row_text(r), ["minimum", "maximum", "boundary", str(min_c - 1), str(max_c + 1)]))
    coverage_ok = len(rows) >= 6 and normal >= 1 and abnormal >= 2 and extreme >= 2
    if coverage_ok:
        checks.append(_check("coverage", "Includes normal, abnormal and extreme data", "pass", f"{len(rows)} rows: {normal} normal, {abnormal} abnormal, {extreme} extreme."))
    elif len(rows) >= 4 and (normal + abnormal + extreme) >= 3:
        checks.append(_check("coverage", "Includes normal, abnormal and extreme data", "partial", f"Add more coverage: {len(rows)} rows so far; include normal, abnormal and extreme cases."))
    else:
        checks.append(_check("coverage", "Includes normal, abnormal and extreme data", "missing", "Add a thorough range of normal, abnormal and extreme tests."))
    all_data = " ".join(str(r.get("data") or "") for r in rows)
    boundary_hits = [str(v) for v in (min_c - 1, min_c, max_c, max_c + 1) if re.search(rf"(?<!\d){v}(?!\d)", all_data)]
    if len(boundary_hits) >= 4:
        checks.append(_check("boundaries", f"Covers {min_c - 1}, {min_c}, {max_c} and {max_c + 1}", "pass", f"Boundary values found: {', '.join(boundary_hits)}."))
    elif len(boundary_hits) >= 2:
        checks.append(_check("boundaries", f"Covers {min_c - 1}, {min_c}, {max_c} and {max_c + 1}", "partial", f"Found {', '.join(boundary_hits)}; include all four boundary values."))
    else:
        checks.append(_check("boundaries", f"Covers {min_c - 1}, {min_c}, {max_c} and {max_c + 1}", "missing", f"Test {min_c - 1} (reject), {min_c} (accept), {max_c} (accept) and {max_c + 1} (reject)."))
    generic = []
    specific = 0
    for r in rows:
        exp = str(r.get("expected") or "").strip()
        if len(exp) < 12 or re.fullmatch(r"(works?|pass(es)?|ok|correct|as expected)[.! ]*", exp, re.I):
            generic.append(r.get("number") or r.get("id") or "row")
        else:
            specific += 1
    if specific >= max(1, len(rows) - 1):
        checks.append(_check("specific_expected", "Expected results are specific (names, count, time with units), not generic 'works'", "pass", f"{specific} of {len(rows)} expected results are specific."))
    elif specific:
        checks.append(_check("specific_expected", "Expected results are specific (names, count, time with units), not generic 'works'", "partial", f"Make expected results specific in rows: {', '.join(str(x) for x in generic[:5])}."))
    else:
        checks.append(_check("specific_expected", "Expected results are specific (names, count, time with units), not generic 'works'", "missing", "State the exact expected name, correct count and elapsed time shown in seconds."))
    invalid_hits = _has_any(all_data, ["abc", "text", "non-numeric", "non numeric", "letters"]) and _has_any(all_data, ["5.5", "decimal", "float", "blank", "digit", "123", "invalid name"])
    if invalid_hits:
        checks.append(_check("invalid_types", "Tests non-numeric and decimal counts and invalid names", "pass", "Invalid types/names covered."))
    elif _has_any(all_data, ["abc", "text", "non-numeric", "decimal", "blank", "123"]):
        checks.append(_check("invalid_types", "Tests non-numeric and decimal counts and invalid names", "partial", "Add both non-numeric/decimal counts and invalid names."))
    else:
        checks.append(_check("invalid_types", "Tests non-numeric and decimal counts and invalid names", "missing", "Add abnormal tests such as abc, 5.5, blank name and digits in a name."))
    all_rows_text = " ".join(row_text(r) for r in rows)
    accuracy_ok = _has_any(all_rows_text, ["incorrect", "wrong", "mismatch", "typo", "shorter"]) and _has_any(all_rows_text, ["all correct", "correctly", "fully correct", "all characters"])
    if accuracy_ok:
        checks.append(_check("accuracy", "Tests both all-correct and partly-incorrect position-by-position accuracy", "pass", "Both all-correct and partly-incorrect accuracy cases found."))
    elif _has_any(all_rows_text, ["correct", "match", "accuracy"]):
        checks.append(_check("accuracy", "Tests both all-correct and partly-incorrect position-by-position accuracy", "partial", "Add both an all-correct case and a partly incorrect case (e.g. ABCDE vs ABXDY = 3)."))
    else:
        checks.append(_check("accuracy", "Tests both all-correct and partly-incorrect position-by-position accuracy", "missing", "Add accuracy tests with a fixed target and attempt."))
    actual_filled = [r for r in rows if str(r.get("actual") or "").strip()]
    evidence = state.get("run_evidence") or []
    if actual_filled and not evidence:
        checks.append(_check("evidence_integrity", "Actual results only come from real runs; no invented evidence", "partial", "Actual results are filled in but no saved sandbox run is attached. Run the program and attach genuine output; never invent evidence."))
    else:
        checks.append(_check("evidence_integrity", "Actual results only come from real runs; no invented evidence", "pass", "Expected and actual results are separate; no fabricated evidence detected." if not actual_filled or evidence else "Expected results are ready for real runs."))
    first_error = next((c for c in checks if c["status"] in ("missing", "partial")), None)
    return {
        "checks": checks,
        "first_error": {"id": first_error["id"], "label": first_error["label"], "detail": first_error["detail"]} if first_error else None,
        "estimate": _estimate_from_bands(activity, checks, generated=lesson["source_kind"] == "generated"),
        "worked_comparison": "The worked plan includes 12 rows with normal, abnormal and extreme data and specific expected results. Actual Result must come from real runs.",
    }


def _evaluate_python(lesson: dict[str, Any], activity: dict[str, Any], answer: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    code = ""
    if isinstance(answer, dict):
        code = str(answer.get("code") or answer.get("python") or "")
    elif isinstance(answer, str):
        code = answer
    if not code:
        code = str(state.get("python_code") or "")
    py = (activity.get("worked") or {}).get("python") or {}
    scenario = {"tests": py.get("tests") or [], "static_checks": py.get("static_checks") or []}
    checks: list[dict[str, Any]] = []
    test_results: list[dict[str, Any]] = []
    run_details: list[dict[str, Any]] = []
    if code.strip() and scenario["tests"]:
        res = grade_python(scenario, code)
        test_results = res.get("test_results") or []
        for tr in test_results:
            checks.append(_check(f"test:{tr['name']}", f"Run: {tr['name']}", "pass" if tr["passed"] else "missing", "Passed in the sandbox." if tr["passed"] else " ".join(tr.get("problems") or [])[:240]))
        for c in res.get("checks") or []:
            if c["id"].startswith("static:"):
                checks.append(_check(c["id"].replace("static:", "static_"), c["label"], "pass" if c["status"] == "pass" else "missing", c.get("detail") or ""))
    else:
        for c in activity.get("checks") or []:
            checks.append(_check(c["id"], c["label"], "missing", "No code yet."))
    raw_evidence = state.get("run_evidence") or []
    evidence = [e for e in raw_evidence if _is_genuine_run_evidence(e)]
    typing_problem = _typing_evidence_problem(lesson, raw_evidence)
    if typing_problem:
        checks.append(_check("evidence", "Genuine sandbox runs saved as evidence", "partial", typing_problem))
    elif evidence:
        checks.append(_check("evidence", "Genuine sandbox runs saved as evidence", "pass", f"{len(evidence)} real run(s) saved."))
    else:
        checks.append(_check("evidence", "Genuine sandbox runs saved as evidence", "partial", "Run the program in the sandbox and save real output as testing evidence."))
    first_error = next((c for c in checks if c["status"] in ("missing", "partial")), None)
    estimate = _estimate_from_bands(activity, checks, generated=lesson["source_kind"] == "generated")
    return {
        "checks": checks,
        "test_results": test_results,
        "first_error": {"id": first_error["id"], "label": first_error["label"], "detail": first_error["detail"]} if first_error else None,
        "estimate": estimate,
        "worked_comparison": "Compare your code with the reviewed Python solution in the worked panel. The tests use deterministic random/time patches; your saved sandbox runs are the only evidence of actual execution.",
    }


def _leaf_text(v: Any) -> str:
    """Extract only learner-written values (never field names/keys) for deterministic checks."""
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    if isinstance(v, (int, float, bool)):
        return str(v)
    if isinstance(v, list):
        return " ".join(_leaf_text(x) for x in v)
    if isinstance(v, dict):
        return " ".join(_leaf_text(x) for x in v.values())
    return str(v)


def _evaluate_writing(lesson: dict[str, Any], activity: dict[str, Any], answer: Any, state: dict[str, Any], tool: str) -> dict[str, Any]:
    if isinstance(answer, dict):
        data = answer
        text = _leaf_text(answer)
    else:
        data = {}
        text = str(answer or "")
    low = text.lower()
    checks: list[dict[str, Any]] = []
    facts = lesson["facts"]
    issues = facts.get("part_b_issues") or {}
    if not text.strip():
        for c in activity.get("checks") or []:
            checks.append(_check(c["id"], c["label"], "missing", "Nothing written yet."))
        return {"checks": checks, "first_error": {"id": "empty", "label": "Start writing", "detail": "Use the worked structure and write your own answer."}, "estimate": _estimate_from_bands(activity, checks, generated=lesson["source_kind"] == "generated"), "worked_comparison": "See the worked example and the step-by-step guidance."}
    if tool == "evaluation":
        req_ok = len(re.findall(r"\b(requirement|brief|scenario|meets?|validat|output|timer|accuracy|generate)\b", low)) >= 3
        quality_ok = len(re.findall(r"\b(efficien|performance|readab|maintain|robust|complexity|o\(|function|helper|test|memory|speed)\b", low)) >= 2
        conv_ok = len(re.findall(r"\b(naming|convention|snake_case|camelcase|comment|docstring|constant|indent|pep 8|style)\b", low)) >= 2
        changes_ok = len(re.findall(r"\b(changed?|fix(ed)?|debug|test(ed)?|retest|during development|initial|originally|error|bug)\b", low)) >= 3
        limits_ok = len(re.findall(r"\b(limitation|improv|next time|could be|would extend|drawback|weakness|not yet|missing)\b", low)) >= 1
        supported = len(re.findall(r"\b(for example|for instance|evidence|observed|test \d+|shows?|because|therefore|output|result)\b", low)) >= 2
        for cid, label, ok, partial_ok, detail in [
            ("requirements", "Evaluates each requirement with evidence and judgement", req_ok, len(re.findall(r"\b(requirement|brief|scenario|meets?)\b", low)) >= 1, "Cover requirements with specific evidence, not just a feature list."),
            ("quality", "Judges quality/performance with technical vocabulary", quality_ok, len(re.findall(r"\b(quality|performance|good|works)\b", low)) >= 1, "Use technical vocabulary to judge efficiency, robustness and readability."),
            ("conventions", "Justifies coding convention choices", conv_ok, len(re.findall(r"\b(naming|comment|style|indent)\b", low)) >= 1, "Name a convention and justify why it helps maintainability."),
            ("changes", "Justifies real changes made during development with retest evidence", changes_ok, len(re.findall(r"\b(change|fix|test|bug|error)\b", low)) >= 1, "Explain a real change, its cause and the retest."),
            ("limitations", "Identifies a genuine limitation and improvement", limits_ok, False, "State a real limitation and what you would change next."),
            ("evidence_integrity", "Claims are supported by real evidence or clearly labelled illustration", supported, True, "Support each judgement with a code line or real run result; label illustrations."),
        ]:
            checks.append(_check(cid, label, "pass" if ok else ("partial" if partial_ok else "missing"), "Evidence found." if ok else detail))
    elif tool == "pid":
        sections = data.get("sections") if isinstance(data.get("sections"), dict) else data
        def sec_text(*keys: str) -> str:
            parts = []
            for k in keys:
                v = sections.get(k) if isinstance(sections, dict) else None
                if v:
                    parts.append(_leaf_text(v))
            return " ".join(parts)
        obj_txt = sec_text("objectives", "smart_objectives")
        obj_ok = len(re.findall(r"\b\d+\b", obj_txt)) >= 2 and _has_any(obj_txt, ["2023", "jan", "feb", "mar", "week", "day", "month", "date", "deadline"]) and _has_any(obj_txt, ["%", "budget", "within", "complete", "reduce", "install", "deploy"])
        business = sec_text("business_case", "business")
        biz_ok = len(business) > 30 and _has_any(business, ["40%", "utility", "safer", "sustainability", "efficiency", "greener"])
        scope_txt = sec_text("scope", "aims", "in_scope")
        scope_ok = len(scope_txt) > 40 and _has_any(scope_txt, ["server", "network", "app", "sensor", "camera", "hub", "lighting", "waste", "traffic", "co2"])
        cons_txt = sec_text("assumptions", "constraints", "assumptions_constraints")
        cons_ok = len(cons_txt) > 40 and _has_any(cons_txt, ["90,000", "£90", "27 march", "9 january", "8 hour", "five days", "fault"])
        risk_txt = sec_text("risks", "risk_management")
        risk_ok = len(risk_txt) > 40 and _has_any(risk_txt, ["cabling", "absence", "security", "fault", "delivery", "engineer"]) and _has_any(risk_txt, ["contingency", "mitigat", "reassign", "cross-train", "rollback", "recover"])
        stake_txt = sec_text("stakeholders", "communication", "communication_plan")
        stake_ok = len(stake_txt) > 30 and _has_any(stake_txt, ["imran", "sponsor", "team", "subcontractor", "weekly", "meeting", "email"])
        deliv_txt = sec_text("deliverables")
        deliv_ok = len(deliv_txt) > 25 and _has_any(deliv_txt, ["server", "network", "app", "hub", "camera", "lighting", "sensor", "bin"])
        quality_txt = sec_text("quality", "quality_management", "team_structure", "management")
        quality_ok = len(quality_txt) > 20 and _has_any(quality_txt, ["test", "review", "acceptance", "gate", "sign-off", "check"])
        for cid, label, ok, partial_ok, detail in [
            ("business_case", "Keeps the pre-populated business case intact", biz_ok, len(business) > 10, "Preserve the seven benefit bullets from the template (40% utility saving, safer communities, etc.)."),
            ("objectives", "Includes SMART objectives with measure, date and relevance", obj_ok, len(obj_txt) > 25, "Add a measurable target, a number/percentage and a date; avoid generic 'reduce costs'."),
            ("scope", "Scope matches the smart-town brief and states boundaries", scope_ok, len(scope_txt) > 20, "Name the server, network, app, sensors/cameras, hub and monitoring functions."),
            ("constraints", "Constraints and assumptions are specific and sourced", cons_ok, len(cons_txt) > 20, "Use the paper's £90,000 budget, 9 Jan start, 27 Mar deadline, 5×8-hour week and fault assumptions."),
            ("risks", "Risks are scenario-specific, scored consistently and have actionable contingencies", risk_ok, len(risk_txt) > 20, "Include specific risks (cabling, engineer absence, security, faults) with probability/impact and contingency."),
            ("stakeholders", "Stakeholders, communication plan, deliverables and team structure are complete", stake_ok and deliv_ok, stake_ok or deliv_ok, "Include Imran Hussain, the team, subcontractors and users; add communication frequency/type/purpose and deliverables."),
            ("quality", "Quality management and control are addressed", quality_ok, len(quality_txt) > 8, "Add quality gates, owners and acceptance evidence."),
        ]:
            checks.append(_check(cid, label, "pass" if ok else ("partial" if partial_ok else "missing"), "Evidence found." if ok else detail))
    elif tool == "checkpoint":
        issues_src = data.get("issues_log") or data.get("issues") or data.get("issues_section")
        issues_txt = _leaf_text(issues_src) if issues_src else text
        low_issues = issues_txt.lower()
        completed_src = data.get("products") or data.get("completed_work") or data.get("summary")
        completed_txt = _leaf_text(completed_src) if completed_src else text
        quality_src = data.get("quality") or data.get("quality_section")
        quality_txt = _leaf_text(quality_src) if quality_src else text
        lessons_src = data.get("lessons") or data.get("lessons_learned")
        lessons_txt = _leaf_text(lessons_src) if lessons_src else text
        checks.append(_check("completed_work", "Summarises work completed by the project team", "pass" if _has_any(completed_txt, ["server", "network", "app", "hub", "test", "installed", "completed"]) and len(completed_txt) > 40 else "partial" if len(completed_txt) > 15 else "missing", "Summary of completed products found." if len(completed_txt) > 40 else "Summarise completed work packages."))
        issue_hits = sum(1 for terms in (["cabling", "four", str(issues["cabling_delay_days"])], ["absence", "ill", "kia", "senior software"], ["security", "shutdown", "shut down", "scripts", str(issues["security_delay_days"])]) if _has_any(low_issues, terms))
        checks.append(_check("issues", "Issues log includes cabling delay, Senior Software Engineer absence and post-go-live security incident", "pass" if issue_hits >= 3 else "partial" if issue_hits else "missing", "All three Part B issues logged." if issue_hits >= 3 else f"Only {issue_hits} of 3 Part B issues found in the issues log."))
        roles_ok = _has_any(low_issues, ["kia", "senior software"]) and not bool(re.search(r"senior software[^.]{0,60}(server|network engineer)", low_issues)) and not ("sophia" in low_issues and "absent" in low_issues and "kia" not in low_issues)
        checks.append(_check("roles", "Distinguishes Senior Software Engineer (Kia Hails) from Senior Network Engineer (Sophia Hurrell)", "pass" if roles_ok else "partial" if _has_any(low_issues, ["senior software", "kia"]) else "missing", "Roles distinguished." if roles_ok else "Name Kia Hails (Senior Software Engineer, absent) separately from Sophia Hurrell (Senior Network Engineer)."))
        overlap_ok = _has_any(low_issues + " " + text, ["overlap", "not simply add", "cannot add", "dependencies", "calendar", "different tasks"])
        checks.append(_check("overlap", "Recognises delays may overlap and should not simply be added", "pass" if overlap_ok else "partial" if _has_any(low_issues, ["delay", "week", "day"]) else "missing", "Overlap/dependency considered." if overlap_ok else "Explain that the delays affect different work and may overlap; do not simply add 4 + absence + 8 days."))
        q_ok = _has_any(quality_txt, ["test", "regression", "tolerance", "quality", "sign-off", "variance"])
        checks.append(_check("quality", "Reports quality/tolerance status and completed testing", "pass" if q_ok else "partial" if "quality" in text.lower() else "missing", "Quality/tolerance status found." if q_ok else "Add quality activities, testing/regression status and time/cost tolerance."))
        l_ok = _has_any(lessons_txt, ["future", "next project", "cross-train", "cross train", "early", "security", "document", "transfer", "lesson"]) and len(lessons_txt) > 60
        checks.append(_check("lessons", "Lessons are transferable (cause → impact → future practice), not an evaluation", "pass" if l_ok else "partial" if "lesson" in text.lower() else "missing", "Transferable lessons found." if l_ok else "Write cause → impact → what future projects should do differently; do not write an evaluation."))
        invented = bool(re.search(r"\b(completed on|finished on|new finish date is|final cost is)\b", text, re.I)) and not _has_any(text, ["assumption", "assumed", "estimate", "illustrative", "forecast", "plan"])
        checks.append(_check("no_invented", "No invented completion date or completion evidence", "partial" if invented else "pass", "Label modelled dates as assumptions; Part B does not give enough progress data for a precise new finish date." if invented else "No invented completion date detected."))
    elif tool == "email":
        body_txt = _fmt(data.get("body") or data.get("text") or data.get("email") or "") + " " + text
        low_body = body_txt.lower()
        recipient_ok = _has_any(low_body, ["imran hussain", "imran"]) and _has_any(low_body, ["subject", "dear", "smart town", "phase 1"])
        checks.append(_check("recipient", "Addressed to Imran Hussain from the project manager with a clear subject", "pass" if recipient_ok else "partial" if "imran" in low_body else "missing", "Audience and subject/purpose present." if recipient_ok else "Address Imran Hussain and include a clear subject/opening."))
        cost_ok = _has_any(low_body, ["final cost", "forecast", "budget"]) and _has_any(low_body, ["over", "under", "variance", "£", "90,000", "95,000", "92,000"])
        checks.append(_check("cost", "States final cost, budget and justified variance", "pass" if cost_ok else "partial" if "cost" in low_body else "missing", "Cost position found." if cost_ok else "State final cost, allocated budget and the over/underspend with causes."))
        criteria_ok = _has_any(low_body, ["success criteria", "40%", "utility", "efficiency", "environment", "safer", "sustainability"]) and _has_any(low_body, ["evidence", "measured", "reported", "baseline", "performance", "not yet"])
        checks.append(_check("criteria", "Evaluates performance against success criteria with evidence", "pass" if criteria_ok else "partial" if "40%" in low_body or "criteria" in low_body else "missing", "Success criteria evaluated with evidence/limitations." if criteria_ok else "Evaluate each criterion with paper-supported evidence; do not claim the 40% saving is proven."))
        lifecycle_ok = sum(1 for w in ("initiation", "planning", "execution", "monitoring", "closure", "lifecycle") if w in low_body) >= 3
        checks.append(_check("lifecycle", "Evaluates project management across the lifecycle stages", "pass" if lifecycle_ok else "partial" if "lifecycle" in low_body else "missing", "Lifecycle stages evaluated." if lifecycle_ok else "Evaluate initiation, planning, execution, monitoring/control and closure."))
        lessons_ok = _has_any(low_body, ["lessons learned", "lesson"]) and _has_any(low_body, ["future", "next phase", "recommend", "cross-train", "security", "delivery"]) and _has_any(low_body, ["success", "went well", "worked well", "achieved"])
        checks.append(_check("lessons", "Summarises transferable lessons including successes and issues", "pass" if lessons_ok else "partial" if "lesson" in low_body else "missing", "Lessons include successes and issues." if lessons_ok else "Include both successes and issues, with transferable actions."))
        unmeasured_claim = bool(re.search(r"(achieved|proven|met)\s+(a\s+)?(verified\s+)?40%", low_body)) or bool(re.search(r"40%.{0,30}(saving).{0,30}(was achieved|is proven|has been met)", low_body))
        checks.append(_check("evidence", "Does not claim unmeasured benefits are proven", "partial" if unmeasured_claim else "pass", "The paper does not provide a measured 40% saving; mark it as requiring baseline measurement." if unmeasured_claim else "No unsupported benefit claim detected."))
        rec_ok = _has_any(low_body, ["recommend", "next step", "approve", "we will", "propose"]) and len(body_txt) > 120
        checks.append(_check("recommendations", "Gives clear, justified next steps", "pass" if rec_ok else "partial", "Recommendations found." if rec_ok else "End with clear, justified next steps for the sponsor."))
    else:
        for c in activity.get("checks") or []:
            checks.append(_check(c["id"], c["label"], "partial" if len(text.strip()) > 20 else "missing", "Writing recorded; compare against the worked structure."))
    first_error = next((c for c in checks if c["status"] in ("missing", "partial")), None)
    return {
        "checks": checks,
        "first_error": {"id": first_error["id"], "label": first_error["label"], "detail": first_error["detail"]} if first_error else None,
        "estimate": _estimate_from_bands(activity, checks, generated=lesson["source_kind"] == "generated"),
        "worked_comparison": "Compare your writing against the worked answer section by section. Writing feedback is a checklist; where a check cannot judge validity, the result stays unassessed and no mark is invented.",
    }


def _fmt(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    if isinstance(v, (int, float, bool)):
        return str(v)
    if isinstance(v, list):
        return " ".join(_fmt(x) for x in v)
    if isinstance(v, dict):
        return " ".join(f"{k} {_fmt(x)}" for k, x in v.items())
    return str(v)


def _evaluate_gantt(lesson: dict[str, Any], activity: dict[str, Any], answer: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    project = None
    if isinstance(answer, dict):
        project = answer.get("project") or (answer if "tasks" in answer else None)
    if not project:
        project = state.get("gantt_project")
    checks: list[dict[str, Any]] = []
    computed = None
    if not isinstance(project, dict) or not project.get("tasks"):
        for c in activity.get("checks") or []:
            checks.append(_check(c["id"], c["label"], "missing", "No Gantt project yet."))
        return {"checks": checks, "first_error": {"id": "empty", "label": "Open the Gantt workspace", "detail": "Load the baseline project and assign resources."}, "estimate": _estimate_from_bands(activity, checks, generated=lesson["source_kind"] == "generated"), "worked_comparison": "Use the worked baseline: effort hours × hourly rate gives labour; equipment is separate."}
    try:
        computed = compute_project(project)
    except Exception as exc:
        checks.append(_check("valid", "Project schedule can be calculated", "missing", f"Could not calculate schedule: {exc}"))
        return {"checks": checks, "first_error": {"id": "valid", "label": "Fix schedule inputs", "detail": str(exc)}, "estimate": _estimate_from_bands(activity, checks, generated=lesson["source_kind"] == "generated"), "worked_comparison": ""}
    facts = lesson["facts"]
    anchor = facts.get("anchor_task") or {}
    a_tid = anchor.get("task_id", "t3")
    a_name = anchor.get("task_name", "Install and configure server")
    a_rid = anchor.get("resource_id", "r-snw")
    a_rname = anchor.get("resource_name", "Sophia Hurrell")
    a_role = anchor.get("role", "Senior Network Engineer")
    milestone_id = anchor.get("milestone_task_id", "t17")
    equipment_name = anchor.get("equipment_name", "Server")
    server = facts["server_task"]
    want_hours = float(server.get("hours") or 80)
    want_days = int(server.get("working_days") or 10)
    rate_fact = float(facts.get("senior_network_rate") or 35)
    is_smart_town = not anchor
    task_label = "Server task" if is_smart_town else a_name
    tasks = computed["tasks"]
    server_task = next((t for t in tasks if t["id"] == a_tid), None)
    if server_task:
        rate = next((r["rate_per_hour"] for r in computed["resources"] if r["id"] == a_rid), 0)
        server_ok = (abs(float(server_task.get("work_hours") or 0) - want_hours) < 0.1 and server_task.get("duration_days") == want_days
                     and any(a["resource_id"] == a_rid for a in server_task.get("assignments") or []) and abs(float(rate) - rate_fact) < 0.01)
        checks.append(_check("server_task", f"{task_label}: {want_hours:g} hours, {want_days} working days, assigned to {a_role} at £{rate_fact:g}/hour", "pass" if server_ok else "partial",
                             "Task reconciled." if server_ok else f"{a_name} currently has {server_task.get('work_hours')} h, {server_task.get('duration_days')} days, resources {[a['resource_id'] for a in server_task.get('assignments') or []]}."))
    else:
        checks.append(_check("server_task", f"{task_label}: {want_hours:g} hours, {want_days} working days, assigned to {a_role} at £{rate_fact:g}/hour", "missing", f"Add the task {a_name}."))
    equipment_lines = computed.get("cost_items") or []
    if is_smart_town:
        anchor_items = [c for c in equipment_lines if equipment_name.lower() in str(c.get("name", "")).lower()]
    else:
        anchor_items = [c for c in equipment_lines if str(c.get("task_id") or "") == a_tid]
    anchor_equipment = round(sum(float(c.get("amount") or 0) for c in anchor_items), 2)
    want_equipment = float(server.get("equipment") or anchor_equipment)
    labour = computed["summary"]["labour_cost"]
    total = computed["summary"]["total_cost"]
    equipment_total = computed["summary"]["equipment_cost"]
    all_equipment_sum = round(sum(float(c.get("amount") or 0) for c in equipment_lines), 2)
    cost_ok = (abs(total - (labour + equipment_total)) < 0.05 and abs(equipment_total - all_equipment_sum) < 0.05
               and abs(anchor_equipment - want_equipment) < 0.05 and len(anchor_items) >= 1)
    checks.append(_check("costs", f"Labour uses hours × rate; {equipment_name.lower()} equipment counted once separately", "pass" if cost_ok else "partial", f"Labour £{labour:,.2f} + equipment £{equipment_total:,.2f} = £{total:,.2f}; anchor equipment lines: {len(anchor_items)} (£{anchor_equipment:,.2f}, expected £{want_equipment:,.2f})."))
    cal = project.get("calendar") or {}
    workdays = set(cal.get("workdays") if cal.get("workdays") is not None else [0, 1, 2, 3, 4])
    cal_ok = workdays == {0, 1, 2, 3, 4} and abs(float(cal.get("hours_per_day") or 8) - 8) < 0.01
    checks.append(_check("calendar", "Uses Mon–Fri 8-hour working calendar and excludes weekends from labour", "pass" if cal_ok else "partial", "Mon–Fri 8h calendar." if cal_ok else "Set workdays to Monday–Friday and hours/day to 8."))
    go_live = next((t for t in tasks if t["id"] == milestone_id), None) or next((t for t in tasks if t.get("milestone") or "go-live" in t["name"].lower() or "closure" in t["name"].lower()), None)
    preds_ok = False
    if go_live:
        pred_ids = {p["id"] for p in go_live.get("predecessors") or []}
        by_tid = {t["id"]: t for t in tasks}
        preds_ok = bool(pred_ids) and any(any(w in by_tid[pid]["name"].lower() for w in ("train", "regress", "test", "handover")) for pid in pred_ids if pid in by_tid)
    checks.append(_check("dependencies", "Has genuine dependencies including testing/regression before go-live", "pass" if preds_ok else "partial", "Go-live depends on testing/regression/handover." if preds_ok else "Link go-live after testing, repair, regression and handover."))
    unassigned = [t["name"] for t in tasks if not t.get("summary") and not t.get("milestone") and not t.get("assignments")]
    checks.append(_check("resources", "Every work package has a named resource; resource list reconciles with assignments", "pass" if not unassigned else "partial", "Every task has a named resource." if not unassigned else f"Unassigned: {', '.join(unassigned[:3])}."))
    summary = computed["summary"]
    status_ok = bool(computed.get("deadline")) and ("budget" in project or True)
    checks.append(_check("budget_deadline", "Shows budget variance and deadline status honestly", "pass" if status_ok and summary["over_budget"] == (summary["variance"] < 0) else "partial", f"Forecast £{summary['total_cost']:,.2f} vs budget £{summary['budget']:,.2f} (variance £{summary['variance']:,.2f}); finish {summary['finish_date']} vs deadline {computed.get('deadline') or '—'}."))
    exports = set(state.get("exports") or [])
    exported = {k for k in ("gantt", "resources", "cost") if k in exports}
    checks.append(_check("three_outputs", "Exports separate Gantt, resource list and cost plan PDFs", "pass" if len(exported) == 3 else "partial" if exported else "missing", f"Exported: {', '.join(sorted(exported)) or 'none yet'}. Use the three print/PDF outputs."))
    first_error = next((c for c in checks if c["status"] in ("missing", "partial")), None)
    return {
        "checks": checks,
        "computed_summary": summary,
        "warnings": computed.get("warnings") or [],
        "first_error": {"id": first_error["id"], "label": first_error["label"], "detail": first_error["detail"]} if first_error else None,
        "estimate": _estimate_from_bands(activity, checks, generated=lesson["source_kind"] == "generated"),
        "worked_comparison": "Compare your Gantt, resource list and cost plan with the worked baseline. Reconcile each task, owner, rate and total; show any budget overrun or late finish explicitly.",
    }


def _is_genuine_run_evidence(entry: Any) -> bool:
    """Genuine observed execution only: never an illustration, simulation or prefilled batch."""
    if not isinstance(entry, dict):
        return False
    if entry.get("simulated") is True or entry.get("illustrative") is True or entry.get("prefilled") is True or entry.get("batch_prefilled") is True:
        return False
    if str(entry.get("source") or "").lower() in ("illustrative", "simulated", "demo", "fixture"):
        return False
    if not (str(entry.get("stdout") or "").strip() or str(entry.get("output") or "").strip()):
        return False
    return True


def _typing_evidence_problem(lesson: dict[str, Any], evidence: list[Any]) -> str:
    """A prefilled batch producing 0.00 seconds cannot count as typing-speed evidence."""
    if lesson.get("family_id") != "u4-typing":
        return ""
    for ev in evidence:
        if not isinstance(ev, dict):
            continue
        claims_speed = bool(ev.get("typing_speed")) or bool(ev.get("timed_attempt")) or ev.get("source") == "interactive"
        if ev.get("prefilled") or ev.get("batch_prefilled") or ev.get("source") == "batch":
            if claims_speed or "0.00 seconds" in str(ev.get("stdout") or ""):
                if not any(isinstance(x, dict) and x.get("source") == "interactive" and x.get("observed") is True and int(x.get("input_requests") or 0) > 0 for x in evidence):
                    return "A prefilled batch run cannot count as typing-speed evidence. Run the program interactively and type the answer after the target is shown."
    return ""


def evaluate_activity(lesson: dict[str, Any], activity: dict[str, Any], state: dict[str, Any], mode: str) -> dict[str, Any]:
    answers = state.get("answers") if isinstance(state.get("answers"), dict) else {}
    answer = answers.get(activity["id"])
    if answer is None:
        answer = state.get(activity["id"])
    tool = activity.get("tool")
    grading = activity.get("grading") if isinstance(activity.get("grading"), dict) else {}
    gkind = grading.get("kind")
    if gkind in ("flowchart", "pseudocode", "testplan", "writing"):
        from . import hm_rubric
        def _estimate(checks: list[dict[str, Any]]) -> dict[str, Any]:
            return _estimate_from_bands(activity, checks, generated=lesson["source_kind"] == "generated")
        if gkind == "flowchart":
            ev = hm_rubric.evaluate_flowchart_rubric(lesson, activity, answer or {}, _estimate)
        elif gkind == "pseudocode":
            ev = hm_rubric.evaluate_pseudocode_rubric(lesson, activity, answer or {}, _estimate)
        elif gkind == "testplan":
            ev = hm_rubric.evaluate_testplan_rubric(lesson, activity, answer or {}, state, _estimate)
        else:
            ev = hm_rubric.evaluate_writing_rubric(lesson, activity, answer, state, _estimate)
    elif tool == "flowchart":
        ev = _evaluate_flowchart(lesson, activity, answer or {})
    elif tool == "pseudocode":
        ev = _evaluate_pseudocode(lesson, activity, answer or {})
    elif tool == "testplan":
        ev = _evaluate_testplan(lesson, activity, answer or {}, state)
    elif tool == "python":
        ev = _evaluate_python(lesson, activity, answer or {}, state)
    elif tool == "gantt":
        ev = _evaluate_gantt(lesson, activity, answer or {}, state)
    else:
        ev = _evaluate_writing(lesson, activity, answer, state, str(tool or "writing"))
    checks = ev.get("checks") or []
    passed = sum(1 for c in checks if c["status"] == "pass")
    partial = sum(1 for c in checks if c["status"] == "partial")
    missing = sum(1 for c in checks if c["status"] == "missing")
    ev.update({
        "activity_id": activity["id"],
        "title": activity["title"],
        "marks_available": activity["marks"],
        "mode": mode,
        "passed": passed, "partial": partial, "missing": missing, "total_checks": len(checks),
        "status": "complete" if checks and missing == 0 and partial == 0 else "needs_work" if checks else "empty",
        "official_marks": {
            "max": activity["marks"], "awarded": None,
            "note": "Atlas does not award or record official marks. This activity is worth " + str(activity["marks"]) + " marks on the paper.",
        },
        "assessment_note": activity.get("assessment_note") or "",
        "examiner_evidence": activity.get("examiner_evidence") or [],
        "mark_bands": activity.get("mark_bands") or [],
        "worked_comparison": ev.get("worked_comparison") or "",
        "next_steps": [c["detail"] for c in checks if c["status"] in ("missing", "partial")][:5],
        "feedback_kind": "atlas_practice_feedback",
        "fabricated_official_marks": False,
    })
    if mode == "watch":
        ev["estimate"] = {**(ev.get("estimate") or {}), "available": False, "label": "Watch mode — no estimate", "reason": "Watching a demonstration never creates an attempt or estimate."}
    return ev


def evaluate_submission(lesson: dict[str, Any], state: dict[str, Any], mode: str, scope: str, activity_id: str) -> dict[str, Any]:
    if scope == "focused":
        acts = [a for a in lesson["activities"] if a["id"] == activity_id]
    else:
        acts = lesson["activities"]
    results = [evaluate_activity(lesson, act, state, mode) for act in acts]
    total_checks = sum(r["total_checks"] for r in results)
    passed = sum(r["passed"] for r in results)
    partial = sum(r["partial"] for r in results)
    missing = sum(r["missing"] for r in results)
    estimates = []
    for r in results:
        est = r.get("estimate") or {}
        if est.get("available"):
            estimates.append({"activity_id": r["activity_id"], "title": r["title"], "min": est.get("min"), "max": est.get("max"), "label": est.get("label"), "band": est.get("band")})
    overall_estimate: dict[str, Any] = {
        "available": False, "kind": "not_an_official_mark",
        "note": "No overall official mark or grade is produced. Activity estimates are Atlas practice feedback only.",
    }
    if estimates and lesson.get("source_kind") == "original" and lesson.get("unit_id") == "unit4":
        overall_estimate = {
            "available": True, "kind": "atlas_practice_estimate_range",
            "min": sum(int(e["min"] or 0) for e in estimates),
            "max": sum(int(e["max"] or 0) for e in estimates),
            "label": f"Atlas practice estimate range {sum(int(e['min'] or 0) for e in estimates)}–{sum(int(e['max'] or 0) for e in estimates)} / {sum(a['marks'] for a in acts)}",
            "note": "Sum of activity-level Atlas practice estimates from deterministic checks against published descriptors. Not an official mark, not recorded in Grades and not a prediction.",
            "activities": estimates,
        }
    elif lesson.get("unit_id") == "unit3":
        overall_estimate = {
            "available": False, "kind": "unassessed_no_matched_scheme",
            "note": "No matched January 2023 mark scheme is available. Verified checklist feedback is shown; no mark or band estimate is invented.",
        }
    all_checks = [c for r in results for c in r.get("checks") or []]
    critical_fail = [c for c in all_checks if c["status"] in ("missing", "partial")]
    return {
        "kind": "atlas_practice_feedback",
        "mode": mode,
        "scope": scope,
        "activity_id": activity_id if scope == "focused" else "",
        "lesson_id": lesson["id"],
        "lesson_version": lesson.get("lesson_version", ""),
        "generated_at": now_iso(),
        "activities": results,
        "summary": {
            "activities": len(results),
            "checks_total": total_checks,
            "passed": passed, "partial": partial, "missing": missing,
            "complete": total_checks > 0 and missing == 0 and partial == 0,
            "headline": "All reviewed checks passed." if total_checks and missing == 0 and partial == 0 else f"{passed}/{total_checks} checks passed" + (f", {partial} partial" if partial else "") + (f", {missing} to fix" if missing else "") + ".",
        },
        "overall_estimate": overall_estimate,
        "official_marks": {"awarded": None, "recorded_grade_changed": False, "note": "Atlas never changes recorded grades or official marks from HoldMyHand practice."},
        "evidence_boundary": "Feedback compares your saved work with reviewed lesson checks. Free-form writing checks are structural checklists, not a substitute for examiner judgement. No examiner feedback, official marks or test results are fabricated.",
    }


# ---------------------------------------------------------------------------
# Submit, progress, annotations
# ---------------------------------------------------------------------------

def _upsert_progress(conn: sqlite3.Connection, lesson_id: str, activity_id: str, *, viewed: bool = False, attempted: bool = False, helped: bool = False, independent: bool = False, best: float | None = None) -> None:
    now = now_iso()
    key = f"{lesson_id}::{activity_id}"
    existing = conn.execute("SELECT * FROM hm_progress WHERE lesson_id=? AND activity_id=?", (lesson_id, activity_id)).fetchone()
    if existing:
        conn.execute(
            """UPDATE hm_progress SET viewed=?, attempted=?, solved_with_help=?, independently_demonstrated=?,
               attempts=attempts+?, best_estimate=COALESCE(?, best_estimate), updated_at=? WHERE lesson_id=? AND activity_id=?""",
            (
                max(int(existing["viewed"]), 1 if viewed else 0),
                max(int(existing["attempted"]), 1 if attempted else 0),
                max(int(existing["solved_with_help"]), 1 if helped else 0),
                max(int(existing["independently_demonstrated"]), 1 if independent else 0),
                1 if attempted else 0,
                best, now, lesson_id, activity_id,
            ),
        )
    else:
        conn.execute(
            """INSERT INTO hm_progress(id, lesson_id, activity_id, viewed, attempted, solved_with_help, independently_demonstrated, attempts, best_estimate, updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (key, lesson_id, activity_id, 1 if viewed else 0, 1 if attempted else 0, 1 if helped else 0, 1 if independent else 0, 1 if attempted else 0, best, now),
        )


def mark_viewed(conn: sqlite3.Connection, lesson_id: str, activity_id: str = "") -> None:
    lesson = get_lesson(conn, lesson_id)
    if not lesson:
        return
    ids = [activity_id] if activity_id else [a["id"] for a in lesson["activities"]]
    for aid in ids:
        if any(a["id"] == aid for a in lesson["activities"]):
            _upsert_progress(conn, lesson_id, aid, viewed=True)


def submit_session(conn: sqlite3.Connection, session_id: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    body = body or {}
    session = _get_session_row(conn, session_id)
    lesson = get_lesson(conn, session["lesson_id"])
    if not lesson:
        raise ValueError("Lesson no longer available")
    if session["status"] == "submitted":
        return {"recorded": False, "duplicate": True, "session": session, "result": session.get("result") or {}}
    if session["mode"] == "watch":
        # Watching never records an assessed attempt, mark, streak or independent mastery.
        result = {
            "kind": "watch_completion", "mode": "watch", "recorded": False,
            "summary": {"headline": "Watch session completed. No attempt, mark, streak or mastery was recorded."},
            "note": "Watching a demonstration is assisted learning. Use Guided or Exam mode for assessed practice.",
        }
        now = now_iso()
        conn.execute("UPDATE hm_sessions SET status='completed', result=?, version=version+1, updated_at=? WHERE id=?", (json.dumps(result, ensure_ascii=False), now, session_id))
        for act in lesson["activities"]:
            _upsert_progress(conn, lesson["id"], act["id"], viewed=True)
        updated = _get_session_row(conn, session_id)
        return {"recorded": False, "mode": "watch", "session": updated, "result": result, "progress": get_progress_for(conn, lesson["id"])}
    state = copy.deepcopy(session.get("state") or {})
    if isinstance(body.get("state"), dict):
        for k, v in body["state"].items():
            if k in ("answers", "source_pack") and isinstance(v, dict) and isinstance(state.get(k), dict):
                state[k] = {**state[k], **v}
            else:
                state[k] = v
    timer = copy.deepcopy(session.get("timer") or {})
    if isinstance(body.get("timer"), dict):
        timer.update(body["timer"])
    result = evaluate_submission(lesson, state, session["mode"], session["scope"], session["activity_id"])
    submission_id = str(body.get("submission_id") or (session.get("result") or {}).get("submission_id") or _uid("sub"))
    result["submission_id"] = submission_id
    hints_used = int(state.get("hints_used") or 0)
    assisted = session["mode"] == "guided" or hints_used > 0
    independent_pass = session["mode"] == "exam" and hints_used == 0 and bool(result["summary"]["complete"])
    # Independent mastery is per activity/scope and requires an Exam attempt with no help.
    targets = [a["id"] for a in lesson["activities"] if session["scope"] == "full" or a["id"] == session["activity_id"]]
    for aid in targets:
        act_res = next((r for r in result["activities"] if r["activity_id"] == aid), None)
        act_complete = bool(act_res and act_res["status"] == "complete")
        indep = independent_pass and act_complete
        _upsert_progress(
            conn, lesson["id"], aid, viewed=True, attempted=True,
            helped=assisted or not indep,
            independent=indep,
            best=float(act_res["passed"]) if act_res else None,
        )
    result["mastery"] = {
        "independent": independent_pass,
        "assisted": assisted,
        "label": "Independently demonstrated" if independent_pass else ("Solved with help" if assisted else "Attempted — not yet independent"),
        "note": "Independent mastery is awarded only for an Exam attempt that passes every reviewed check without hints. Guided work is recorded as assisted.",
        "transfer_required": assisted or not independent_pass,
        "transfer_lesson_id": variant_id_for(lesson["unit_id"], (int(lesson.get("variant_seed") or 0) % 4) + 1 if lesson.get("source_kind") == "original" else (int(lesson.get("variant_seed") or 1) % 4) + 1),
    }
    now = now_iso()
    conn.execute(
        "UPDATE hm_sessions SET status='submitted', state=?, timer=?, result=?, submitted_at=?, version=version+1, updated_at=? WHERE id=?",
        (json.dumps(state, ensure_ascii=False), json.dumps(timer, ensure_ascii=False), json.dumps(result, ensure_ascii=False), now, now, session_id),
    )
    log_activity(conn, "holdmyhand_submit", f"{lesson['id']} · {session['mode']} · {session['scope']}", lesson["unit_id"])
    updated = _get_session_row(conn, session_id)
    return {"recorded": True, "duplicate": False, "session": updated, "result": result, "progress": get_progress_for(conn, lesson["id"])}


def get_progress_for(conn: sqlite3.Connection, lesson_id: str | None = None) -> dict[str, Any]:
    if lesson_id:
        rows = conn.execute("SELECT * FROM hm_progress WHERE lesson_id=? ORDER BY activity_id", (lesson_id,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM hm_progress ORDER BY lesson_id, activity_id").fetchall()
    items = []
    for r in rows:
        d = dict(r)
        d["viewed"] = bool(d["viewed"])
        d["attempted"] = bool(d["attempted"])
        d["solved_with_help"] = bool(d["solved_with_help"])
        d["independently_demonstrated"] = bool(d["independently_demonstrated"])
        items.append(d)
    return {"progress": items, "lesson_id": lesson_id or ""}


def list_progress(conn: sqlite3.Connection) -> dict[str, Any]:
    return get_progress_for(conn)


# ---------------------------------------------------------------------------
# Annotations
# ---------------------------------------------------------------------------

def list_annotations(conn: sqlite3.Connection, session_id: str) -> list[dict[str, Any]]:
    session = _get_session_row(conn, session_id)
    return list((session.get("state") or {}).get("annotations") or [])


def save_annotations(conn: sqlite3.Connection, session_id: str, annotations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    session = _get_session_row(conn, session_id)
    if session["status"] == "submitted":
        raise PermissionError("Submitted attempt annotations are preserved separately; start a correction attempt to edit.")
    state = copy.deepcopy(session.get("state") or {})
    clean = []
    for idx, ann in enumerate(annotations or []):
        if not isinstance(ann, dict):
            continue
        raw_rects = ann.get("rects") if isinstance(ann.get("rects"), list) else []
        rects = [
            {k: float(r[k]) for k in ("x", "y", "w", "h")}
            for r in raw_rects[:400]
            if isinstance(r, dict) and all(isinstance(r.get(k), (int, float)) for k in ("x", "y", "w", "h"))
        ]
        raw_anchor = ann.get("anchor") if isinstance(ann.get("anchor"), dict) else None
        anchor = None
        if raw_anchor and str(raw_anchor.get("quote") or "").strip():
            try:
                anchor_page = int(raw_anchor.get("page") or ann.get("page") or 1)
            except Exception:
                anchor_page = int(ann.get("page") or 1)
            anchor = {
                "quote": str(raw_anchor.get("quote") or "")[:1000],
                "prefix": str(raw_anchor.get("prefix") or "")[:200],
                "suffix": str(raw_anchor.get("suffix") or "")[:200],
                "page": anchor_page,
            }
        raw_points = ann.get("points") if isinstance(ann.get("points"), list) else None
        item = {
            "id": str(ann.get("id") or _uid("ann")),
            "page": int(ann.get("page") or 1),
            "kind": str(ann.get("kind") or "highlight"),
            "rect": ann.get("rect") if isinstance(ann.get("rect"), dict) else {},
            "rects": rects,
            "anchor": anchor,
            "requirement_ids": [str(x)[:80] for x in (ann.get("requirement_ids") or []) if isinstance(x, (str, int))][:20],
            "activity_ids": [str(x)[:80] for x in (ann.get("activity_ids") or []) if isinstance(x, (str, int))][:20],
            "text": str(ann.get("text") or "")[:4000],
            "quote": str(ann.get("quote") or "")[:1000],
            "colour": str(ann.get("colour") or "")[:30],
            "layer": str(ann.get("layer") or "learner"),
            "source": str(ann.get("source") or "learner")[:20],
            "created_at": str(ann.get("created_at") or now_iso()),
            "updated_at": now_iso(),
        }
        if raw_points:
            item["points"] = raw_points[:2000]
        clean.append(item)
    state["annotations"] = clean
    conn.execute("UPDATE hm_sessions SET state=?, version=version+1, updated_at=? WHERE id=?", (json.dumps(state, ensure_ascii=False), now_iso(), session_id))
    return clean


# ---------------------------------------------------------------------------
# Sync (offline reconnection, conflict preservation, idempotency)
# ---------------------------------------------------------------------------

def _sync_op_exists(conn: sqlite3.Connection, op_id: str) -> bool:
    return bool(conn.execute("SELECT 1 FROM hm_sync_ops WHERE op_id=?", (op_id,)).fetchone())


def _record_op(conn: sqlite3.Connection, op_id: str, device_id: str, entity: str, entity_id: str, payload: dict[str, Any]) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO hm_sync_ops(op_id, device_id, entity, entity_id, payload, created_at) VALUES(?,?,?,?,?,?)",
        (op_id, device_id, entity, entity_id, json.dumps(payload, ensure_ascii=False), now_iso()),
    )


def _apply_session_op(conn: sqlite3.Connection, op: dict[str, Any]) -> dict[str, Any]:
    device_id = str(op.get("device_id") or "")[:80]
    entity_id = str(op.get("entity_id") or "")
    payload = op.get("payload") if isinstance(op.get("payload"), dict) else {}
    base_version = payload.get("base_version", op.get("base_version"))
    existing = conn.execute("SELECT * FROM hm_sessions WHERE id=?", (entity_id,)).fetchone()
    if not existing:
        lesson_id = str(payload.get("lesson_id") or "")
        lesson = get_lesson(conn, lesson_id)
        if not lesson:
            return {"op_id": op.get("op_id"), "status": "error", "error": "Unknown lesson"}
        mode = str(payload.get("mode") or "guided")
        scope = str(payload.get("scope") or "full")
        activity_id = str(payload.get("activity_id") or "")
        now = now_iso()
        timer = payload.get("timer") if isinstance(payload.get("timer"), dict) else {"enabled": False, "label": "Untimed — no deadline"}
        state = payload.get("state") if isinstance(payload.get("state"), dict) else {}
        status = "submitted" if payload.get("status") == "submitted" else "in_progress"
        result = payload.get("result") if isinstance(payload.get("result"), dict) else {}
        conn.execute(
            """INSERT INTO hm_sessions(id, lesson_id, paper_id, unit_id, mode, scope, activity_id, scenario_id, paper_version, device_id, status, version, timer, state, result, created_at, updated_at, submitted_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                entity_id, lesson_id, lesson.get("file_id") or lesson.get("paper_code") or "", lesson.get("unit_id", "unit4"),
                mode, scope, activity_id, lesson.get("series", ""), lesson.get("lesson_version", ""), device_id,
                status, 1, json.dumps(timer, ensure_ascii=False), json.dumps(state, ensure_ascii=False),
                json.dumps(result, ensure_ascii=False), now, now, now if status == "submitted" else "",
            ),
        )
        if status == "submitted":
            # A submitted offline session may carry its locally computed result. Preserve the
            # original result and record progress once; never double-count an attempt.
            if result:
                targets = [a["id"] for a in lesson["activities"] if scope == "full" or a["id"] == activity_id]
                mastery = result.get("mastery") if isinstance(result.get("mastery"), dict) else {}
                complete = bool((result.get("summary") or {}).get("complete"))
                independent = bool(mastery.get("independent", complete))
                indep = independent and mode == "exam" and int(state.get("hints_used") or 0) == 0
                assisted = mode == "guided" or int(state.get("hints_used") or 0) > 0
                for aid in targets:
                    act_res = next((r for r in (result.get("activities") or []) if isinstance(r, dict) and r.get("activity_id") == aid), None)
                    _upsert_progress(conn, lesson_id, aid, viewed=True, attempted=True, helped=assisted or not indep, independent=indep and bool(act_res and act_res.get("status") == "complete"), best=float(act_res.get("passed") or 0) if act_res else None)
                log_activity(conn, "holdmyhand_submit", f"{lesson_id} · {mode} · {scope} (synced)", lesson.get("unit_id", "unit4"))
                return {"op_id": op.get("op_id"), "status": "applied", "entity_id": entity_id, "session": _get_session_row(conn, entity_id), "submitted": True}
            sub = submit_session(conn, entity_id, {"state": state, "timer": timer, "submission_id": payload.get("submission_id")})
            return {"op_id": op.get("op_id"), "status": "applied", "entity_id": entity_id, "session": sub["session"], "submitted": True}
        return {"op_id": op.get("op_id"), "status": "applied", "entity_id": entity_id, "session": _get_session_row(conn, entity_id)}
    server = _session_row(existing)
    # Already submitted server-side: keep original; if same submission id treat as idempotent.
    if server["status"] == "submitted":
        server_sub = (server.get("result") or {}).get("submission_id")
        local_sub = payload.get("submission_id") or (payload.get("result") or {}).get("submission_id")
        if server_sub and local_sub and server_sub == local_sub:
            return {"op_id": op.get("op_id"), "status": "already_applied", "entity_id": entity_id, "session": server}
        conflict = _create_conflict(conn, server, {"op_id": op.get("op_id"), **payload, "base_version": base_version}, device_id)
        return {"op_id": op.get("op_id"), "status": "conflict", "entity_id": entity_id, "conflict_id": conflict["id"], "server_version": server["version"], "server_session": server}
    if base_version is not None:
        try:
            bv = int(base_version)
        except Exception:
            bv = -1
        if bv != int(server["version"]):
            conflict = _create_conflict(conn, server, {"op_id": op.get("op_id"), **payload, "base_version": base_version}, device_id)
            return {"op_id": op.get("op_id"), "status": "conflict", "entity_id": entity_id, "conflict_id": conflict["id"], "server_version": server["version"], "server_session": server}
    state = copy.deepcopy(server.get("state") or {})
    if isinstance(payload.get("state"), dict):
        for k, v in payload["state"].items():
            if k in ("answers", "source_pack") and isinstance(v, dict) and isinstance(state.get(k), dict):
                state[k] = {**state[k], **v}
            else:
                state[k] = v
    timer = copy.deepcopy(server.get("timer") or {})
    if isinstance(payload.get("timer"), dict):
        timer.update(payload["timer"])
    status = "submitted" if payload.get("status") == "submitted" else server["status"]
    result = payload.get("result") if isinstance(payload.get("result"), dict) and payload.get("result") else server.get("result") or {}
    now = now_iso()
    if status == "submitted" and server["status"] != "submitted":
        # Keep the row in progress for a moment so submit_session performs the single
        # authoritative evaluation and progress upsert.
        conn.execute(
            "UPDATE hm_sessions SET state=?, timer=?, updated_at=? WHERE id=?",
            (json.dumps(state, ensure_ascii=False), json.dumps(timer, ensure_ascii=False), now, entity_id),
        )
        sub = submit_session(conn, entity_id, {"state": state, "timer": timer, "submission_id": payload.get("submission_id") or (result or {}).get("submission_id")})
        return {"op_id": op.get("op_id"), "status": "applied", "entity_id": entity_id, "session": sub["session"], "submitted": True}
    conn.execute(
        "UPDATE hm_sessions SET state=?, timer=?, status=?, result=?, version=version+1, updated_at=?, submitted_at=? WHERE id=?",
        (json.dumps(state, ensure_ascii=False), json.dumps(timer, ensure_ascii=False), status, json.dumps(result, ensure_ascii=False), now, now if status == "submitted" else server.get("submitted_at") or "", entity_id),
    )
    return {"op_id": op.get("op_id"), "status": "applied", "entity_id": entity_id, "session": _get_session_row(conn, entity_id)}


def _apply_progress_op(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    lesson_id = str(payload.get("lesson_id") or "")
    activity_id = str(payload.get("activity_id") or "")
    if not lesson_id:
        return {"status": "error", "error": "lesson_id required"}
    existing = conn.execute("SELECT * FROM hm_progress WHERE lesson_id=? AND activity_id=?", (lesson_id, activity_id)).fetchone()
    now = now_iso()
    if existing:
        conn.execute(
            """UPDATE hm_progress SET viewed=MAX(viewed,?), attempted=MAX(attempted,?), solved_with_help=MAX(solved_with_help,?),
               independently_demonstrated=MAX(independently_demonstrated,?), attempts=MAX(attempts,?),
               best_estimate=CASE WHEN ? IS NULL THEN best_estimate WHEN best_estimate IS NULL THEN ? ELSE MAX(best_estimate, ?) END, updated_at=?
               WHERE lesson_id=? AND activity_id=?""",
            (
                1 if payload.get("viewed") else 0, 1 if payload.get("attempted") else 0,
                1 if payload.get("solved_with_help") else 0, 1 if payload.get("independently_demonstrated") else 0,
                int(payload.get("attempts") or 0),
                float(payload["best_estimate"]) if payload.get("best_estimate") is not None else None,
                float(payload["best_estimate"]) if payload.get("best_estimate") is not None else None,
                float(payload["best_estimate"]) if payload.get("best_estimate") is not None else None,
                now, lesson_id, activity_id,
            ),
        )
    else:
        conn.execute(
            """INSERT INTO hm_progress(id, lesson_id, activity_id, viewed, attempted, solved_with_help, independently_demonstrated, attempts, best_estimate, updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (
                f"{lesson_id}::{activity_id}", lesson_id, activity_id,
                1 if payload.get("viewed") else 0, 1 if payload.get("attempted") else 0,
                1 if payload.get("solved_with_help") else 0, 1 if payload.get("independently_demonstrated") else 0,
                int(payload.get("attempts") or 0),
                float(payload["best_estimate"]) if payload.get("best_estimate") is not None else None, now,
            ),
        )
    return {"status": "applied"}


def sync(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    device_id = str(body.get("device_id") or "unknown-device")[:80]
    device_name = str(body.get("device_name") or device_id)[:80]
    ops = body.get("ops") if isinstance(body.get("ops"), list) else []
    results = []
    for op in ops:
        if not isinstance(op, dict) or not op.get("op_id"):
            continue
        op_id = str(op["op_id"])
        if _sync_op_exists(conn, op_id):
            results.append({"op_id": op_id, "status": "already_applied", "entity": op.get("entity"), "entity_id": op.get("entity_id")})
            continue
        entity = str(op.get("entity") or "")
        payload = op.get("payload") if isinstance(op.get("payload"), dict) else {}
        if entity == "session":
            op2 = {**op, "device_id": device_id}
            res = _apply_session_op(conn, op2)
        elif entity == "progress":
            res = {**_apply_progress_op(conn, payload), "op_id": op_id, "entity": entity, "entity_id": op.get("entity_id")}
        elif entity == "preferences":
            prefs_patch = payload.get("preferences") if isinstance(payload.get("preferences"), dict) else payload
            from .preferences import update_preferences
            try:
                update_preferences(conn, prefs_patch)
                res = {"status": "applied"}
            except ValueError as exc:
                res = {"status": "error", "error": str(exc)}
            res.update({"op_id": op_id, "entity": entity, "entity_id": op.get("entity_id") or "preferences"})
        else:
            res = {"op_id": op_id, "status": "error", "error": f"Unknown sync entity {entity}"}
        _record_op(conn, op_id, device_id, entity, str(op.get("entity_id") or ""), payload)
        results.append(res)
    conflicts = list_conflicts(conn)
    return {
        "device_id": device_id, "device_name": device_name, "server_time": now_iso(),
        "results": results, "conflicts": conflicts,
        "progress": get_progress_for(conn)["progress"],
        "preferences": get_preferences(conn),
        "sessions": list_sessions(conn, limit=60),
        "idempotent": True,
    }


def list_conflicts(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM hm_conflicts WHERE resolved=0 ORDER BY created_at DESC").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["local_payload"] = json_load(d.get("local_payload"), {}) or {}
        d["server_payload"] = json_load(d.get("server_payload"), {}) or {}
        d["resolved"] = bool(d["resolved"])
        out.append(d)
    return out


def resolve_conflict(conn: sqlite3.Connection, conflict_id: str, resolution: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM hm_conflicts WHERE id=?", (conflict_id,)).fetchone()
    if not row:
        raise KeyError("Conflict not found")
    conflict = dict(row)
    local = json_load(conflict.get("local_payload"), {}) or {}
    server = json_load(conflict.get("server_payload"), {}) or {}
    session_id = conflict["session_id"]
    if resolution not in ("keep_server", "keep_local", "keep_both"):
        raise ValueError("resolution must be keep_server, keep_local or keep_both")
    now = now_iso()
    created_copy = ""
    if resolution == "keep_local":
        state = copy.deepcopy(server.get("state") or {})
        for k, v in (local.get("state") or {}).items():
            if k in ("answers", "source_pack") and isinstance(v, dict) and isinstance(state.get(k), dict):
                state[k] = {**state[k], **v}
            else:
                state[k] = v
        timer = {**(server.get("timer") or {}), **(local.get("timer") or {})}
        conn.execute(
            "UPDATE hm_sessions SET state=?, timer=?, version=version+1, updated_at=? WHERE id=?",
            (json.dumps(state, ensure_ascii=False), json.dumps(timer, ensure_ascii=False), now, session_id),
        )
    elif resolution == "keep_both":
        # Preserve both versions: server stays, local becomes a separate correction/draft session.
        created_copy = _uid("hm")
        lesson_id = server.get("lesson_id") or local.get("lesson_id") or ""
        conn.execute(
            """INSERT INTO hm_sessions(id, lesson_id, paper_id, unit_id, mode, scope, activity_id, scenario_id, paper_version, device_id, status, version, timer, state, result, created_at, updated_at, submitted_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                created_copy, lesson_id, server.get("paper_id") or "", server.get("unit_id") or "unit4",
                server.get("mode") or local.get("mode") or "guided", server.get("scope") or "full",
                server.get("activity_id") or local.get("activity_id") or "", server.get("scenario_id") or "",
                server.get("paper_version") or "", conflict.get("device_id") or "", "in_progress", 1,
                json.dumps(local.get("timer") or server.get("timer") or {}, ensure_ascii=False),
                json.dumps(local.get("state") or {}, ensure_ascii=False),
                json.dumps({"conflict_copy_of": session_id, "preserved_from_device": conflict.get("device_id") or ""}, ensure_ascii=False),
                now, now, "",
            ),
        )
    conn.execute("UPDATE hm_conflicts SET resolved=1, resolution=? WHERE id=?", (resolution, conflict_id))
    return {"resolved": True, "resolution": resolution, "session_id": session_id, "session": _get_session_row(conn, session_id), "copied_session_id": created_copy, "conflicts": list_conflicts(conn)}


def sync_snapshot(conn: sqlite3.Connection, device_id: str = "") -> dict[str, Any]:
    return {
        "server_time": now_iso(), "device_id": device_id,
        "sessions": list_sessions(conn, limit=60),
        "progress": get_progress_for(conn)["progress"],
        "preferences": get_preferences(conn),
        "conflicts": list_conflicts(conn),
    }


# ---------------------------------------------------------------------------
# Gantt compute + exports
# ---------------------------------------------------------------------------

def compute_gantt(body: dict[str, Any]) -> dict[str, Any]:
    project = body.get("project") if isinstance(body.get("project"), dict) else body
    if not isinstance(project, dict):
        raise ValueError("project object required")
    computed = compute_project(project)
    from .gantt_engine import analyse_budget
    computed["budget_analysis"] = analyse_budget(project, computed)
    return computed


def export_session_pdf(conn: sqlite3.Connection, session_id: str, export_type: str = "revision") -> bytes:
    session = _get_session_row(conn, session_id)
    lesson = get_lesson(conn, session["lesson_id"])
    if not lesson:
        raise ValueError("Lesson unavailable")
    if export_type not in ("revision", "clean"):
        raise ValueError("export_type must be revision or clean")
    if export_type == "revision" and session.get("mode") == "exam" and session.get("status") != "submitted":
        raise ValueError("Revision exports containing worked solutions are locked during an unsubmitted Exam attempt. Submit manually first, or use the clean export for your own work.")
    return export_holdmyhand_pdf(lesson, session, export_type)


def export_gantt(computed: dict[str, Any], kind: str = "gantt") -> bytes:
    return export_gantt_pdf(computed, kind)


# ---------------------------------------------------------------------------
# AI coaching (reviewed offline first; online adds personalised explanation only)
# ---------------------------------------------------------------------------

def _find_step(lesson: dict[str, Any], activity_id: str, step_id: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    act = next((a for a in lesson["activities"] if a["id"] == activity_id), None)
    if not act:
        return None, None
    step = next((s for s in act.get("steps") or [] if s["id"] == step_id), None)
    if not step and act.get("steps"):
        step = act["steps"][0]
    return act, step


def _depth_text(step: dict[str, Any], depth: str) -> str:
    depths = step.get("depth") or {}
    key = depth if depth in depths else "standard"
    return str(depths.get(key) or depths.get("standard") or step.get("why") or "")


def _offline_coach(lesson: dict[str, Any], act: dict[str, Any], step: dict[str, Any], depth: str) -> str:
    ev = step.get("evidence") or {}
    pred = step.get("prediction") or {}
    res = step.get("result") or {}
    demo = step.get("demonstration") or {}
    return "\n\n".join(part for part in [
        f"**{step.get('title', 'Next step')}**",
        _depth_text(step, depth),
        f"**Evidence** — page {ev.get('page', '?')}: “{ev.get('quote', '')}”. {ev.get('explanation', '')}",
        f"**Demonstration** — {demo.get('summary', '')}",
        f"**Check** — {res.get('check', '')}",
        f"**Why it matters** — {step.get('why', '')}",
        f"**Think** — {pred.get('prompt', '')}",
    ] if part and str(part).strip())


def _validate_ai_coach_answer(answer: str, lesson: dict[str, Any]) -> tuple[bool, str]:
    if not answer or not answer.strip():
        return False, "Empty response"
    if study_policy.unsafe_output(answer):
        return False, "Unsafe output"
    low = answer.lower()
    # Never let a provider invent official marks or examiner judgements.
    if re.search(r"\b(you|this answer|your answer)\s+(would\s+)?(get|score|achieve|earn|award)\w*\s+\d+\s*(marks?|/)\b", low):
        return False, "Invented mark"
    if re.search(r"\b(examiner|official)\s+(awarded|gave|marked)\b", low) and not any(str(x.get("source", "")).lower() in low for x in lesson.get("examiner_examples") or []):
        return False, "Invented examiner judgement"
    if "as an ai" in low or "i cannot help" in low:
        return False, "Generic disclaimer"
    return True, ""


def coach(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    lesson_id = str(body.get("lesson_id") or "")
    lesson = get_lesson(conn, lesson_id)
    if not lesson:
        raise ValueError("Unknown lesson")
    activity_id = str(body.get("activity_id") or "")
    step_id = str(body.get("step_id") or "")
    mode = str(body.get("mode") or "watch")
    session_id = str(body.get("session_id") or "")
    question = str(body.get("question") or "").strip()[:2000]
    depth = str(body.get("depth") or get_preferences(conn)["holdmyhand"].get("explanation_depth") or "standard")
    act, step = _find_step(lesson, activity_id, step_id)
    if not act or not step:
        raise ValueError("Unknown activity or step")
    offline_answer = _offline_coach(lesson, act, step, depth)
    # Exam mode withholds all coaching until manual submission.
    if mode == "exam":
        submitted = False
        if session_id:
            try:
                sess = _get_session_row(conn, session_id)
                submitted = sess.get("status") == "submitted"
            except KeyError:
                submitted = False
        if not submitted:
            return {"allowed": False, "source": "withheld_exam", "answer": "Coaching and worked comparisons are withheld in Exam mode until you submit manually.", "offline_answer": "", "citations": []}
    if question and study_policy.forbidden_request(question):
        return {"allowed": False, "refused": True, "source": "policy", "answer": study_policy.REFUSAL, "offline_answer": "", "citations": []}
    prefs = get_preferences(conn)
    online_coaching = bool(prefs.get("ai_privacy", {}).get("online_coaching", True))
    offline_mode = ai.is_offline_mode()
    configured = ai.ai_configured()
    if offline_mode or not configured or not online_coaching:
        return {
            "allowed": True, "source": "reviewed_offline", "answer": offline_answer,
            "offline_answer": offline_answer,
            "reason": "Offline mode" if offline_mode else "No AI provider configured" if not configured else "Online coaching is turned off in Settings",
            "citations": [{"page": (step.get("evidence") or {}).get("page"), "quote": (step.get("evidence") or {}).get("quote"), "file_id": lesson.get("file_id") or ""}],
        }
    depth_names = {
        "concise": "Reply concisely: 1–3 short sentences, no extra sections.",
        "standard": "Reply with a short explanation, one evidence link and one next action.",
        "detailed": "Reply with explanation, evidence, a prediction question and error recovery.",
        "extremely_detailed": "Reply with step-by-step reasoning, evidence, prediction, common error and transfer question.",
    }
    system = study_policy.system_prompt(
        "You are Atlas HoldMyHand coaching one reviewed BTEC Level 3 Computing lesson step. "
        "The reviewed offline explanation is authoritative. Add a personalised explanation only; never invent marks, examiner feedback, test results or citations. "
        "Never claim an official mark or band. Complete worked solutions exist only in reviewed lesson materials and must not be replaced by unsupported content. "
        "Do not list source inventories, add generic disclaimers, or tell the learner to read their documents. "
        + depth_names.get(depth, depth_names["standard"])
    )
    context = {
        "lesson": lesson["title"],
        "source_status": lesson.get("source_status"),
        "activity": act["title"],
        "step": step.get("title"),
        "goal": step.get("goal"),
        "evidence": step.get("evidence"),
        "reviewed_explanation": offline_answer,
        "learner_attempt": str(body.get("attempt") or "")[:2000],
        "learner_question": question or "Explain this decision and what to do next.",
        "mode": mode,
    }
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
    ]
    try:
        answer = ai.chat_completion(messages, temperature=0.2, max_tokens=900)
        if answer.strip() == study_policy.REFUSAL:
            return {"allowed": False, "refused": True, "source": "policy", "answer": study_policy.REFUSAL, "offline_answer": "", "citations": []}
        ok, reason = _validate_ai_coach_answer(answer, lesson)
        if not ok:
            return {
                "allowed": True, "source": "reviewed_offline", "answer": offline_answer, "offline_answer": offline_answer,
                "ai_rejected_reason": reason,
                "note": "The online suggestion was not used because it risked inventing marks or unsupported claims. Reviewed feedback is shown instead.",
                "citations": [{"page": (step.get("evidence") or {}).get("page"), "quote": (step.get("evidence") or {}).get("quote"), "file_id": lesson.get("file_id") or ""}],
            }
        return {
            "allowed": True, "source": "ai", "answer": answer, "offline_answer": offline_answer,
            "citations": [{"page": (step.get("evidence") or {}).get("page"), "quote": (step.get("evidence") or {}).get("quote"), "file_id": lesson.get("file_id") or ""}],
        }
    except Exception as exc:
        return {
            "allowed": True, "source": "reviewed_offline", "answer": offline_answer, "offline_answer": offline_answer,
            "ai_error": type(exc).__name__,
            "note": "Provider unavailable; your position, edits and reviewed feedback are preserved.",
            "citations": [{"page": (step.get("evidence") or {}).get("page"), "quote": (step.get("evidence") or {}).get("quote"), "file_id": lesson.get("file_id") or ""}],
        }


# ---------------------------------------------------------------------------
# Downloads manifest
# ---------------------------------------------------------------------------

def register_download(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    lesson_id = str(body.get("lesson_id") or "")
    lesson = get_lesson(conn, lesson_id)
    if not lesson:
        raise ValueError("Unknown lesson")
    device_id = str(body.get("device_id") or "this-device")[:80]
    size = int(body.get("size_bytes") or 0)
    manifest = body.get("manifest") if isinstance(body.get("manifest"), dict) else lesson.get("download_manifest") or {}
    now = now_iso()
    conn.execute(
        """INSERT INTO hm_downloads(lesson_id, device_id, version, size_bytes, manifest, downloaded_at)
           VALUES(?,?,?,?,?,?)
           ON CONFLICT(lesson_id) DO UPDATE SET device_id=excluded.device_id, version=excluded.version, size_bytes=excluded.size_bytes, manifest=excluded.manifest, downloaded_at=excluded.downloaded_at""",
        (lesson_id, device_id, lesson.get("lesson_version", ""), size, json.dumps(manifest, ensure_ascii=False), now),
    )
    return {"saved": True, "lesson_id": lesson_id, "device_id": device_id, "downloaded_at": now, "manifest": manifest}


def list_downloads(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM hm_downloads ORDER BY downloaded_at DESC").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["manifest"] = json_load(d.get("manifest"), {}) or {}
        out.append(d)
    return out
