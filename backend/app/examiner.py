"""Marked student answers, read from the examiner reports in the learner's own Library.

Nothing from the reports ships with Atlas. Many answers in them are pictures, so only the ones with
enough readable text are used. `marked_examples.json` in the data folder can hold full transcriptions,
which replace the PDF text of the reports they came from.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from functools import lru_cache
from typing import Any

from . import config
from .marking import ACTIVITIES, band_for

_ACTIVITY = re.compile(r"^\s*(?:Activity|Question)\s+(\d)\b[^\n]*$", re.I | re.M)
_RESPONSE = re.compile(r"^[^\n]{0,60}\b(good|strong|better|poor|weak(?:er)?|average)\b[^\n]{0,20}\b(?:response|answer|example)s?\b[^\n]{0,40}$", re.I | re.M)
_COMMENTARY = re.compile(r"^\s*(?:(?:Principal|Lead|Senior)\s+)?Examiner(?:[’']s)?\s+comment(?:ary|s)?\b\s*:?", re.I | re.M)
_MARK = re.compile(r"\(\s*(\d{1,2})\s*marks?\s*\)|\b(\d{1,2})\s+marks?\s+(?:was|were|is|are|awarded)\b|\bat\s+(\d{1,2})\s+marks?\b", re.I)
_FOOTER = re.compile(r"^\s*(?:BTEC (?:LE|PE) Report.*|Owner:.*|Issue \d+|DCL\d|\d{1,3}|Continue)\s*$", re.I | re.M)
_CODE = re.compile(r"^\s*(?:def |import |print\s*\(|while |if .+:|\w+\s*=\s*(?:input|int|float|str)\s*\(|using System|Console\.)", re.M)
MIN_CHARS, MAX_CHARS = 350, 9000
MAX_ANCHOR = 15_000  # longer answers are left out, because half an answer would teach the wrong standard


def _activity_id(number: int, heading: str, text: str) -> str:
    if number == 4:
        return "u4-testing" if re.search(r"\btest", heading, re.I) else "u4-code"
    return {1: "u4-flowchart", 2: "u4-pseudocode", 3: "u4-testplan", 5: "u4-evaluation"}.get(number, "")


def _usable(activity_id: str, text: str) -> bool:
    if not MIN_CHARS <= len(text) <= MAX_CHARS:
        return False
    # Flowcharts, test plans and testing logs lose their layout in the PDF text.
    if activity_id == "u4-code":
        return len(_CODE.findall(text)) >= 3
    return activity_id in ("u4-pseudocode", "u4-evaluation")


def _clean(text: str) -> str:
    text = _FOOTER.sub("", text)
    return re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t]+\n", "\n", text)).strip()


@lru_cache(maxsize=64)
def parse_report(text: str, source: str) -> tuple[dict[str, Any], ...]:
    out = []
    comments = list(_COMMENTARY.finditer(text))
    for i, c in enumerate(comments):
        start = comments[i - 1].end() if i else 0
        before = text[start:c.start()]
        heads = list(_RESPONSE.finditer(before))
        if not heads:
            continue
        answer = _clean(before[heads[-1].end():])
        after = text[c.end():comments[i + 1].start() if i + 1 < len(comments) else c.end() + 2500]
        m = _MARK.search(after)
        acts = [a for a in _ACTIVITY.finditer(text, 0, start + heads[-1].start())]
        if not m or not acts:
            continue
        mark = int(next(g for g in m.groups() if g))
        activity_id = _activity_id(int(acts[-1].group(1)), acts[-1].group(0) + text[acts[-1].end():acts[-1].end() + 60], answer)
        activity = ACTIVITIES.get(activity_id)
        if not activity or mark > activity["max"] or not _usable(activity_id, answer):
            continue
        why = re.sub(r"\s+", " ", after[:m.end()]).strip()
        out.append(_example(activity_id, answer, {activity["criteria"][0]["id"]: mark}, why, source))
    return tuple(out)


def _example(activity_id: str, answer: str, marks: dict[str, int], commentary: str, source: str, shown: str = "") -> dict[str, Any]:
    """One marked answer. `marks` can cover part of an activity, such as the risk table of a PID."""
    activity = ACTIVITIES[activity_id]
    grids = [c for c in activity["criteria"] if c["id"] in marks]
    total = sum(marks.values())
    band = band_for(grids[0], total) if len(grids) == 1 else None
    part = f" · {grids[0]['label']}" if len(grids) == 1 < len(activity["criteria"]) else ""
    return {
        "id": "ex_" + hashlib.sha1(f"{activity_id}{answer}".encode()).hexdigest()[:12],
        "unit_id": activity["unit_id"], "activity_id": activity_id, "label": activity["label"] + part, "max": sum(c["max"] for c in grids),
        "answer": answer, "mark": total, "marks": marks, "band": band["band"] if band else 0, "bands": len(grids[0]["bands"]),
        "commentary": commentary[:900 * len(marks)], "source": source, "shown": shown,
    }


def transcribed() -> list[dict[str, Any]]:
    """Answers and single sections typed up from the reports, if the learner has that file. Bad entries are skipped."""
    try:
        rows = json.loads((config.DATA_DIR / "marked_examples.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for r in rows if isinstance(rows, list) else []:
        activity = ACTIVITIES.get(str(r.get("activity_id"))) if isinstance(r, dict) else None
        marks = r.get("marks") if activity else None
        if not isinstance(marks, dict) or not str(r.get("answer") or "").strip():
            continue
        limits = {c["id"]: c["max"] for c in activity["criteria"]}
        if marks and all(k in limits and type(m) is int and 0 <= m <= limits[k] for k, m in marks.items()):
            example = _example(activity["id"], r["answer"].strip(), marks, *(str(r.get(k) or "") for k in ("commentary", "source", "shown")))
            out.append({**example, "guess_only": bool(r.get("guess_only"))})  # for Beat the examiner, not for the marker
    return out


def examples(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT name, rel_path, text_content FROM files WHERE unit_id='unit4' AND doc_type='Examiner report' ORDER BY rel_path DESC"
    ).fetchall()
    full = transcribed()
    typed_up = {e["source"] for e in full}
    seen: dict[str, dict[str, Any]] = {e["id"]: e for e in full}
    for r in rows:
        series = re.search(r"(?:Examiners?.{0,3} Report|Feedback)\s*\n?\s*(January|June)\s+(20\d\d)|\b(January|June)\s+(20\d\d)", r["text_content"][:1500], re.I)
        label = " ".join(g for g in series.groups() if g) if series else r["name"]
        source = f"{label} examiner report"
        for e in parse_report(r["text_content"], source) if source not in typed_up else ():
            seen.setdefault(e["id"], e)
    # A report sometimes prints the same answer twice with different marks. Neither can be trusted.
    texts: dict[str, list[str]] = {}
    for e in seen.values():
        texts.setdefault(re.sub(r"\W+", "", e["answer"].lower())[:700], []).append(e["id"])
    clash = {i for ids in texts.values() if len(ids) > 1 for i in ids}
    return [e for e in seen.values() if e["id"] not in clash]


def anchors(conn: sqlite3.Connection, activity_id: str, answer: str, limit: int = 6) -> list[dict[str, Any]]:
    """Marked answers taken from every band in turn, weakest first, never the answer being marked."""
    squash = lambda text: re.sub(r"\W+", "", text).lower()  # noqa: E731
    own = squash(answer)[:400]
    by_band: dict[int, list[dict[str, Any]]] = {}
    for e in examples(conn):
        if e["activity_id"] == activity_id and not e.get("guess_only") and len(e["answer"]) <= MAX_ANCHOR and squash(e["answer"])[:400] != own:
            by_band.setdefault(e["band"], []).append(e)
    picked: list[dict[str, Any]] = []
    for turn in range(limit):
        picked += [found[turn] for _, found in sorted(by_band.items(), reverse=True) if len(found) > turn]
    return sorted(picked[:limit], key=lambda e: e["mark"])
