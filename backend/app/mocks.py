"""Timed mock exams. The server owns the clock: a sitting is over when its allowed seconds have passed."""
from __future__ import annotations

import json
import math
import sqlite3
import time
import uuid
from typing import Any

from . import ai, marking
from .db import get_content, json_load, now_iso
from .exam_papers import attach_paper_documents
from .past_papers import TEMPLATE_FACTORIES, check_papers, generate_varied_bundle
from .planner import grade_for
from .routes.common import _save_attempt

GRACE = 30
MAX_ANSWER = marking.MAX_ANSWER

# (label, minutes, activities that can be written in it)
U4 = ["u4-flowchart", "u4-pseudocode", "u4-testplan", "u4-code", "u4-testing", "u4-evaluation"]
SITTINGS = {
    "unit4": [(f"Sitting {n}", 120, U4) for n in (1, 2, 3)],
    "unit3": [("Part A", 180, ["u3-pid", "u3-plans"]), ("Part B", 120, ["u3-checkpoint", "u3-email"])],
}
# Suggested minutes, in order. Unit 4 programming and testing share one 140-minute slot.
PACE = {
    "unit4": [("Flowchart", 70), ("Pseudocode", 70), ("Test plan", 35), ("Program and testing", 140), ("Evaluation", 45)],
    "unit3": [("Reading", 30), ("PID", 90), ("Gantt, resources and costs", 60), ("Checkpoint report", 45), ("Closure email", 75)],
}
PRACTISE = {
    "u4-flowchart": "/practice?tab=flowchart",
    "u4-pseudocode": "/practice?tab=writing&task=pseudocode",
    "u4-testplan": "/practice?tab=testplan",
    "u4-code": "/practice?tab=python",
    "u4-testing": "/practice?tab=writing&task=testing",
    "u4-evaluation": "/practice?tab=writing&task=evaluation",
    **{f"u3-{t}": f"/practice?tab=unit3&task=u3-{t}" for t in ("pid", "plans", "checkpoint", "email")},
}


class MockError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def now() -> float:
    return time.time()


def activity_ids(unit: str) -> list[str]:
    return [a for a in marking.ACTIVITIES if marking.ACTIVITIES[a]["unit_id"] == unit]


def _check_unit(unit: str) -> str:
    if unit not in SITTINGS:
        raise MockError(400, "unit must be unit4 or unit3")
    return unit


# --- clock ------------------------------------------------------------------

def _end(sitting: dict[str, Any]) -> float | None:
    """When a started sitting closed or will close."""
    if sitting["started_at"] is None:
        return None
    return sitting["finished_at"] or sitting["started_at"] + sitting["seconds"]


def _state(sitting: dict[str, Any], at: float) -> str:
    if sitting["started_at"] is None:
        return "waiting"
    return "running" if not sitting["finished_at"] and at < _end(sitting) else "ended"


def _current(sittings: list[dict[str, Any]], at: float) -> int | None:
    return next((i for i, s in enumerate(sittings) if _state(s, at) != "ended"), None)


def _writable(sittings: list[dict[str, Any]], at: float) -> int | None:
    """The sitting that still accepts autosaves, allowing a short grace after time runs out."""
    for i, s in enumerate(sittings):
        if s["started_at"] is None:
            break
        if not s["finished_at"] and at < _end(s) + GRACE:
            later = sittings[i + 1:]
            if not later or later[0]["started_at"] is None:
                return i
    return None


def active_sitting(conn: sqlite3.Connection) -> dict[str, Any] | None:
    at = now()
    for row in conn.execute("SELECT id, unit_id, sittings FROM mocks WHERE attempt_id IS NULL"):
        sittings = json_load(row["sittings"], [])
        i = _current(sittings, at)
        if i is not None and _state(sittings[i], at) == "running":
            return {"mock_id": row["id"], "unit_id": row["unit_id"], "sitting": i,
                    "label": sittings[i]["label"], "seconds_left": math.ceil(_end(sittings[i]) - at)}
    return None


# --- papers -----------------------------------------------------------------

def papers(conn: sqlite3.Connection, unit: str) -> list[dict[str, Any]]:
    """Papers that can be sat, unseen first. A paper counts as sat once its first sitting has started."""
    _check_unit(unit)
    sat_ids, sat_templates = set(), set()
    for row in conn.execute("SELECT paper_id, template, sittings FROM mocks WHERE unit_id=?", (unit,)):
        if json_load(row["sittings"], [{}])[0].get("started_at") is not None:
            sat_ids.add(row["paper_id"])
            sat_templates.add(row["template"])
    out, have = [], set()
    for bundle in reversed(get_content(conn, "exam_bundles")):
        part = bundle.get(unit) or {}
        template = str(bundle.get("template") or "") if unit == "unit4" else ""
        have.add(template)
        out.append({"id": bundle["id"], "title": str(part.get("title") or bundle.get("title") or "Practice paper"),
                    "seen": bundle["id"] in sat_ids or bool(template) and template in sat_templates})
    if unit == "unit4":
        for key, factory in TEMPLATE_FACTORIES.items():
            if key not in have:
                tpl = factory()
                out.append({"id": f"past:{key}", "title": f"{tpl['topic']} ({tpl['series']})",
                            "seen": key in sat_templates or f"past:{key}" in sat_ids})
    return sorted(out, key=lambda p: p["seen"])


def _bundle(conn: sqlite3.Connection, unit: str, paper_id: str) -> tuple[str, dict[str, Any]]:
    if not paper_id:
        unseen = next((p for p in papers(conn, unit) if not p["seen"]), None)
        paper_id = unseen["id"] if unseen else "new"
    if paper_id == "new" or paper_id.startswith("past:"):
        template = None
        if paper_id != "new":
            template = paper_id[5:]
            if template not in TEMPLATE_FACTORIES or unit != "unit4":
                raise MockError(404, "That paper wasn't found")
        found = check_papers(conn, scan_inbox_now=False)["papers"]
        bundle = generate_varied_bundle(conn, tool="exam", template=template, papers=found)["bundle"]
        return bundle["id"], bundle
    bundle = next((b for b in get_content(conn, "exam_bundles") if b["id"] == paper_id), None)
    if not bundle:
        raise MockError(404, "That paper wasn't found")
    return paper_id, attach_paper_documents(bundle)


def create(conn: sqlite3.Connection, unit: str, paper_id: str = "", short: bool = False) -> str:
    _check_unit(unit)
    paper_id, bundle = _bundle(conn, unit, paper_id)
    # Mocks that were set up but never started are just replaced.
    for row in conn.execute("SELECT id, sittings FROM mocks WHERE unit_id=?", (unit,)).fetchall():
        if json_load(row["sittings"])[0]["started_at"] is None:
            conn.execute("DELETE FROM mocks WHERE id=?", (row["id"],))
    sittings = [{"label": label, "seconds": minutes * 60 // (3 if short else 1), "started_at": None, "finished_at": None}
                for label, minutes, _ in SITTINGS[unit]]
    mock_id = f"mock-{unit}-{uuid.uuid4().hex[:10]}"  # the planner reads the unit from the id
    part = bundle.get(unit) or {}
    conn.execute(
        "INSERT INTO mocks(id, unit_id, paper_id, template, title, short, paper, sittings, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
        (mock_id, unit, paper_id, str(bundle.get("template") or "") if unit == "unit4" else "",
         str(part.get("title") or bundle.get("title") or "Practice paper"), int(short),
         json.dumps(bundle["paper4" if unit == "unit4" else "paper3"], ensure_ascii=False), json.dumps(sittings), now_iso()),
    )
    return mock_id


# --- reading ----------------------------------------------------------------

def _row(conn: sqlite3.Connection, mock_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM mocks WHERE id=?", (mock_id,)).fetchone()
    if not row:
        raise MockError(404, "That mock wasn't found")
    out = dict(row)
    for key in ("paper", "sittings", "answers", "results"):
        out[key] = json_load(out[key], {})
    return out


def _totals(unit: str, results: dict[str, Any]) -> dict[str, Any] | None:
    ids = activity_ids(unit)
    if any(results.get(a, {}).get("status") != "marked" for a in ids):
        return None
    rows = []
    for a in ids:
        r = results[a]
        own = r["marked_by"] == "you"
        rows.append({"activity": a, "label": r["label"], "mark": r["mark"], "max": r["max"], "lost": r["max"] - r["mark"],
                     "low": r["mark"] if own else r["low"], "high": r["mark"] if own else r["high"], "practise": PRACTISE[a]})
    low, high = sum(r["low"] for r in rows), sum(r["high"] for r in rows)
    return {"mark": sum(r["mark"] for r in rows), "low": low, "high": high, "max": sum(r["max"] for r in rows),
            "grade_low": grade_for(unit, low), "grade_high": grade_for(unit, high),
            "activities": sorted(rows, key=lambda r: -r["lost"])}


def _status(sittings: list[dict[str, Any]], totals: Any, at: float) -> str:
    i = _current(sittings, at)
    if i is None:
        return "done" if totals else "marking"
    return "running" if _state(sittings[i], at) == "running" else "ready"


def _summary(row: dict[str, Any], at: float) -> dict[str, Any]:
    sittings, totals = row["sittings"], _totals(row["unit_id"], row["results"])
    i = _current(sittings, at)
    status = _status(sittings, totals, at)
    return {
        "id": row["id"], "unit": row["unit_id"], "title": row["title"], "short": bool(row["short"]),
        "status": status, "sitting": i, "created_at": row["created_at"],
        "seconds_left": math.ceil(_end(sittings[i]) - at) if status == "running" else None,
        "sittings": [{"label": s["label"], "seconds": s["seconds"], "state": _state(s, at)} for s in sittings],
        "totals": totals,
    }


def listing(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    at = now()
    ids = [r["id"] for r in conn.execute("SELECT id FROM mocks ORDER BY created_at DESC, rowid DESC")]
    return [_summary(_row(conn, i), at) for i in ids]


def view(conn: sqlite3.Connection, mock_id: str) -> dict[str, Any]:
    """The exam as the student may see it right now: nothing between sittings, no Part B before it starts."""
    row, at = _row(conn, mock_id), now()
    out = _summary(row, at)
    unit, sittings, i, status = row["unit_id"], row["sittings"], out["sitting"], out["status"]
    out["ai"] = ai.ai_configured()
    if status == "ready":
        return out
    over = status in ("marking", "done")
    paper = row["paper"]
    if unit == "unit3" and not over:
        paper = {**paper, "parts": paper["parts"][: i + 1]}
    out["paper"] = paper
    open_now = [] if over else SITTINGS[unit][i][2]
    shown = activity_ids(unit)
    if unit == "unit3" and not over:
        shown = [a for _, _, ids in SITTINGS[unit][: i + 1] for a in ids]
    out["activities"] = [{
        "id": a, "label": marking.ACTIVITIES[a]["label"], "writable": a in open_now,
        "answer": row["answers"].get(a) or {"text": "", "done": False, "rev": 0},
        **({"rubric": marking.public_rubric(a), "result": row["results"].get(a)} if over else {}),
    } for a in shown]
    if not over:
        scale = 3 if row["short"] else 1
        used = sum(min(at, _end(s)) - s["started_at"] for s in sittings[: i + 1])
        out["pace"] = [{"label": label, "seconds": minutes * 60 // scale} for label, minutes in PACE[unit]]
        out["elapsed"] = int(used)
    return out


# --- writing ----------------------------------------------------------------
# Each of these takes the write lock first so two requests can't overwrite each other.

def _locked(conn: sqlite3.Connection, mock_id: str) -> dict[str, Any]:
    if not conn.in_transaction:
        conn.execute("BEGIN IMMEDIATE")
    return _row(conn, mock_id)


def _store(conn: sqlite3.Connection, mock_id: str, column: str, value: Any) -> None:
    conn.execute(f"UPDATE mocks SET {column}=? WHERE id=?", (json.dumps(value, ensure_ascii=False), mock_id))


def start(conn: sqlite3.Connection, mock_id: str) -> None:
    row, at = _locked(conn, mock_id), now()
    i = _current(row["sittings"], at)
    if i is None:
        raise MockError(409, "Every sitting of this mock is over")
    if _state(row["sittings"][i], at) == "running":
        return
    if active_sitting(conn):
        raise MockError(409, "Another mock sitting is still running")
    row["sittings"][i]["started_at"] = at
    _store(conn, mock_id, "sittings", row["sittings"])


def finish(conn: sqlite3.Connection, mock_id: str, sitting: Any) -> None:
    row, at = _locked(conn, mock_id), now()
    sittings = row["sittings"]
    if not isinstance(sitting, int) or not 0 <= sitting < len(sittings) or sittings[sitting]["started_at"] is None:
        raise MockError(409, "That sitting hasn't started")
    if _state(sittings[sitting], at) == "running":
        sittings[sitting]["finished_at"] = at
        _store(conn, mock_id, "sittings", sittings)


def save_answer(conn: sqlite3.Connection, mock_id: str, activity: str, text: Any, rev: Any, done: Any = False) -> dict[str, Any]:
    if not isinstance(text, str) or len(text) > MAX_ANSWER:
        raise MockError(400, f"An answer can be at most {MAX_ANSWER:,} characters")
    if isinstance(rev, bool) or not isinstance(rev, int) or rev < 1:
        raise MockError(400, "rev must be a positive whole number")
    row = _locked(conn, mock_id)
    if activity not in activity_ids(row["unit_id"]):
        raise MockError(404, "No such activity in this mock")
    i = _writable(row["sittings"], now())
    if i is None or activity not in SITTINGS[row["unit_id"]][i][2]:
        raise MockError(409, "This answer is locked")
    old = row["answers"].get(activity)
    if old and old["rev"] >= rev:
        return {"saved": False, "answer": old}
    answer = {"text": text, "done": bool(done), "rev": rev}
    _store(conn, mock_id, "answers", {**row["answers"], activity: answer})
    return {"saved": True, "answer": answer}


# --- marking ----------------------------------------------------------------

def _paper_text(blocks: list[dict[str, Any]]) -> list[str]:
    out: list[str] = []
    for b in blocks or []:
        if b.get("text"):
            out.append(b["text"])
        out += [item if isinstance(item, str) else item.get("text", "") for item in b.get("items", [])]
        if b.get("headers"):
            out += [" | ".join(map(str, r)) for r in [b["headers"], *b.get("rows", [])]]
        out += _paper_text(b.get("blocks", []))
    return out


def scenario(paper: dict[str, Any]) -> str:
    parts = paper.get("parts") or [paper]
    return "\n".join(line for p in parts for line in _paper_text(p.get("brief", []) + p.get("information", [])))


def prepare_mark(conn: sqlite3.Connection, mock_id: str, activity: str) -> dict[str, Any]:
    row = _row(conn, mock_id)
    if activity not in activity_ids(row["unit_id"]):
        raise MockError(404, "No such activity in this mock")
    if _current(row["sittings"], now()) is not None:
        raise MockError(409, "Finish every sitting before marking")
    return {"result": row["results"].get(activity), "answer": (row["answers"].get(activity) or {}).get("text", ""),
            "scenario": scenario(row["paper"])}


def run_mark(activity: str, job: dict[str, Any], marks: Any) -> dict[str, Any]:
    """No database connection is open here: the AI call is slow."""
    previous = job["result"]
    if marks is not None:
        if activity != "u4-flowchart" and ai.ai_configured() and (previous or {}).get("reason") != "error":
            raise MockError(400, "Only the flowchart is marked by you while AI marking works")
        try:
            return marking.self_mark(activity, marks if isinstance(marks, dict) else {})
        except ValueError as exc:
            raise MockError(400, str(exc))
    if activity == "u4-flowchart":
        raise MockError(400, "Mark your flowchart yourself against the bands")
    result = marking.mark(activity, job["answer"], job["scenario"])
    if result.get("reason") == "short":
        # The exam is over, so a blank or tiny answer simply scores nothing.
        zero = marking.self_mark(activity, {c["id"]: 0 for c in marking.ACTIVITIES[activity]["criteria"]})
        return {**zero, "marked_by": "ai", "next_fix": "There was too little here to mark. Give every activity an answer."}
    return result


def store_mark(conn: sqlite3.Connection, mock_id: str, activity: str, result: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Keep the first real mark. Returns it, and whether this call saved the mock's one attempt."""
    row = _locked(conn, mock_id)
    old = row["results"].get(activity)
    if old and old["status"] == "marked":
        return old, False
    results = {**row["results"], activity: result}
    _store(conn, mock_id, "results", results)
    totals = _totals(row["unit_id"], results)
    if not totals or row["attempt_id"] is not None:
        return result, False
    feedback = {r["activity"]: {"mark": r["mark"], "low": r["low"], "high": r["high"], "max": r["max"]} for r in totals["activities"]}
    payload = {"unit": row["unit_id"], "title": row["title"], "short": bool(row["short"])}
    info = _save_attempt(conn, "mock", mock_id, round(totals["mark"] / totals["max"] * 10, 1), payload, feedback, row["unit_id"])
    conn.execute("UPDATE mocks SET attempt_id=? WHERE id=?", (info["id"], mock_id))
    return result, True
