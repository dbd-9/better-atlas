"""Rubric-driven deterministic evaluation for non-typing HoldMyHand scenarios.

Typing lessons keep their specialised evaluators in holdmyhand.py. Practice
families supply `activity["grading"]` and are graded by these generic rules so
graders never assume a typing exercise. Feedback compares saved work with the
reviewed checklist; it never invents official marks or examiner judgements.
"""
from __future__ import annotations

import re
from typing import Any

from .holdmyhand import _check, _flow_nodes, _has_any, _has_cycle, _reachable  # type: ignore  # circular-safe at call time


def _any_group(text: str, group: list[str]) -> bool:
    low = text.lower()
    for pattern in group:
        try:
            if re.search(pattern, low, re.I):
                return True
        except re.error:
            if pattern.lower() in low:
                return True
    return False


def _logic_checks(text: str, logic: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in logic or []:
        groups = item.get("groups") or []
        hits = [g for g in groups if _any_group(text, g)]
        partial_min = int(item.get("partial_min", 1))
        if groups and len(hits) == len(groups):
            out.append(_check(item["id"], item["label"], "pass", item.get("pass_detail") or "Reviewed evidence found in your answer."))
        elif hits and len(hits) >= partial_min:
            out.append(_check(item["id"], item["label"], "partial", item.get("hint") or "Part of this requirement is shown; add the missing detail."))
        else:
            out.append(_check(item["id"], item["label"], "missing", item.get("hint") or "Add the missing logic for this requirement."))
    return out


# ---------------------------------------------------------------------------
# Flowchart rubric
# ---------------------------------------------------------------------------

def evaluate_flowchart_rubric(lesson: dict[str, Any], activity: dict[str, Any], answer: dict[str, Any], estimate) -> dict[str, Any]:
    nodes, edges = _flow_nodes(answer or {})
    grading = activity.get("grading") or {}
    checks: list[dict[str, Any]] = []
    labels_meta = [(c.get("id"), c.get("label")) for c in activity.get("checks") or []]
    if not nodes:
        for cid, label in labels_meta:
            checks.append(_check(cid or "empty", label or "Flowchart", "missing", "No flowchart shapes yet."))
        return {"checks": checks, "first_error": None, "estimate": estimate(checks), "worked_comparison": grading.get("comparison") or "Compare your chart with the reviewed flowchart."}
    by_id = {str(n["id"]): n for n in nodes}
    label = {str(n["id"]): str(n.get("label") or "") for n in nodes}
    types = {str(n["id"]): str(n.get("type") or "").lower() for n in nodes}
    starts = [i for i in by_id if types[i] in ("start", "terminator") and "start" in label[i].lower()] or [i for i in by_id if types[i] in ("start", "terminator")][:1]
    ends = [i for i in by_id if types[i] in ("end", "terminator") and "end" in label[i].lower()] or [i for i in by_id if types[i] in ("end", "terminator")][-1:]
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
    required_types = set(grading.get("required_types") or ["input", "output", "process", "decision"])
    present = {types[i] for i in by_id}
    if bad_types:
        checks.append(_check("bcs_symbols", "Uses BCS symbols correctly", "partial", f"Unknown shape type on: {', '.join(bad_types[:4])}.", {"nodes": bad_types}))
    elif required_types <= present and has_start_end:
        checks.append(_check("bcs_symbols", "Uses BCS symbols correctly", "pass", "All required BCS shape categories are present."))
    else:
        missing_types = sorted(required_types - present)
        checks.append(_check("bcs_symbols", "Uses BCS symbols correctly", "partial", f"Missing shape category: {', '.join(missing_types)}."))
    out_edges: dict[str, list[dict[str, Any]]] = {}
    for e in edges:
        out_edges.setdefault(str(e["from"]), []).append(e)
    dead = [i for i in by_id if i not in ends and not out_edges.get(i)]
    reachable = _reachable(starts, edges) if starts else set()
    unreachable = [i for i in by_id if i not in reachable and i not in starts]
    end_reach: set[str] = set()
    if ends:
        end_reach = _reachable(ends, [{"from": e["to"], "to": e["from"]} for e in edges])
    no_end = [i for i in by_id if i not in end_reach and i not in ends]
    if not dead and not no_end and has_start_end:
        checks.append(_check("dead_ends", "Every path reaches END with no dead ends", "pass", "All shapes have outgoing links and can reach END."))
    else:
        msg = []
        if dead:
            msg.append(f"Dead end at: {', '.join(dead[:3])}")
        if no_end:
            msg.append(f"Cannot reach END from: {', '.join(no_end[:3])}")
        if unreachable:
            msg.append(f"Not reachable from START: {', '.join(unreachable[:3])}")
        checks.append(_check("dead_ends", "Every path reaches END with no dead ends", "missing" if dead else "partial", "; ".join(msg), {"nodes": list(dict.fromkeys(dead + no_end + unreachable))[:6]}))
    decisions = [i for i in by_id if types[i] == "decision"]
    unlabeled = []
    for d in decisions:
        outs = out_edges.get(d, [])
        if not (len(outs) == 2 and all(re.search(r"\b(yes|no|true|false|y|n)\b", str(e.get("label") or ""), re.I) for e in outs)):
            unlabeled.append(d)
    if decisions and not unlabeled:
        checks.append(_check("labels", "Every decision has two labelled exits (Yes/No)", "pass", f"{len(decisions)} decision(s) have two labelled exits."))
    elif not decisions:
        checks.append(_check("labels", "Every decision has two labelled exits (Yes/No)", "missing", "No decision diamonds found."))
    else:
        checks.append(_check("labels", "Every decision has two labelled exits (Yes/No)", "partial", f"Check exits/labels on: {', '.join(unlabeled[:3])}.", {"nodes": unlabeled}))
    if grading.get("must_cycle") and not _has_cycle(edges):
        checks.append(_check("loop", "Contains a loop that repeats as required", "missing", "No return arrow or loop was found in the chart."))
    all_text = " \n".join(label.values()) + " \n" + " \n".join(str(e.get("label") or "") for e in edges)
    checks.extend(_logic_checks(all_text, grading.get("logic") or []))
    first_error = next((c for c in checks if c["status"] in ("missing", "partial")), None)
    return {
        "checks": checks,
        "first_error": {"id": first_error["id"], "label": first_error["label"], "detail": first_error["detail"], "evidence": first_error.get("evidence")} if first_error else None,
        "estimate": estimate(checks),
        "worked_comparison": grading.get("comparison") or "Compare your chart with the reviewed flowchart.",
    }


# ---------------------------------------------------------------------------
# Pseudocode rubric
# ---------------------------------------------------------------------------

def evaluate_pseudocode_rubric(lesson: dict[str, Any], activity: dict[str, Any], answer: dict[str, Any], estimate) -> dict[str, Any]:
    raw = answer.get("pseudocode") if isinstance(answer, dict) else answer
    if isinstance(raw, list):
        lines = [str(x.get("text") if isinstance(x, dict) else x) for x in raw]
    else:
        lines = str(raw or "").splitlines()
    text = "\n".join(lines)
    grading = activity.get("grading") or {}
    checks: list[dict[str, Any]] = []
    if not text.strip():
        for c in activity.get("checks") or []:
            checks.append(_check(c["id"], c["label"], "missing", "No pseudocode yet."))
        return {"checks": checks, "first_error": {"id": "empty", "label": "Write pseudocode", "detail": "The editor is empty."}, "estimate": estimate(checks), "worked_comparison": grading.get("comparison") or "Use the worked pseudocode as a model and write your own."}
    indented = sum(1 for ln in lines if ln[:1] in (" ", "\t") and ln.strip())
    min_indent = int(grading.get("min_indented_lines", 3))
    if indented >= min_indent:
        checks.append(_check("indentation", "Blocks are consistently indented", "pass", f"{indented} indented lines show hierarchy."))
    elif indented > 0:
        checks.append(_check("indentation", "Blocks are consistently indented", "partial", "Some indentation exists; indent every line inside loops/IF blocks."))
    else:
        checks.append(_check("indentation", "Blocks are consistently indented", "missing", "Indent lines inside loops and IF blocks."))
    if grading.get("requires_loop"):
        has_loop = bool(re.search(r"\b(repeat|while|for|do)\b", text, re.I))
        checks.append(_check("loop", "Uses iteration to repeat work", "pass" if has_loop else "missing", "Loop keywords found." if has_loop else "Add a loop (WHILE/REPEAT/FOR) for the repeated process."))
    checks.extend(_logic_checks(text, grading.get("logic") or []))
    # Keep activity check order where ids match.
    order = {c.get("id"): i for i, c in enumerate(activity.get("checks") or [])}
    checks.sort(key=lambda c: order.get(c["id"], 999))
    first_error = next((c for c in checks if c["status"] in ("missing", "partial")), None)
    return {
        "checks": checks,
        "first_error": {"id": first_error["id"], "label": first_error["label"], "detail": first_error["detail"]} if first_error else None,
        "estimate": estimate(checks),
        "worked_comparison": grading.get("comparison") or "The worked pseudocode shows the required sequence, selection, iteration and outputs.",
    }


# ---------------------------------------------------------------------------
# Test plan rubric
# ---------------------------------------------------------------------------

def _genuine_evidence(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    if entry.get("simulated") is True or entry.get("illustrative") is True or entry.get("prefilled") is True or entry.get("batch_prefilled") is True:
        return False
    if str(entry.get("source") or "").lower() in ("illustrative", "simulated", "demo", "fixture"):
        return False
    return bool(str(entry.get("stdout") or "").strip() or str(entry.get("output") or "").strip() or entry.get("source") in ("server", "offline", "interactive"))


def evaluate_testplan_rubric(lesson: dict[str, Any], activity: dict[str, Any], answer: dict[str, Any], state: dict[str, Any], estimate) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    if isinstance(answer, dict):
        rows = [r for r in (answer.get("rows") or []) if isinstance(r, dict)]
    elif isinstance(answer, list):
        rows = [r for r in answer if isinstance(r, dict)]
    grading = activity.get("grading") or {}
    checks: list[dict[str, Any]] = []
    if not rows:
        for c in activity.get("checks") or []:
            checks.append(_check(c["id"], c["label"], "missing", "No test rows yet."))
        return {"checks": checks, "first_error": {"id": "empty", "label": "Add test rows", "detail": "The test plan is empty."}, "estimate": estimate(checks), "worked_comparison": grading.get("comparison") or "Start with normal, abnormal and boundary tests."}

    def row_text(r: dict[str, Any]) -> str:
        return " ".join(str(r.get(k) or "") for k in ("purpose", "data", "expected", "actual", "comments", "type", "test_type")).lower()

    all_text = " ".join(row_text(r) for r in rows)
    all_data = " ".join(str(r.get("data") or "") for r in rows)
    normal = sum(1 for r in rows if "normal" in row_text(r) or "normal" in str(r.get("type") or "").lower())
    abnormal_words = grading.get("abnormal_words") or ["abc", "non-numeric", "decimal", "blank", "invalid", "digit", "reject", "over", "declined", "not collected", "text"]
    extreme_words = grading.get("extreme_words") or ["minimum", "maximum", "boundary", "exact", "threshold", "last", "limit"]
    abnormal = sum(1 for r in rows if "abnormal" in row_text(r) or _has_any(row_text(r), abnormal_words))
    extreme = sum(1 for r in rows if "extreme" in row_text(r) or "boundary" in row_text(r) or _has_any(row_text(r), extreme_words))
    need = grading.get("min_rows") or 6
    req = grading.get("required_types") or {"normal": 1, "abnormal": 2, "extreme": 2}
    coverage_ok = len(rows) >= need and normal >= req.get("normal", 1) and abnormal >= req.get("abnormal", 2) and extreme >= req.get("extreme", 2)
    if coverage_ok:
        checks.append(_check("coverage", "Includes normal, abnormal and extreme data", "pass", f"{len(rows)} rows: {normal} normal, {abnormal} abnormal, {extreme} extreme."))
    elif len(rows) >= max(3, need - 2) and (normal + abnormal + extreme) >= 3:
        checks.append(_check("coverage", "Includes normal, abnormal and extreme data", "partial", f"Add more coverage: {len(rows)} rows so far; include normal, abnormal and extreme cases."))
    else:
        checks.append(_check("coverage", "Includes normal, abnormal and extreme data", "missing", "Add a thorough range of normal, abnormal and extreme tests."))
    boundaries = [str(v) for v in (grading.get("boundary_values") or [])]
    hits = [v for v in boundaries if re.search(rf"(?<![\d.]){re.escape(v)}(?![\d.])", all_data)]
    if boundaries:
        if len(hits) >= len(boundaries):
            checks.append(_check("boundaries", "Covers the boundary values", "pass", f"Boundary values found: {', '.join(hits)}."))
        elif len(hits) >= max(1, len(boundaries) // 2):
            checks.append(_check("boundaries", "Covers the boundary values", "partial", f"Found {', '.join(hits)}; include all boundary values: {', '.join(boundaries)}."))
        else:
            checks.append(_check("boundaries", "Covers the boundary values", "missing", f"Test the boundary values: {', '.join(boundaries)}."))
    generic = []
    specific = 0
    for r in rows:
        exp = str(r.get("expected") or "").strip()
        if len(exp) < 12 or re.fullmatch(r"(works?|pass(es)?|ok|correct|as expected|fine)[.! ]*", exp, re.I):
            generic.append(r.get("number") or r.get("id") or "row")
        else:
            specific += 1
    if specific >= max(1, len(rows) - 1):
        checks.append(_check("specific_expected", "Expected results are specific, not generic 'works'", "pass", f"{specific} of {len(rows)} expected results are specific."))
    elif specific:
        checks.append(_check("specific_expected", "Expected results are specific, not generic 'works'", "partial", f"Make expected results specific in rows: {', '.join(str(x) for x in generic[:5])}."))
    else:
        checks.append(_check("specific_expected", "Expected results are specific, not generic 'works'", "missing", "State the exact expected outputs, values and messages for each test."))
    checks.extend(_logic_checks(all_text, grading.get("logic") or []))
    actual_filled = [r for r in rows if str(r.get("actual") or "").strip()]
    evidence = [e for e in (state.get("run_evidence") or []) if _genuine_evidence(e)]
    if actual_filled and not evidence:
        checks.append(_check("evidence_integrity", "Actual results only come from real runs; no invented evidence", "partial", "Actual results are filled in but no saved run is attached. Run the program and attach genuine output; never invent evidence."))
    else:
        checks.append(_check("evidence_integrity", "Actual results only come from real runs; no invented evidence", "pass", "Expected and actual results are separate; no fabricated evidence detected." if not actual_filled or evidence else "Expected results are ready for real runs."))
    first_error = next((c for c in checks if c["status"] in ("missing", "partial")), None)
    return {
        "checks": checks,
        "first_error": {"id": first_error["id"], "label": first_error["label"], "detail": first_error["detail"]} if first_error else None,
        "estimate": estimate(checks),
        "worked_comparison": grading.get("comparison") or "The worked plan includes normal, abnormal and extreme data with specific expected results. Actual Result must come from real runs.",
    }


# ---------------------------------------------------------------------------
# Evaluation / writing rubric
# ---------------------------------------------------------------------------

def _section_text(data: Any, keys: list[str] | None) -> str:
    if not keys:
        if isinstance(data, dict):
            return " ".join(_flat(v) for v in data.values())
        return _flat(data)
    if isinstance(data, dict):
        parts = []
        for k in keys:
            v = data.get(k)
            if v:
                parts.append(_flat(v))
        return " ".join(parts)
    return _flat(data)


def _flat(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    if isinstance(v, (int, float, bool)):
        return str(v)
    if isinstance(v, list):
        return " ".join(_flat(x) for x in v)
    if isinstance(v, dict):
        return " ".join(_flat(x) for x in v.values())
    return str(v)


def evaluate_writing_rubric(lesson: dict[str, Any], activity: dict[str, Any], answer: Any, state: dict[str, Any], estimate) -> dict[str, Any]:
    grading = activity.get("grading") or {}
    if isinstance(answer, dict):
        data: Any = answer
        text = _flat(answer)
    else:
        data = answer
        text = str(answer or "")
    checks: list[dict[str, Any]] = []
    if not text.strip():
        for c in activity.get("checks") or []:
            checks.append(_check(c["id"], c["label"], "missing", "Nothing written yet."))
        return {"checks": checks, "first_error": {"id": "empty", "label": "Start writing", "detail": "Use the worked structure and write your own answer."}, "estimate": estimate(checks), "worked_comparison": grading.get("comparison") or "See the worked example and the step-by-step guidance."}
    for part in grading.get("parts") or []:
        src = _section_text(data, part.get("source_keys"))
        # Whole-answer fallback when a learner stores the answer as plain text.
        source = src if src.strip() else text
        groups = part.get("groups") or []
        hits = [g for g in groups if _any_group(source, g)]
        min_hits = int(part.get("pass_min") or len(groups))
        partial_min = int(part.get("partial_min", 1))
        if groups and len(hits) >= min_hits and len(hits) > 0:
            status = "pass"
        elif hits and len(hits) >= partial_min:
            status = "partial"
        else:
            status = "missing"
        detail = part.get("pass_detail") or "Evidence found." if status == "pass" else part.get("hint") or "Add specific evidence for this part."
        checks.append(_check(part["id"], part["label"], status, detail))
        if part.get("forbid"):
            forb = part["forbid"]
            bad = any(_any_group(source, g) for g in forb)
            if bad:
                checks[-1] = _check(part["id"], part["label"], "partial", part.get("forbid_detail") or part.get("hint") or "Remove the unsupported claim.")
    first_error = next((c for c in checks if c["status"] in ("missing", "partial")), None)
    return {
        "checks": checks,
        "first_error": {"id": first_error["id"], "label": first_error["label"], "detail": first_error["detail"]} if first_error else None,
        "estimate": estimate(checks),
        "worked_comparison": grading.get("comparison") or "Compare your writing against the worked answer section by section. Writing feedback is a checklist; where a check cannot judge validity, the result stays unassessed and no mark is invented.",
    }
