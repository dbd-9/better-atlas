"""First-run imports share the Library's files, search index and pack lifecycle."""
from __future__ import annotations

import re
import sqlite3
from typing import Any

from . import ai
from .planner import MARK_FIELDS

AUTO_SORT = 0.90
# Only recognise explicit scores with a plausible denominator, never bare numbers.
_SCORE = re.compile(r"(?<![\w./-])(\d{1,2}(?:\.\d+)?)\s*(?:/|out of)\s*(66|68|36|30|10|24|12|6)(?![\d/]|\.\d)", re.I)
_LABELS = {
    "unit3": {"part_a": r"part\s*a\b", "part_b": r"part\s*b\b"},
    "unit4": {
        "flowchart": r"flow[\s-]*chart|activity\s*1\b",
        "pseudocode": r"p(?:seudo|suedo)[\s-]*code|activity\s*2\b",
        "test_plan": r"test[\s-]?plan|activity\s*3\b",
        "program": r"program(?:ming)?\b|python|activity\s*4\b",
        "testing": r"testing(?:\s+evidence)?|activity\s*4\b",
        "evaluation": r"evaluation|activity\s*5\b",
    },
}
_UNIT_BY_LIMIT = {66: "unit3", 68: "unit4"}

# ---------------------------------------------------------------------------
# Context guards: reference material must never be read as a learner's result.
# ---------------------------------------------------------------------------

_ABBREV = re.compile(r"\b(e\.g|i\.e|etc|vs|approx|max|min)\.\s", re.I)
_SENTENCE_SPLIT = re.compile(r"[.!?;]\s+")

# Filenames that describe reference documents rather than a learner's results.
_NAME_REFERENCE = re.compile(
    r"\b(?:grade\s*boundar(?:y|ies)|boundar(?:y|ies)|thresholds?|cut\s*-?\s*offs?|"
    r"mark(?:ing)?\s*-?\s*schemes?|markschemes?|worked\s+examples?|exemplars?|"
    r"grade\s+calculators?|grade\s+scales?|band\s+descriptors?|answer\s+keys?|model\s+answers?)\b"
)
_NAME_REPORT = re.compile(r"\b(?:marks?|results?|scores?|grades?|feedback|reports?|transcripts?)\b")
_RESULT_TEXT = re.compile(
    r"\b(?:scored|achieved|was\s+awarded|awarded|"
    r"my\s+(?:marks?|scores?|grades?|results?|total)|"
    r"results?\s*(?:[:=.]|are\b|is\b|for\b|in\s+unit)|"
    r"scores?\s*(?:[:=.]|are\b|is\b)|"
    r"(?:exam|mock|test|unit\s*[34]|overall|final|module)\s+(?:results?|scores?|marks?|grade)\b|"
    r"total\s*(?:marks?|score)?\s*(?:is\b|of\b|=|:)|"
    r"final\s+(?:marks?|score|total|grade)\b|"
    r"overall\s+(?:marks?|score|total|grade)\b|"
    r"grade\s*(?:[:=]|is\s+[a-eu]\b))",
    re.I,
)

# Boundary / threshold wording around a score.
_BOUNDARY_STRONG = re.compile(
    r"\b(?:boundar(?:y|ies)|thresholds?|cut\s*-?\s*offs?|pass\s+marks?|passing\s+(?:marks?|scores?)|"
    r"minimum\s+(?:marks?|scores?)|required\s+(?:marks?|scores?)|grade\s+bands?|"
    r"(?:distinction|merit|pass|near\s+pass|grade\s*[a-eu1-4])\s+(?:grade\s+)?(?:boundar(?:y|ies)|thresholds?|marks?|scores?))\b"
)
_GRADE_WORD = re.compile(r"\b(?:distinction|merit|near\s+pass|pass|fail|grade\s*[a-eu1-4])\b")
_REQUIREMENT_WORD = re.compile(
    r"\b(?:needs?|needed|requires?|required|to\s+(?:get|achieve|reach|obtain)|"
    r"for\s+(?:a\s+|an\s+|the\s+)?(?:distinction|merit|pass|grade)|"
    r"worth|available|allocated|max(?:imum)?|at\s+least|minimum)\b"
)
# A grade label sitting immediately before the score, e.g. "Distinction: 55/68".
_GRADE_EDGE = re.compile(
    r"(?:^|\s)(?:distinction|merit|near\s+pass|pass(?:\s+marks?)?|fail|grade(?:\s*[a-eu1-4])?|[dmpnu])\s*"
    r"(?:(?:grade|boundar(?:y|ies)|thresholds?|marks?|scores?|level|band)\s*)*"
    r"(?:[:=(\[\-–—]|of\b|is\b|at\b)?\s*$"
)
_GRADE_REQUIREMENT_SUFFIX = re.compile(
    r"^\s*(?:is\s+|are\s+)?(?:needed|required|needs?|for)\b.*\b(?:distinction|merit|near\s+pass|pass|grade\s*[a-eu])\b|"
    r"^\s*(?:for|to\s+(?:get|achieve|reach|obtain))\s+(?:a\s+|an\s+|the\s+)?(?:distinction|merit|near\s+pass|pass|grade\s*[a-eu])\b|"
    r"^\s*(?:needed|required)\s+to\s+(?:pass|achieve|get|reach|obtain)\b",
    re.I,
)

# Targets, predictions and aspirations.
_TARGET = re.compile(
    r"\b(?:targets?|targeted|goals?|aspir(?:e|es|ed|ing|ation|ations|ational)?|aim(?:s|ed|ing)?|"
    r"want(?:s|ing)?|hop(?:e|es|ing|eful(?:ly)?)|wishes|wish|predict(?:s|ed|ion|ions)?|projected|projections?|"
    r"forecast(?:ed|s)?|estimat(?:ed|es?|ion|ions)?|expected)\b"
)
_TARGET_SUFFIX = re.compile(
    r"^\s*(?:is|was|as|would\s+be)?\s*(?:my|the|our|a|an)?\s*"
    r"(?:target|goal|aim|aspiration)(?:\s+(?:grade|score|marks?))?\b"
)

# Worked examples, mark schemes and hypotheticals.
_EXAMPLE = re.compile(
    r"(?:\be\.\s?g\.?|\beg\b|\bfor\s+example\b|\bfor\s+instance\b|\bexamples?\b|"
    r"\bworked\s+(?:examples?|answers?|solutions?|responses?|through)\b|"
    r"\bsample\s+(?:answer|response|result|report|script)\b|\bmodel\s+answers?\b|\bexemplars?\b|"
    r"\bdemonstration\b|\bpractice\s+(?:question|paper|test)\b|\bhypothetical(?:ly)?\b|"
    r"\bsuppose\b|\bsupposing\b|\bimagine\b|\bassum(?:e|ing)\b|\billustrat(?:e|ed|ing|ion)\b|"
    r"\bmark(?:ing)?\s*-?\s*schemes?\b|\bmarkschemes?\b)"
)
_EXAMPLE_SUFFIX = re.compile(r"^\s*,?\s*(?:for\s+example\b|for\s+instance\b|e\.\s?g\.?|as\s+an\s+example\b)", re.I)
_REFERENCE_WINDOW = re.compile(
    r"\b(?:worked\s+examples?|mark\s*schemes?|marking\s+schemes?|grade\s+boundar(?:y|ies)|"
    r"band\s+descriptors?|sample\s+(?:answer|response|result|report|script)|model\s+answers?|exemplars?|"
    r"for\s+example\b|for\s+instance\b)\b|\be\.\s?g\.?(?!\w)|\beg\b"
)
_RESULT_RESET = re.compile(
    r"\b(?:my\s+(?:results?|marks?|scores?|grades?|total)|i\s+(?:scored|got|achieved|received)|"
    r"actual\s+(?:results?|scores?|marks?)|real\s+(?:results?|scores?|marks?)|"
    r"results?\s*[:=]|feedback\s*[:=])\b"
)
_HYPOTHETICAL = re.compile(
    r"\b(?:if|whether)\b|\b(?:suppose|supposing|imagine|assuming)\b|"
    r"\b(?:would|should|could|might)\s+(?:be|get|score|scoring|achieve|reach|obtain|have)\b|"
    r"\b(?:a|the|any)\s+(?:student|learner)\s+(?:who\s+)?(?:scores|scoring|gets|getting|achieves|achieving|would)\b"
)
_HYPOTHETICAL_SUFFIX = re.compile(
    r"^\s*,?\s*(?:would|could|might|should)\b|\bwould\s+(?:be|get|score|achieve|mean|give|count)\b"
)
_ALLOCATION_PREFIX = re.compile(
    r"\b(?:worth|allocated|available|max(?:imum)?\.?|full\s+marks?|possible)\s*(?:marks?\s*)?(?:of\s*)?$"
)
_ALLOCATION_SUFFIX = re.compile(
    r"^\s*(?:marks?\s+available\b|available\b|is\s+worth\b|worth\s+\d|max(?:imum)?\b)"
)

# Labels that mark a score as a reported learner total.
_TOTAL_LABEL = re.compile(
    r"\b(?:total(?:\s+(?:mark|marks|score))?|overall(?:\s+(?:mark|marks|score|total))?|"
    r"final(?:\s+(?:mark|marks|score|total|grade))?|results?|scores?|marks?|grades?|"
    r"scored|achieved|achievement|awarded|award|received|got)\s*"
    r"(?:(?:is|are|was|were|of)\s*)?[:=\-–—]?\s*$"
)
_UNIT_LABEL = re.compile(r"\bunit\s*[34]\b[\s.:=\-–—]*$")


def _collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _clause_before(text: str, start: int, limit: int = 120) -> str:
    raw = text[max(0, start - limit):start]
    raw = _ABBREV.sub(lambda m: m.group(1).lower().replace(".", "") + " ", raw)
    raw = _collapse(raw)
    if not raw:
        return ""
    return _SENTENCE_SPLIT.split(raw)[-1]


def _clause_after(text: str, end: int, limit: int = 70) -> str:
    raw = text[end:end + limit]
    raw = _ABBREV.sub(lambda m: m.group(1).lower().replace(".", "") + " ", raw)
    raw = _collapse(raw)
    if not raw:
        return ""
    return re.split(r"[.!?](?:\s|$)", raw, maxsplit=1)[0].strip()


def _segment(clause: str) -> str:
    """The part of a sentence immediately governing this score (after commas/conjunctions)."""
    parts = [p for p in re.split(r"(?:[,;]\s*|\s+(?:and|but)\b\s*)", clause) if p.strip()]
    return parts[-1].strip() if parts else clause


def _boundary_in_clause(clause: str, local: str) -> bool:
    if _BOUNDARY_STRONG.search(local):
        return True
    last = None
    for last in _BOUNDARY_STRONG.finditer(clause):
        pass
    if last is None:
        return False
    # A list ("...Distinction 55/68, Merit 41/68") stays reference material; a new
    # learner result after "and I scored..." does not.
    tail = clause[last.end():]
    return not re.search(
        r"\b(?:i|we)\s+(?:scored|got|achieved|received)\b|"
        r"\b(?:learner|student)\s+(?:scored|achieved|got|received)\b|"
        r"\bmy\s+(?:results?|marks?|scores?|grades?|total)\b|"
        r"\b(?:actually|really)\s+(?:scored|got|achieved)\b",
        tail,
    )


def _in_reference_window(window: str) -> bool:
    last_end = None
    for match in _REFERENCE_WINDOW.finditer(window):
        last_end = match.end()
    if last_end is None:
        return False
    # An explicit "my result: / I scored / results:" later in the window starts a genuine result.
    return not _RESULT_RESET.search(window[last_end:])


def _excluded_context(clause: str, suffix: str, window: str) -> bool:
    """True when the surrounding wording describes reference material, not a result."""
    local = _segment(clause)
    if _in_reference_window(window):
        return True
    if _boundary_in_clause(clause, local) or _BOUNDARY_STRONG.search(suffix):
        return True
    if _GRADE_EDGE.search(local):
        return True
    if _GRADE_WORD.search(local) and _REQUIREMENT_WORD.search(local):
        return True
    if _GRADE_REQUIREMENT_SUFFIX.search(suffix):
        return True
    if _TARGET.search(local) or _TARGET_SUFFIX.search(suffix):
        return True
    if _EXAMPLE.search(local) or _EXAMPLE_SUFFIX.search(suffix):
        return True
    if _HYPOTHETICAL.search(local) or _HYPOTHETICAL_SUFFIX.search(suffix):
        return True
    if _ALLOCATION_PREFIX.search(local) or _ALLOCATION_SUFFIX.search(suffix):
        return True
    return False


def _is_total_labelled(clause: str, near: str) -> bool:
    return bool(_TOTAL_LABEL.search(_segment(clause)) or _UNIT_LABEL.search(near))


def _component_unit(limit: int) -> str | None:
    """The unit whose breakdown uses this denominator (unit3 36/30, unit4 10/6/24/12)."""
    for unit, fields in MARK_FIELDS.items():
        if any(field["max"] == limit for field in fields):
            return unit
    return None


def _component_label(unit: str, limit: int, before: str, after_raw: str) -> tuple[str | None, int]:
    """Return (component key, characters after the score consumed by a suffix label)."""
    fields = MARK_FIELDS[unit]
    possible = [f["key"] for f in fields if f["max"] == limit]
    labels = [(m.end(), key) for key in possible for m in re.finditer(_LABELS[unit][key], before)]
    if labels:
        return max(labels)[1], 0
    # Accept an immediately following label such as "7/10 for the flowchart" or "7/10 (flowchart)".
    suffix = re.match(
        r"\s*(?:(?:for|in|on)\s+)?(?:the\s+)?(?:\(\s*)?(" + "|".join(_LABELS[unit][key] for key in possible) + r")",
        after_raw, re.I,
    ) if possible else None
    if suffix:
        matched_text = suffix.group(1).lower()
        for key in possible:
            if re.search(_LABELS[unit][key], matched_text):
                return key, suffix.end()
    return None, 0


def detect_marks(name: str, text: str, unit_id: str) -> list[dict[str, Any]]:
    """Propose learner scores for review.

    Only explicit scores with a plausible denominator are considered. Grade
    boundaries, thresholds, targets, mark schemes, worked examples, hypotheticals
    and reference documents are never treated as learner results. Ambiguous or
    contradictory evidence stays below the 90% auto-apply threshold (or is
    excluded), partial breakdowns contain only detected components, and a
    suggestion is never emitted without a total or at least one component.
    """
    if not text or unit_id not in MARK_FIELDS:
        return []
    clean_name = re.sub(r"[_\-]+", " ", name.lower())
    if _NAME_REFERENCE.search(clean_name):
        # Boundary tables, mark schemes, worked examples and grade calculators are reference material.
        return []
    # A target or sample document can also include a real result. Ask the learner
    # to confirm it even when an individual line looks like a labelled total.
    review_name = bool(_TARGET.search(clean_name) or _EXAMPLE.search(clean_name))
    report = bool(_NAME_REPORT.search(clean_name)) or bool(_RESULT_TEXT.search(text[:2500]))
    matches = list(_SCORE.finditer(text))
    if not matches:
        return []

    units: dict[str, dict[str, Any]] = {
        unit: {"totals": {}, "scores": {}, "conflicted": set(), "conflict": False}
        for unit in MARK_FIELDS
    }
    foreign_component: set[str] = set()
    prev_suffix_end = 0

    for match in matches:
        value = float(match[1])
        limit = int(match[2])
        own_suffix_end = match.end()
        if value > limit:
            prev_suffix_end = match.end()
            continue
        clause = _clause_before(text, match.start())
        suffix = _clause_after(text, match.end())
        window = _collapse(text[max(0, match.start() - 250):match.start()])
        excluded = _excluded_context(clause, suffix, window)
        # Labels ahead of this score only count up to the previous score and its trailing label.
        near = _collapse(text[max(prev_suffix_end, match.start() - 65):match.start()])
        if limit in _UNIT_BY_LIMIT:
            if not excluded:
                unit = _UNIT_BY_LIMIT[limit]
                entry = units[unit]["totals"].setdefault(value, {"labelled": False})
                entry["labelled"] |= _is_total_labelled(clause, near)
        else:
            unit = _component_unit(limit)
            if unit is not None:
                key, consumed = _component_label(unit, limit, near, text[match.end():match.end() + 32])
                if consumed:
                    own_suffix_end = match.end() + consumed
                if key is not None and not excluded:
                    if unit != unit_id:
                        foreign_component.add(unit)
                    else:
                        state = units[unit]
                        if key not in state["conflicted"]:
                            existing = state["scores"].get(key)
                            if existing is None:
                                state["scores"][key] = {"value": value}
                            elif existing["value"] != value:
                                # Duplicate, different scores for the same component cannot be
                                # trusted: drop the component rather than guessing or inventing blanks.
                                state["conflicted"].add(key)
                                state["scores"].pop(key, None)
                                state["conflict"] = True
        prev_suffix_end = own_suffix_end

    units_with_data = [u for u, st in units.items() if st["totals"] or st["scores"]]
    mixed = len(units_with_data) > 1 or bool(foreign_component - {unit_id})
    result: list[dict[str, Any]] = []

    for unit in ("unit3", "unit4"):
        state = units[unit]
        totals = sorted(state["totals"])
        scores = {key: float(entry["value"]) for key, entry in state["scores"].items()}
        if not totals and not scores:
            continue
        fields = MARK_FIELDS[unit]
        complete = len(scores) == len(fields)
        known_sum = round(sum(scores.values()), 1)
        available = sum(field["max"] for field in fields if field["key"] not in scores)

        def confidence(*, total: float | None, labelled: bool, complete_breakdown: bool,
                       conflict: bool) -> float:
            uncertain = (
                conflict or mixed or review_name or unit != unit_id or len(totals) > 1
                or not (report or labelled or complete_breakdown)
            )
            if uncertain:
                return 0.6
            if total is None:
                return 0.8
            if labelled or complete_breakdown:
                return 0.97
            return 0.93

        if totals:
            for total in totals:
                # A total must be reachable with the marks left in the missing parts.
                # With a full breakdown, both bounds equal the component sum.
                possible = known_sum <= round(total, 1) <= round(known_sum + available, 1)
                conflict = state["conflict"] or not possible
                breakdown = scores if complete and len(totals) == 1 and not conflict else {}
                labelled = state["totals"][total]["labelled"]
                conf = confidence(
                    total=total, labelled=labelled,
                    complete_breakdown=complete and not conflict and len(totals) == 1,
                    conflict=conflict,
                )
                result.append({
                    "unit_id": unit, "total": float(total), "confidence": conf,
                    "breakdown": breakdown, "source": name,
                })
        elif complete:
            conf = confidence(total=known_sum, labelled=False, complete_breakdown=True, conflict=state["conflict"])
            result.append({
                "unit_id": unit, "total": float(known_sum), "confidence": conf,
                "breakdown": scores, "source": name,
            })
        elif scores:
            # Partial reports keep only genuinely detected components, never blanks or zeros.
            conf = confidence(total=None, labelled=True, complete_breakdown=False, conflict=state["conflict"])
            result.append({
                "unit_id": unit, "total": None, "confidence": conf,
                "breakdown": scores, "source": name,
            })

    # Never hand back an actionable suggestion with neither a total nor a component.
    return [c for c in result if c["total"] is not None or c["breakdown"]]


def setup_files(conn: sqlite3.Connection) -> dict[str, Any]:
    files, candidates = [], []
    for row in conn.execute(
        """SELECT f.id, f.name, f.unit_id, f.sort_status, f.confidence, f.sort_reason, f.text_content,
                  f.ext, f.preview_type FROM files f JOIN source_packs p ON f.pack_id=p.id
           WHERE p.kind='setup' ORDER BY (f.sort_status='pending') DESC, f.rowid"""
    ):
        file = dict(row)
        text = file.pop("text_content")
        if file["sort_status"] == "confirmed":
            candidates.extend(detect_marks(file["name"], text, file["unit_id"]))
        files.append(file)
    return {"files": files, "candidates": candidates}


def sort_starters(conn: sqlite3.Connection, pack_id: str, target: str, use_ai: bool) -> int:
    """Only setup can auto-confirm. Regular Library uploads retain the existing review process."""
    if target in MARK_FIELDS:
        conn.execute(
            """UPDATE files SET assignment=CASE WHEN unit_id=? THEN assignment ELSE ? END,
               topic=CASE WHEN unit_id=? THEN topic ELSE 'General' END,
               unit_id=?, confidence=1, sort_status='confirmed', sort_reason='You chose this unit.'
               WHERE pack_id=?""",
            (target, f"Unit {target[-1]} materials", target, target, pack_id),
        )
        conn.execute("UPDATE chunks SET unit_id=? WHERE file_id IN (SELECT id FROM files WHERE pack_id=?)",
                     (target, pack_id))
        return 0
    refined = 0
    if use_ai:
        uncertain = [r[0] for r in conn.execute(
            "SELECT id FROM files WHERE pack_id=? AND (unit_id='inbox' OR confidence<?)", (pack_id, AUTO_SORT)
        )]
        refined = ai.classify_files_ai(conn, uncertain, max_files=40)
    conn.execute(
        """UPDATE files SET sort_status=CASE WHEN unit_id='exams' THEN 'confirmed'
           WHEN unit_id IN ('unit3','unit4') AND confidence>=? THEN 'confirmed' ELSE 'pending' END WHERE pack_id=?""", (AUTO_SORT, pack_id),
    )
    # A ZIP is only a container: the files inside it are what need reviewing.
    conn.execute(
        """UPDATE files SET sort_status=CASE WHEN unit_id IN ('unit3','unit4','exams') THEN 'confirmed' ELSE 'inbox' END
           WHERE pack_id=? AND ext='zip' AND preview_type='archive'
           AND EXISTS (SELECT 1 FROM files c WHERE c.pack_id=files.pack_id AND c.ext!='zip')""", (pack_id,),
    )
    return refined
