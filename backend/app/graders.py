from __future__ import annotations

import re
from collections import defaultdict, deque
from typing import Any

from .generators import DEFAULT_SOLAR_PARAMS, fmt_num, gbp, power_pattern, public_bands


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

YES_TOKENS = {"yes", "y"}
NO_TOKENS = {"no", "n"}


def _norm_label(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _low(value: Any) -> str:
    return _norm_label(value).lower()


def _status(got: float) -> str:
    if got >= 0.85:
        return "pass"
    if got > 0:
        return "partial"
    return "fail"


def _check(cid: str, label: str, got: float, weight: float, hint: str, detail: str = "") -> dict[str, Any]:
    got = max(0.0, min(1.0, got))
    return {
        "id": cid, "label": label, "got": round(got, 2), "weight": weight,
        "status": _status(got), "hint": hint, "detail": detail,
    }


def _band_for(score: float) -> str:
    if score >= 9:
        return "Distinction-ready"
    if score >= 7:
        return "Strong pass — nearly there"
    if score >= 5:
        return "Developing"
    if score >= 3:
        return "Getting started"
    return "Needs rebuilding"


def _words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9£]+", text or ""))


def _lines(text: str) -> list[str]:
    return [ln.strip(" \t-•*") for ln in (text or "").splitlines() if ln.strip(" \t-•*")]


def _has_any(text: str, words: list[str]) -> bool:
    low = (text or "").lower()
    return any(w in low for w in words)


def _has_placeholder(text: str) -> bool:
    return bool(re.search(r"\[[^\]]{2,}\]|\bTBD\b|\bTODO\b|lorem ipsum", text or "", re.I))


# ---------------------------------------------------------------------------
# Flowchart grader
# ---------------------------------------------------------------------------

NODE_TYPES = {"start", "end", "io", "process", "decision", "connector", "document", "database"}


def _graph_metrics(nodes: list[dict], edges: list[dict]) -> dict[str, Any]:
    ids = {n["id"] for n in nodes}
    valid_edges = [e for e in edges if e.get("from") in ids and e.get("to") in ids and e.get("from") != e.get("to") or (e.get("from") in ids and e.get("to") in ids)]
    adj: dict[str, list[dict]] = defaultdict(list)
    rev: dict[str, list[str]] = defaultdict(list)
    for e in valid_edges:
        adj[e["from"]].append(e)
        rev[e["to"]].append(e["from"])

    starts = [n["id"] for n in nodes if n.get("type") == "start"]
    ends = [n["id"] for n in nodes if n.get("type") == "end"]

    def reachable_from(sources: list[str]) -> set[str]:
        seen = set(sources)
        q = deque(sources)
        while q:
            u = q.popleft()
            for e in adj.get(u, []):
                v = e["to"]
                if v not in seen:
                    seen.add(v)
                    q.append(v)
        return seen

    from_start = reachable_from(starts)
    can_reach_end = set(ends)
    q = deque(ends)
    while q:
        u = q.popleft()
        for p in rev.get(u, []):
            if p not in can_reach_end:
                can_reach_end.add(p)
                q.append(p)

    def can_reach(src: str, dst: str, limit: int = 40) -> bool:
        q2 = deque([(src, 0)])
        seen = {src}
        while q2:
            u, d = q2.popleft()
            if u == dst:
                return True
            if d >= limit:
                continue
            for e in adj.get(u, []):
                v = e["to"]
                if v not in seen:
                    seen.add(v)
                    q2.append((v, d + 1))
        return False

    return {
        "ids": ids, "valid_edges": valid_edges, "adj": adj, "rev": rev,
        "starts": starts, "ends": ends, "from_start": from_start,
        "can_reach_end": can_reach_end, "can_reach": can_reach,
    }


def _outgoing(adj: dict[str, list[dict]], node_id: str) -> list[dict]:
    return adj.get(node_id, [])


def _edge_label_kind(label: Any) -> str | None:
    raw = _low(label)
    cleaned = re.sub(r"[^a-z/ ]", " ", raw).strip()
    parts = [p.strip() for p in re.split(r"[/,|]", cleaned) if p.strip()]
    if not parts:
        return None
    if len(parts) == 1:
        if parts[0] in YES_TOKENS:
            return "yes"
        if parts[0] in NO_TOKENS:
            return "no"
    # "yes/no" on one edge is not acceptable
    return None


def grade_flowchart(scenario: dict[str, Any], nodes: list[dict], edges: list[dict]) -> dict[str, Any]:
    nodes = [
        {"id": str(n.get("id")), "type": n.get("type") if n.get("type") in NODE_TYPES else "process", "label": _norm_label(n.get("label"))}
        for n in nodes if n.get("id") is not None
    ]
    edges = [
        {"id": str(e.get("id") or f"{e.get('from')}->{e.get('to')}"), "from": str(e.get("from")), "to": str(e.get("to")), "label": _norm_label(e.get("label"))}
        for e in edges
    ]
    m = _graph_metrics(nodes, edges)
    adj = m["adj"]
    valid_edges = m["valid_edges"]
    by_type: dict[str, list[dict]] = defaultdict(list)
    for n in nodes:
        by_type[n["type"]].append(n)
    all_text = " ".join(n["label"] for n in nodes) + " " + " ".join(e["label"] for e in valid_edges)
    all_low = all_text.lower()

    isolated = [n["id"] for n in nodes if n["type"] not in ("start", "end") and not adj.get(n["id"]) and not m["rev"].get(n["id"])]
    unlabelled = [n["id"] for n in nodes if not n["label"]]

    decision_problems: list[str] = []
    for d in by_type["decision"]:
        outs = _outgoing(adj, d["id"])
        kinds = [_edge_label_kind(e["label"]) for e in outs]
        if len(outs) < 2:
            decision_problems.append(f"Decision '{d['label'] or d['id']}' needs 2 exits (found {len(outs)}).")
        elif "yes" not in kinds or "no" not in kinds or len(outs) != 2:
            decision_problems.append(f"Decision '{d['label'] or d['id']}' must have exactly one Yes exit and one No exit.")
    unreachable = [n for n in nodes if n["id"] not in m["from_start"]]
    dead_ends = [n for n in nodes if n["id"] not in m["can_reach_end"]]
    structure_ok = (
        len(m["starts"]) >= 1 and len(m["ends"]) >= 1 and not unlabelled and not isolated
        and not decision_problems and not unreachable and not dead_ends
        and len(by_type["decision"]) >= 1
    )
    structure_notes: list[str] = []
    if not m["starts"]:
        structure_notes.append("Add a START terminator.")
    if not m["ends"]:
        structure_notes.append("Add an END terminator.")
    if unlabelled:
        structure_notes.append(f"{len(unlabelled)} shape(s) have no label.")
    if isolated:
        structure_notes.append(f"{len(isolated)} shape(s) are not connected.")
    if unreachable:
        structure_notes.append(f"{len(unreachable)} shape(s) cannot be reached from START.")
    if dead_ends:
        structure_notes.append(f"{len(dead_ends)} shape(s) cannot reach END (dead ends).")
    structure_notes.extend(decision_problems[:3])
    if not by_type["decision"]:
        structure_notes.append("No decision diamonds yet.")
    structure_detail = "Valid structure: labelled shapes, decisions with Yes/No exits, no dead ends." if structure_ok else " ".join(structure_notes[:4])

    if scenario.get("rubric") and scenario.get("template") != "solar-quotation":
        return _grade_rubric_flowchart(scenario, nodes, edges, by_type, structure_ok, structure_detail)

    if scenario["id"] == "validated-age":
        checks: list[dict[str, Any]] = []
        checks.append(_check("structure", "Clean BCS structure (Start, End, labels, decisions)", 1.0 if structure_ok else 0.0, 2.0,
                             "Every shape labelled and connected; each decision has one Yes and one No exit; every path reaches END.", structure_detail))
        io_nodes = by_type["io"]
        age_nodes = [n for n in io_nodes if re.search(r"\bage\b", _low(n["label"]))]
        checks.append(_check("input_age", "INPUT age", 1.0 if age_nodes else 0.0, 1.0,
                             "Add an Input/Output parallelogram labelled 'INPUT age'.", "Found an age input." if age_nodes else "No INPUT shape mentions age."))
        dec_age = [d for d in by_type["decision"] if re.search(r"\bage\b", _low(d["label"])) and "11" in d["label"] and "18" in d["label"]]
        partial_age = [d for d in by_type["decision"] if re.search(r"\bage\b", _low(d["label"])) and ("11" in d["label"] or "18" in d["label"] or "range" in _low(d["label"]))]
        got_age = 1.0 if dec_age else (0.5 if partial_age else 0.0)
        checks.append(_check("age_rule", "Decision checks age 11–18 inclusive", got_age, 1.5,
                             "Use a diamond containing 'age ≥ 11 AND age ≤ 18?' (or equivalent).", "Age range decision found." if dec_age else "Add a decision that explicitly checks 11 and 18."))
        retry_got = 0.0
        if dec_age:
            for out in _outgoing(adj, dec_age[0]["id"]):
                target = out["to"]
                if any(m["can_reach"](target, inp["id"]) and m["can_reach"](inp["id"], dec_age[0]["id"]) for inp in age_nodes):
                    retry_got = 1.0
                    break
        checks.append(_check("retry_loop", "Invalid age loops back to re-ask", retry_got, 2.0,
                             "The failing branch must reach an error output and return to INPUT age (a cycle).", "Retry loop found." if retry_got else "No path from the age decision loops back to re-enter age."))
        invalid_nodes = [n for n in by_type["io"] + by_type["process"] + by_type["document"] if _has_any(_low(n["label"]), ["invalid", "error", "not valid", "incorrect"])]
        checks.append(_check("invalid_output", "Outputs an error on invalid age", 1.0 if invalid_nodes else 0.0, 1.25,
                             "Add an OUTPUT shape such as 'OUTPUT Invalid age' on the invalid branch.", "Invalid-age output found." if invalid_nodes else "No error output for invalid age."))
        eligible_nodes = [n for n in by_type["io"] + by_type["process"] + by_type["document"] if _has_any(_low(n["label"]), ["eligible", "accepted", "allowed", "welcome", "valid"])]
        checks.append(_check("eligible_output", "Outputs 'Eligible' for a valid age", 1.0 if eligible_nodes else 0.0, 1.25,
                             "Add an OUTPUT shape 'OUTPUT Eligible' when age is valid.", "Eligible output found." if eligible_nodes else "No eligible/valid output found."))
        checks.append(_check("end_reachable", "Every valid/invalid path reaches END", 1.0 if m["ends"] and len(by_type["io"] + by_type["document"]) >= 1 and all(n["id"] in m["can_reach_end"] for n in nodes) else (0.5 if m["ends"] else 0.0), 1.0,
                             "Connect every branch to an END terminator.", "All paths reach END." if m["ends"] and all(n["id"] in m["can_reach_end"] for n in nodes) else "Some shapes cannot reach END."))
        return _finish_score(checks, nodes, structure_ok, scenario, cap_if_structure=4)

    # --- Solar quotation scenario -------------------------------------------------
    checks = []
    checks.append(_check("structure", "Clean BCS structure (Start/End, labels, Yes/No exits, no dead ends)", 1.0 if structure_ok else 0.0, 2.0,
                         "Every shape labelled & connected; every decision has one Yes + one No exit; no dead ends; all paths reach END.",
                         structure_detail))

    def io_has(patterns: list[str]) -> bool:
        for p in patterns:
            if not any(re.search(p, _low(n["label"])) for n in by_type["io"]):
                return False
        return True

    def io_partial(patterns: list[str]) -> float:
        return sum(1 for p in patterns if any(re.search(p, _low(n["label"])) for n in by_type["io"])) / len(patterns)

    got_cust = 1.0 if io_has([r"\bname\b", r"\baddress\b"]) else 0.5 * io_partial([r"\bname\b", r"\baddress\b"])
    checks.append(_check("inputs_customer", "INPUT customer name and address", got_cust, 0.75,
                         "Add Input/Output shapes for name and address (presence checks optional).", "Name and address inputs found." if got_cust >= 1 else "Missing a name or address INPUT."))

    got_dims = 1.0 if io_has([r"length", r"width"]) else 0.5 * io_partial([r"length", r"width"])
    checks.append(_check("inputs_roof", "INPUT roof length and width", got_dims, 0.75,
                         "Add Input/Output shapes for roof length and roof width.", "Length and width inputs found." if got_dims >= 1 else "Missing a length or width INPUT."))

    params = scenario.get("params") or DEFAULT_SOLAR_PARAMS
    lmin, lmax = fmt_num(params["length"]["min"]), fmt_num(params["length"]["max"])
    wmin, wmax = fmt_num(params["width"]["min"]), fmt_num(params["width"]["max"])

    def find_validation(field: str, lo: str, hi: str) -> tuple[float, dict | None]:
        lo_pat, hi_pat = re.escape(lo), re.escape(hi)
        num_lo = rf"(?<![\d.]){lo_pat}(?![\d.])"
        num_hi = rf"(?<![\d.]){hi_pat}(?![\d.])"
        full = [d for d in by_type["decision"] if re.search(field, _low(d["label"])) and re.search(num_lo, d["label"]) and re.search(num_hi, d["label"])]
        part = [d for d in by_type["decision"] if re.search(field, _low(d["label"])) and (re.search(num_lo, d["label"]) or re.search(num_hi, d["label"]))]
        if full:
            return 1.0, full[0]
        # Sometimes validation is split into multiple decisions (e.g. length ≥ 5? then length ≤ 15?)
        split_low = [d for d in by_type["decision"] if re.search(field, _low(d["label"])) and re.search(num_lo, d["label"])]
        split_hi = [d for d in by_type["decision"] if re.search(field, _low(d["label"])) and re.search(num_hi, d["label"])]
        if split_low and split_hi:
            return 0.75, split_low[0]
        if part:
            return 0.5, part[0]
        return 0.0, None

    len_got, len_dec = find_validation(r"\blength\b", lmin, lmax)
    checks.append(_check("validate_length", f"Decision validates roof length {lmin}–{lmax}", len_got, 1.0,
                         f"Add a diamond asking 'length ≥ {lmin} AND length ≤ {lmax}?' (inclusive).", "Length validation found." if len_got >= 1 else (f"Partial length validation — include both {lmin} and {lmax} in one decision." if len_got > 0 else "No roof-length validation decision found.")))
    wid_got, wid_dec = find_validation(r"\bwidth\b", wmin, wmax)
    checks.append(_check("validate_width", f"Decision validates roof width {wmin}–{wmax}", wid_got, 1.0,
                         f"Add a diamond asking 'width ≥ {wmin} AND width ≤ {wmax}?' (inclusive).", "Width validation found." if wid_got >= 1 else (f"Partial width validation — include both {wmin} and {wmax} in one decision." if wid_got > 0 else "No roof-width validation decision found.")))

    def has_retry(dec: dict | None, field: str) -> bool:
        if not dec:
            return False
        inputs = [n for n in by_type["io"] if re.search(field, _low(n["label"]))]
        if not inputs:
            return False
        for out in _outgoing(adj, dec["id"]):
            target = out["to"]
            for inp in inputs:
                if m["can_reach"](target, inp["id"], 20) and m["can_reach"](inp["id"], dec["id"], 20):
                    return True
        return False

    retry_len = has_retry(len_dec, r"\blength\b")
    retry_wid = has_retry(wid_dec, r"\bwidth\b")
    retry_got = (0.5 * int(retry_len)) + (0.5 * int(retry_wid))
    checks.append(_check("retry_loops", "Invalid length and width loop back to re-ask", retry_got, 1.5,
                         "On each validation decision, the invalid branch must output an error and return to the matching INPUT shape (a cycle).",
                         f"Length retry loop: {'yes' if retry_len else 'no'} · Width retry loop: {'yes' if retry_wid else 'no'}."))

    area_nodes = [p for p in by_type["process"] if "area" in _low(p["label"])]
    area_formula = [p for p in area_nodes if _has_any(_low(p["label"]), ["length", "width", "×", "*", " x ", "x", "multiply"]) and (_has_any(_low(p["label"]), ["length", "width"]) and _has_any(_low(p["label"]), ["×", "*", " x ", "x", "multiply"]))]
    got_area = 1.0 if area_formula else (0.5 if area_nodes else 0.0)
    checks.append(_check("area_calc", "Calculate area = length × width in a process", got_area, 0.75,
                         "Add a process rectangle: 'area ← roofLength × roofWidth'.", "Area calculation found." if got_area >= 1 else ("Area mentioned, but show the formula length × width." if got_area > 0 else "No area calculation process found.")))

    bands = params["bands"]
    panel_counts = [b["panels"] for b in bands]
    power_tokens = [(fmt_num(b["power"]), power_pattern(b["power"])) for b in bands]
    label_text = " ".join(n["label"] for n in nodes)
    label_nocomma = re.sub(r"(?<=\d),(?=\d)", "", label_text)
    has_panel = [bool(re.search(rf"(?<![\d.]){c}(?![\d.])", label_text)) and any(_has_any(_low(n["label"]), ["panel"]) and re.search(rf"(?<![\d.]){c}(?![\d.])", n["label"]) for n in nodes) for c in panel_counts]
    has_power = [bool(re.search(pat, label_text)) and any(_has_any(_low(n["label"]), ["kw", "power", "po", "output"]) and re.search(pat, n["label"]) for n in nodes) for _, pat in power_tokens]
    panel_frac = sum(has_panel) / len(bands)
    power_frac = sum(has_power) / len(bands)
    got_bands = 0.55 * panel_frac + 0.45 * power_frac
    panels_txt = "/".join(str(c) for c in panel_counts)
    powers_txt = "/".join(fmt_num(b["power"]) for b in bands)
    band_examples = ", ".join(f"{b['panels']}→{fmt_num(b['power'])}kW" for b in bands)
    checks.append(_check("bands", f"All four bands: {panels_txt} panels + {powers_txt} kW", got_bands, 0.75,
                         f"Show each band's panel count and max power ({band_examples}).",
                         f"Panels found: {sum(has_panel)}/{len(bands)} · Power outputs found: {sum(has_power)}/{len(bands)}."))

    pp, ip = float(params["panel_price"]), float(params["inverter_price"])
    install_values = sorted({float(v) for v in (params["bands"][0]["install"], params["bands"][-1]["install"])})

    def has_money(value: float) -> bool:
        return bool(re.search(rf"(?<![\d.]){int(round(value))}(?![\d.])", label_nocomma))

    price_ok = has_money(pp) and has_money(ip)
    install_ok = all(has_money(v) for v in install_values)
    calc_ok = _has_any(label_text.lower(), ["price", "quote", "total", "cost", "finalprice"]) and _has_any(label_text.lower(), ["×", "*", " x ", "+"])
    got_price = (0.4 if price_ok else 0.2 if has_money(pp) or has_money(ip) else 0.0) + (0.35 if install_ok else 0.15 if any(has_money(v) for v in install_values) else 0.0) + (0.25 if calc_ok else 0.0)
    install_txt = " and ".join(f"£{int(v):,}" for v in install_values)
    checks.append(_check("price_calc", f"Price calculation: {fmt_num(pp)} × panels + {fmt_num(ip)} + install fee", got_price, 0.75,
                         f"Show the formula using £{fmt_num(pp)} per panel, £{fmt_num(ip)} inverter and the band's installation fee ({install_txt}).",
                         "Full price formula found." if got_price >= 0.99 else f"Include {fmt_num(pp)}, {fmt_num(ip)} and {install_txt} (or the formula with all values)."))

    quote_nodes = [n for n in by_type["io"] + by_type["process"] + by_type["document"] if _has_any(_low(n["label"]), ["quote", "final price", "total", "breakdown", "cost", "output", "display", "print", "£"])]
    no_match = _has_any(all_low, ["no matching", "no band", "no match", "unable", "cannot quote", "not eligible"])
    got_quote = (0.7 if quote_nodes else 0.0) + (0.3 if no_match else 0.0)
    checks.append(_check("quote_output", "Output the quote (and handle no matching band)", got_quote, 0.5,
                         "Add an OUTPUT for the quote (customer, panels, power, total & breakdown) and a 'No matching band' output for areas outside the bands.",
                         "Quote output and no-match handling found." if got_quote >= 1 else ("Quote output found — add a 'No matching band' path for unexpected areas." if quote_nodes else "No quote output shape found.")))

    return _finish_score(checks, nodes, structure_ok, scenario, cap_if_structure=4)


def _grade_rubric_flowchart(
    scenario: dict[str, Any],
    nodes: list[dict],
    edges: list[dict],
    by_type: dict[str, list[dict]],
    structure_ok: bool,
    structure_detail: str,
) -> dict[str, Any]:
    """Rubric-driven flowchart grading for past-paper scenarios.

    Each rubric check lists regex patterns that must appear in the labels of
    shapes in a given scope (all / io / process / decision).  Partial credit is
    awarded per matched pattern so feedback stays specific.
    """
    checks: list[dict[str, Any]] = [
        _check(
            "structure", "Clean BCS structure (Start/End, labels, Yes/No exits, no dead ends)",
            1.0 if structure_ok else 0.0, 2.0,
            "Every shape labelled & connected; every decision has one Yes + one No exit; no dead ends; all paths reach END.",
            structure_detail,
        )
    ]

    def scope_text(scope: str) -> str:
        if scope == "io":
            pool = by_type["io"] + by_type["document"]
        elif scope == "process":
            pool = by_type["process"] + by_type["document"]
        elif scope == "decision":
            pool = by_type["decision"]
        else:
            pool = nodes
        return " ".join(n.get("label", "") for n in pool)

    for item in scenario.get("rubric") or []:
        scope = item.get("scope", "all")
        text = scope_text(scope)
        patterns = [str(p) for p in item.get("patterns", []) if str(p)]
        matched = [p for p in patterns if re.search(p, text, re.I)]
        got = len(matched) / len(patterns) if patterns else 0.0
        weight = float(item.get("weight", 1.0))
        detail = (
            f"Shown in the {scope if scope != 'all' else 'flowchart'} labels."
            if got >= 1
            else (f"Partially shown ({len(matched)}/{len(patterns)} required details)." if got > 0 else "Missing from the flowchart.")
        )
        checks.append(_check(str(item.get("id", f"rubric_{len(checks)}")), str(item.get("label", "Scenario requirement")), got, weight, str(item.get("hint", "")), detail))
    return _finish_score(checks, nodes, structure_ok, scenario, cap_if_structure=4)


def _finish_score(checks: list[dict[str, Any]], nodes: list[dict], structure_ok: bool, scenario: dict[str, Any], cap_if_structure: int) -> dict[str, Any]:
    total_weight = sum(c["weight"] for c in checks) or 1.0
    raw = sum(c["got"] * c["weight"] for c in checks) / total_weight * 10.0
    if len(nodes) < 2:
        score = 1 if nodes else 0
    else:
        score = max(1, min(10, int(round(raw))))
        if not structure_ok:
            score = min(score, cap_if_structure)
    return {
        "score": score,
        "raw_score": round(raw, 2),
        "band": _band_for(score),
        "checks": checks,
        "passed": sum(1 for c in checks if c["status"] == "pass"),
        "total_checks": len(checks),
        "summary": _summary_from_checks(score, checks),
    }


def _summary_from_checks(score: int, checks: list[dict[str, Any]]) -> str:
    fails = [c for c in checks if c["status"] != "pass"]
    if not fails:
        return "Everything checks out against the scenario — this is in the top band."
    top = fails[0]
    if len(fails) == 1:
        return f"Nearly there. Fix: {top['label'].lower()} — {top['detail'] or top['hint']}"
    return f"{len(checks) - len(fails)} of {len(checks)} checks passed. Priority fix: {top['label'].lower()} — {top['detail'] or top['hint']}"


# ---------------------------------------------------------------------------
# Test plan grader
# ---------------------------------------------------------------------------

def grade_testplan(scenario: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    clean_rows = []
    for idx, r in enumerate(rows, 1):
        row = {
            "type": (_low(r.get("type")) or "normal") if _low(r.get("type")) in ("normal", "abnormal", "extreme") else "normal",
            "purpose": _norm_label(r.get("purpose")),
            "data": _norm_label(r.get("data")),
            "expected": _norm_label(r.get("expected")),
            "actual": _norm_label(r.get("actual")),
            "comments": _norm_label(r.get("comments")),
        }
        if any(row[k] for k in ("purpose", "data", "expected", "actual", "comments")):
            row["n"] = idx
            clean_rows.append(row)
    types_present = {r["type"] for r in clean_rows}
    all_data = " ".join(r["data"] for r in clean_rows)
    all_expected = " ".join(r["expected"] for r in clean_rows)
    all_purpose = " ".join(r["purpose"] for r in clean_rows)

    if scenario.get("plan_rubric") and scenario.get("template") != "solar-quotation":
        return _grade_rubric_testplan(scenario, clean_rows, types_present)

    params = scenario.get("params") or DEFAULT_SOLAR_PARAMS
    lmin, lmax = float(params["length"]["min"]), float(params["length"]["max"])
    wmin, wmax = float(params["width"]["min"]), float(params["width"]["max"])
    lmin_s, lmax_s, wmin_s, wmax_s = fmt_num(lmin), fmt_num(lmax), fmt_num(wmin), fmt_num(wmax)
    band_defs = public_bands(params)

    def amount_in_row(row: dict[str, Any], value: int) -> bool:
        exp = row["expected"].lower().replace(",", "")
        return bool(re.search(rf"(?<![\d.]){int(value)}(?![\d.])", exp))

    rows_with_content = [r for r in clean_rows if (r["purpose"] or r["data"] or r["expected"])]

    got_cov = 0.0
    got_cov += 0.5 * (len(types_present & {"normal", "abnormal", "extreme"}) / 3)
    got_cov += 0.5 * (1.0 if len(rows_with_content) >= 8 else min(1.0, len(rows_with_content) / 8))
    checks = [_check("coverage", "At least 8 tests with normal, abnormal and extreme data", got_cov, 1.0,
                     "Aim for 8+ rows and choose actual types (normal / abnormal / extreme) — all three must appear.",
                     f"{len(rows_with_content)} filled rows · types present: {', '.join(sorted(types_present)) or 'none'}.")]

    for idx, band in enumerate(band_defs, 1):
        total = band["total"]
        panels = band["panels"]
        label = f"Band {band['label']}: {panels} panels and {gbp(total)}"
        hint = f"Add a normal test for an area like {band['example']} expecting {panels} panels, {fmt_num(band['power'])} kW and {gbp(total)}."
        best = 0.0
        for r in clean_rows:
            exp = r["expected"].lower()
            has_p = bool(re.search(rf"(?<![\d.]){panels}(?![\d.])", exp)) and ("panel" in exp or "panel" in (r["purpose"] + " " + r["data"]).lower())
            has_t = amount_in_row(r, total)
            if has_p and has_t:
                best = 1.0
                break
            if has_p or has_t:
                best = max(best, 0.5)
        checks.append(_check(f"band_{idx}", label, best, 1.0, hint,
                             "Panel count and total match." if best >= 1 else ("Found only part (panel count or total) — include both." if best > 0 else "No row checks this band's expected result.")))

    def dimension_values(text: str) -> tuple[list[float], list[float]]:
        """Pull explicit length/width values out of test data, ignoring prices and panel counts."""
        low = text.lower()
        lens: list[float] = []
        wids: list[float] = []
        for m in re.finditer(r"(?:roof\s+)?len(?:gth)?\s*(?:of|=|:|is)?\s*(\d+(?:\.\d+)?)", low):
            lens.append(float(m.group(1)))
        for m in re.finditer(r"(?:roof\s+)?width\s*(?:of|=|:|is)?\s*(\d+(?:\.\d+)?)", low):
            wids.append(float(m.group(1)))
        return lens, wids

    def row_mentions(r: dict[str, Any], word: str) -> bool:
        return word in (r["purpose"] + " " + r["data"] + " " + r["expected"]).lower()

    def guard_phrases(value_s: str, lo: bool) -> list[str]:
        if lo:
            return [f"below {value_s}", f"below {value_s}m", f"less than {value_s}", f"< {value_s}", f"<{value_s}", f"lower than {value_s}", f"under {value_s}"]
        return [f"above {value_s}", f"above {value_s}m", f"over {value_s}", f"greater than {value_s}", f"> {value_s}", f">{value_s}", f"more than {value_s}"]

    # Length validation
    len_low = False
    len_high = False
    for r in clean_rows:
        ctx = (r["purpose"] + " " + r["data"] + " " + r["expected"]).lower()
        lens, _ = dimension_values(r["data"])
        if not (lens or row_mentions(r, "length") or row_mentions(r, "roof len")):
            continue
        low_ctx = _has_any(ctx, guard_phrases(lmin_s, True))
        high_ctx = _has_any(ctx, guard_phrases(lmax_s, False))
        if lens:
            if any(v < lmin for v in lens) or low_ctx:
                len_low = True
            if any(v > lmax for v in lens) or high_ctx:
                len_high = True
        else:
            if low_ctx:
                len_low = True
            if high_ctx:
                len_high = True
    got_len = 0.5 * int(len_low) + 0.5 * int(len_high)
    checks.append(_check("length_validation", f"Length validation: below {lmin_s} and above {lmax_s}", got_len, 1.25,
                         f"Add an abnormal test with roof length below {lmin_s} and another above {lmax_s}, expecting a re-prompt.",
                         f"Below {lmin_s}: {'yes' if len_low else 'no'} · Above {lmax_s}: {'yes' if len_high else 'no'}."))

    # Width validation
    wid_low = False
    wid_high = False
    for r in clean_rows:
        ctx = (r["purpose"] + " " + r["data"] + " " + r["expected"]).lower()
        _, wids = dimension_values(r["data"])
        if not (wids or row_mentions(r, "width")):
            continue
        low_ctx = _has_any(ctx, guard_phrases(wmin_s, True))
        high_ctx = _has_any(ctx, guard_phrases(wmax_s, False))
        if wids:
            if any(v < wmin for v in wids) or low_ctx:
                wid_low = True
            if any(v > wmax for v in wids) or high_ctx:
                wid_high = True
        else:
            if low_ctx:
                wid_low = True
            if high_ctx:
                wid_high = True
    got_wid = 0.5 * int(wid_low) + 0.5 * int(wid_high)
    checks.append(_check("width_validation", f"Width validation: below {wmin_s} and above {wmax_s}", got_wid, 1.25,
                         f"Add abnormal tests with roof width below {wmin_s} and above {wmax_s}, expecting a re-prompt.",
                         f"Below {wmin_s}: {'yes' if wid_low else 'no'} · Above {wmax_s}: {'yes' if wid_high else 'no'}."))

    bad_type = bool(re.search(r"\b(abc|xyz|text|letters?|non[- ]?numeric|word|hello)\b", all_data + " " + all_purpose, re.I)) and _has_any(all_expected.lower(), ["enter a number", "number", "re-prompt", "again", "invalid", "must be"])
    checks.append(_check("bad_type", "Non-numeric input test (e.g. abc)", 1.0 if bad_type else 0.0, 1.0,
                         "Add an abnormal test entering 'abc' for a roof dimension, expecting a 'please enter a number' / re-prompt.",
                         "Bad data-type test found." if bad_type else "No row tests non-numeric input."))

    boundary_values = [lmin_s, lmax_s, wmin_s, wmax_s, fmt_num(band_defs[0]["min"])]
    boundary_pattern = "|".join(re.escape(v) for v in dict.fromkeys(boundary_values))
    extreme_rows = [r for r in clean_rows if r["type"] == "extreme"]
    extreme_boundary = bool(extreme_rows) and any(
        re.search(rf"(?<![\d.])({boundary_pattern})(?![\d.])", r["data"]) or _has_any((r["purpose"] + " " + r["expected"]).lower(), ["boundary", "inclusive", "extreme", "minimum", "maximum"])
        for r in extreme_rows
    )
    got_bound = (0.5 if extreme_rows else 0.0) + (0.5 if extreme_boundary else 0.0)
    checks.append(_check("boundaries", f"Extreme boundary tests (e.g. {lmin_s}, {lmax_s}, {wmin_s}, {wmax_s})", got_bound, 1.0,
                         f"Mark boundary rows as 'Extreme' and use values like length {lmin_s}/{lmax_s} or width {wmin_s}/{wmax_s} (inclusive limits).",
                         f"{len(extreme_rows)} extreme row(s) · boundary values: {'found' if extreme_boundary else 'not found'}."))

    generic = {"", "error", "error message", "works", "it works", "correct", "ok", "pass", "success", "no errors", "works correctly", "valid", "invalid"}
    good_rows = 0
    for r in rows_with_content:
        exp_l = r["expected"].lower().strip(" .")
        specific_exp = len(r["expected"]) >= 10 and exp_l not in generic and bool(re.search(r"\d|[£]|error|reject|accept|prompt|quote|panel|must|valid|invalid|message", exp_l))
        specific_purpose = len(r["purpose"]) >= 8 and not _has_placeholder(r["purpose"])
        if specific_exp and specific_purpose:
            good_rows += 1
    spec_frac = good_rows / max(1, len(rows_with_content))
    checks.append(_check("specificity", "Specific purposes and expected results (not 'error' / 'works')", spec_frac, 0.5,
                         "Give every row a clear purpose and a specific expected result with exact values/messages.",
                         f"{good_rows}/{max(1, len(rows_with_content))} rows are specific enough."))

    total_weight = sum(c["weight"] for c in checks)
    raw = sum(c["got"] * c["weight"] for c in checks) / total_weight * 10
    score = 0 if not rows_with_content else max(1, min(10, int(round(raw))))
    return {
        "score": score, "raw_score": round(raw, 2), "band": _band_for(score), "checks": checks,
        "passed": sum(1 for c in checks if c["status"] == "pass"), "total_checks": len(checks),
        "summary": _summary_from_checks(score, checks),
    }


def _grade_rubric_testplan(scenario: dict[str, Any], clean_rows: list[dict[str, Any]], types_present: set[str]) -> dict[str, Any]:
    rubric = scenario.get("plan_rubric") or {}
    rows_with_content = [r for r in clean_rows if (r["purpose"] or r["data"] or r["expected"])]
    checks: list[dict[str, Any]] = []

    got_cov = 0.5 * (1.0 if {"normal", "abnormal", "extreme"} <= types_present else len(types_present & {"normal", "abnormal", "extreme"}) / 3)
    got_cov += 0.5 * (1.0 if len(rows_with_content) >= 8 else min(1.0, len(rows_with_content) / 8))
    checks.append(_check("coverage", "At least 8 tests with normal, abnormal and extreme data", got_cov, 1.0,
                         "Aim for 8+ rows and choose actual types (normal / abnormal / extreme) — all three must appear.",
                         f"{len(rows_with_content)} filled rows · types present: {', '.join(sorted(types_present)) or 'none'}."))

    for case in rubric.get("cases") or []:
        pattern = str(case.get("pattern") or "")
        if not pattern:
            continue
        found_at = 0
        for idx, r in enumerate(clean_rows, 1):
            hay = " ".join([r["purpose"], r["data"], r["expected"], r["actual"], r["comments"]])
            if re.search(pattern, hay, re.I):
                found_at = r.get("n", idx)
                break
        detail = f"Matched by row {found_at}." if found_at else "No row covers this yet — add a specific test."
        checks.append(_check(
            str(case.get("id") or f"case_{len(checks)}"), str(case.get("label") or "Required test case"),
            1.0 if found_at else 0.0, float(case.get("weight", 1.0)),
            str(case.get("hint") or "Add a test that covers this scenario requirement."), detail,
        ))

    # Every plan should test invalid/non-numeric data where the program reads input.
    bad_rows = [
        r for r in clean_rows
        if re.search(r"\b(abc|xyz|text|letters?|non[- ]?numeric|not a number|word|hello|invalid|negative|-\d)\b", r["data"] + " " + r["purpose"], re.I)
        and re.search(r"error|reject|re-?prompt|please|must|invalid|message|number|between|again|not accept", r["expected"] + " " + r["comments"], re.I)
    ]
    checks.append(_check("bad_type", "Abnormal test for bad data type / invalid input", 1.0 if bad_rows else 0.0, 1.0,
                         "Add an abnormal row with data such as 'abc' or an invalid option and a clear error/re-prompt expected result.",
                         f"{len(bad_rows)} invalid-data row(s) found." if bad_rows else "No row tests invalid data with an error expectation."))

    boundary_tokens = [str(b) for b in rubric.get("boundaries") or [] if str(b)]
    if boundary_tokens:
        extreme_rows = [r for r in clean_rows if r["type"] == "extreme"]
        pattern = "|".join(re.escape(b) for b in boundary_tokens)
        boundary_hit = bool(extreme_rows) and any(re.search(pattern, (r["data"] + " " + r["purpose"] + " " + r["expected"]).lower()) for r in extreme_rows)
        got = (0.5 if extreme_rows else 0.0) + (0.5 if boundary_hit else 0.0)
        checks.append(_check("boundaries", "Extreme boundary tests at the scenario limits", got, 1.0,
                             f"Mark boundary rows as 'Extreme' and use limit values such as {', '.join(boundary_tokens[:6])}.",
                             f"{len(extreme_rows)} extreme row(s) · boundary value {'found' if boundary_hit else 'not found'}."))

    generic = {"", "error", "error message", "works", "it works", "correct", "ok", "pass", "success", "no errors", "works correctly", "valid", "invalid"}
    good_rows = 0
    for r in rows_with_content:
        exp_l = r["expected"].lower().strip(" .")
        specific_exp = len(r["expected"]) >= 10 and exp_l not in generic and bool(re.search(r"\d|[£]|error|reject|accept|prompt|quote|total|must|valid|invalid|message|record", exp_l))
        specific_purpose = len(r["purpose"]) >= 8 and not _has_placeholder(r["purpose"])
        if specific_exp and specific_purpose:
            good_rows += 1
    checks.append(_check("specificity", "Specific purposes and expected results (not 'error' / 'works')", good_rows / max(1, len(rows_with_content)), 0.5,
                         "Give every row a clear purpose and a specific expected result with exact values/messages.",
                         f"{good_rows}/{max(1, len(rows_with_content))} rows are specific enough."))

    total_weight = sum(c["weight"] for c in checks) or 1.0
    raw = sum(c["got"] * c["weight"] for c in checks) / total_weight * 10
    score = 0 if not rows_with_content else max(1, min(10, int(round(raw))))
    return {
        "score": score, "raw_score": round(raw, 2), "band": _band_for(score), "checks": checks,
        "passed": sum(1 for c in checks if c["status"] == "pass"), "total_checks": len(checks),
        "summary": _summary_from_checks(score, checks),
    }


# ---------------------------------------------------------------------------
# Unit 3 workspace graders
# ---------------------------------------------------------------------------

def _field(fields: dict[str, Any], key: str) -> str:
    return str(fields.get(key, "") or "").strip()


def grade_u3_task(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    if task_id == "u3-pid":
        checks = _grade_pid(fields)
    elif task_id == "u3-plans":
        checks = _grade_plans(fields)
    elif task_id == "u3-checkpoint":
        checks = _grade_checkpoint(fields)
    elif task_id == "u3-email":
        checks = _grade_email(fields)
    else:
        raise ValueError("unknown Unit 3 task")
    total_weight = sum(c["weight"] for c in checks)
    raw = sum(c["got"] * c["weight"] for c in checks) / total_weight * 10
    any_content = any(_words(str(v)) >= 8 for v in fields.values())
    score = 0 if not any_content else max(1, min(10, int(round(raw))))
    return {
        "score": score, "raw_score": round(raw, 2), "band": _band_for(score), "checks": checks,
        "passed": sum(1 for c in checks if c["status"] == "pass"), "total_checks": len(checks),
        "summary": _summary_from_checks(score, checks),
    }


def _grade_pid(f: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    bc = _field(f, "business_case")
    got = 1.0 if _words(bc) >= 25 and _has_any(bc, ["problem", "benefit", "because", "reduce", "improve", "replace", "need", "cost", "risk", "scenario"]) and not _has_placeholder(bc) else (0.5 if _words(bc) >= 10 else 0.0)
    checks.append(_check("business_case", "Business case explains the problem and benefit", got, 1.0,
                         "Use 2–3 sentences from the scenario: the problem, why the project is needed, the expected benefit.", f"{_words(bc)} words."))

    objs = _lines(_field(f, "objectives"))
    if len(objs) == 1:
        objs = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\s*;\s*", objs[0]) if s.strip()]
    date_pat = r"(\b\d{1,2}\s*(?:st|nd|rd|th)?\s*(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}\b|\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b|\bby\s+(?:the\s+)?(?:end of\s+)?\w+|\bweek\s*\d+|\b\d+\s*(?:days?|weeks?|hours?|sessions?|%|users?|staff|test cases?)\b)"
    smart_objs = [o for o in objs if re.search(date_pat, o, re.I) and _words(o) >= 5]
    got = 0.0
    if len(objs) >= 3:
        got += 0.35
    elif len(objs) >= 1:
        got += 0.15
    if objs:
        got += 0.65 * min(1.0, len(smart_objs) / max(2, min(4, len(objs))))
    checks.append(_check("objectives", "SMART objectives (3+, measurable + time-bound)", got, 2.0,
                         "Write 4–6 objectives, each with a measurable target and a date/duration (e.g. 'Train 25 staff in four sessions by 14 March').",
                         f"{len(objs)} objective(s); {len(smart_objs)} look SMART (measurable + time-bound)."))

    scope = _field(f, "scope")
    scope_low = scope.lower()
    got = 0.0
    if _words(scope) >= 8:
        got += 0.35
    if ("in scope" in scope_low or "included" in scope_low or "include" in scope_low) and ("out of scope" in scope_low or "excluded" in scope_low or "not in scope" in scope_low or "out-of-scope" in scope_low):
        got += 0.65
    elif len(_lines(scope)) >= 2 or "out" in scope_low or "exclude" in scope_low:
        got += 0.4
    checks.append(_check("scope", "Scope: explicitly in and out", got, 1.0,
                         "State what is in scope and what is explicitly out of scope (e.g. 'Out of scope: ...').", "Use headings In scope / Out of scope."))

    deliv = _lines(_field(f, "deliverables"))
    concrete = [d for d in deliv if _words(d) >= 3 and (re.search(date_pat, d, re.I) or re.search(r"\d", d) or _has_any(d.lower(), ["guide", "report", "system", "module", "plan", "training", "test", "signed", "document"]))]
    got = 0.4 * min(1.0, len(deliv) / 3) + 0.6 * min(1.0, len(concrete) / 3)
    if not deliv:
        got = 0.0
    checks.append(_check("deliverables", "Concrete deliverables (3+, specific)", got, 1.0,
                         "List at least three deliverables with a quality standard or deadline (e.g. 'tested booking module + user guide by 12 March').", f"{len(deliv)} deliverable line(s), {len(concrete)} concrete."))

    cons_lines = _lines(_field(f, "constraints"))
    just = [c for c in cons_lines if _words(c) >= 5 and _has_any(c.lower(), ["because", "due to", "since", "so that", "as ", "—", " - ", ":", "which means", "therefore"])]
    got = 0.4 * min(1.0, len(cons_lines) / 2) + 0.6 * min(1.0, len(just) / 2)
    if not cons_lines:
        got = 0.0
    checks.append(_check("constraints", "Constraints & assumptions with justification", got, 1.25,
                         "Give at least two scenario constraints/assumptions and say WHY each matters (budget, deadline, staff availability).", f"{len(cons_lines)} item(s), {len(just)} justified."))

    risk_lines = _lines(_field(f, "risks"))
    rated = [r for r in risk_lines if re.search(r"high|medium|low|high|med|\b[1-3]\b|\b[1-9]\b\s*[x×]\s*\b[1-9]\b", r, re.I) and len(r) >= 15]
    contingency = [r for r in risk_lines if _has_any(r.lower(), ["contingency", "backup", "cross-train", "cross train", "if ", "then ", "plan b", "reschedule", "reassign", "overtime", "extend", "buffer", "allocate", "hire", "prioritise"])]
    got = 0.35 * min(1.0, len(risk_lines) / 2) + 0.3 * min(1.0, len(rated) / 2) + 0.35 * min(1.0, len(contingency) / 2)
    checks.append(_check("risks", "Scenario-specific risks with matrix + contingency", got, 1.5,
                         "List 2–3 risks as `Risk | likelihood | impact | contingency`. Use a real 3-point scale and a concrete contingency for each.", f"{len(risk_lines)} risk line(s), {len(rated)} rated, {len(contingency)} with contingency."))

    comm_lines = _lines(_field(f, "stakeholders"))
    methods = [c for c in comm_lines if _has_any(c.lower(), ["email", "meeting", "call", "report", "workshop", "stand-up", "standup", "newsletter", "dashboard", "presentation", "phone", "face to face", "face-to-face", "chat", "memo"])]
    freqs = [c for c in comm_lines if _has_any(c.lower(), ["daily", "weekly", "fortnight", "monthly", "per week", "per month", "each week", "each month", "milestone", "phase", "quarterly", "bi-weekly", "twice"])]
    purposes = [c for c in comm_lines if _has_any(c.lower(), ["purpose", "update", "approve", "approval", "progress", "decision", "feedback", "status", "sign-off", "sign off", "review", "inform", "resolve", "escalate"])]
    got = 0.3 * min(1.0, len(comm_lines) / 3) + 0.25 * min(1.0, len(methods) / 3) + 0.2 * min(1.0, len(freqs) / 3) + 0.25 * min(1.0, len(purposes) / 3)
    checks.append(_check("communication", "Stakeholders + varied communication plan", got, 1.25,
                         "Add rows: `Stakeholder | purpose | method | frequency`. Mix email, meetings/calls and reports; include who, why and how often.", f"{len(comm_lines)} row(s) · methods {len(methods)} · frequencies {len(freqs)} · purposes {len(purposes)}."))

    all_text = " ".join(_field(f, k) for k in ("project_title", "business_case", "objectives", "scope", "deliverables", "constraints", "risks", "stakeholders"))
    details = len(re.findall(r"£\s?\d|\b\d+\s*(?:hours?|days?|weeks?|staff|users?|%)|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", all_text, re.I))
    got = 0.5 * min(1.0, details / 5) + 0.5 * (1.0 if _words(all_text) >= 110 and not _has_placeholder(all_text) else 0.3 if _words(all_text) >= 50 else 0.0)
    checks.append(_check("specificity", "Scenario-specific detail, no placeholders", got, 1.0,
                         "Replace generic wording with names, dates, budgets and numbers from the scenario. Remove [brackets]/TBD.", f"{details} concrete detail(s), {_words(all_text)} words."))
    return checks


def _money_numbers(text: str) -> list[float]:
    out = []
    for m in re.finditer(r"£\s?(\d[\d,]*(?:\.\d{1,2})?)", text):
        try:
            out.append(float(m.group(1).replace(",", "")))
        except ValueError:
            pass
    return out


def _grade_plans(f: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    tasks_text = _field(f, "tasks")
    task_lines = [ln for ln in _lines(tasks_text) if (("|" in ln) or ("\t" in ln) or len(ln.split("  ")) >= 3) and _words(ln) >= 4]
    if not task_lines:
        task_lines = [ln for ln in _lines(tasks_text) if _words(ln) >= 4]
    dated = [ln for ln in task_lines if re.search(r"\d{1,2}\s*(?:st|nd|rd|th)?\s*(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|\d{1,2}/\d{1,2}|\b(?:mon|tue|wed|thu|fri|sat|sun)\b|week\s*\d+|\b\d+\s*days?\b", ln, re.I)]
    got = 0.5 * min(1.0, len(task_lines) / 8) + 0.5 * min(1.0, len(dated) / 8)
    if not task_lines:
        got = 0.0
    checks.append(_check("task_count", "At least 8 tasks with dates and durations", got, 1.5,
                         "List 8+ tasks as `Task | Start | End | Duration | Depends on | Resource` — every task needs dates.", f"{len(task_lines)} task line(s), {len(dated)} dated."))

    low = tasks_text.lower()
    stage_words = [
        ("analysis", ["analysis", "requirements", "gather", "discovery", "initiation"]),
        ("design", ["design", "prototype", "wireframe", "specification"]),
        ("build", ["build", "develop", "implement", "code", "configure", "migrate"]),
        ("test", ["test", "qa", "uat"]),
        ("install", ["install", "deploy", "go-live", "go live", "rollout", "roll-out", "train", "launch"]),
        ("review", ["review", "evaluat", "closure", "handover", "lessons"]),
    ]
    positions: list[tuple[str, int, int]] = []
    for name, words in stage_words:
        hits = [(low.find(w), w) for w in words if low.find(w) != -1]
        if hits:
            pos, word = min(hits)
            positions.append((name, pos, low.find(word)))
    positions.sort(key=lambda x: x[1])
    order = [p[0] for p in positions]
    in_order = sum(1 for i in range(len(order) - 1) if order[i] != order[i + 1])
    stage_frac = len(positions) / 6
    test_pos = next((p[1] for p in positions if p[0] == "test"), None)
    install_pos = next((p[1] for p in positions if p[0] == "install"), None)
    order_ok = in_order >= max(1, len(order) - 1)
    test_first = not (test_pos is not None and install_pos is not None and install_pos < test_pos)
    got = 0.6 * stage_frac + 0.25 * (1.0 if order_ok else 0.4) + 0.15 * (1.0 if test_first else 0.0)
    checks.append(_check("lifecycle", "Lifecycle order (analysis → design → build → test → install → review)", got, 1.5,
                         "Sequence tasks sensibly, with testing before installation/go-live and review at the end.", f"Stages found in order: {' → '.join(order) if order else 'none'}. " + ("Testing precedes installation." if test_first else "Testing appears after installation — swap them.")))

    structured = []
    for ln in task_lines:
        if "|" in ln:
            structured.append([c.strip() for c in ln.split("|")])
        elif "\t" in ln:
            structured.append([c.strip() for c in ln.split("\t")])
    allocated = [cols for cols in structured if len(cols) >= 5 and cols[-1] and cols[-1].strip(" -—–").lower() not in ("", "none", "n/a", "tbc", "resource", "resources", "unassigned")]
    resource_field = _field(f, "resources")
    got = 0.75 * min(1.0, len(allocated) / max(1, min(8, len(task_lines)))) if task_lines else 0.0
    got += 0.25 * (1.0 if _words(resource_field) >= 8 else 0.0)
    checks.append(_check("resources", "Resources allocated to tasks + resource list", got, 1.25,
                         "Add a Resource column to every task row (who does it), and list people, hardware, software and rooms.",
                         f"{len(allocated)} of {len(task_lines)} task rows show a resource; resource list has {_words(resource_field)} words."))

    ms_text = _field(f, "milestones") + "\n" + "\n".join(ln for ln in task_lines if "milestone" in ln.lower())
    ms_lines = _lines(ms_text)
    ms_good = [ln for ln in ms_lines if _words(ln) >= 2 and (re.search(r"\d|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*", ln, re.I) or "milestone" in ln.lower())]
    got = 1.0 if len(ms_good) >= 1 and _words(ms_text) >= 6 else (0.5 if _words(ms_text) >= 4 else 0.0)
    checks.append(_check("milestones", "Milestones with dates", got, 1.0,
                         "List at least two milestones with dates (e.g. 'Design sign-off — 6 Feb; Go-live — 20 Mar').", f"{len(ms_good)} milestone line(s)."))

    costs_text = _field(f, "costs")
    costs_low = costs_text.lower()
    labour = _has_any(costs_low, ["staff", "developer", "manager", "trainer", "analyst", "tester", "dba", "consultant", "hours", "hrs", "day rate", "£"]) and bool(re.search(r"(\d+(\.\d+)?\s*(?:hrs?|hours?|days?|weeks?)\s*[×x*@]\s*£?\d+|\d+\s*[×x*]\s*£?\d+|rate|hour)", costs_low))
    got = 1.0 if labour else (0.5 if _has_any(costs_low, ["staff", "developer", "hours", "hrs", "trainer", "tester"]) else 0.0)
    checks.append(_check("cost_labour", "Staff/labour costs with hours × rate", got, 1.25,
                         "Show labour as `Role | hours × rate | cost` for each person/task (e.g. Developer | 60 hrs × £35 | £2,100).", "Labour calculation found." if got >= 1 else "No clear hours × rate calculation for staff."))

    categories = {
        "hardware": ["hardware", "device", "laptop", "pc", "server", "equipment", "printer", "tablet"],
        "software": ["software", "licen", "license", "subscription", "azure", "aws", "tool"],
        "training": ["training", "materials", "venue", "catering", "travel"],
        "contingency": ["contingency", "buffer", "reserve"],
    }
    found_cats = [name for name, words in categories.items() if _has_any(costs_low, words)]
    got = min(1.0, len(found_cats) / 3)
    checks.append(_check("cost_categories", "Hardware, software, training and contingency included", got, 1.25,
                         "Add hardware/equipment, software/licences, training and a contingency line where relevant.", f"Categories found: {', '.join(found_cats) or 'none'}."))

    cost_lines = _lines(costs_text)
    total_lines = [ln for ln in cost_lines if _has_any(ln.lower(), ["total", "subtotal", "sub-total", "grand total"])]
    total_val = None
    for ln in total_lines:
        nums = _money_numbers(ln) or [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d{1,2})?", ln)]
        if nums:
            total_val = nums[-1]
    line_amounts: list[float] = []
    for ln in cost_lines:
        if _has_any(ln.lower(), ["total", "subtotal", "sub-total"]):
            continue
        nums = _money_numbers(ln)
        if not nums:
            nums = [float(x.replace(",", "")) for x in re.findall(r"£?\s?(\d[\d,]*(?:\.\d{1,2})?)\s*$", ln)]
        if nums:
            # ignore values that look like hours×rate inputs unless they are explicit £ cost at end
            line_amounts.append(nums[-1])
    got = 0.0
    detail = "No total line found."
    if total_val is not None and total_val > 0:
        s = sum(line_amounts)
        if line_amounts and abs(s - total_val) <= max(2.0, total_val * 0.02):
            got, detail = 1.0, f"Total £{total_val:,.0f} matches the item costs (£{s:,.0f})."
        elif line_amounts:
            got, detail = 0.65, f"Total £{total_val:,.0f} doesn't match the item costs (£{s:,.0f}) — check the arithmetic."
        else:
            got, detail = 0.6, f"Total £{total_val:,.0f} shown, but no itemised £ costs to verify."
    checks.append(_check("cost_total", "Itemised costs add up to a final total", got, 1.25,
                         "Show each cost with £, then a TOTAL line. Make sure the total equals the sum of the rows.", detail))

    notes = _field(f, "notes")
    all_text = " ".join(_field(f, k) for k in ("tasks", "milestones", "resources", "costs", "notes"))
    details = len(re.findall(r"£\s?\d|\b\d+\s*(?:hours?|hrs?|days?|weeks?|units?|users?|staff)|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", all_text, re.I))
    got = 0.5 * min(1.0, details / 12) + 0.5 * (1.0 if _words(all_text) >= 80 and not _has_placeholder(all_text) else 0.3 if _words(all_text) >= 40 else 0.0)
    got = max(got, 0.15 if _words(notes) >= 8 else 0.0)
    checks.append(_check("specificity", "Scenario-specific details, budget notes, no placeholders", got, 1.0,
                         "Use real scenario roles, dates, rates and budget figures; explain assumptions in the notes.", f"{details} concrete detail(s), {_words(all_text)} words."))
    return checks


def _grade_checkpoint(f: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    progress = _field(f, "progress")
    got = 0.0
    if _words(progress) >= 20:
        got += 0.45
    if _has_any(progress.lower(), ["complete", "delayed", "on track", "on schedule", "milestone", "late", "behind", "signed off", "in progress", "remaining", "progress"]):
        got += 0.3
    if re.search(r"\d|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", progress, re.I):
        got += 0.25
    got = min(1.0, got)
    checks.append(_check("progress", "Progress summary against the plan (dates/milestones)", got, 1.25,
                         "State what is complete, delayed or in progress with dates/milestones from Part A. Use scenario facts.", f"{_words(progress)} words."))

    issues_text = _field(f, "issues")
    issue_lines = [ln for ln in _lines(issues_text) if _words(ln) >= 5]
    structured = [ln for ln in issue_lines if len([c for c in re.split(r"\||\t|;", ln) if c.strip()]) >= 3]
    got = 0.4 * min(1.0, len(issue_lines) / 2) + 0.6 * min(1.0, len(structured) / 2)
    if not issue_lines:
        got = 0.0
    checks.append(_check("issues_log", "Issues log uses the Part B issues (2+ rows)", got, 2.0,
                         "List the specific issues raised in the Part B brief as rows: Issue | Impact | Action taken | Owner | Date | Status. Don't invent issues.", f"{len(issue_lines)} issue line(s), {len(structured)} structured."))

    issues_low = issues_text.lower()
    action_ok = _has_any(issues_low, ["completed", "trained", "assigned", "replanned", "rescheduled", "arranged", "resolved", "extended", "prioritised", "prioritized", "moved", "reassigned", "overtime", "approved", "escalated", "mitigat"])
    date_ok = bool(re.search(r"\d{1,2}\s*(?:st|nd|rd|th)?\s*(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|\b\d{1,2}/\d{1,2}|\b\d+\s*(?:days?|hours?)", issues_low))
    owner_ok = _has_any(issues_low, ["owner", "manager", "developer", "dba", "tester", "sponsor", "team", "lead", "analyst", "trainer", "hr"]) or bool(re.search(r"\|\s*[A-Z][a-z]+", issues_text))
    status_ok = _has_any(issues_low, ["open", "closed", "resolved", "in progress", "complete", "ongoing", "mitigated"])
    got = 0.3 * int(action_ok) + 0.25 * int(date_ok) + 0.2 * int(owner_ok) + 0.25 * int(status_ok)
    checks.append(_check("issue_controls", "Issues show action, owner, date and status", got, 1.25,
                         "For every issue include: action taken, responsible owner, date and current status.", f"Action {'✓' if action_ok else '✗'} · Date {'✓' if date_ok else '✗'} · Owner {'✓' if owner_ok else '✗'} · Status {'✓' if status_ok else '✗'}."))

    quality = _field(f, "quality")
    q_good = _words(quality) >= 20 and _has_any(quality.lower(), ["criteria", "criterion", "standard", "quality", "evidence", "test", "sign-off", "sign off", "passed", "defect", "responsible", "acceptance"])
    checks.append(_check("quality", "Quality review with evidence", 1.0 if q_good and not _has_placeholder(quality) else (0.5 if _words(quality) >= 8 else 0.0), 1.25,
                         "Say whether quality criteria/standards were met, with evidence (tests passed, sign-offs, defects) and who is responsible.", f"{_words(quality)} words."))

    lifecycle = _field(f, "lifecycle")
    stages = ["analysis", "design", "develop", "build", "test", "implement", "install", "review", "evaluat", "closure"]
    found_stages = [s for s in stages if s in lifecycle.lower()]
    lc_good = _words(lifecycle) >= 20 and len(found_stages) >= 2
    checks.append(_check("lifecycle", "Lifecycle review (what went well/poorly)", 1.0 if lc_good else (0.5 if _words(lifecycle) >= 10 else 0.0), 1.25,
                         "Review at least two lifecycle stages (analysis, design, build, testing, implementation, review) with what went well or badly.", f"{_words(lifecycle)} words · stages: {', '.join(found_stages[:5]) or 'none'}."))

    lessons = _field(f, "lessons")
    lesson_lines = [ln for ln in _lines(lessons) if _words(ln) >= 5] or ([lessons] if _words(lessons) >= 5 else [])
    transfer = [ln for ln in lesson_lines if _has_any(ln.lower(), ["next time", "future", "next project", "in future", "recommend", "should", "will ", "on future", "going forward", "another project", "other projects"])]
    got = 0.4 * min(1.0, len(lesson_lines) / 2) + 0.6 * min(1.0, len(transfer) / 2)
    if not lesson_lines:
        got = 0.0
    checks.append(_check("lessons", "Transferable lessons learned (not an evaluation)", got, 1.5,
                         "Write 2–4 lessons as cause → impact → what you'll do differently on future projects. Include 'next time…' recommendations.", f"{len(lesson_lines)} lesson(s), {len(transfer)} with future action."))

    all_text = " ".join(_field(f, k) for k in ("progress", "issues", "quality", "lifecycle", "lessons"))
    details = len(re.findall(r"£\s?\d|\b\d+\s*(?:days?|hours?|weeks?|staff|users?|%)|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", all_text, re.I))
    got = 0.5 * min(1.0, details / 5) + 0.5 * (1.0 if _words(all_text) >= 100 and not _has_placeholder(all_text) else 0.3 if _words(all_text) >= 50 else 0.0)
    checks.append(_check("specificity", "Scenario-specific names, dates and facts", got, 1.0,
                         "Tie every section to the scenario: use names, dates, budgets and the actual Part B issues. Remove placeholders.", f"{details} concrete detail(s), {_words(all_text)} words."))

    all_fields = [_field(f, k) for k in ("progress", "issues", "quality", "lifecycle", "lessons")]
    filled = sum(1 for x in all_fields if _words(x) >= 5)
    checks.append(_check("coherence", "All five sections completed", filled / 5, 0.5,
                         "Complete progress, issues log, quality review, lifecycle review and lessons learned.", f"{filled}/5 sections filled."))
    return checks


def _grade_email(f: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    subject = _field(f, "subject")
    greeting = _field(f, "greeting")
    got = (0.5 if _words(subject) >= 3 and not _has_placeholder(subject) else 0.0) + (0.5 if re.search(r"\b(dear|hi|hello|good (morning|afternoon))\b", greeting.lower()) else 0.0)
    checks.append(_check("subject_greeting", "Specific subject line + professional greeting", got, 0.75,
                         "Use a specific subject (project name + purpose) and 'Dear [Sponsor name],'.", "Subject and greeting checked."))

    progress = _field(f, "progress")
    got = 0.0
    if _words(progress) >= 20:
        got += 0.4
    if _has_any(progress.lower(), ["objective", "deliver", "complete", "met", "milestone", "outcome", "requirement", "progress"]):
        got += 0.3
    if re.search(r"\d|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|£", progress, re.I):
        got += 0.3
    got = min(1.0, got)
    checks.append(_check("progress", "Purpose & progress against objectives", got, 1.0,
                         "Briefly state what was delivered and compare with the PID objectives using scenario facts.", f"{_words(progress)} words."))

    success = _field(f, "success")
    crit_lines = [ln for ln in _lines(success) if _words(ln) >= 4] or ([success] if _words(success) >= 4 else [])
    eval_lines = [ln for ln in crit_lines if _has_any(ln.lower(), ["met", "partly", "partially", "not met", "achieved", "exceeded", "below", "failed", "on time", "within budget", "not evidenced", "unproven", "missed"])]
    evidence_lines = [ln for ln in crit_lines if re.search(r"\d|%|£|week|day|test|pilot|feedback|survey|uptime|ticket|defect|sign-off|measured", ln, re.I)]
    got = 0.3 * (1.0 if _words(success) >= 35 else 0.5 if _words(success) >= 15 else 0.0) + 0.4 * min(1.0, len(eval_lines) / 2) + 0.3 * min(1.0, len(evidence_lines) / 2)
    checks.append(_check("success_criteria", "Evaluates success criteria with evidence", got, 2.0,
                         "Take each objective/success criterion and say how far it was met (met / partly met / not met) with evidence — don't just list them.", f"{len(crit_lines)} criterion line(s), {len(eval_lines)} judged, {len(evidence_lines)} evidenced."))

    perf = _field(f, "performance")
    perf_low = perf.lower()
    topics = sum(1 for words in (["time", "delay", "late", "schedule", "milestone"], ["cost", "budget", "spend", "£"], ["quality", "defect", "test", "standard"], ["staff", "absence", "team", "resource", "stakeholder", "user", "feedback"]) if _has_any(perf_low, words))
    judgement = _has_any(perf_low, ["because", "however", "although", "therefore", "as a result", "this meant", "met", "partly", "exceeded", "below", "failed", "success", "weakness", "strength", "issue", "affected"])
    got = 0.3 * (1.0 if _words(perf) >= 30 else 0.5 if _words(perf) >= 12 else 0.0) + 0.35 * min(1.0, topics / 3) + 0.35 * (1.0 if judgement else 0.0)
    checks.append(_check("performance", "Supported judgements on performance, quality & issues", got, 1.5,
                         "Evaluate time, cost, quality and the Part B issues. Use evidence and explain impact — avoid a task list or blame.", f"{_words(perf)} words · themes {topics}/4 · judgement language: {'yes' if judgement else 'no'}."))

    all_low = " ".join(_field(f, k) for k in ("progress", "success", "performance", "lessons")).lower()
    stages = ["analysis", "design", "develop", "build", "test", "implement", "install", "review", "closure", "pilot", "lifecycle", "life cycle"]
    found = [s for s in stages if s in all_low]
    checks.append(_check("lifecycle", "Links outcomes to the project lifecycle", 1.0 if len(found) >= 2 else (0.5 if len(found) == 1 else 0.0), 1.0,
                         "Refer to at least two lifecycle stages (analysis, design, build, testing, implementation, review) and what happened in them.", f"Stages referenced: {', '.join(found[:5]) or 'none'}."))

    lessons = _field(f, "lessons")
    less_low = lessons.lower()
    forward = _has_any(less_low, ["recommend", "next time", "future", "should", "introduce", "going forward", "ensure", "propose", "would"])
    got = 0.4 * (1.0 if _words(lessons) >= 20 else 0.5 if _words(lessons) >= 8 else 0.0) + 0.6 * (1.0 if forward and _words(lessons) >= 10 else 0.0)
    checks.append(_check("lessons", "Lessons learned + forward-looking recommendations", got, 1.25,
                         "State 1–2 transferable lessons and what you recommend for future projects (not just what went wrong).", f"{_words(lessons)} words · recommendations: {'yes' if forward else 'no'}."))

    closing = _field(f, "closing")
    has_close = bool(re.search(r"\b(kind regards|regards|yours sincerely|yours faithfully|best wishes|many thanks|thank you)\b", closing.lower()))
    has_name = len(_lines(closing)) >= 2 or bool(re.search(r"[A-Z][a-z]+\s+[A-Z][a-z]+", closing))
    got = (0.5 if has_close else 0.0) + (0.3 if has_name else 0.0) + (0.2 if _words(closing) >= 8 else 0.0)
    checks.append(_check("tone_closing", "Professional closing & sign-off", got, 0.75,
                         "Close with a clear next step or decision, 'Kind regards' and your name/role.", f"{_words(closing)} words in closing."))

    all_text = " ".join(_field(f, k) for k in ("subject", "greeting", "progress", "success", "performance", "lessons", "closing"))
    details = len(re.findall(r"£\s?\d|\b\d+\s*(?:days?|weeks?|hours?|staff|users?|%)|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", all_text, re.I))
    got = 0.5 * min(1.0, details / 5) + 0.5 * (1.0 if _words(all_text) >= 150 and not _has_placeholder(all_text) else 0.3 if _words(all_text) >= 80 else 0.0)
    checks.append(_check("specificity", "Scenario-specific, evidence-based detail", got, 1.25,
                         "Use the scenario's names, dates, budgets, metrics and actual outcomes. Remove placeholders and generic praise.", f"{details} concrete detail(s), {_words(all_text)} words."))

    keys = ("subject", "greeting", "progress", "success", "performance", "lessons", "closing")
    filled = sum(1 for k in keys if _words(_field(f, k)) >= 2)
    checks.append(_check("coherence", "All email sections present", filled / len(keys), 0.5,
                         "Complete every section: subject, greeting, progress, success, performance, lessons and closing.", f"{filled}/{len(keys)} sections filled."))
    return checks
