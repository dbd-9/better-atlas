"""Marked student answers, read from the examiner reports in the learner's own Library.

Nothing from the reports ships with Atlas. Many answers in them are pictures, so only the ones with
enough readable text are used.
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
from functools import lru_cache
from typing import Any

from .marking import ACTIVITIES, band_for

_ACTIVITY = re.compile(r"^\s*(?:Activity|Question)\s+(\d)\b[^\n]*$", re.I | re.M)
_RESPONSE = re.compile(r"^[^\n]{0,60}\b(good|strong|better|poor|weak(?:er)?|average)\b[^\n]{0,20}\b(?:response|answer|example)s?\b[^\n]{0,40}$", re.I | re.M)
_COMMENTARY = re.compile(r"^\s*(?:(?:Principal|Lead|Senior)\s+)?Examiner(?:[’']s)?\s+comment(?:ary|s)?\b\s*:?", re.I | re.M)
_MARK = re.compile(r"\(\s*(\d{1,2})\s*marks?\s*\)|\b(\d{1,2})\s+marks?\s+(?:was|were|is|are|awarded)\b|\bat\s+(\d{1,2})\s+marks?\b", re.I)
_FOOTER = re.compile(r"^\s*(?:BTEC (?:LE|PE) Report.*|Owner:.*|Issue \d+|DCL\d|\d{1,3}|Continue)\s*$", re.I | re.M)
_CODE = re.compile(r"^\s*(?:def |import |print\s*\(|while |if .+:|\w+\s*=\s*(?:input|int|float|str)\s*\(|using System|Console\.)", re.M)
MIN_CHARS, MAX_CHARS = 350, 9000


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
        band = band_for(activity["criteria"][0], mark)
        out.append({
            "id": "ex_" + hashlib.sha1(f"{activity_id}{answer}".encode()).hexdigest()[:12],
            "unit_id": "unit4", "activity_id": activity_id, "label": activity["label"], "max": activity["max"],
            "answer": answer, "mark": mark, "band": band["band"] if band else 0, "bands": len(activity["criteria"][0]["bands"]),
            "commentary": why[:900], "source": source,
        })
    return tuple(out)


def examples(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT name, rel_path, text_content FROM files WHERE unit_id='unit4' AND doc_type='Examiner report' ORDER BY rel_path DESC"
    ).fetchall()
    seen: dict[str, dict[str, Any]] = {}
    for r in rows:
        series = re.search(r"(?:Examiners?.{0,3} Report|Feedback)\s*\n?\s*(January|June)\s+(20\d\d)|\b(January|June)\s+(20\d\d)", r["text_content"][:1500], re.I)
        label = " ".join(g for g in series.groups() if g) if series else r["name"]
        for e in parse_report(r["text_content"], f"{label} examiner report"):
            seen.setdefault(e["id"], e)
    # A report sometimes prints the same answer twice with different marks. Neither can be trusted.
    texts: dict[str, list[str]] = {}
    for e in seen.values():
        texts.setdefault(re.sub(r"\W+", "", e["answer"].lower())[:700], []).append(e["id"])
    clash = {i for ids in texts.values() if len(ids) > 1 for i in ids}
    return [e for e in seen.values() if e["id"] not in clash]


def anchors(conn: sqlite3.Connection, activity_id: str, answer: str, limit: int = 3) -> list[dict[str, Any]]:
    """One marked answer per band, spread from weakest to strongest, never the answer being marked."""
    squash = lambda text: re.sub(r"\W+", "", text).lower()  # noqa: E731
    own = squash(answer)[:400]
    by_band: dict[int, dict[str, Any]] = {}  # the longest answer in a band shows the standard best
    for e in examples(conn):
        if e["activity_id"] == activity_id and squash(e["answer"])[:400] != own:
            if e["band"] not in by_band or len(e["answer"]) > len(by_band[e["band"]]["answer"]):
                by_band[e["band"]] = e
    picked = [by_band[b] for b in sorted(by_band)]
    if len(picked) > limit:
        picked = [picked[0], picked[len(picked) // 2], picked[-1]]
    return [{**e, "answer": e["answer"][:5500]} for e in picked]
