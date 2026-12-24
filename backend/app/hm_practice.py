"""Atlas-authored Unit 4 practice families (DeepSeek).

Five genuinely different scenarios with their own business rules, units,
boundaries, rounding and expected results: parcel collection, cinema bookings,
hotel reservations, car rental and sports competition. Each family is a
complete HoldMyHand pack: requirements, progressive flowchart/pseudocode/Python
teaching frames, reviewed program, deterministic tests, test plan, evaluation,
feedback criteria, all three modes and offline data.

These are authored practice scenarios. They carry no Pearson attribution,
official examiner judgement or grade guarantee.
"""
from __future__ import annotations

import copy
from typing import Any

from . import hm_teaching as ht
from .hm_teaching import _r, make_step, u4_evaluation_steps, u4_requirements as _typing_requirements  # noqa: F401

PACK_VERSION = "hm-pack-2"
LESSON_VERSION = "2026-12-22.2"
U4_ACTS = ["u4-a1-flowchart", "u4-a2-pseudocode", "u4-a3-testplan", "u4-a4-program", "u4-a5-evaluation"]
A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM, A_EVAL = U4_ACTS

NO_OFFICIAL_NOTE = (
    "Atlas-authored practice scenario. No official Pearson mark scheme, examiner report, band estimate "
    "or grade guarantee applies; feedback compares your saved work with the reviewed scenario rules only."
)


def _req(prefix: str, key: str, title: str, page: int, quote: str, description: str, acts: list[str]) -> dict[str, Any]:
    return {"id": f"req-{prefix}-{key}", "title": title, "page": page, "quote": quote,
            "description": description, "activity_ids": acts, "annotation_ids": []}


def _node(nid: str, ntype: str, label: str, x: float, y: float, w: float = 250, h: float = 58) -> dict[str, Any]:
    return {"id": nid, "type": ntype, "label": label, "x": x, "y": y, "w": w, "h": h}


def _edge(eid: str, frm: str, to: str, label: str = "", **kw: Any) -> dict[str, Any]:
    out: dict[str, Any] = {"id": eid, "from": frm, "to": to}
    if label:
        out["label"] = label
    out.update(kw)
    return out


def _flow_steps(prefix: str, plan: list[dict[str, Any]], reqs: dict[str, dict[str, Any]], booklet_page: int) -> list[dict[str, Any]]:
    nodes: list[str] = []
    edges: list[str] = []
    steps: list[dict[str, Any]] = []
    for item in plan:
        for n in item.get("add_nodes") or []:
            if n not in nodes:
                nodes.append(n)
        for e in item.get("add_edges") or []:
            if e not in edges:
                edges.append(e)
        frame: dict[str, Any] = {"node_ids": list(nodes), "edge_ids": list(edges), "active_ids": list(item.get("active") or [])}
        for key in ("variables", "outputs", "tool_state"):
            if item.get(key):
                frame[key] = item[key]
        req_ids = item["reqs"]
        first_req = reqs[req_ids[0]]
        steps.append(make_step(
            f"{prefix}-flow-{item['n']:02d}", item["title"], item["goal"],
            page=first_req["page"] if item.get("use_req_page", True) else booklet_page,
            quote=first_req["quote"], explanation=item.get("why") or first_req["description"],
            reqs=req_ids, frame=frame, pause_for=item.get("pause"), why=item.get("why", ""),
            prediction=item.get("prediction"),
            hints=item.get("hints") or [f"Next action: {item['goal']}", f"Rule behind it: {item.get('why') or first_req['description']}"],
            assessment="Atlas practice feedback checks the reviewed rules for this scenario; no official mark is awarded.",
            transfer=item.get("transfer") or "Change one boundary value and predict the new result.",
        ))
    return steps


def _pseudo_steps(prefix: str, plan: list[dict[str, Any]], pseudo: list[dict[str, Any]], reqs: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    by_id = {line["id"]: i + 1 for i, line in enumerate(pseudo)}
    steps: list[dict[str, Any]] = []
    for item in plan:
        a = by_id[item["first"]]; b = by_id[item["last"]]
        frame: dict[str, Any] = {"pseudocode_lines": [a, b], "pseudocode_until": b, "active_ids": [f"line-{i}" for i in range(a, b + 1)]}
        for key in ("variables", "outputs", "tool_state"):
            if item.get(key):
                frame[key] = item[key]
        first_req = reqs[item["reqs"][0]]
        steps.append(make_step(
            f"{prefix}-pseudo-{item['n']:02d}", item["title"], item["goal"], page=first_req["page"], quote=first_req["quote"],
            explanation=item.get("why") or first_req["description"], reqs=item["reqs"], frame=frame,
            pause_for=item.get("pause"), why=item.get("why", ""), prediction=item.get("prediction"),
            hints=item.get("hints") or [f"Next action: {item['goal']}", f"Rule behind it: {item.get('why') or first_req['description']}"],
            assessment="Atlas practice feedback checks hierarchy, precise logical operations and consistent naming.",
            transfer=item.get("transfer") or "Rewrite one loop with a different loop keyword and explain the change.",
        ))
    return steps


def _line_span(lines: list[str], start_marker: str, end_marker: str) -> tuple[int, int]:
    a = next((i + 1 for i, ln in enumerate(lines) if start_marker in ln), None)
    if a is None:
        raise ValueError(f"start marker not found: {start_marker}")
    b = next((i + 1 for i in range(a - 1, len(lines)) if end_marker in lines[i]), None)
    if b is None:
        raise ValueError(f"end marker not found: {end_marker}")
    return a, b


def _python_steps(prefix: str, code: str, plan: list[dict[str, Any]], reqs: dict[str, dict[str, Any]], booklet_page: int) -> list[dict[str, Any]]:
    lines = code.splitlines()
    steps: list[dict[str, Any]] = []
    for item in plan:
        a, b = _line_span(lines, item["start"], item["end"])
        frame: dict[str, Any] = {"python_lines": [a, b], "python_until": b, "active_ids": [f"py-{i}" for i in range(a, b + 1)]}
        for key in ("variables", "outputs", "tool_state"):
            if item.get(key):
                frame[key] = item[key]
        first_req = reqs[item["reqs"][0]]
        steps.append(make_step(
            f"{prefix}-code-{item['n']:02d}", item["title"], item["goal"],
            page=first_req["page"] if item.get("use_req_page", True) else booklet_page,
            quote=first_req["quote"], explanation=item.get("why") or first_req["description"], reqs=item["reqs"],
            frame=frame, pause_for=item.get("pause"), why=item.get("why", ""), prediction=item.get("prediction"),
            hints=item.get("hints") or [f"Next action: {item['goal']}", f"Rule behind it: {item.get('why') or first_req['description']}"],
            assessment="Atlas practice feedback runs deterministic tests on your code and checks saved genuine run evidence.",
            transfer=item.get("transfer") or "Change one rule constant and rerun the boundary tests.",
        ))
    return steps


def _testplan_steps(prefix: str, plan: list[dict[str, Any]], rows: list[dict[str, Any]], reqs: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    for item in plan:
        visible = min(int(item["rows"]), len(rows))
        frame = {"tool_state": {"rows_visible": visible, "rows_total": len(rows), "focus": item["focus"],
                                "covered_types": sorted({str(r.get("type") or "") for r in rows[:visible] if r.get("type")})}}
        first_req = reqs[item["reqs"][0]]
        steps.append(make_step(
            f"{prefix}-test-{item['n']:02d}", item["title"], item["goal"], page=first_req["page"], quote=first_req["quote"],
            explanation=item.get("why") or first_req["description"], reqs=item["reqs"], frame=frame,
            pause_for=item.get("pause"), why=item.get("why", ""), prediction=item.get("prediction"),
            hints=item.get("hints") or [f"Next action: {item['goal']}", f"Rule behind it: {item.get('why') or first_req['description']}"],
            assessment="Atlas practice feedback checks normal, abnormal and boundary coverage and expected-result specificity.",
            transfer=item.get("transfer") or "Add one more boundary test for the rule you think is most likely to fail.",
        ))
    return steps


_EVAL_WHY = {
    "requirements": "A feature list is not an evaluation; each judgement needs evidence from your code or a real test run.",
    "quality": "Quality and performance need technical vocabulary and evidence, not adjectives like 'good'.",
    "conventions": "Conventions are choices; strong answers explain why they help someone maintaining the program.",
    "changes": "A fix is only evidenced by rerunning the failing case and a nearby regression case.",
    "limitations": "A strong evaluation acknowledges a real limitation instead of claiming perfection.",
}
_EVAL_HINTS = {
    "requirements": ["Name a requirement, cite a code line or test result, then judge how well it is met.", "Use the frame: requirement, evidence, judgement, effect on the user."],
    "quality": ["Mention helper functions, one pass over the data and clear error messages.", "Link each claim to a line or a test result."],
    "conventions": ["Name your naming style, docstrings, comments and named constants.", "Explain the benefit of each choice to a maintainer."],
    "changes": ["Describe the failing input, the cause, the change and the retest result.", "Use a real bug you found, not a made-up one."],
    "limitations": ["Name one genuine limitation and who it affects.", "Say what you would improve next and why it would help the user."],
}
_EVAL_CHECK = {
    "requirements": "Each requirement judgement cites specific code or test evidence.",
    "quality": "The paragraph judges efficiency, robustness and readability with evidence.",
    "conventions": "Named conventions are linked to a clear benefit.",
    "changes": "A real change is recorded with cause and retest evidence.",
    "limitations": "A limitation is stated with its user impact and a justified improvement.",
}


def _eval_steps(prefix: str, reqs: dict[str, dict[str, Any]], req_ids: list[str], worked_text: str) -> list[dict[str, Any]]:
    plan = [
        ("Judge each requirement with evidence", "Name a requirement, cite a test result or code line, then judge how well it is met.", "requirements", "reqs", None),
        ("Judge quality and performance", "Use technical vocabulary to judge efficiency, robustness and readability.", "quality", "quality", None),
        ("Justify coding conventions", "Name the conventions you chose and explain why they help a maintainer.", "conventions", "conventions", None),
        ("Describe a real change and retest", "Record a real bug found during development: the failing test, cause, change and retest.", "changes", "changes", "input"),
        ("State a limitation and improvement", "Identify one genuine limitation, its effect on the user and a proposed improvement.", "limitations", "limitations", None),
    ]
    steps: list[dict[str, Any]] = []
    for i, (title, goal, section, req_key, pause) in enumerate(plan, 1):
        rid = req_ids[0] if req_key == "reqs" else (req_ids[1] if req_key in ("quality", "conventions") and len(req_ids) > 1 else req_ids[-1])
        req = reqs.get(rid) or reqs[req_ids[0]]
        steps.append(make_step(
            f"{prefix}-eval-{i:02d}", title, goal, page=req["page"], quote=req["quote"],
            explanation="Cover requirements, quality/performance, coding conventions, changes and limitations with evidence.",
            reqs=[rid], frame={"tool_state": {"section": section}}, pause_for=pause,
            why=_EVAL_WHY[section], hints=_EVAL_HINTS[section], result=("", "", _EVAL_CHECK[section]),
            prediction=("What evidence supports your judgement here?", "A code line or observed test output.", "Cite the exact result or line rather than a general claim.") if section == "requirements" else None,
            assessment="Atlas practice feedback checks that each judgement is supported; no official mark is awarded.",
            transfer="Write one evidence-backed paragraph about a limitation and what you would change next.",
        ))
    return steps


def _python_tests(spec: dict[str, Any]) -> list[dict[str, Any]]:
    tests = []
    for t in spec["py_tests"]:
        runs = []
        for run in t["runs"]:
            r: dict[str, Any] = {"stdin": run["stdin"]}
            if run.get("stdout_contains"):
                r["stdout_contains"] = run["stdout_contains"]
            if run.get("stdout_forbidden"):
                r["stdout_forbidden"] = run["stdout_forbidden"]
            runs.append(r)
        tests.append({"name": t["name"], "runs": runs})
    return tests


def _testplan_rows(spec: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for i, (ttype, purpose, data, expected) in enumerate(spec["testplan_rows"], 1):
        rows.append({"number": i, "type": ttype, "purpose": purpose, "data": data, "expected": expected, "actual": "", "comments": ""})
    return rows


EVAL_PARTS = [
    {"id": "requirements", "label": "Evaluates each requirement with evidence and judgement", "pass_min": 1, "partial_min": 0,
     "groups": [["requirement", "brief", "scenario", "meets", "validat", "rule", "calculate", "calculat", "output", "reject", "accept", "display", "print", "total", "charge", "rank", "booking", "nights", "deposit"]],
     "hint": "Cover the scenario requirements with specific evidence, not a feature list."},
    {"id": "quality", "label": "Judges quality and performance with technical vocabulary", "pass_min": 1, "partial_min": 0,
     "groups": [["efficien", "performance", "readab", "maintain", "robust", "function", "helper", "loop", "o\\(", "complexity", "test"]],
     "hint": "Use technical vocabulary to judge efficiency, robustness and readability."},
    {"id": "conventions", "label": "Justifies coding convention choices", "pass_min": 1, "partial_min": 0,
     "groups": [["naming", "convention", "snake_case", "camelcase", "comment", "docstring", "constant", "indent", "pep 8", "style"]],
     "hint": "Name a convention and justify why it helps maintainability."},
    {"id": "changes", "label": "Justifies real changes made during development with retest evidence", "pass_min": 1, "partial_min": 0,
     "groups": [["changed", "fixed", "debug", "retest", "during development", "originally", "bug", "error", "failed"]],
     "hint": "Explain a real change, its cause and the retest."},
    {"id": "limitations", "label": "Identifies a genuine limitation and improvement", "pass_min": 1, "partial_min": 0,
     "groups": [["limitation", "improv", "next time", "could be", "would extend", "drawback", "weakness", "not yet", "missing"]],
     "hint": "State a real limitation and what you would change next."},
    {"id": "evidence_integrity", "label": "Claims are supported by real evidence or clearly labelled illustration", "pass_min": 1, "partial_min": 0,
     "groups": [["for example", "for instance", "evidence", "observed", "test \\d+", "shows", "because", "therefore", "output", "result"]],
     "hint": "Support each judgement with a code line or observed result; label illustrations."},
]


# ---------------------------------------------------------------------------
# Family 1 — Parcel collection
# ---------------------------------------------------------------------------

def _parcel_spec() -> dict[str, Any]:
    P = "parcel"
    reqs = [
        _req(P, "inputs", "Collect 1–6 parcels with dimensions, weight and extras", 2,
             "Enter 1 to 6 parcels. For each parcel enter height, length and width in whole cm, weight in kg, and yes/no for signature and tracking.",
             "Validate the parcel count 1–6 and read each parcel's three dimensions, weight and optional extras.", [A_FLOW, A_PSEUDO, A_PROGRAM]),
        _req(P, "size", "Calculate size = height + length + width", 2,
             "The size of a parcel is height + length + width.",
             "Sum the three dimensions in whole centimetres.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM]),
        _req(P, "limits", "Reject parcels over 450 cm or over 30 kg", 2,
             "Parcels with size over 450 cm or weight over 30 kg are not collected.",
             "A rejected parcel prints a clear message and does not add anything to the collection total.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM]),
        _req(P, "bands", "Choose the higher of the size-band and weight-band prices", 2,
             "Size bands: Small under 95 cm £5.00, Medium 95–150 cm £20.00, Large 151–450 cm £30.00. Weight bands: up to 2 kg £5.00, over 2 up to 15 kg £20.00, over 15 up to 30 kg £30.00. Charge the higher of the two band prices, never both.",
             "At 90 cm and 10 kg the size price is £5 and the weight price is £20, so £20 is charged.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "extras", "Add signature £2.00 and tracking £5.00 per parcel", 2,
             "Signature on delivery adds £2.00 and parcel tracking adds £5.00 to each parcel that requests it.",
             "Extras are added after the higher base price is chosen.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM]),
        _req(P, "outputs", "Display each parcel line and the collection total", 2,
             "Print one line per parcel and a final total for the whole collection to 2 decimal places.",
             "Outputs identify collected parcels, rejected parcels and the grand total.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "testing", "Plan and record genuine testing", 5,
             "Plan normal, abnormal and boundary tests with specific expected results, then record only real observed outputs.",
             "Boundary values include 95, 150, 450, 2, 15 and 30.", [A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "evaluation", "Evaluate the program with evidence", 6,
             "Evaluate how well the program meets the parcel collection rules, its quality and the changes you made.",
             "Support each judgement with a test or code line.", [A_EVAL]),
    ]
    nodes = [
        _node("p_start", "start", "START", 330, 16, 150, 54),
        _node("p_count", "input", "INPUT numParcels", 300, 96, 240, 58),
        _node("p_count_dec", "decision", "Is 1 <= numParcels <= 6?", 250, 180, 340, 88),
        _node("p_count_err", "output", 'OUTPUT "Enter 1 to 6 parcels"', 730, 190, 280, 64),
        _node("p_loop", "decision", "parcel <= numParcels?", 250, 300, 340, 88),
        _node("p_dims", "input", "INPUT height, length, width, weight", 290, 420, 260, 66),
        _node("p_size", "process", "size = height + length + width", 290, 516, 260, 58),
        _node("p_limit", "decision", "size > 450 or weight > 30?", 250, 604, 340, 88),
        _node("p_reject", "output", 'OUTPUT "Parcel not collected"', 730, 614, 280, 64),
        _node("p_size_band", "process", "sizePrice = 5 (<95) / 20 (95-150) / 30 (151-450)", 250, 724, 340, 72),
        _node("p_weight_band", "process", "weightPrice = 5 (<=2) / 20 (<=15) / 30 (<=30)", 250, 822, 340, 72),
        _node("p_price", "process", "base = higher of sizePrice and weightPrice", 270, 920, 300, 66),
        _node("p_extras", "process", "extras = signature £2 + tracking £5", 270, 1014, 300, 66),
        _node("p_add", "process", "grandTotal = grandTotal + base + extras; parcel = parcel + 1", 240, 1106, 360, 72),
        _node("p_total", "output", "OUTPUT collected count and grand total £", 250, 1206, 340, 70),
        _node("p_end", "end", "END", 330, 1304, 150, 54),
    ]
    edges = [
        _edge("e1", "p_start", "p_count"), _edge("e2", "p_count", "p_count_dec"),
        _edge("e3", "p_count_dec", "p_loop", "Yes"), _edge("e4", "p_count_dec", "p_count_err", "No"),
        _edge("e5", "p_count_err", "p_count", "retry"),
        _edge("e6", "p_loop", "p_dims", "Yes"), _edge("e7", "p_dims", "p_size"),
        _edge("e8", "p_size", "p_limit"), _edge("e9", "p_limit", "p_reject", "Yes"),
        _edge("e11", "p_limit", "p_size_band", "No"),
        _edge("e12", "p_size_band", "p_weight_band"), _edge("e13", "p_weight_band", "p_price"),
        _edge("e14", "p_price", "p_extras"), _edge("e15", "p_extras", "p_add"),
        _edge("e10", "p_reject", "p_add", "next parcel"), _edge("e16", "p_add", "p_loop", "next parcel"),
        _edge("e17", "p_loop", "p_total", "No"), _edge("e18", "p_total", "p_end"),
    ]
    plan = [
        {"n": 1, "title": "Start the collection flowchart", "goal": "Start with one START oval for the parcel collection program.", "add_nodes": ["p_start"], "active": ["p_start"], "reqs": [f"req-{P}-inputs"]},
        {"n": 2, "title": "Input the number of parcels", "goal": "Add INPUT numParcels so staff say how many parcels are in this collection.", "add_nodes": ["p_count"], "add_edges": ["e1"], "active": ["p_count", "e1"], "reqs": [f"req-{P}-inputs"]},
        {"n": 3, "title": "Check 1 to 6 parcels", "goal": "Ask: is numParcels between 1 and 6? Yes starts the parcel loop; No shows a clear message and asks again.", "add_nodes": ["p_count_dec", "p_count_err", "p_loop"], "add_edges": ["e2", "e3", "e4"], "active": ["p_count_dec", "e3", "e4"], "reqs": [f"req-{P}-inputs"], "pause": "prediction", "prediction": ("Staff enter 7 parcels. Which exit is taken?", "No → OUTPUT the error → ask for the count again.", "The collection handles 1–6 parcels; 7 is outside the range.")},
        {"n": 4, "title": "Return an invalid count to the prompt", "goal": "Send the count error straight back to INPUT numParcels so staff can correct it.", "add_edges": ["e5"], "active": ["p_count_err", "e5"], "reqs": [f"req-{P}-inputs"], "pause": "retry"},
        {"n": 5, "title": "Repeat once per parcel", "goal": "Add the loop condition parcel <= numParcels. Yes reads the next parcel; No finishes and prints the total.", "add_nodes": ["p_dims"], "add_edges": ["e6"], "active": ["p_loop", "e6"], "reqs": [f"req-{P}-inputs"], "pause": "prediction", "prediction": ("parcel = 1 and numParcels = 2. Which exit is taken?", "Yes → read parcel 1.", "One is within 1–2, so the loop body runs.")},
        {"n": 6, "title": "Read the parcel dimensions and weight", "goal": "Input height, length, width in whole cm and weight in kg for this parcel.", "active": ["p_dims"], "reqs": [f"req-{P}-inputs"]},
        {"n": 7, "title": "Calculate the parcel size", "goal": "Add the three dimensions: size = height + length + width.", "add_nodes": ["p_size"], "add_edges": ["e7"], "active": ["p_size", "e7"], "reqs": [f"req-{P}-size"], "variables": {"height": 30, "length": 30, "width": 30, "size": 90}},
        {"n": 8, "title": "Reject parcels over 450 cm or 30 kg", "goal": "Ask: is size over 450 cm or weight over 30 kg? Yes prints 'not collected' and skips the price bands; No goes on to price the parcel.", "add_nodes": ["p_limit", "p_reject", "p_size_band"], "add_edges": ["e8", "e9", "e11"], "active": ["p_limit", "e9", "e11"], "reqs": [f"req-{P}-limits"], "pause": "prediction", "prediction": ("A parcel has size 500 cm. What happens next?", "It is not collected: OUTPUT the message and move to the next parcel.", "500 is over the 450 cm limit, so no price is calculated.")},
        {"n": 9, "title": "Price the size band", "goal": "Set sizePrice: £5 under 95 cm, £20 from 95 to 150 cm, £30 from 151 to 450 cm.", "add_nodes": ["p_weight_band"], "add_edges": ["e12"], "active": ["p_size_band", "e12"], "reqs": [f"req-{P}-bands"], "variables": {"size": 90, "sizePrice": 5}},
        {"n": 10, "title": "Price the weight band", "goal": "Set weightPrice: £5 up to 2 kg, £20 over 2 up to 15 kg, £30 over 15 up to 30 kg.", "add_nodes": ["p_price"], "add_edges": ["e13"], "active": ["p_weight_band", "e13"], "reqs": [f"req-{P}-bands"], "variables": {"weight": 10, "weightPrice": 20}},
        {"n": 11, "title": "Charge the higher band price", "goal": "Choose base = the higher of sizePrice and weightPrice. Do not add the two band prices together.", "add_nodes": ["p_extras"], "add_edges": ["e14"], "active": ["p_price", "e14"], "reqs": [f"req-{P}-bands"], "pause": "prediction", "prediction": ("A parcel is 90 cm and 10 kg: sizePrice £5, weightPrice £20. What is charged before extras?", "£20 — the higher band price.", "Adding both would double-charge; the rule takes the higher price only.")},
        {"n": 12, "title": "Add signature and tracking extras", "goal": "Add £2 for a signature and £5 for tracking to this parcel's charge.", "add_nodes": ["p_add"], "add_edges": ["e15"], "active": ["p_extras", "e15"], "reqs": [f"req-{P}-extras"], "pause": "prediction", "variables": {"base": 20, "signature": "no", "tracking": "yes"}, "prediction": ("The 90 cm, 10 kg parcel adds tracking only. What is its total charge?", "£25.00 — £20 base plus £5 tracking.", "Signature is not requested, so only tracking is added.")},
        {"n": 13, "title": "Add to the collection and advance the loop", "goal": "Add base + extras to grandTotal, increase parcel by 1, and return to parcel <= numParcels.", "add_edges": ["e10", "e16"], "active": ["p_add", "e10", "e16"], "reqs": [f"req-{P}-outputs"], "pause": "retry", "why": "Rejected parcels skip the price steps and go straight to the next parcel; collected parcels add to the total."},
        {"n": 14, "title": "Output the collection total and finish", "goal": "When every parcel is handled, OUTPUT how many were collected and the grand total to 2 decimal places, then END.", "add_nodes": ["p_total", "p_end"], "add_edges": ["e17", "e18"], "active": ["p_total", "p_end"], "reqs": [f"req-{P}-outputs"], "pause": "output", "variables": {"collected": 2, "grandTotal": 42.0}, "outputs": ["Collected 2 of 2 parcels.", "Total: £42.00"]},
    ]
    pseudo = [
        ("p_start", 0, "START", "p_start"), ("p_count", 0, "INPUT numParcels", "p_count"),
        ("p_count_valid", 0, "WHILE numParcels < 1 OR numParcels > 6 OR NOT isWholeNumber(numParcels)", "p_count_dec"),
        ("p_count_err", 1, 'OUTPUT "Enter 1 to 6 parcels"', "p_count_err"),
        ("p_count_again", 1, "INPUT numParcels", "p_count"),
        ("p_count_end", 0, "ENDWHILE", "p_count_dec"),
        ("p_init", 0, "SET parcel = 1", "p_loop"), ("p_grand", 0, "SET grandTotal = 0", "p_loop"),
        ("p_loop", 0, "WHILE parcel <= numParcels DO", "p_loop"),
        ("p_dims", 1, "INPUT height, length, width, weight", "p_dims"),
        ("p_size", 1, "SET size = height + length + width", "p_size"),
        ("p_limit", 1, "IF size > 450 OR weight > 30 THEN", "p_limit"),
        ("p_reject", 2, 'OUTPUT "Parcel not collected"', "p_reject"),
        ("p_else", 1, "ELSE", "p_limit"),
        ("p_size_band", 2, "SET sizePrice = bandPrice(size, 95, 150)", "p_size_band"),
        ("p_weight_band", 2, "SET weightPrice = bandPrice(weight, 2, 15)", "p_weight_band"),
        ("p_base", 2, "SET base = HIGHER(sizePrice, weightPrice)", "p_price"),
        ("p_extras", 2, "SET extras = signature £2 + tracking £5", "p_extras"),
        ("p_add", 2, "SET grandTotal = grandTotal + base + extras", "p_add"),
        ("p_if_end", 1, "ENDIF", "p_limit"),
        ("p_next", 1, "SET parcel = parcel + 1", "p_add"),
        ("p_loop_end", 0, "ENDWHILE", "p_loop"),
        ("p_output", 0, "OUTPUT collected count, grandTotal", "p_total"),
        ("p_end", 0, "END", "p_end"),
    ]
    code = '''SIZE_BANDS = [(95, 5.00), (150, 20.00), (450, 30.00)]
WEIGHT_BANDS = [(2, 5.00), (15, 20.00), (30, 30.00)]
SIGNATURE = 2.00
TRACKING = 5.00


def band_price(value, bands):
    """Return the price for the first band whose limit is not exceeded."""
    for limit, price in bands:
        if value <= limit:
            return price
    return 0.0


def size_price(size):
    if size < 95:
        return 5.00
    if size <= 150:
        return 20.00
    return 30.00


def weight_price(weight):
    if weight <= 2:
        return 5.00
    if weight <= 15:
        return 20.00
    return 30.00


def read_count():
    while True:
        raw = input("Number of parcels (1-6): ").strip()
        try:
            count = int(raw)
        except ValueError:
            print("Invalid response. Enter a whole number from 1 to 6.")
            continue
        if 1 <= count <= 6:
            return count
        print("Invalid response. Enter a whole number from 1 to 6.")


def read_parcel(number):
    while True:
        parts = input(f"Parcel {number} (height,length,width,weight,signature,tracking): ").split(",")
        if len(parts) != 6:
            print("Enter six comma-separated values.")
            continue
        try:
            height = int(parts[0])
            length = int(parts[1])
            width = int(parts[2])
            weight = float(parts[3])
        except ValueError:
            print("Dimensions must be whole cm and weight must be a number.")
            continue
        signature = parts[4].strip().lower()
        tracking = parts[5].strip().lower()
        if signature not in ("yes", "no") or tracking not in ("yes", "no"):
            print("Signature and tracking must be yes or no.")
            continue
        return height, length, width, weight, signature, tracking


def main():
    count = read_count()
    grand_total = 0.0
    collected = 0
    for number in range(1, count + 1):
        height, length, width, weight, signature, tracking = read_parcel(number)
        size = height + length + width
        if size > 450 or weight > 30 or size <= 0 or weight <= 0:
            print(f"Parcel {number}: not collected (over size or weight limit).")
            continue
        base = max(size_price(size), weight_price(weight))
        extras = (SIGNATURE if signature == "yes" else 0.0) + (TRACKING if tracking == "yes" else 0.0)
        total = base + extras
        grand_total += total
        collected += 1
        print(f"Parcel {number}: base £{base:.2f}, extras £{extras:.2f}, total £{total:.2f}")
    print(f"Collected {collected} of {count} parcels.")
    print(f"Total: £{grand_total:.2f}")


if __name__ == "__main__":
    main()
'''
    py_tests = [
        {"name": "Normal: small parcel and higher weight-band parcel with extras", "runs": [{"stdin": "2\n30,20,20,1.5,no,no\n50,30,20,20,yes,yes\n", "stdout_contains": ["Parcel 1: base £5.00, extras £0.00, total £5.00", "Parcel 2: base £30.00, extras £7.00, total £37.00", "Collected 2 of 2 parcels.", "Total: £42.00"]}]},
        {"name": "Normal: 90 cm and 10 kg chooses £20 over £5; tracking gives £25", "runs": [{"stdin": "1\n30,30,30,10,no,yes\n", "stdout_contains": ["Parcel 1: base £20.00, extras £5.00, total £25.00", "Total: £25.00"]}]},
        {"name": "Boundary: size 95 is Medium £20, size 94 is Small £5", "runs": [{"stdin": "2\n30,34,30,1.5,no,no\n30,34,31,1.5,no,no\n", "stdout_contains": ["Parcel 1: base £5.00", "Parcel 2: base £20.00"]}]},
        {"name": "Boundary: weight 15 kg is £20 and 15.5 kg is £30", "runs": [{"stdin": "2\n20,20,20,15,no,no\n20,20,20,15.5,no,no\n", "stdout_contains": ["Parcel 1: base £20.00", "Parcel 2: base £30.00"]}]},
        {"name": "Boundary: exactly 30 kg accepted, 30.1 kg rejected", "runs": [{"stdin": "2\n20,20,20,30,no,no\n20,20,20,30.1,no,no\n", "stdout_contains": ["Parcel 1: base £30.00", "Parcel 2: not collected", "Collected 1 of 2 parcels.", "Total: £30.00"]}]},
        {"name": "Abnormal: size over 450 cm is rejected and does not add to the total", "runs": [{"stdin": "2\n200,200,100,10,no,no\n30,20,20,1.5,no,no\n", "stdout_contains": ["Parcel 1: not collected", "Collected 1 of 2 parcels.", "Total: £5.00"]}]},
        {"name": "Abnormal: parcel count 0 and 7 rejected before 6 is accepted", "runs": [{"stdin": "0\n7\nabc\n6\n" + "30,20,20,1.5,no,no\n" * 6, "stdout_contains": ["from 1 to 6", "Collected 6 of 6 parcels.", "Total: £30.00"]}]},
    ]
    py_plan = [
        {"n": 1, "title": "Set the price rules as constants", "goal": "Start with the size and weight band limits and the signature and tracking prices as named constants.", "start": "SIZE_BANDS =", "end": "TRACKING =", "reqs": [f"req-{P}-bands", f"req-{P}-extras"], "variables": {"SIGNATURE": 2.0, "TRACKING": 5.0}},
        {"n": 2, "title": "Write the size and weight band helpers", "goal": "Return £5, £20 or £30 for a size or weight, checking the limits in order.", "start": "def size_price", "end": "return 30.00", "reqs": [f"req-{P}-bands"], "pause": "prediction", "prediction": ("What does size_price(95) return?", "£20.00 — 95 is not under 95, so it falls in 95–150.", "The Small band is strictly under 95 cm.")},
        {"n": 3, "title": "Validate the parcel count", "goal": "Read the number of parcels in a loop: reject non-whole numbers and values outside 1–6 with a clear message.", "start": "def read_count", "end": "from 1 to 6.", "reqs": [f"req-{P}-inputs"], "pause": "retry", "prediction": ("The user types abc. What happens?", "The loop prints the message and asks for 1–6 again.", "int('abc') raises ValueError, which is caught.")},
        {"n": 4, "title": "Read and validate one parcel line", "goal": "Read six comma-separated values; reject wrong field counts, non-numeric dimensions or extras that are not yes/no.", "start": "def read_parcel", "end": "return height, length, width, weight, signature, tracking", "reqs": [f"req-{P}-inputs"]},
        {"n": 5, "title": "Loop over each parcel and calculate size", "goal": "For each parcel, add height + length + width to get the size.", "start": "def main", "end": "size = height + length + width", "reqs": [f"req-{P}-size"], "variables": {"height": 30, "length": 30, "width": 30, "size": 90}},
        {"n": 6, "title": "Reject over-limit parcels", "goal": "If size is over 450 cm or weight is over 30 kg, print the rejection and continue with the next parcel.", "start": "if size > 450", "end": "continue", "reqs": [f"req-{P}-limits"], "pause": "prediction", "prediction": ("A 500 cm parcel is read. Is it added to grand_total?", "No — the loop continues before any price is added.", "Rejected parcels are not collected.")},
        {"n": 7, "title": "Choose the higher band price", "goal": "Set base to the higher of size_price(size) and weight_price(weight). Never add both band prices.", "start": "base = max(", "end": "base = max(", "reqs": [f"req-{P}-bands"], "pause": "prediction", "variables": {"size": 90, "weight": 10, "base": 20.0}, "prediction": ("90 cm and 10 kg: size price £5, weight price £20. What is base?", "£20.00 — max(5, 20).", "The higher band price is charged.")},
        {"n": 8, "title": "Add extras and the parcel total", "goal": "Add £2 for a signature and £5 for tracking, then add the parcel total to grand_total and count it as collected.", "start": "extras = (SIGNATURE", "end": "collected += 1", "reqs": [f"req-{P}-extras"], "outputs": ["Parcel 1: base £20.00, extras £5.00, total £25.00"]},
        {"n": 9, "title": "Print the collection total", "goal": "After the loop print how many parcels were collected and the grand total to 2 decimal places.", "start": 'print(f"Collected', "end": 'print(f"Total:', "reqs": [f"req-{P}-outputs"], "pause": "output", "outputs": ["Collected 2 of 2 parcels.", "Total: £42.00"]},
        {"n": 10, "title": "Run main() and test genuinely", "goal": "Call main() only when the file is run directly. Run the deterministic tests, then save a real run as evidence.", "start": 'if __name__ == "__main__":', "end": "main()", "reqs": [f"req-{P}-testing"], "use_req_page": False},
    ]
    testplan_rows = [
        ("normal", "Normal: small parcel under 95 cm and up to 2 kg costs £5", "30,20,20,1.5,no,no (size 70 cm, 1.5 kg)", "Parcel 1: base £5.00, extras £0.00, total £5.00"),
        ("normal", "Normal: 90 cm and 10 kg uses the higher £20 band price; tracking adds £5", "30,30,30,10,no,yes (size 90 cm, 10 kg)", "Parcel 1: base £20.00, extras £5.00, total £25.00"),
        ("normal", "Normal: signature and tracking both add £2 + £5", "50,30,20,20,yes,yes (size 100 cm, 20 kg)", "Parcel 2: base £30.00, extras £7.00, total £37.00"),
        ("normal", "Normal: six small parcels are all collected", "6 parcels of 30,20,20,1.5,no,no", "Collected 6 of 6 parcels.; Total: £30.00"),
        ("extreme", "Boundary: size 94 cm is Small £5 and size 95 cm is Medium £20", "30,34,30,1.5 (size 94 cm) then 30,34,31,1.5 (size 95 cm)", "Parcel 1 base £5.00; Parcel 2 base £20.00"),
        ("extreme", "Boundary: size 150 cm is £20 and size 151 cm is £30", "50,50,50,1.5 (size 150 cm) then 50,50,51,1.5 (size 151 cm)", "Parcel 1 base £20.00; Parcel 2 base £30.00"),
        ("extreme", "Boundary: weight 2 kg is £5, 2.5 kg is £20, 15 kg is £20 and 15.5 kg is £30", "20,20,20 (size 60 cm) with weights 2 kg, 2.5 kg, 15 kg, 15.5 kg", "Base prices £5.00, £20.00, £20.00, £30.00"),
        ("extreme", "Boundary: weight 30 kg accepted; 30.1 kg rejected", "20,20,20,30 (weight 30 kg) then 20,20,20,30.1 (weight 30.1 kg)", "Parcel 1 base £30.00; Parcel 2 not collected; Total: £30.00"),
        ("extreme", "Boundary: size 450 cm accepted; 451 cm rejected", "150,150,150,10 (size 450 cm) then 150,150,151,10 (size 451 cm)", "Parcel 1 base £30.00; Parcel 2 not collected"),
        ("abnormal", "Abnormal: parcel count 0 and 7 rejected with a message", "0 then 7 then 2", "Prompt repeats naming 1 to 6; 2 is accepted"),
        ("abnormal", "Abnormal: non-numeric dimension rejected without crashing", "30,abc,20,1.5,no,no then a valid line", "Error message; same parcel line asked again; valid parcel priced"),
        ("abnormal", "Abnormal: extras not yes/no rejected", "30,20,20,1.5,maybe,no then valid", "Error message asking yes or no; valid parcel priced"),
    ]
    testplan_plan = [
        {"n": 1, "title": "Plan the count and normal parcel tests", "goal": "Start with a valid 1–6 parcel count, a small parcel at £5 and the 90 cm / 10 kg parcel that proves the higher-price rule.", "rows": 3, "focus": "purpose", "reqs": [f"req-{P}-inputs", f"req-{P}-bands"]},
        {"n": 2, "title": "Add the size and weight boundaries", "goal": "Add rows for 94, 95, 150, 151, 450 cm and for 2, 15, 30 kg so an off-by-one band error is caught.", "rows": 9, "focus": "data", "reqs": [f"req-{P}-bands", f"req-{P}-limits"], "pause": "prediction", "prediction": ("Which size values sit exactly on the Small/Medium and Medium/Large boundaries?", "94/95 cm and 150/151 cm.", "Small is under 95; Medium is 95–150; Large is 151–450.")},
        {"n": 3, "title": "Add abnormal inputs and over-limit parcels", "goal": "Add rows for over 450 cm, over 30 kg, a count outside 1–6 and a non-numeric dimension.", "rows": 12, "focus": "data", "reqs": [f"req-{P}-limits"], "pause": "prediction", "prediction": ("A parcel is 451 cm. What is the specific expected result?", "Not collected; nothing is added to the collection total.", "451 is over the 450 cm limit.")},
        {"n": 4, "title": "Keep actual results for real runs only", "goal": "Leave Actual Result blank until you run the program. Then copy only the observed output and record the retest after any fix.", "rows": 12, "focus": "actual", "reqs": [f"req-{P}-testing"], "pause": "input", "why": "Expected results come from the rules; actual results must be observed from a genuine run."},
    ]
    flow_rubric = [
        {"id": "count_validation", "label": "Validates the parcel count is 1–6 and asks again", "groups": [["1.{0,8}6|numparcels|parcel"], ["invalid|error|enter 1|retry|again|whole"]], "hint": "Validate 1–6 parcels and loop back to the count prompt with a clear message."},
        {"id": "size_calc", "label": "Calculates size = height + length + width", "groups": [["size|height|length|width"], ["\\+|sum|add"]], "hint": "Add a process summing height, length and width."},
        {"id": "limit_reject", "label": "Rejects parcels over 450 cm or over 30 kg", "groups": [["450"], ["30"], ["reject|not collected|over|exceed|limit|>"]], "hint": "Add a decision for size > 450 or weight > 30 and an OUTPUT saying the parcel is not collected."},
        {"id": "price_bands", "label": "Uses £5, £20 and £30 bands and the higher of the two prices", "groups": [["95|150|small|medium|large"], ["highest|higher|max"], ["5"], ["20"], ["30"]], "hint": "Show both band calculations and choose the higher price, never their sum."},
        {"id": "extras", "label": "Adds signature £2 and tracking £5 per parcel", "groups": [["signature"], ["tracking"], ["2"], ["5"]], "hint": "Add optional signature (£2) and tracking (£5) to each parcel."},
        {"id": "loop", "label": "Repeats for each parcel and accumulates the collection total", "groups": [["loop|parcel = parcel \\+|next parcel|for each|while|repeat|parcel \\+ 1"], ["total|grand"]], "hint": "Add a loop over 1..numParcels and accumulate each parcel's charge."},
        {"id": "outputs", "label": "Outputs each parcel line and the collection total", "groups": [["output|display|print"], ["total|grand|collected"]], "hint": "Output the parcel charge and the final collection total."},
    ]
    pseudo_rubric = [
        {"id": "count_validation", "label": "Validates the parcel count 1–6 with a loop", "groups": [["repeat|while|until"], ["1.{0,8}6|numparcels|parcel"], ["invalid|error|enter|whole"]], "hint": "Use a loop that re-reads the count and rejects values outside 1–6."},
        {"id": "size_calc", "label": "Calculates size from the three dimensions", "groups": [["size"], ["height|length|width"], ["\\+|add|sum"]], "hint": "SET size = height + length + width."},
        {"id": "limit_reject", "label": "Rejects size over 450 cm or weight over 30 kg", "groups": [["450"], ["30"], ["reject|not collected|over|>"]], "hint": "IF size > 450 OR weight > 30 THEN OUTPUT the rejection."},
        {"id": "price_bands", "label": "Chooses the higher of size and weight band prices", "groups": [["95"], ["150"], ["highest|higher|max"], ["bandprice|20|30"]], "hint": "Set both band prices and SET base = HIGHER(sizePrice, weightPrice)."},
        {"id": "extras", "label": "Adds signature £2 and tracking £5", "groups": [["signature"], ["tracking"], ["2"], ["5"]], "hint": "Add £2 for signature and £5 for tracking per parcel."},
        {"id": "outputs", "label": "Outputs each parcel and the grand total", "groups": [["output|print|display"], ["total|grand"], ["collected|parcel"]], "hint": "Output each parcel line and the collection total."},
    ]
    test_rubric = [
        {"id": "higher_rule", "label": "Tests the higher of size-band and weight-band price rule", "groups": [["higher|highest|max|90.*10|10.*90|weight.*size|size.*weight"]], "hint": "Include a parcel such as 90 cm and 10 kg where the bands differ and the higher price wins."},
        {"id": "over_limit", "label": "Tests parcels over 450 cm and over 30 kg", "groups": [["450"], ["30"], ["reject|not collect|over|declin|error"]], "hint": "Add abnormal rows for size over 450 cm and weight over 30 kg."},
        {"id": "extras_tested", "label": "Tests signature £2 and tracking £5", "groups": [["signature"], ["tracking"], ["2"], ["5"]], "hint": "Test signature, tracking and both extras with exact totals."},
        {"id": "bad_type", "label": "Tests non-numeric input and an invalid parcel count", "groups": [["abc|non[- ]?numeric|text|invalid|not a number|maybe"]], "hint": "Add a non-numeric value and a parcel count outside 1–6."},
    ]
    return {
        "id": "u4-practice-parcel", "family_id": "u4-parcel", "family_title": "Parcel collection",
        "title": "Unit 4 · Atlas practice — Parcel collection", "subtitle": "Atlas-authored practice booklet · Parcel collection · 68 marks · not a Pearson paper",
        "paper_code": "ATLAS-U4-PARCEL", "series": "Atlas practice",
        "brief": "A parcel collection service prices 1–6 parcels. For each parcel, size = height + length + width (cm) and weight (kg) choose a size band and a weight band; charge the higher price, never both. Add signature £2 and tracking £5 per parcel when requested. Reject parcels over 450 cm or over 30 kg and print the collection total.",
        "facts": {
            "unit_id": "unit4", "paper_ref": "31771H", "scenario": "parcel", "min_parcels": 1, "max_parcels": 6,
            "max_size": 450, "max_weight": 30, "signature_fee": 2.0, "tracking_fee": 5.0,
            "size_bands": [{"label": "Small", "condition": "size < 95", "price": 5.0}, {"label": "Medium", "condition": "95 <= size <= 150", "price": 20.0}, {"label": "Large", "condition": "151 <= size <= 450", "price": 30.0}],
            "weight_bands": [{"label": "Light", "condition": "weight <= 2", "price": 5.0}, {"label": "Medium", "condition": "2 < weight <= 15", "price": 20.0}, {"label": "Heavy", "condition": "15 < weight <= 30", "price": 30.0}],
            "worked_examples": [{"input": "90 cm, 10 kg, tracking", "working": "sizePrice £5, weightPrice £20 → higher £20; + £5 tracking", "result": "£25.00"}],
            "inputs": ["number of parcels (1–6)", "for each parcel: height, length, width (cm), weight (kg), signature yes/no, tracking yes/no"],
            "outputs": ["one line per parcel: base, extras and parcel total", "collected count", "collection grand total in £ to 2 decimal places"],
            "booklet": {
                "heading": "Parcel collection receipt", "brief": "Price 1–6 parcels by size and weight and print a collection total.",
                "rules": [
                    "1–6 parcels per collection. Size = height + length + width in whole cm.",
                    "Reject any parcel with size over 450 cm or weight over 30 kg.",
                    "Size bands: under 95 cm £5.00; 95–150 cm £20.00; 151–450 cm £30.00.",
                    "Weight bands: up to 2 kg £5.00; over 2 up to 15 kg £20.00; over 15 up to 30 kg £30.00.",
                    "If the two bands differ, charge the higher price only. Never add both band prices.",
                    "Signature adds £2.00 and tracking adds £5.00 per parcel.",
                    "Print each parcel's base, extras and total, the collected count and the collection total.",
                ],
                "examples": [{"prompt": "A parcel is 90 cm and 10 kg with tracking.", "answer": "Size £5, weight £20 → higher £20 + £5 tracking = £25.00."}, {"prompt": "A parcel is 500 cm and 10 kg.", "answer": "Not collected — size is over 450 cm."}],
            },
        },
        "requirements": reqs, "flow": {"nodes": nodes, "edges": edges, "viewBox": {"w": 1120, "h": 1380}},
        "flow_plan": plan, "pseudo": pseudo, "pseudo_plan": [
            {"n": 1, "title": "Start and input the parcel count", "goal": "START, then INPUT numParcels before checking the count.", "first": "p_start", "last": "p_count", "reqs": [f"req-{P}-inputs"]},
            {"n": 2, "title": "Validate 1–6 parcels with a loop", "goal": "WHILE the count is not a whole number from 1 to 6, OUTPUT the message and INPUT numParcels again.", "first": "p_count_valid", "last": "p_count_end", "reqs": [f"req-{P}-inputs"], "pause": "retry", "prediction": ("Staff enter 7. What does the WHILE condition do?", "It is true, so the error prints and the count is read again.", "7 is outside 1–6.")},
            {"n": 3, "title": "Initialise parcel number and grand total", "goal": "SET parcel = 1 and grandTotal = 0 before the parcel loop.", "first": "p_init", "last": "p_grand", "reqs": [f"req-{P}-outputs"], "variables": {"parcel": 1, "grandTotal": 0}},
            {"n": 4, "title": "Loop over each parcel and read its data", "goal": "WHILE parcel <= numParcels DO: INPUT the three dimensions, weight and extras.", "first": "p_loop", "last": "p_dims", "reqs": [f"req-{P}-inputs"]},
            {"n": 5, "title": "Calculate size", "goal": "SET size = height + length + width.", "first": "p_size", "last": "p_size", "reqs": [f"req-{P}-size"], "variables": {"size": 90}},
            {"n": 6, "title": "Reject over-limit parcels", "goal": "IF size > 450 OR weight > 30 THEN OUTPUT the rejection; otherwise price the parcel.", "first": "p_limit", "last": "p_else", "reqs": [f"req-{P}-limits"], "pause": "prediction", "prediction": ("A 500 cm parcel is read. Which branch runs?", "The THEN branch: OUTPUT 'Parcel not collected'; pricing is skipped.", "Size is over 450 cm.")},
            {"n": 7, "title": "Calculate both band prices", "goal": "Inside the ELSE branch, SET sizePrice from the size bands and weightPrice from the weight bands.", "first": "p_size_band", "last": "p_weight_band", "reqs": [f"req-{P}-bands"], "variables": {"sizePrice": 5, "weightPrice": 20}},
            {"n": 8, "title": "Charge the higher price and add extras", "goal": "SET base = HIGHER(sizePrice, weightPrice), add signature £2 and tracking £5, and add the parcel total to grandTotal.", "first": "p_base", "last": "p_add", "reqs": [f"req-{P}-bands", f"req-{P}-extras"], "pause": "prediction", "variables": {"base": 20, "extras": 5, "grandTotal": 25}, "prediction": ("90 cm and 10 kg with tracking: what is added to grandTotal?", "£25 — higher of £5 and £20 is £20, plus £5 tracking.", "Never add both band prices.")},
            {"n": 9, "title": "Close the IF and advance the loop", "goal": "ENDIF, then SET parcel = parcel + 1 and ENDWHILE so rejected and collected parcels both move to the next parcel.", "first": "p_if_end", "last": "p_loop_end", "reqs": [f"req-{P}-outputs"]},
            {"n": 10, "title": "Output the collected count and total", "goal": "After the loop OUTPUT the number collected and grandTotal, then END.", "first": "p_output", "last": "p_end", "reqs": [f"req-{P}-outputs"], "pause": "output", "outputs": ["Collected 2 of 2 parcels.", "Total: £42.00"]},
        ],
        "code": code, "py_tests": py_tests, "py_plan": py_plan,
        "static_checks": [
            {"id": "bands", "label": "Uses the £5, £20 and £30 price bands", "pattern": r"\b(5\.0+|20\.0+|30\.0+)\b", "min_count": 3, "hint": "Use the Small £5, Medium £20 and Large £30 prices."},
            {"id": "size", "label": "Calculates size = height + length + width", "pattern": r"height\s*\+\s*length\s*\+\s*width", "min_count": 1, "hint": "size = height + length + width."},
            {"id": "highest", "label": "Uses the higher of the two band prices", "pattern": r"max\s*\(\s*size_price|>\s*weight_price|if\s+.*price", "min_count": 1, "hint": "Take max(size_price(size), weight_price(weight)) — never add both band prices."},
            {"id": "extras", "label": "Adds signature £2 and tracking £5", "pattern": r"SIGNATURE|TRACKING|signature|tracking", "min_count": 3, "hint": "Add £2 for signature and £5 for tracking per parcel."},
            {"id": "limits", "label": "Rejects size over 450 cm or weight over 30 kg", "pattern": r"450|30", "min_count": 2, "hint": "Reject any parcel with size > 450 or weight > 30."},
        ],
        "testplan_rows": testplan_rows, "testplan_plan": testplan_plan,
        "testplan_rubric": {"boundary_values": ["95", "150", "450", "30", "15"], "logic": test_rubric},
        "flow_rubric": {"required_types": ["start", "end", "input", "output", "process", "decision"], "must_cycle": True, "logic": flow_rubric},
        "pseudo_rubric": {"requires_loop": True, "logic": pseudo_rubric},
        "worked_eval": (
            "The program meets the parcel collection rules: read_count validates 1–6 parcels and asks again after an invalid count; "
            "read_parcel rejects malformed lines; main calculates size = height + length + width, rejects parcels over 450 cm or 30 kg, "
            "and charges max(size_price(size), weight_price(weight)). For example, 90 cm and 10 kg gives size £5 and weight £20, so £20 is charged "
            "and tracking raises the parcel to £25.00. The band helpers keep the pricing readable and easy to change, and named constants avoid magic numbers. "
            "One limitation is that size bands use strictly under 95 cm, so a 95 cm parcel is Medium; this matches the brief but could surprise staff, so the "
            "receipt could state the band chosen. During development an early version added both band prices; the 90 cm / 10 kg test failed at £25 before extras, "
            "so it was changed to max() and the test plan was rerun. A future improvement would print an itemised receipt with each parcel's band labels."
        ),
        "testplan_comparison": "The worked plan has 12 rows covering the 90 cm / 10 kg higher-price case, the 94/95/150/151/450 boundaries, 2/15/30 kg, over-limit rejection and invalid input. Actual Result must come from real runs.",
        "flow_comparison": "Compare with the reviewed parcel chart: validate 1–6 parcels, loop over each parcel, calculate size, reject over 450 cm or 30 kg, price both bands, choose the higher, add extras, accumulate and output the total.",
        "pseudo_comparison": "The worked pseudocode validates the count, loops over each parcel, rejects over-limit parcels, chooses HIGHER(sizePrice, weightPrice), adds extras and outputs the collection total.",
        "trace_script": {
            "variables": {"numParcels": 1, "parcel": 1, "grandTotal": 0.0},
            "steps": [
                {"id": "t1", "nodeId": "p_count", "label": "INPUT numParcels", "input": {"variable": "numParcels", "prompt": "Number of parcels (1-6): ", "kind": "count", "parse": "int"}, "semantic": "input_count"},
                {"id": "t2", "nodeId": "p_dims", "label": "INPUT parcel 1", "note": "Read parcel 1: 30,30,30,10,no,yes (90 cm, 10 kg, tracking)", "set": {"height": 30, "length": 30, "width": 30, "weight": 10, "signature": "no", "tracking": "yes"}, "semantic": "input_parcel"},
                {"id": "t3", "nodeId": "p_size", "label": "size = height + length + width", "set": {"size": 90}, "note": "size = 30 + 30 + 30 = 90 cm", "semantic": "calculate"},
                {"id": "t4", "nodeId": "p_size_band", "label": "sizePrice", "set": {"sizePrice": 5}, "note": "90 < 95 → sizePrice = £5.00", "semantic": "band"},
                {"id": "t5", "nodeId": "p_weight_band", "label": "weightPrice", "set": {"weightPrice": 20}, "note": "10 kg is over 2 up to 15 → weightPrice = £20.00", "semantic": "band"},
                {"id": "t6", "nodeId": "p_price", "label": "base = higher(sizePrice, weightPrice)", "set": {"base": 20}, "note": "Higher of £5 and £20 is £20.00 — do not add both", "semantic": "choose_higher"},
                {"id": "t7", "nodeId": "p_extras", "label": "extras = signature + tracking", "set": {"extras": 5}, "note": "Tracking yes, signature no → extras = £5.00", "semantic": "extras"},
                {"id": "t8", "nodeId": "p_add", "label": "grandTotal = grandTotal + base + extras", "set": {"grandTotal": 25}, "note": "grandTotal = 0 + 20 + 5 = £25.00", "semantic": "accumulate"},
                {"id": "t9", "nodeId": "p_total", "label": "OUTPUT grandTotal", "output": "Total: £{{grandTotal}}.00", "semantic": "output_total"},
                {"id": "t10", "nodeId": "p_end", "label": "END", "semantic": "end", "end": True},
            ],
        },
        "trace_demo": {"inputs": ["1"], "expected": ["Total: £25.00"], "note": "Labelled demonstration: 1 parcel, 90 cm, 10 kg, tracking only."},
    }


# ---------------------------------------------------------------------------
# Generic family lesson builder
# ---------------------------------------------------------------------------

def _pseudo_rows(rows: list[tuple[str, int, str, str]]) -> list[dict[str, Any]]:
    return [{"id": rid, "indent": indent, "text": text, "node": node} for rid, indent, text, node in rows]


def build_family_lesson(spec: dict[str, Any]) -> dict[str, Any]:
    prefix = spec["family_id"].split("-")[-1]
    reqs = {r["id"]: r for r in spec["requirements"]}
    flow = ht.respace_flow(copy.deepcopy(spec["flow"]))
    pseudo = _pseudo_rows(spec["pseudo"])
    flow_steps = _flow_steps(prefix, spec["flow_plan"], reqs, 2)
    pseudo_steps = _pseudo_steps(prefix, spec["pseudo_plan"], pseudo, reqs)
    py_code = spec["code"]
    py_steps = _python_steps(prefix, py_code, spec["py_plan"], reqs, 5)
    rows = _testplan_rows(spec)
    test_steps = _testplan_steps(prefix, spec["testplan_plan"], rows, reqs)
    eval_reqs = [f"req-{prefix}-outputs", f"req-{prefix}-evaluation"]
    eval_reqs = [r for r in eval_reqs if r in reqs] or [spec["requirements"][-1]["id"]]
    if f"req-{prefix}-testing" in reqs:
        eval_reqs.append(f"req-{prefix}-testing")
    eval_steps = _eval_steps(prefix, reqs, eval_reqs, spec["worked_eval"])

    family_id = spec["family_id"]; family_title = spec["family_title"]
    common = {
        "family_id": family_id, "family_title": family_title,
        "mark_bands": [], "examiner_evidence": [], "assessment_note": NO_OFFICIAL_NOTE,
    }
    flow_rubric = spec["flow_rubric"]
    flow_checks = [
        {"id": "has_start_end", "label": "One START and one END oval", "type": "flow_structure"},
        {"id": "bcs_symbols", "label": "Uses input, output, process, decision and terminator shapes correctly", "type": "flow_structure"},
        {"id": "dead_ends", "label": "Every path reaches END with no dead ends", "type": "flow_structure"},
        {"id": "labels", "label": "Every decision has two labelled exits (Yes/No)", "type": "flow_structure"},
    ]
    if flow_rubric.get("must_cycle"):
        flow_checks.append({"id": "loop", "label": "Contains the loop that repeats as required", "type": "flow_logic"})
    flow_checks += [{"id": item["id"], "label": item["label"], "type": "flow_logic"} for item in flow_rubric["logic"]]
    pseudo_rubric = spec["pseudo_rubric"]
    pseudo_checks = [{"id": "indentation", "label": "Blocks are consistently indented", "type": "pseudo"}]
    if pseudo_rubric.get("requires_loop"):
        pseudo_checks.append({"id": "loop", "label": "Uses iteration to repeat work", "type": "pseudo"})
    pseudo_checks += [{"id": item["id"], "label": item["label"], "type": "pseudo"} for item in pseudo_rubric["logic"]]
    test_rubric = spec["testplan_rubric"]
    test_checks = [
        {"id": "coverage", "label": "Includes normal, abnormal and extreme data", "type": "testplan"},
        {"id": "boundaries", "label": "Covers the boundary values for this scenario", "type": "testplan"},
        {"id": "specific_expected", "label": "Expected results are specific, not generic 'works'", "type": "testplan"},
    ] + [{"id": item["id"], "label": item["label"], "type": "testplan"} for item in test_rubric["logic"]] + [
        {"id": "evidence_integrity", "label": "Actual results only come from real runs; no invented evidence", "type": "testplan"},
    ]
    py_checks = [{"id": "tests", "label": "Reviewed deterministic tests pass", "type": "python"}] + [
        {"id": sc["id"], "label": sc["label"], "type": "python"} for sc in spec["static_checks"]
    ] + [{"id": "evidence", "label": "Genuine sandbox or interactive run saved as evidence", "type": "python"}]
    eval_checks = [{"id": part["id"], "label": part["label"], "type": "evaluation"} for part in EVAL_PARTS]
    demo = spec.get("trace_demo") or {}
    trace_script = spec.get("trace_script")

    activities = [
        {
            "id": A_FLOW, "number": 1, "part": "Part S", "title": "Activity 1 · Flowchart", "short_title": "Flowchart",
            "marks": 10, "advised_minutes": 70, "tool": "flowchart", "submission": "activity1flowchart_[Registration number]_[surname]_[first letter of first name] as PDF",
            "requirement": spec["brief"], "brief": "Plan the complete logic with accurate BCS symbols, clear labels, complete links and loops that return to the right place.",
            "steps": flow_steps, **common,
            "worked": {"flowchart": flow, "pseudocode": pseudo, "trace_script": trace_script, "demo_case": demo,
                       "explanation": spec["flow_comparison"]},
            "checks": flow_checks, "grading": {"kind": "flowchart", **flow_rubric, "comparison": spec["flow_comparison"]},
            "common_mistakes": spec.get("common_mistakes") or [
                {"mistake": "Adds both band prices or ignores a limit", "why": "The scenario rules define exactly one price rule.", "fix": "Re-read the rules table and trace one worked example through the chart."},
                {"mistake": "Decision without both labelled exits", "why": "A branch cannot be traced when its label or destination is missing.", "fix": "Give every decision a Yes and a No exit that both reach a shape."},
            ],
            "transfer": {"prompt": spec.get("flow_transfer_prompt") or "Change one boundary value in the brief and state which shapes and labels change.", "answer": spec.get("flow_transfer_answer") or "Update the limit in the condition, any message text and the matching boundary tests."},
        },
        {
            "id": A_PSEUDO, "number": 2, "part": "Part S", "title": "Activity 2 · Pseudocode", "short_title": "Pseudocode",
            "marks": 10, "advised_minutes": 70, "tool": "pseudocode", "submission": "activity2pseudocode_[Registration number]_[surname]_[first letter of first name] as PDF",
            "requirement": "Produce unambiguous, indented pseudocode that a developer could use to create the program.",
            "brief": "Use standard keywords and show hierarchy, validation, loops, calculations and all outputs.",
            "steps": pseudo_steps, **common,
            "worked": {"pseudocode": pseudo, "flowchart": flow, "trace_script": trace_script, "demo_case": demo,
                       "explanation": spec["pseudo_comparison"]},
            "checks": pseudo_checks, "grading": {"kind": "pseudocode", **pseudo_rubric, "comparison": spec["pseudo_comparison"]},
            "common_mistakes": spec.get("common_mistakes") or [
                {"mistake": "Loop repeats without reading a new value", "why": "It can never recover from invalid input.", "fix": "Place the INPUT inside the loop."},
                {"mistake": "Missing indentation", "why": "Indentation shows what repeats and what belongs to a branch.", "fix": "Indent every line inside a loop or IF block."},
            ],
            "transfer": {"prompt": spec.get("pseudo_transfer_prompt") or "Rewrite one loop using a different loop keyword and explain what changes.", "answer": spec.get("pseudo_transfer_answer") or "The condition moves to the loop header and any initialisation must happen before it."},
        },
        {
            "id": A_TEST, "number": 3, "part": "Part S", "title": "Activity 3 · Test plan", "short_title": "Test plan",
            "marks": 6, "advised_minutes": 35, "tool": "testplan", "submission": "activity3testplan_[Registration number]_[surname]_[first letter of first name] as PDF",
            "requirement": "Plan normal, abnormal and extreme tests with specific test data and expected results, ready to add actual results after real runs.",
            "brief": "Use normal, abnormal and boundary data. Leave Actual Result blank until you run the program.",
            "steps": test_steps, **common,
            "worked": {"rows": rows, "illustrative_note": "Worked expected results come from the scenario rules; Actual Result stays blank until a real run.", "coverage": {"normal": sum(1 for r in rows if r["type"] == "normal"), "abnormal": sum(1 for r in rows if r["type"] == "abnormal"), "extreme": sum(1 for r in rows if r["type"] == "extreme")}},
            "checks": test_checks, "grading": {"kind": "testplan", **test_rubric, "comparison": spec["testplan_comparison"]},
            "common_mistakes": [
                {"mistake": "Expected result says 'works'", "why": "It cannot be checked objectively.", "fix": "State the exact values, messages and totals expected."},
                {"mistake": "Only tests normal data", "why": "Boundary and invalid cases are where errors hide.", "fix": "Add the boundary values and invalid inputs listed in the rules."},
                {"mistake": "Fills Actual Result without running", "why": "Fabricated evidence is dishonest and invalid.", "fix": "Run the program and copy only the observed output."},
            ],
            "transfer": {"prompt": spec.get("test_transfer_prompt") or "Choose the boundary you think is most likely to fail and write its exact expected result.", "answer": spec.get("test_transfer_answer") or "State the input, the exact expected output and why the boundary matters."},
        },
        {
            "id": A_PROGRAM, "number": 4, "part": "Part S", "title": "Activity 4 · Program & testing", "short_title": "Program & testing",
            "marks": 30, "advised_minutes": 140, "tool": "python", "submission": "activity4code_… as .txt and PDF; activity4testing_… as PDF",
            "requirement": "Write, test and debug the complete program in Python 3, and record genuine iterative testing evidence.",
            "brief": "Implement the scenario rules, run the deterministic tests, then save genuine run output as testing evidence.",
            "steps": py_steps, **common,
            "worked": {"python": {
                "title": spec["family_title"] + " program", "language": "Python 3", "code": py_code, "starter": spec.get("starter") or "# Write your program here using the scenario rules.\n# Read input(), calculate the required values and print the outputs.\n",
                "tests": _python_tests(spec), "static_checks": spec["static_checks"], "concepts": spec.get("concepts") or ["functions", "loops", "selection", "validation"],
                "assumptions": spec.get("assumptions") or ["Inputs are read from standard input exactly as described in the brief.", "Currency is rounded to 2 decimal places."],
                "illustrative_run": {"note": "Illustrative demonstration only — not evidence that the learner ran a test.", "inputs": demo.get("inputs") or [], "outputs": demo.get("expected") or []},
            }, "testing_log": [
                {"test": 1, "observed": "Illustrative: an early draft used a wrong boundary comparison and failed a boundary test.", "cause": "The boundary value fell into the wrong band or was accepted when it should be rejected.", "change": "Corrected the comparison to match the inclusive/exclusive rule in the brief.", "retest": "The boundary test and its neighbouring value were rerun and both matched the expected result.", "labelled": "illustrative"},
            ]},
            "checks": py_checks, "grading": {"kind": "python"},
            "common_mistakes": [
                {"mistake": "Off-by-one boundary", "why": "The brief states whether each boundary is inclusive.", "fix": "Check every limit against the worked boundary tests."},
                {"mistake": "Invented evidence", "why": "Actual Result must be observed from a real run.", "fix": "Run in the sandbox or interactively and attach the real output."},
            ],
            "transfer": {"prompt": "Change one rule constant and rerun the boundary tests. State which expected results change.", "answer": "Update the constant, recompute the affected expected values and rerun the boundary tests."},
        },
        {
            "id": A_EVAL, "number": 5, "part": "Part S", "title": "Activity 5 · Evaluation", "short_title": "Evaluation",
            "marks": 12, "advised_minutes": 45, "tool": "evaluation", "submission": "activity5evaluation_[Registration number]_[surname]_[first letter of first name] as PDF",
            "requirement": "Evaluate how well the program meets the scenario, its quality and performance, coding convention choices and changes made during development.",
            "brief": "Write justified, evidence-based judgements using real run evidence; do not invent results.",
            "steps": eval_steps, **common,
            "worked": {"text": spec["worked_eval"], "structure": [
                {"heading": "Requirements met", "evidence": "Validation, rule calculations, outputs", "judgement": "Meets the scenario rules; limitations are stated explicitly."},
                {"heading": "Quality and performance", "evidence": "Small helper functions, loops, clear messages", "judgement": "Readable and robust for the stated input range."},
                {"heading": "Coding conventions", "evidence": "snake_case names, constants, docstrings, comments", "judgement": "Consistent and maintainable."},
                {"heading": "Development changes", "evidence": "A failing boundary test, the fix and the retest", "judgement": "Iterative improvement supported by evidence."},
                {"heading": "Limitations and improvements", "evidence": "One genuine limitation and its user impact", "judgement": "Reasonable next step."},
            ], "illustrative": True},
            "checks": eval_checks, "grading": {"kind": "writing", "parts": EVAL_PARTS, "comparison": "Compare your evaluation with the worked evaluation. Each judgement must cite a code line or observed result; illustrations are labelled."},
            "common_mistakes": [
                {"mistake": "Listing features without judgement", "why": "It does not evaluate quality or effect on the user.", "fix": "Use requirement → evidence → judgement → limitation."},
                {"mistake": "Claiming tests passed without evidence", "why": "Unsupported and potentially dishonest.", "fix": "Cite saved real runs only."},
            ],
            "transfer": {"prompt": "Write a supported judgement about one limitation of your program and what you would change next.", "answer": "Name the limitation, its effect on the user and the specific change with its expected benefit."},
        },
    ]
    return {
        "id": spec["id"], "unit_id": "unit4", "source_kind": "generated", "lesson_version": LESSON_VERSION,
        "pack_version": PACK_VERSION, "family_id": family_id, "family_title": family_title,
        "title": spec["title"], "subtitle": spec["subtitle"], "paper_ref": "31771H", "paper_code": spec["paper_code"],
        "series": spec["series"], "file_id": "", "file_name": f"Atlas practice booklet — {family_title}",
        "source_docs": [{"role": "practice_booklet", "file_id": "", "name": f"Atlas practice booklet — {family_title}", "pages": 7, "status": "generated", "note": "Atlas-authored practice booklet. Not a Pearson paper."}],
        "source_status": {"question_paper": "generated", "mark_scheme": "none", "examiner_report": "none",
                          "note": "Atlas-authored practice scenario: no official examiner judgement, matched mark scheme or grade guarantee applies."},
        "total_marks": 68, "duration": {"minutes": 360, "label": "Practice booklet · suggested rehearsal time (not an official duration)", "verified": False},
        "variant_seed": None,
        "variation_notes": [f"Atlas-authored practice family: {family_title}.", "Rules, units, boundaries, rounding and expected results are defined in the booklet facts.", "No Pearson attribution, examiner judgement or grade guarantee applies."],
        "facts": spec["facts"], "requirements": spec["requirements"], "annotations": [], "activities": activities,
        "examiner_examples": [],
        "official_document_notes": {"mark_scheme_file": "", "examiner_report_file": "", "note": NO_OFFICIAL_NOTE},
        "practice_family": True, "booklet": spec["facts"].get("booklet"),
    }




# ---------------------------------------------------------------------------
# Family 2 — Cinema bookings
# ---------------------------------------------------------------------------

def _cinema_spec() -> dict[str, Any]:
    P = "cinema"
    reqs = [
        _req(P, "booking", "Validate bookings of 1–8 tickets, or 0 to finish", 2,
             "Enter 1 to 8 tickets for each booking, or 0 to finish the day. Invalid counts are rejected and asked again.",
             "The program handles several bookings in one run until 0 is entered.", [A_FLOW, A_PSEUDO, A_PROGRAM]),
        _req(P, "ages", "Price each ticket by age category", 2,
             "Child (0–11) £6.50, Teen (12–17) £8.50, Adult (18–64) £11.00, Senior (65+) £8.00.",
             "Each ticket reads one age from 0 to 120 and maps it to exactly one category price.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "discount", "Apply a 10% discount for 5 or more tickets", 2,
             "Bookings of 5 or more tickets get 10% off the ticket subtotal. Bookings of 1–4 get no discount.",
             "Discount is calculated on the subtotal and subtracted to give the total.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM]),
        _req(P, "seats", "Limit to 40 seats and decline overbooking without changing availability", 2,
             "The cinema has 40 seats. If a booking asks for more seats than remain, decline it, print how many seats remain and leave availability unchanged.",
             "Seats are only reduced when a booking is accepted.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM]),
        _req(P, "outputs", "Print ticket lines and a booking receipt", 2,
             "Print one line per ticket, then Subtotal, Discount, Total and Seats remaining for each accepted booking.",
             "At the end print the day summary with seats remaining.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "testing", "Plan and record genuine testing", 5,
             "Plan normal, abnormal and boundary tests with specific expected results, then record only real observed outputs.",
             "Boundary values include 4/5 tickets, ages 11/12, 17/18, 64/65, the last seat and overbooking.", [A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "evaluation", "Evaluate the program with evidence", 6,
             "Evaluate how well the program meets the cinema booking rules, its quality and the changes you made.",
             "Support each judgement with a test or code line.", [A_EVAL]),
    ]
    nodes = [
        _node("c_start", "start", "START", 330, 16, 150, 54),
        _node("c_tickets", "input", "INPUT tickets", 300, 96, 240, 58),
        _node("c_tickets_dec", "decision", "Is 0 <= tickets <= 8?", 250, 180, 340, 88),
        _node("c_tickets_err", "output", 'OUTPUT "Enter 0 to 8 tickets"', 730, 190, 280, 64),
        _node("c_finish_dec", "decision", "tickets = 0?", 250, 294, 340, 88),
        _node("c_end", "end", "END", 780, 304, 150, 54),
        _node("c_avail_dec", "decision", "tickets <= available?", 250, 408, 340, 88),
        _node("c_declined", "output", 'OUTPUT "Declined: only available seats left"', 730, 418, 280, 64),
        _node("c_loop", "decision", "ticket <= tickets?", 250, 522, 340, 88),
        _node("c_age", "input", "INPUT age", 300, 630, 240, 58),
        _node("c_cat", "process", "category, price = ageCategory(age): Child 6.50 / Teen 8.50 / Adult 11.00 / Senior 8.00", 230, 712, 380, 72),
        _node("c_sub", "process", "subtotal = subtotal + price", 260, 796, 320, 62),
        _node("c_next", "process", "ticket = ticket + 1", 260, 880, 320, 62),
        _node("c_discount", "process", "discount = 10% if tickets >= 5 else 0", 250, 966, 340, 66),
        _node("c_update", "process", "total = subtotal - discount; available = available - tickets", 230, 1054, 380, 72),
        _node("c_receipt", "output", "OUTPUT ticket lines, subtotal, discount, total, seats remaining", 220, 1148, 400, 78),
    ]
    edges = [
        _edge("e1", "c_start", "c_tickets"), _edge("e2", "c_tickets", "c_tickets_dec"),
        _edge("e3", "c_tickets_dec", "c_finish_dec", "Yes"), _edge("e4", "c_tickets_dec", "c_tickets_err", "No"),
        _edge("e5", "c_tickets_err", "c_tickets", "retry"),
        _edge("e6", "c_finish_dec", "c_end", "Yes"), _edge("e7", "c_finish_dec", "c_avail_dec", "No"),
        _edge("e8", "c_avail_dec", "c_declined", "No"), _edge("e9", "c_declined", "c_tickets", "next booking"),
        _edge("e10", "c_avail_dec", "c_loop", "Yes"), _edge("e11", "c_loop", "c_age", "Yes"),
        _edge("e13", "c_age", "c_cat"), _edge("e14", "c_cat", "c_sub"), _edge("e15", "c_sub", "c_next"),
        _edge("e16", "c_next", "c_loop", "loop"), _edge("e12", "c_loop", "c_discount", "No"),
        _edge("e17", "c_discount", "c_update"), _edge("e18", "c_update", "c_receipt"),
        _edge("e19", "c_receipt", "c_tickets", "next booking"),
    ]
    plan = [
        {"n": 1, "title": "Start the booking program", "goal": "Start with one START oval for the cinema booking program.", "add_nodes": ["c_start"], "active": ["c_start"], "reqs": [f"req-{P}-booking"]},
        {"n": 2, "title": "Input the number of tickets", "goal": "Add INPUT tickets so staff enter how many seats this booking wants (0 finishes the day).", "add_nodes": ["c_tickets"], "add_edges": ["e1"], "active": ["c_tickets", "e1"], "reqs": [f"req-{P}-booking"]},
        {"n": 3, "title": "Validate 0 to 8 tickets", "goal": "Ask: is tickets from 0 to 8? Yes checks whether the day is finished; No shows a clear message and asks again.", "add_nodes": ["c_tickets_dec", "c_tickets_err", "c_finish_dec"], "add_edges": ["e2", "e3", "e4"], "active": ["c_tickets_dec", "e3", "e4"], "reqs": [f"req-{P}-booking"], "pause": "prediction", "prediction": ("A booking asks for 9 tickets. Which exit is taken?", "No → OUTPUT the error → ask for 0 to 8 again.", "9 is above the maximum of 8 tickets per booking.")},
        {"n": 4, "title": "Return an invalid count to the prompt", "goal": "Connect the count error back to INPUT tickets so the booking can be corrected.", "add_edges": ["e5"], "active": ["c_tickets_err", "e5"], "reqs": [f"req-{P}-booking"], "pause": "retry"},
        {"n": 5, "title": "Finish the day or check seats", "goal": "If tickets = 0, go to END. Otherwise check that enough seats remain before reading ages.", "add_nodes": ["c_avail_dec", "c_declined", "c_end"], "add_edges": ["e6", "e7", "e8"], "active": ["c_finish_dec", "e6", "e8"], "reqs": [f"req-{P}-seats", f"req-{P}-booking"], "pause": "prediction", "prediction": ("tickets = 0. Which shape runs next?", "END — the day is finished.", "Zero is the signal to stop taking bookings.")},
        {"n": 6, "title": "Decline overbooking without changing seats", "goal": "If tickets > available, OUTPUT the declined message and return to INPUT tickets. Availability stays unchanged; otherwise start the ticket loop.", "add_nodes": ["c_loop"], "add_edges": ["e9", "e10"], "active": ["c_avail_dec", "e9", "e10"], "reqs": [f"req-{P}-seats"], "pause": "retry", "prediction": ("0 seats remain and a booking asks for 1. What happens?", "Declined: only 0 seats available. Seats remain 0.", "The declined path returns to the ticket prompt without subtracting seats.")},
        {"n": 7, "title": "Repeat once per ticket", "goal": "Add the loop condition ticket <= tickets. Yes reads the next age; No moves on to the discount.", "add_nodes": ["c_age"], "add_edges": ["e11"], "active": ["c_loop", "e11"], "reqs": [f"req-{P}-ages"]},
        {"n": 8, "title": "Input an age and find the category price", "goal": "Read one age and map it to Child £6.50, Teen £8.50, Adult £11.00 or Senior £8.00.", "add_nodes": ["c_cat"], "add_edges": ["e13"], "active": ["c_cat", "e13"], "reqs": [f"req-{P}-ages"], "variables": {"age": 15, "category": "Teen", "price": 8.5}},
        {"n": 9, "title": "Add the ticket price to the subtotal", "goal": "Add this ticket's price to subtotal so the booking total accumulates.", "add_nodes": ["c_sub"], "add_edges": ["e14"], "active": ["c_sub", "e14"], "reqs": [f"req-{P}-ages"]},
        {"n": 10, "title": "Count the ticket", "goal": "Add 1 to ticket so the loop processes each ticket once.", "add_nodes": ["c_next"], "add_edges": ["e15"], "active": ["c_next", "e15"], "reqs": [f"req-{P}-ages"]},
        {"n": 11, "title": "Return to the ticket loop", "goal": "Follow the loop arrow from ticket = ticket + 1 back to ticket <= tickets.", "add_edges": ["e16"], "active": ["c_next", "e16"], "reqs": [f"req-{P}-ages"], "pause": "prediction", "prediction": ("After the last ticket, ticket becomes 6 for a 5-ticket booking. Which exit is taken?", "No → move on to the discount.", "6 is greater than 5, so every ticket has been priced.")},
        {"n": 12, "title": "Apply the group discount", "goal": "When tickets >= 5, discount is 10% of subtotal; otherwise discount is 0.", "add_nodes": ["c_discount"], "add_edges": ["e12"], "active": ["c_loop", "e12", "c_discount"], "reqs": [f"req-{P}-discount"], "pause": "prediction", "prediction": ("Five tickets have subtotal £45.00. What are the discount and total?", "Discount £4.50, total £40.50.", "10% of £45.00 is £4.50; subtract it from the subtotal.")},
        {"n": 13, "title": "Calculate the total and reduce availability", "goal": "Set total = subtotal − discount and subtract tickets from available.", "add_nodes": ["c_update"], "add_edges": ["e17"], "active": ["c_discount", "e17", "c_update"], "reqs": [f"req-{P}-seats", f"req-{P}-discount"], "variables": {"subtotal": 45.0, "discount": 4.5, "total": 40.5, "available": 35}},
        {"n": 14, "title": "Print the receipt and take the next booking", "goal": "OUTPUT each ticket line, Subtotal, Discount, Total and Seats remaining, then return to INPUT tickets for the next booking.", "add_nodes": ["c_receipt"], "add_edges": ["e18", "e19"], "active": ["c_receipt"], "reqs": [f"req-{P}-outputs"], "pause": "output", "outputs": ["Subtotal: £45.00", "Discount: £4.50", "Total: £40.50", "Seats remaining: 35"]},
    ]
    pseudo = [
        ("c_start", 0, "START", "c_start"), ("c_seats", 0, "SET available = 40", "c_tickets"), ("c_repeat", 0, "REPEAT", "c_tickets"),
        ("c_tickets", 1, "INPUT tickets", "c_tickets"),
        ("c_while_bad", 1, "WHILE NOT isWholeNumber(tickets) OR tickets < 0 OR tickets > 8", "c_tickets_dec"),
        ("c_err", 2, 'OUTPUT "Enter 0 to 8 tickets"', "c_tickets_err"), ("c_again", 2, "INPUT tickets", "c_tickets"), ("c_endwhile_bad", 1, "ENDWHILE", "c_tickets_dec"),
        ("c_if_booking", 1, "IF tickets > 0 THEN", "c_finish_dec"),
        ("c_if_avail", 2, "IF tickets > available THEN", "c_avail_dec"),
        ("c_declined", 3, 'OUTPUT "Declined: only " + available + " seats available."', "c_declined"),
        ("c_else_avail", 2, "ELSE", "c_avail_dec"),
        ("c_init", 3, "SET subtotal = 0", "c_loop"), ("c_init_ticket", 3, "SET ticket = 1", "c_loop"),
        ("c_loop", 3, "WHILE ticket <= tickets DO", "c_loop"),
        ("c_age", 4, "INPUT age", "c_age"), ("c_cat", 4, "SET category, price = ageCategory(age)  {Child 6.50, Teen 8.50, Adult 11.00, Senior 8.00}", "c_cat"),
        ("c_line", 4, 'OUTPUT "Ticket " + ticket + ": " + category + " £" + price', "c_cat"),
        ("c_sub", 4, "SET subtotal = subtotal + price", "c_sub"), ("c_next", 4, "SET ticket = ticket + 1", "c_next"), ("c_loop_end", 3, "ENDWHILE", "c_loop"),
        ("c_if_disc", 3, "IF tickets >= 5 THEN", "c_discount"), ("c_disc", 4, "SET discount = subtotal * 10 / 100", "c_discount"),
        ("c_else_disc", 3, "ELSE", "c_discount"), ("c_no_disc", 4, "SET discount = 0", "c_discount"), ("c_endif_disc", 3, "ENDIF", "c_discount"),
        ("c_total", 3, "SET total = subtotal - discount", "c_update"), ("c_update", 3, "SET available = available - tickets", "c_update"),
        ("c_receipt", 3, 'OUTPUT "Subtotal: £" + subtotal, "Discount: £" + discount, "Total: £" + total, "Seats remaining: " + available', "c_receipt"),
        ("c_endif_avail", 2, "ENDIF", "c_avail_dec"), ("c_endif_booking", 1, "ENDIF", "c_finish_dec"),
        ("c_until", 0, "UNTIL tickets = 0", "c_finish_dec"), ("c_summary", 0, 'OUTPUT "Bookings complete. Seats remaining: " + available', "c_finish_dec"), ("c_end", 0, "END", "c_end"),
    ]
    code = '''SEATS = 40
MAX_TICKETS = 8
PRICES = {"Child": 6.50, "Teen": 8.50, "Adult": 11.00, "Senior": 8.00}


def read_int(prompt, low, high):
    """Read a whole number within the inclusive range low..high."""
    while True:
        raw = input(prompt).strip()
        try:
            value = int(raw)
        except ValueError:
            print(f"Invalid response. Enter a whole number from {low} to {high}.")
            continue
        if low <= value <= high:
            return value
        print(f"Invalid response. Enter a whole number from {low} to {high}.")


def age_category(age):
    """Map an age 0-120 to one ticket category."""
    if age < 12:
        return "Child"
    if age < 18:
        return "Teen"
    if age < 65:
        return "Adult"
    return "Senior"


def main():
    available = SEATS
    while True:
        tickets = read_int("How many tickets (1-8, 0 to finish): ", 0, MAX_TICKETS)
        if tickets == 0:
            break
        if tickets > available:
            print(f"Declined: only {available} seats available.")
            continue
        subtotal = 0.0
        lines = []
        for number in range(1, tickets + 1):
            age = read_int(f"Ticket {number} age: ", 0, 120)
            category = age_category(age)
            price = PRICES[category]
            subtotal += price
            lines.append(f"Ticket {number}: {category} £{price:.2f}")
        discount = round(subtotal * 0.10, 2) if tickets >= 5 else 0.0
        total = subtotal - discount
        available -= tickets
        for line in lines:
            print(line)
        print(f"Subtotal: £{subtotal:.2f}")
        print(f"Discount: £{discount:.2f}")
        print(f"Total: £{total:.2f}")
        print(f"Seats remaining: {available}")
    print(f"Bookings complete. Seats remaining: {available}")


if __name__ == "__main__":
    main()
'''
    mixed = "5\n8\n15\n40\n70\n30\n0\n"
    py_tests = [
        {"name": "Normal: mixed group of 5 gets 10% discount and receipt", "runs": [{"stdin": mixed, "stdout_contains": ["Ticket 1: Child £6.50", "Ticket 2: Teen £8.50", "Ticket 3: Adult £11.00", "Ticket 4: Senior £8.00", "Ticket 5: Adult £11.00", "Subtotal: £45.00", "Discount: £4.50", "Total: £40.50", "Seats remaining: 35", "Bookings complete. Seats remaining: 35"]}]},
        {"name": "Boundary: 4 tickets get no discount; ages 11/12/18/65 map to Child/Teen/Adult/Senior", "runs": [{"stdin": "4\n11\n12\n18\n65\n0\n", "stdout_contains": ["Ticket 1: Child £6.50", "Ticket 2: Teen £8.50", "Ticket 3: Adult £11.00", "Ticket 4: Senior £8.00", "Subtotal: £34.00", "Discount: £0.00", "Total: £34.00", "Seats remaining: 36"]}]},
        {"name": "Boundary: age 17 is Teen and age 64 is Adult; 6 tickets get discount", "runs": [{"stdin": "6\n11\n12\n17\n18\n64\n65\n0\n", "stdout_contains": ["Ticket 2: Teen £8.50", "Ticket 3: Teen £8.50", "Ticket 5: Adult £11.00", "Ticket 6: Senior £8.00", "Subtotal: £53.50", "Discount: £5.35", "Total: £48.15"]}]},
        {"name": "Boundary: last seats sold, then overbooking declined without changing availability", "runs": [{"stdin": "8\n30\n30\n30\n30\n30\n30\n30\n30\n8\n30\n30\n30\n30\n30\n30\n30\n30\n8\n30\n30\n30\n30\n30\n30\n30\n30\n8\n30\n30\n30\n30\n30\n30\n30\n30\n7\n30\n30\n30\n30\n30\n30\n30\n1\n30\n1\n30\n0\n", "stdout_contains": ["Seats remaining: 32", "Seats remaining: 0", "Total: £11.00", "Declined: only 0 seats available.", "Bookings complete. Seats remaining: 0"]}]},
        {"name": "Abnormal: invalid ticket count 9 and invalid age 130 are rejected", "runs": [{"stdin": "9\n1\n130\n30\n0\n", "stdout_contains": ["from 0 to 8", "from 0 to 120", "Ticket 1: Adult £11.00", "Total: £11.00", "Seats remaining: 39"]}]},
    ]
    py_plan = [
        {"n": 1, "title": "Set the seat limit, booking limit and prices", "goal": "Start with SEATS = 40, MAX_TICKETS = 8 and the four age-category prices as named constants.", "start": "SEATS = 40", "end": "PRICES =", "reqs": [f"req-{P}-ages", f"req-{P}-seats"]},
        {"n": 2, "title": "Validate whole numbers in a range", "goal": "read_int() loops until the user enters a whole number between low and high inclusive.", "start": "def read_int", "end": "from {low} to {high}.", "reqs": [f"req-{P}-booking"], "pause": "prediction", "prediction": ("The user types 9 for a ticket count. What happens?", "The message prints and the prompt repeats until 0–8 is entered.", "9 is outside the inclusive range 0–8.")},
        {"n": 3, "title": "Map each age to one category", "goal": "age_category() returns Child under 12, Teen 12–17, Adult 18–64 and Senior 65 or over.", "start": "def age_category", "end": 'return "Senior"', "reqs": [f"req-{P}-ages"], "pause": "prediction", "prediction": ("What category and price does age 12 get?", "Teen, £8.50.", "12 is not under 12, but it is under 18.")},
        {"n": 4, "title": "Read a booking and finish on zero", "goal": "main() keeps taking bookings until 0 is entered, then leaves the loop.", "start": "def main", "end": "if tickets == 0:", "reqs": [f"req-{P}-booking"]},
        {"n": 5, "title": "Decline overbooking without changing seats", "goal": "If tickets is greater than available, print the declined message and continue to the next booking without subtracting seats.", "start": "if tickets > available:", "end": "continue", "reqs": [f"req-{P}-seats"], "pause": "prediction", "prediction": ("0 seats remain and 1 ticket is requested. What is printed and what is available afterwards?", "Declined: only 0 seats available; availability stays 0.", "The continue skips the seat update.")},
        {"n": 6, "title": "Price each ticket and build the subtotal", "goal": "For each ticket read an age, find the category price, print the ticket line and add the price to subtotal.", "start": "subtotal = 0.0", "end": "subtotal += price", "reqs": [f"req-{P}-ages"], "variables": {"tickets": 5, "subtotal": 45.0}},
        {"n": 7, "title": "Apply the 10% group discount", "goal": "If tickets is 5 or more, discount is 10% of subtotal rounded to 2 decimal places; otherwise discount is 0.", "start": "discount = round(", "end": "total = subtotal - discount", "reqs": [f"req-{P}-discount"], "pause": "prediction", "prediction": ("Five tickets have subtotal £45.00. What are discount and total?", "£4.50 and £40.50.", "10% of £45.00 is £4.50; subtract from subtotal.")},
        {"n": 8, "title": "Reduce availability only for accepted bookings", "goal": "Subtract tickets from available after the booking is accepted, then print the receipt lines.", "start": "available -= tickets", "end": "Seats remaining:", "reqs": [f"req-{P}-seats", f"req-{P}-outputs"], "outputs": ["Subtotal: £45.00", "Discount: £4.50", "Total: £40.50", "Seats remaining: 35"]},
        {"n": 9, "title": "Print the day summary and finish", "goal": "After the loop print the final seats remaining. Call main() only when run directly.", "start": 'print(f"Bookings complete', "end": "main()", "reqs": [f"req-{P}-testing"], "pause": "output", "use_req_page": False, "outputs": ["Bookings complete. Seats remaining: 35"]},
    ]
    testplan_rows = [
        ("normal", "Normal: mixed group of 5 gets the 10% discount", "Ages 8, 15, 40, 70, 30 (5 tickets)", "Child £6.50, Teen £8.50, Adult £11.00, Senior £8.00, Adult £11.00; Subtotal £45.00; Discount £4.50; Total £40.50; Seats remaining 35"),
        ("normal", "Normal: 4 tickets get no discount", "Ages 10, 12, 18, 65 (4 tickets)", "Subtotal £34.00; Discount £0.00; Total £34.00; Seats remaining 36"),
        ("normal", "Normal: two separate bookings reduce seats twice", "Booking 1: 2 adults; Booking 2: 1 senior; then 0", "Seats remaining 38 after booking 1 and 37 after booking 2; day summary seats 37"),
        ("extreme", "Boundary: age 11 is Child and age 12 is Teen", "Ages 11 and 12 in a 2-ticket booking", "Ticket 1 Child £6.50; Ticket 2 Teen £8.50; Total £15.00"),
        ("extreme", "Boundary: age 17 is Teen and age 18 is Adult", "Ages 17 and 18 in a 2-ticket booking", "Ticket 1 Teen £8.50; Ticket 2 Adult £11.00; Total £19.50"),
        ("extreme", "Boundary: age 64 is Adult and age 65 is Senior", "Ages 64 and 65 in a 2-ticket booking", "Ticket 1 Adult £11.00; Ticket 2 Senior £8.00; Total £19.00"),
        ("extreme", "Boundary: 4 tickets no discount; 5 tickets 10% discount", "Booking of 4 adults then booking of 5 adults", "4 tickets: Discount £0.00, Total £44.00; 5 tickets: Subtotal £55.00, Discount £5.50, Total £49.50"),
        ("extreme", "Boundary: last seats sold, next booking of 1 declined", "8,8,8,8,7 then 1 then 1 more (0 to finish)", "Seats remaining 0 after the last seat; next request prints Declined: only 0 seats available.; Seats remaining stays 0"),
        ("extreme", "Boundary: overbooking declined leaves availability unchanged", "Book 8 four times (32 seats), then request 8 when only 8 remain, then request 1", "8 accepted leaving 0; next 8 declined; availability stays 0"),
        ("abnormal", "Abnormal: ticket count 9 and -1 rejected", "9 then -1 then 1", "Prompt repeats naming 0 to 8; 1 ticket is then accepted"),
        ("abnormal", "Abnormal: age 130 and -5 rejected", "1 ticket; ages 130, -5, then 30", "Prompt repeats naming 0 to 120; Adult £11.00 is charged"),
        ("abnormal", "Abnormal: non-numeric ticket count rejected", "abc then 2", "Error message; 2 tickets accepted"),
    ]
    testplan_plan = [
        {"n": 1, "title": "Plan normal bookings and the discount rule", "goal": "Start with a mixed group of 5 that gets the discount, a 4-ticket booking with no discount and two bookings in one run.", "rows": 3, "focus": "purpose", "reqs": [f"req-{P}-booking", f"req-{P}-discount"]},
        {"n": 2, "title": "Add age category and discount boundaries", "goal": "Add rows for ages 11/12, 17/18, 64/65 and for 4 versus 5 tickets so off-by-one category and discount errors are caught.", "rows": 7, "focus": "data", "reqs": [f"req-{P}-ages", f"req-{P}-discount"], "pause": "prediction", "prediction": ("Which ages sit on the Child/Teen and Adult/Senior boundaries?", "11/12 and 64/65.", "Child is under 12; Senior is 65 and over.")},
        {"n": 3, "title": "Add seat limits, last seat and overbooking", "goal": "Add rows for the last seat, a declined overbooking and availability unchanged after rejection.", "rows": 9, "focus": "data", "reqs": [f"req-{P}-seats"], "pause": "prediction", "prediction": ("A booking is declined for overbooking. What must Seats remaining show afterwards?", "The same number as before the request.", "Declined bookings do not subtract seats.")},
        {"n": 4, "title": "Add abnormal input tests", "goal": "Add rows for ticket count 9 and -1, ages 130 and -5 and a non-numeric count.", "rows": 12, "focus": "data", "reqs": [f"req-{P}-booking", f"req-{P}-ages"]},
        {"n": 5, "title": "Keep actual results for real runs only", "goal": "Leave Actual Result blank until you run the program, then copy only observed output and record the retest after any fix.", "rows": 12, "focus": "actual", "reqs": [f"req-{P}-testing"], "pause": "input", "why": "Expected results come from the rules; actual results must be observed from a genuine run."},
    ]
    flow_rubric = [
        {"id": "booking_validation", "label": "Validates ticket counts 0–8 and repeats invalid entries", "groups": [["0.{0,8}8|maxtickets|tickets"], ["invalid|error|enter 0|retry|again|whole"]], "hint": "Validate 0–8 tickets and loop back to the input with a clear message."},
        {"id": "seats", "label": "Checks seats available and declines overbooking without reducing availability", "groups": [["available|seats"], ["declin|overbook|>" ], ["unchanged|continue|not.*subtract|retry|next booking"]], "hint": "Add a decision tickets > available that prints the declined message and returns to the ticket prompt."},
        {"id": "age_prices", "label": "Maps ages to the four category prices", "groups": [["child|teen|adult|senior"], ["6\\.50|8\\.50|11|8"], ["age"]], "hint": "Show how age maps to Child £6.50, Teen £8.50, Adult £11.00 and Senior £8.00."},
        {"id": "discount", "label": "Applies 10% discount only for 5 or more tickets", "groups": [["5"], ["10%|0\\.10|/ 100|\\* 0\\.1"], ["discount"]], "hint": "Add a decision tickets >= 5 that calculates discount = 10% of subtotal, otherwise 0."},
        {"id": "loop", "label": "Prices each ticket in a loop and accumulates the subtotal", "groups": [["loop|ticket = ticket \\+|ticket \\+ 1|while|for each|repeat"], ["subtotal|total"]], "hint": "Loop once per ticket adding each price to subtotal."},
        {"id": "outputs", "label": "Outputs ticket lines, subtotal, discount, total and seats remaining", "groups": [["output|display|print"], ["subtotal"], ["discount"], ["total"], ["seats remaining|available"]], "hint": "Output the ticket lines and receipt including seats remaining."},
    ]
    pseudo_rubric = [
        {"id": "booking_validation", "label": "Validates ticket counts 0–8 with a loop", "groups": [["repeat|while|until"], ["0.{0,8}8|maxtickets|tickets"], ["invalid|error|enter|whole"]], "hint": "Use a loop that re-reads tickets and rejects values outside 0–8."},
        {"id": "seats", "label": "Declines overbooking without changing availability", "groups": [["available|seats"], ["declin|overbook|>"], ["unchanged|not.*subtract|endif|else"]], "hint": "IF tickets > available THEN OUTPUT the declined message, otherwise reduce availability."},
        {"id": "age_prices", "label": "Maps ages to category prices", "groups": [["child|teen|adult|senior"], ["6\\.50|8\\.50|11|8"], ["age"]], "hint": "SET category and price from the age bands."},
        {"id": "discount", "label": "Applies 10% discount only for 5 or more tickets", "groups": [["5"], ["10|0\\.10|/ 100"], ["discount"]], "hint": "IF tickets >= 5 THEN discount = subtotal * 10 / 100 ELSE discount = 0."},
        {"id": "outputs", "label": "Outputs ticket lines and receipt values", "groups": [["output|print|display"], ["subtotal"], ["discount"], ["total"], ["available|seats remaining"]], "hint": "Output each ticket line and the receipt including seats remaining."},
    ]
    test_rubric = [
        {"id": "discount_rule", "label": "Tests both 4 tickets (no discount) and 5 tickets (10% discount)", "groups": [["4"], ["5"], ["10%|discount|4\\.50|5\\.50"]], "hint": "Add a 4-ticket and a 5-ticket booking with exact discount totals."},
        {"id": "age_boundaries", "label": "Tests age category boundaries 11/12, 17/18 and 64/65", "groups": [["11"], ["12"], ["17"], ["18"], ["64"], ["65"]], "hint": "Include ages either side of each category boundary."},
        {"id": "seat_limit", "label": "Tests the last seat and a declined overbooking with unchanged availability", "groups": [["last|0|40"], ["declin|overbook|available"], ["unchanged|stays|remain"]], "hint": "Sell the last seat, then request one more and expect Declined with seats unchanged."},
        {"id": "bad_type", "label": "Tests invalid ticket counts and ages", "groups": [["9|abc|non[- ]?numeric|-1|invalid|130"]], "hint": "Add abnormal rows for 9 tickets, a non-numeric count and an out-of-range age."},
    ]
    return {
        "id": "u4-practice-cinema", "family_id": "u4-cinema", "family_title": "Cinema bookings",
        "title": "Unit 4 · Atlas practice — Cinema bookings", "subtitle": "Atlas-authored practice booklet · Cinema bookings · 68 marks · not a Pearson paper",
        "paper_code": "ATLAS-U4-CINEMA", "series": "Atlas practice",
        "brief": "A 40-seat cinema takes bookings of 1–8 tickets until 0 is entered. Price each ticket by age: Child 0–11 £6.50, Teen 12–17 £8.50, Adult 18–64 £11.00, Senior 65+ £8.00. Bookings of 5 or more get 10% off the subtotal. Decline overbooking without changing availability and print a receipt.",
        "facts": {
            "unit_id": "unit4", "paper_ref": "31771H", "scenario": "cinema", "seats": 40, "max_tickets": 8,
            "prices": {"Child": 6.5, "Teen": 8.5, "Adult": 11.0, "Senior": 8.0},
            "age_bands": [{"label": "Child", "ages": "0-11", "price": 6.5}, {"label": "Teen", "ages": "12-17", "price": 8.5}, {"label": "Adult", "ages": "18-64", "price": 11.0}, {"label": "Senior", "ages": "65-120", "price": 8.0}],
            "group_discount": {"min_tickets": 5, "percent": 10},
            "worked_examples": [{"input": "Ages 8, 15, 40, 70, 30", "working": "£6.50 + £8.50 + £11.00 + £8.00 + £11.00 = £45.00; 10% discount £4.50", "result": "Total £40.50; seats remaining 35"}],
            "inputs": ["repeated bookings: number of tickets 1–8, or 0 to finish", "one age (0–120) per ticket"],
            "outputs": ["one line per ticket with category and price", "Subtotal, Discount, Total and Seats remaining per booking", "day summary with final seats remaining"],
            "booklet": {
                "heading": "Cinema box office bookings", "brief": "Take repeated bookings, price tickets by age, apply the group discount and protect the 40-seat limit.",
                "rules": [
                    "The cinema has 40 seats. Each booking is 1–8 tickets; enter 0 to finish the day.",
                    "Child 0–11 £6.50; Teen 12–17 £8.50; Adult 18–64 £11.00; Senior 65+ £8.00.",
                    "Bookings of 5 or more tickets get 10% off the ticket subtotal. Round money to 2 decimal places.",
                    "If a booking asks for more tickets than seats remain, decline it, print how many seats remain and leave availability unchanged.",
                    "Print each ticket line, then Subtotal, Discount, Total and Seats remaining. Finish with the day summary.",
                ],
                "examples": [{"prompt": "Ages 8, 15, 40, 70, 30.", "answer": "Subtotal £45.00, discount £4.50, total £40.50, seats remaining 35."}, {"prompt": "0 seats remain and a booking asks for 1.", "answer": "Declined: only 0 seats available. Seats remaining stays 0."}],
            },
        },
        "requirements": reqs, "flow": {"nodes": nodes, "edges": edges, "viewBox": {"w": 1120, "h": 1260}},
        "flow_plan": plan, "pseudo": pseudo, "pseudo_plan": [
            {"n": 1, "title": "Start with 40 seats and repeat bookings", "goal": "START, SET available = 40 and open a REPEAT loop for each booking.", "first": "c_start", "last": "c_repeat", "reqs": [f"req-{P}-seats", f"req-{P}-booking"]},
            {"n": 2, "title": "Input and validate the ticket count", "goal": "INPUT tickets, then WHILE it is not a whole number from 0 to 8, OUTPUT the message and INPUT again.", "first": "c_tickets", "last": "c_endwhile_bad", "reqs": [f"req-{P}-booking"], "pause": "retry", "prediction": ("Staff enter 9 tickets. What happens?", "The WHILE condition is true: the error prints and tickets is read again.", "9 is outside 0–8.")},
            {"n": 3, "title": "Check whether the booking is for zero tickets", "goal": "IF tickets > 0 THEN process a booking; a zero booking skips straight to the day summary.", "first": "c_if_booking", "last": "c_if_booking", "reqs": [f"req-{P}-booking"]},
            {"n": 4, "title": "Decline overbooking without changing seats", "goal": "IF tickets > available THEN OUTPUT the declined message; ELSE price the tickets and reduce availability.", "first": "c_if_avail", "last": "c_else_avail", "reqs": [f"req-{P}-seats"], "pause": "prediction", "prediction": ("Only 2 seats remain and tickets = 3. What happens to available?", "It stays 2; the declined message prints and no tickets are processed.", "Availability is only reduced in the ELSE branch.")},
            {"n": 5, "title": "Initialise the subtotal and ticket counter", "goal": "SET subtotal = 0 and ticket = 1 before the ticket loop.", "first": "c_init", "last": "c_init_ticket", "reqs": [f"req-{P}-ages"], "variables": {"subtotal": 0, "ticket": 1}},
            {"n": 6, "title": "Price each ticket in a loop", "goal": "WHILE ticket <= tickets: INPUT age, map to category and price, OUTPUT the ticket line and add the price to subtotal.", "first": "c_loop", "last": "c_loop_end", "reqs": [f"req-{P}-ages"], "variables": {"age": 15, "category": "Teen", "price": 8.5}},
            {"n": 7, "title": "Apply the 10% group discount", "goal": "IF tickets >= 5 THEN discount = subtotal * 10 / 100 ELSE discount = 0.", "first": "c_if_disc", "last": "c_endif_disc", "reqs": [f"req-{P}-discount"], "pause": "prediction", "prediction": ("Subtotal is £45.00 for 5 tickets. What is discount?", "£4.50.", "10% of £45.00 is £4.50.")},
            {"n": 8, "title": "Calculate total, reduce seats and print the receipt", "goal": "SET total = subtotal − discount, SET available = available − tickets, then OUTPUT subtotal, discount, total and seats remaining.", "first": "c_total", "last": "c_receipt", "reqs": [f"req-{P}-outputs", f"req-{P}-seats"], "pause": "output", "variables": {"subtotal": 45.0, "discount": 4.5, "total": 40.5, "available": 35}, "outputs": ["Subtotal: £45.00", "Discount: £4.50", "Total: £40.50", "Seats remaining: 35"]},
            {"n": 9, "title": "Close the branches and repeat until zero", "goal": "ENDIF both IF blocks and UNTIL tickets = 0 so the next booking can be entered.", "first": "c_endif_avail", "last": "c_until", "reqs": [f"req-{P}-booking"]},
            {"n": 10, "title": "Print the day summary and end", "goal": "OUTPUT the final seats remaining and END.", "first": "c_summary", "last": "c_end", "reqs": [f"req-{P}-outputs"], "pause": "output", "outputs": ["Bookings complete. Seats remaining: 35"]},
        ],
        "code": code, "py_tests": py_tests, "py_plan": py_plan,
        "static_checks": [
            {"id": "seats", "label": "Starts with 40 seats and checks availability", "pattern": r"SEATS\s*=\s*40|available\s*=\s*SEATS|available\s*=\s*40", "min_count": 1, "hint": "Start availability at 40 seats."},
            {"id": "overbooking", "label": "Declines overbooking without reducing seats", "pattern": r"tickets\s*>\s*available", "min_count": 1, "hint": "Check tickets > available and continue without subtracting seats."},
            {"id": "ages", "label": "Maps ages to the four category prices", "pattern": r"<\s*12|<\s*18|<\s*65|Child|Teen|Senior", "min_count": 3, "hint": "Use age bands under 12, under 18, under 65 and Senior."},
            {"id": "discount", "label": "Applies 10% discount for 5 or more tickets", "pattern": r"tickets\s*>=\s*5", "min_count": 1, "hint": "Apply the discount only when tickets >= 5."},
            {"id": "outputs", "label": "Prints subtotal, discount, total and seats remaining", "pattern": r"Subtotal:|Discount:|Total:|Seats remaining:", "min_count": 4, "hint": "Print all four receipt lines with 2 decimal places."},
        ],
        "testplan_rows": testplan_rows, "testplan_plan": testplan_plan,
        "testplan_rubric": {"boundary_values": ["4", "5", "11", "12", "17", "18", "64", "65", "40", "0"], "logic": test_rubric},
        "flow_rubric": {"required_types": ["start", "end", "input", "output", "process", "decision"], "must_cycle": True, "logic": flow_rubric},
        "pseudo_rubric": {"requires_loop": True, "logic": pseudo_rubric},
        "worked_eval": (
            "The program meets the cinema booking rules. read_int validates ticket counts 0–8 and ages 0–120; age_category maps 0–11 to Child £6.50, "
            "12–17 to Teen £8.50, 18–64 to Adult £11.00 and 65+ to Senior £8.00. For example, ages 8, 15, 40, 70 and 30 give a subtotal of £45.00, "
            "a 10% discount of £4.50 and a total of £40.50, leaving 35 seats. The overbooking check runs before seats are subtracted, so a declined booking "
            "leaves availability unchanged; a test that sold the last seat and then requested one more showed Declined: only 0 seats available. The main "
            "loop is readable and uses small helper functions with snake_case names, UPPER_CASE constants, docstrings and comments, which makes the category boundaries easy to change. One limitation is that each booking is "
            "processed immediately and not stored, so there is no daily report of individual bookings; a future improvement would append receipts to a list "
            "and print them at the end. During development an early draft applied the discount to every booking; the 4-ticket test exposed it (total £30.60 "
            "instead of £34.00), so the condition tickets >= 5 was added and the 4/5 boundary tests were rerun."
        ),
        "testplan_comparison": "The worked plan has 12 rows covering mixed groups, the 4/5 ticket discount boundary, age boundaries 11/12, 17/18 and 64/65, the last seat, overbooking with unchanged availability and invalid counts/ages. Actual Result must come from real runs.",
        "flow_comparison": "Compare with the reviewed cinema chart: validate 0–8 tickets, finish on 0, decline overbooking before changing seats, loop per ticket to price by age, apply 10% for 5+, reduce seats and print the receipt.",
        "pseudo_comparison": "The worked pseudocode repeats bookings until 0, validates counts, declines overbooking without changing availability, prices each ticket in a loop, applies the 10% discount for 5 or more and outputs the receipt.",
        "trace_script": {
            "variables": {"available": 40, "tickets": 5, "subtotal": 0.0, "ticket": 1},
            "steps": [
                {"id": "t1", "nodeId": "c_tickets", "label": "INPUT tickets", "input": {"variable": "tickets", "prompt": "How many tickets (1-8, 0 to finish): ", "kind": "count", "parse": "int"}, "semantic": "input_count"},
                {"id": "t2", "nodeId": "c_avail_dec", "label": "tickets <= available?", "note": "5 <= 40 → Yes", "semantic": "check_seats"},
                {"id": "t3", "nodeId": "c_age", "label": "Ticket 1 age 8", "set": {"age": 8, "category": "Child", "price": 6.5}, "note": "Age 8 → Child £6.50", "semantic": "price_ticket"},
                {"id": "t4", "nodeId": "c_age", "label": "Ticket 2 age 15", "set": {"age": 15, "category": "Teen", "price": 8.5}, "note": "Age 15 → Teen £8.50", "semantic": "price_ticket"},
                {"id": "t5", "nodeId": "c_age", "label": "Ticket 3 age 40", "set": {"age": 40, "category": "Adult", "price": 11}, "note": "Age 40 → Adult £11.00", "semantic": "price_ticket"},
                {"id": "t6", "nodeId": "c_age", "label": "Ticket 4 age 70", "set": {"age": 70, "category": "Senior", "price": 8}, "note": "Age 70 → Senior £8.00", "semantic": "price_ticket"},
                {"id": "t7", "nodeId": "c_age", "label": "Ticket 5 age 30", "set": {"age": 30, "category": "Adult", "price": 11}, "note": "Age 30 → Adult £11.00", "semantic": "price_ticket"},
                {"id": "t8", "nodeId": "c_discount", "label": "discount = 10% of subtotal", "set": {"subtotal": 45, "discount": 4.5, "totalText": "40.50", "available": 35}, "note": "subtotal £45.00; 5 tickets → 10% discount £4.50; total £40.50; seats 35", "semantic": "discount"},
                {"id": "t9", "nodeId": "c_receipt", "label": "OUTPUT receipt", "output": "Total: £{{totalText}}", "semantic": "output_total"},
                {"id": "t10", "nodeId": "c_end", "label": "END", "semantic": "end", "end": True},
            ],
        },
        "trace_demo": {"inputs": ["5"], "expected": ["Total: £40.50"], "note": "Labelled demonstration: mixed group of 5 tickets."},
    }



# ---------------------------------------------------------------------------
# Family 3 — Car rental
# ---------------------------------------------------------------------------

def _car_spec() -> dict[str, Any]:
    P = "car"
    reqs = [
        _req(P, "vehicle", "Choose a valid vehicle type and read its rules", 2,
             "Vehicle types: Economy E (£35/day, 100 miles/day included, 15p per extra mile, £150 deposit); Compact C (£45/day, 150 miles/day, 18p, £200); SUV S (£65/day, 200 miles/day, 22p, £300); Van V (£75/day, 250 miles/day, 25p, £350).",
             "Each vehicle type has its own daily rate, included mileage, extra-mile pence rate and refundable deposit.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "period", "Validate the rental period is 1–30 whole days", 2,
             "Enter the number of rental days as a whole number from 1 to 30 inclusive.",
             "Zero days, 31 days and non-whole numbers are rejected with a message and asked again.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM]),
        _req(P, "mileage", "Calculate included mileage and charge only extra miles", 2,
             "Included miles = included miles per day × rental days. Extra miles = max(0, miles driven − included miles). Mileage charge = extra miles × pence per extra mile.",
             "At exactly the included mileage the extra charge is £0.00; one mile over is charged at the vehicle's pence rate.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "deposit", "Separate rental cost from the refundable deposit", 2,
             "Rental cost = daily rate × days + mileage charge. The refundable deposit is held separately and is not part of rental cost. Total payable now = rental cost + deposit.",
             "The receipt must label rental cost, refundable deposit and total payable now separately.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "outputs", "Print the rental calculation clearly", 2,
             "Print vehicle, days, included miles, extra miles, mileage charge, rental cost, refundable deposit and total payable now.",
             "Money is shown in £ to 2 decimal places.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM]),
        _req(P, "testing", "Plan and record genuine testing", 5,
             "Plan normal, abnormal and boundary tests with specific expected results, then record only real observed outputs.",
             "Boundary values include 1/30 days, 0 miles and the exact included mileage versus one mile over.", [A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "evaluation", "Evaluate the program with evidence", 6,
             "Evaluate how well the program meets the car rental rules, its quality and the changes you made.",
             "Support each judgement with a test or code line.", [A_EVAL]),
    ]
    nodes = [
        _node("r_start", "start", "START", 330, 16, 150, 54),
        _node("r_vehicle", "input", "INPUT vehicleType", 300, 96, 240, 58),
        _node("r_vehicle_dec", "decision", "Valid vehicle E, C, S or V?", 250, 180, 340, 88),
        _node("r_vehicle_err", "output", 'OUTPUT "Enter E, C, S or V"', 730, 190, 280, 64),
        _node("r_days", "input", "INPUT days", 300, 294, 240, 58),
        _node("r_days_dec", "decision", "Is 1 <= days <= 30?", 250, 378, 340, 88),
        _node("r_days_err", "output", 'OUTPUT "Enter days from 1 to 30"', 730, 388, 280, 64),
        _node("r_miles", "input", "INPUT miles", 300, 492, 240, 58),
        _node("r_miles_dec", "decision", "miles >= 0?", 250, 576, 340, 88),
        _node("r_miles_err", "output", 'OUTPUT "Enter miles 0 or more"', 730, 586, 280, 64),
        _node("r_included", "process", "included = includedPerDay * days", 260, 690, 320, 62),
        _node("r_extra", "process", "extraMiles = max(0, miles - included)", 260, 774, 320, 62),
        _node("r_charge", "process", "mileageCharge = extraMiles * pencePerMile / 100", 240, 858, 360, 66),
        _node("r_rental", "process", "rentalCost = rate * days + mileageCharge", 250, 948, 340, 66),
        _node("r_output", "output", "OUTPUT rental cost, refundable deposit, total payable now", 220, 1040, 400, 76),
        _node("r_end", "end", "END", 330, 1142, 150, 54),
    ]
    edges = [
        _edge("e1", "r_start", "r_vehicle"), _edge("e2", "r_vehicle", "r_vehicle_dec"),
        _edge("e3", "r_vehicle_dec", "r_days", "Yes"), _edge("e4", "r_vehicle_dec", "r_vehicle_err", "No"),
        _edge("e5", "r_vehicle_err", "r_vehicle", "retry"),
        _edge("e6", "r_days", "r_days_dec"), _edge("e7", "r_days_dec", "r_miles", "Yes"),
        _edge("e8", "r_days_dec", "r_days_err", "No"), _edge("e9", "r_days_err", "r_days", "retry"),
        _edge("e10", "r_miles", "r_miles_dec"), _edge("e11", "r_miles_dec", "r_included", "Yes"),
        _edge("e12", "r_miles_dec", "r_miles_err", "No"), _edge("e13", "r_miles_err", "r_miles", "retry"),
        _edge("e14", "r_included", "r_extra"), _edge("e15", "r_extra", "r_charge"),
        _edge("e16", "r_charge", "r_rental"), _edge("e17", "r_rental", "r_output"), _edge("e18", "r_output", "r_end"),
    ]
    plan = [
        {"n": 1, "title": "Start the rental quote", "goal": "Start with one START oval for the car rental quote.", "add_nodes": ["r_start"], "active": ["r_start"], "reqs": [f"req-{P}-vehicle"]},
        {"n": 2, "title": "Input the vehicle type", "goal": "Add INPUT vehicleType so staff choose E, C, S or V.", "add_nodes": ["r_vehicle"], "add_edges": ["e1"], "active": ["r_vehicle", "e1"], "reqs": [f"req-{P}-vehicle"]},
        {"n": 3, "title": "Check the vehicle type", "goal": "Ask: is vehicleType valid? Yes moves to the rental period; No shows a clear message and asks again.", "add_nodes": ["r_vehicle_dec", "r_vehicle_err", "r_days"], "add_edges": ["e2", "e3", "e4"], "active": ["r_vehicle_dec", "e3", "e4"], "reqs": [f"req-{P}-vehicle"], "pause": "prediction", "prediction": ("A customer asks for vehicle X. What happens?", "No → OUTPUT the message → INPUT vehicleType again.", "Only E, C, S and V have rates and deposits.")},
        {"n": 4, "title": "Return an invalid vehicle to the prompt", "goal": "Connect the vehicle error back to INPUT vehicleType.", "add_edges": ["e5"], "active": ["r_vehicle_err", "e5"], "reqs": [f"req-{P}-vehicle"], "pause": "retry"},
        {"n": 5, "title": "Input and validate the rental days", "goal": "Add INPUT days and a decision for 1 <= days <= 30. Invalid values go to an error output and back to INPUT days.", "add_nodes": ["r_days_dec", "r_days_err", "r_miles"], "add_edges": ["e6", "e7", "e8"], "active": ["r_days_dec", "e7", "e8"], "reqs": [f"req-{P}-period"], "pause": "prediction", "prediction": ("A customer enters 31 days. Which exit is taken?", "No → OUTPUT the error → INPUT days again.", "The maximum rental period is 30 days.")},
        {"n": 6, "title": "Retry the days prompt", "goal": "Connect the days error back to INPUT days.", "add_edges": ["e9"], "active": ["r_days_err", "e9"], "reqs": [f"req-{P}-period"], "pause": "retry"},
        {"n": 7, "title": "Input and validate the miles", "goal": "Add INPUT miles and a decision for miles >= 0. Negative or invalid values show a message and ask again.", "add_nodes": ["r_miles_dec", "r_miles_err", "r_included"], "add_edges": ["e10", "e11", "e12"], "active": ["r_miles_dec", "e11", "e12"], "reqs": [f"req-{P}-mileage"]},
        {"n": 8, "title": "Retry the miles prompt", "goal": "Connect the miles error back to INPUT miles.", "add_edges": ["e13"], "active": ["r_miles_err", "e13"], "reqs": [f"req-{P}-mileage"], "pause": "retry"},
        {"n": 9, "title": "Calculate included mileage", "goal": "Multiply the vehicle's included miles per day by the rental days.", "active": ["r_included"], "reqs": [f"req-{P}-mileage"], "variables": {"vehicle": "Economy", "days": 3, "includedPerDay": 100, "included": 300}},
        {"n": 10, "title": "Calculate extra miles", "goal": "Subtract included from miles driven and never go below zero: extraMiles = max(0, miles − included).", "add_nodes": ["r_extra"], "add_edges": ["e14"], "active": ["r_extra", "e14"], "reqs": [f"req-{P}-mileage"], "pause": "prediction", "prediction": ("Economy for 3 days includes 300 miles. The customer drives 301 miles. How many extra miles are charged?", "1 extra mile.", "301 − 300 = 1; at exactly 300 the extra charge is £0.00.")},
        {"n": 11, "title": "Calculate the mileage charge", "goal": "Multiply extra miles by the vehicle's pence per extra mile and divide by 100 to get pounds.", "add_nodes": ["r_charge"], "add_edges": ["e15"], "active": ["r_charge", "e15"], "reqs": [f"req-{P}-mileage"], "variables": {"extraMiles": 1, "pencePerMile": 15, "mileageCharge": 0.15}},
        {"n": 12, "title": "Calculate the rental cost", "goal": "rentalCost = daily rate × days + mileage charge. Keep the deposit separate.", "add_nodes": ["r_rental"], "add_edges": ["e16"], "active": ["r_rental", "e16"], "reqs": [f"req-{P}-deposit"], "variables": {"rate": 35, "days": 3, "mileageCharge": 0.15, "rentalCost": 105.15}},
        {"n": 13, "title": "Output rental cost, deposit and payable now", "goal": "OUTPUT the rental cost, the refundable deposit and total payable now (rental cost + deposit), then END.", "add_nodes": ["r_output", "r_end"], "add_edges": ["e17", "e18"], "active": ["r_output", "r_end", "e17", "e18"], "reqs": [f"req-{P}-deposit", f"req-{P}-outputs"], "pause": "output", "variables": {"rentalCost": 105.15, "deposit": 150, "payableNow": 255.15}, "outputs": ["Rental cost: £105.15", "Refundable deposit: £150.00", "Total payable now: £255.15"]},
    ]
    pseudo = [
        ("r_start", 0, "START", "r_start"), ("r_input_vehicle", 0, "INPUT vehicleType", "r_vehicle"),
        ("r_while_vehicle", 0, 'WHILE vehicleType NOT IN {"E", "C", "S", "V"}', "r_vehicle_dec"),
        ("r_err_vehicle", 1, 'OUTPUT "Enter E, C, S or V"', "r_vehicle_err"), ("r_again_vehicle", 1, "INPUT vehicleType", "r_vehicle"), ("r_endwhile_vehicle", 0, "ENDWHILE", "r_vehicle_dec"),
        ("r_details", 0, "SET rate, includedPerDay, pencePerMile, deposit = vehicleDetails(vehicleType)", "r_vehicle"),
        ("r_input_days", 0, "INPUT days", "r_days"), ("r_while_days", 0, "WHILE NOT isWholeNumber(days) OR days < 1 OR days > 30", "r_days_dec"),
        ("r_err_days", 1, 'OUTPUT "Enter days from 1 to 30"', "r_days_err"), ("r_again_days", 1, "INPUT days", "r_days"), ("r_endwhile_days", 0, "ENDWHILE", "r_days_dec"),
        ("r_input_miles", 0, "INPUT miles", "r_miles"), ("r_while_miles", 0, "WHILE NOT isWholeNumber(miles) OR miles < 0", "r_miles_dec"),
        ("r_err_miles", 1, 'OUTPUT "Enter miles 0 or more"', "r_miles_err"), ("r_again_miles", 1, "INPUT miles", "r_miles"), ("r_endwhile_miles", 0, "ENDWHILE", "r_miles_dec"),
        ("r_included", 0, "SET included = includedPerDay * days", "r_included"),
        ("r_extra", 0, "SET extraMiles = MAX(0, miles - included)", "r_extra"),
        ("r_charge", 0, "SET mileageCharge = extraMiles * pencePerMile / 100", "r_charge"),
        ("r_rental", 0, "SET rentalCost = rate * days + mileageCharge", "r_rental"),
        ("r_output_rental", 0, 'OUTPUT "Rental cost: £" + rentalCost', "r_output"),
        ("r_output_deposit", 0, 'OUTPUT "Refundable deposit: £" + deposit', "r_output"),
        ("r_output_payable", 0, 'OUTPUT "Total payable now: £" + (rentalCost + deposit)', "r_output"),
        ("r_end", 0, "END", "r_end"),
    ]
    code = '''VEHICLES = {
    "E": {"name": "Economy", "rate": 35.00, "included_per_day": 100, "pence_per_extra_mile": 15, "deposit": 150.00},
    "C": {"name": "Compact", "rate": 45.00, "included_per_day": 150, "pence_per_extra_mile": 18, "deposit": 200.00},
    "S": {"name": "SUV", "rate": 65.00, "included_per_day": 200, "pence_per_extra_mile": 22, "deposit": 300.00},
    "V": {"name": "Van", "rate": 75.00, "included_per_day": 250, "pence_per_extra_mile": 25, "deposit": 350.00},
}


def read_int(prompt, low, high):
    """Read a whole number within the inclusive range low..high."""
    while True:
        raw = input(prompt).strip()
        try:
            value = int(raw)
        except ValueError:
            print(f"Invalid response. Enter a whole number from {low} to {high}.")
            continue
        if low <= value <= high:
            return value
        print(f"Invalid response. Enter a whole number from {low} to {high}.")


def choose_vehicle():
    """Return the vehicle code after validating it against the price table."""
    while True:
        code = input("Vehicle (E=Economy, C=Compact, S=SUV, V=Van): ").strip().upper()
        if code in VEHICLES:
            return code
        print("Invalid vehicle. Enter E, C, S or V.")


def main():
    code = choose_vehicle()
    vehicle = VEHICLES[code]
    days = read_int("Rental days (1-30): ", 1, 30)
    miles = read_int("Miles to be driven (0 or more): ", 0, 100000)
    included = vehicle["included_per_day"] * days
    extra_miles = max(0, miles - included)
    mileage_charge = round(extra_miles * vehicle["pence_per_extra_mile"] / 100, 2)
    rental_cost = round(vehicle["rate"] * days + mileage_charge, 2)
    deposit = vehicle["deposit"]
    payable_now = round(rental_cost + deposit, 2)
    print(f"Vehicle: {vehicle['name']}")
    print(f"Days: {days}")
    print(f"Included miles: {included}")
    print(f"Extra miles: {extra_miles}")
    print(f"Mileage charge: £{mileage_charge:.2f}")
    print(f"Rental cost: £{rental_cost:.2f}")
    print(f"Refundable deposit: £{deposit:.2f}")
    print(f"Total payable now: £{payable_now:.2f}")


if __name__ == "__main__":
    main()
'''
    py_tests = [
        {"name": "Boundary: exact included mileage has no extra charge (Economy 3 days, 300 miles)", "runs": [{"stdin": "E\n3\n300\n", "stdout_contains": ["Included miles: 300", "Extra miles: 0", "Mileage charge: £0.00", "Rental cost: £105.00", "Refundable deposit: £150.00", "Total payable now: £255.00"]}]},
        {"name": "Boundary: one mile over the threshold is charged (Economy 3 days, 301 miles)", "runs": [{"stdin": "E\n3\n301\n", "stdout_contains": ["Included miles: 300", "Extra miles: 1", "Mileage charge: £0.15", "Rental cost: £105.15", "Refundable deposit: £150.00", "Total payable now: £255.15"]}]},
        {"name": "Normal: Van 2 days 600 miles includes 500 miles", "runs": [{"stdin": "V\n2\n600\n", "stdout_contains": ["Vehicle: Van", "Included miles: 500", "Extra miles: 100", "Mileage charge: £25.00", "Rental cost: £175.00", "Refundable deposit: £350.00", "Total payable now: £525.00"]}]},
        {"name": "Boundary: Compact 1 day and 0 miles; SUV 30 days at exactly included miles", "runs": [{"stdin": "C\n1\n0\n", "stdout_contains": ["Included miles: 150", "Extra miles: 0", "Rental cost: £45.00", "Total payable now: £245.00"]}, {"stdin": "S\n30\n6000\n", "stdout_contains": ["Included miles: 6000", "Extra miles: 0", "Rental cost: £1950.00", "Total payable now: £2250.00"]}]},
        {"name": "Boundary: Compact one mile over (151 miles) charges 18p", "runs": [{"stdin": "C\n1\n151\n", "stdout_contains": ["Extra miles: 1", "Mileage charge: £0.18", "Rental cost: £45.18", "Total payable now: £245.18"]}]},
        {"name": "Abnormal: invalid vehicle, 0 days, 31 days and negative miles are rejected", "runs": [{"stdin": "X\nE\n0\n31\n1\n-5\n100\n", "stdout_contains": ["Invalid vehicle", "from 1 to 30", "from 0 to 100000", "Vehicle: Economy", "Days: 1", "Total payable now: £185.00"]}]},
    ]
    py_plan = [
        {"n": 1, "title": "Store the four vehicle rules", "goal": "Start with VEHICLES: each type has a daily rate, included miles per day, pence per extra mile and refundable deposit.", "start": "VEHICLES = {", "end": '"V": {', "reqs": [f"req-{P}-vehicle"]},
        {"n": 2, "title": "Validate whole numbers in a range", "goal": "read_int() loops until the value is a whole number between low and high inclusive.", "start": "def read_int", "end": "from {low} to {high}.", "reqs": [f"req-{P}-period"], "pause": "prediction", "prediction": ("The user types 0 for days. What happens?", "The message prints and the prompt repeats until 1–30 is entered.", "0 is below the minimum of 1 day.")},
        {"n": 3, "title": "Choose and validate the vehicle type", "goal": "choose_vehicle() accepts E, C, S or V in either case and asks again after any other input.", "start": "def choose_vehicle", "end": "Invalid vehicle. Enter E, C, S or V.", "reqs": [f"req-{P}-vehicle"]},
        {"n": 4, "title": "Read the validated inputs", "goal": "main() chooses the vehicle, then reads days (1–30) and miles (0 or more).", "start": "def main", "end": 'read_int("Miles to be driven', "reqs": [f"req-{P}-period", f"req-{P}-mileage"]},
        {"n": 5, "title": "Calculate included and extra miles", "goal": "included = included_per_day × days. extra_miles = max(0, miles − included) so driving less than the allowance is never negative.", "start": "included = vehicle", "end": "extra_miles = max(0, miles - included)", "reqs": [f"req-{P}-mileage"], "pause": "prediction", "variables": {"included": 300, "miles": 301, "extra_miles": 1}, "prediction": ("Economy for 3 days includes 300 miles. At 301 miles, how many extra miles are charged?", "1 mile.", "301 − 300 = 1; at exactly 300 the charge is £0.00.")},
        {"n": 6, "title": "Calculate the mileage charge and rental cost", "goal": "Mileage charge = extra_miles × pence_per_extra_mile ÷ 100. Rental cost = rate × days + mileage charge.", "start": "mileage_charge = round(", "end": "rental_cost = round(", "reqs": [f"req-{P}-mileage"], "pause": "prediction", "variables": {"extra_miles": 1, "pence": 15, "mileage_charge": 0.15, "rental_cost": 105.15}, "prediction": ("Economy for 3 days with 301 miles: what is the rental cost?", "£105.15 — £105.00 for 3 days plus £0.15 for one extra mile.", "Mileage is only charged above the included 300 miles.")},
        {"n": 7, "title": "Keep the deposit separate and calculate payable now", "goal": "Read the refundable deposit from the vehicle rules and add it to rental cost only for total payable now.", "start": "deposit = vehicle[", "end": "payable_now = round(", "reqs": [f"req-{P}-deposit"], "variables": {"rental_cost": 105.15, "deposit": 150.0, "payable_now": 255.15}},
        {"n": 8, "title": "Print the quote lines", "goal": "Print the vehicle, days, included miles, extra miles, mileage charge, rental cost, refundable deposit and total payable now to 2 decimal places.", "start": 'print(f"Vehicle:', "end": 'print(f"Total payable now:', "reqs": [f"req-{P}-outputs"], "pause": "output", "outputs": ["Rental cost: £105.15", "Refundable deposit: £150.00", "Total payable now: £255.15"]},
        {"n": 9, "title": "Run main() and test genuinely", "goal": "Call main() only when the file is run directly, then run the deterministic tests and save a real run as evidence.", "start": 'if __name__ == "__main__":', "end": "main()", "reqs": [f"req-{P}-testing"], "use_req_page": False},
    ]
    testplan_rows = [
        ("normal", "Normal: Economy 3 days with 200 miles stays within the allowance", "E; 3 days; 200 miles", "Included miles 300; Extra miles 0; Mileage charge £0.00; Rental cost £105.00; Refundable deposit £150.00; Total payable now £255.00"),
        ("normal", "Normal: Van 2 days with 600 miles charges 100 extra miles", "V; 2 days; 600 miles", "Included miles 500; Extra miles 100; Mileage charge £25.00; Rental cost £175.00; Refundable deposit £350.00; Total payable now £525.00"),
        ("normal", "Normal: SUV 5 days with 1100 miles charges 100 extra miles at 22p", "S; 5 days; 1100 miles", "Included miles 1000; Extra miles 100; Mileage charge £22.00; Rental cost £347.00; Refundable deposit £300.00; Total payable now £647.00"),
        ("extreme", "Boundary: exact mileage threshold has no extra charge", "E; 3 days; 300 miles", "Extra miles 0; Mileage charge £0.00; Rental cost £105.00; Total payable now £255.00"),
        ("extreme", "Boundary: one mile over the threshold charges 15p", "E; 3 days; 301 miles", "Extra miles 1; Mileage charge £0.15; Rental cost £105.15; Refundable deposit £150.00; Total payable now £255.15"),
        ("extreme", "Boundary: one mile over Compact threshold (150 included) charges 18p", "C; 1 day; 151 miles (1 over 150 included)", "Extra miles 1; Mileage charge £0.18; Rental cost £45.18; Total payable now £245.18"),
        ("extreme", "Boundary: 1 day and 0 miles is accepted (150 included)", "C; 1 day; 0 miles; 150 miles included", "Included miles 150; Extra miles 0; Rental cost £45.00; Refundable deposit £200.00; Total payable now £245.00"),
        ("extreme", "Boundary: 30 days is accepted and includes 6000 SUV miles", "S; 30 days; 6000 miles", "Included miles 6000; Extra miles 0; Rental cost £1950.00; Total payable now £2250.00"),
        ("abnormal", "Abnormal: 0 days rejected, then 1 day accepted", "E; 0 days then 1 day; 0 miles", "Prompt repeats naming 1 to 30; Rental cost £35.00; Total payable now £185.00"),
        ("abnormal", "Abnormal: 31 days rejected, then 30 days accepted", "E; 31 days then 30 days; 3000 miles", "Prompt repeats naming 1 to 30; Rental cost £1050.00; Total payable now £1200.00"),
        ("abnormal", "Abnormal: negative miles and non-numeric miles rejected", "E; 1 day; -5 miles, abc, then 100 miles", "Prompt repeats naming 0 or more; Extra miles 0; Rental cost £35.00"),
        ("abnormal", "Abnormal: invalid vehicle X rejected, then E accepted", "X then E; 1 day; 100 miles", "Invalid vehicle message; then Economy quote: Rental cost £35.00; Total payable now £185.00"),
    ]
    testplan_plan = [
        {"n": 1, "title": "Plan normal quotes for different vehicles", "goal": "Start with an Economy quote inside the allowance, a Van quote with extra miles and an SUV quote with extra miles.", "rows": 3, "focus": "purpose", "reqs": [f"req-{P}-vehicle", f"req-{P}-mileage"]},
        {"n": 2, "title": "Add the exact mileage threshold and one mile over", "goal": "Add rows at exactly the included mileage and one mile over for at least two vehicle types, plus 1-day and 30-day boundaries.", "rows": 8, "focus": "data", "reqs": [f"req-{P}-mileage", f"req-{P}-period"], "pause": "prediction", "prediction": ("Economy for 3 days at exactly 300 miles: what is the mileage charge and rental cost?", "Mileage charge £0.00; rental cost £105.00.", "The first 300 miles are included; extra miles start at 301.")},
        {"n": 3, "title": "Add invalid days, miles and vehicle tests", "goal": "Add rows for 0 days, 31 days, negative miles, non-numeric miles and an invalid vehicle code.", "rows": 12, "focus": "data", "reqs": [f"req-{P}-period", f"req-{P}-vehicle"], "pause": "prediction", "prediction": ("A customer enters 31 days. What is the specific expected result?", "The prompt repeats naming 1 to 30 and no quote is produced until a valid period is entered.", "31 is above the 30-day maximum.")},
        {"n": 4, "title": "Keep actual results for real runs only", "goal": "Leave Actual Result blank until you run the program, then copy only observed output and record the retest after any fix.", "rows": 12, "focus": "actual", "reqs": [f"req-{P}-testing"], "pause": "input", "why": "Expected results come from the rules; actual results must be observed from a genuine run."},
    ]
    flow_rubric = [
        {"id": "vehicle_validation", "label": "Validates the vehicle type E, C, S or V", "groups": [["vehicle|economy|compact|suv|van|e, c, s"], ["invalid|error|enter e|retry|again"]], "hint": "Validate the vehicle code and loop back to the input with a clear message."},
        {"id": "period_validation", "label": "Validates the rental period is 1–30 days", "groups": [["days"], ["1.{0,8}30|30|period"], ["invalid|error|enter days|retry|again|whole"]], "hint": "Add a decision for 1 <= days <= 30 with an error output returning to INPUT days."},
        {"id": "included_miles", "label": "Calculates included miles from the daily allowance × days", "groups": [["included"], ["includedperday|per day|\\* days|\\*"], ["days"]], "hint": "included = includedPerDay * days."},
        {"id": "extra_miles", "label": "Charges only miles above the included allowance", "groups": [["extra"], ["max\\(0|miles - included|miles − included|- included|subtract"], ["pence|/ 100|\\* 0\\.|mileagecharge|charge"]], "hint": "extraMiles = max(0, miles - included); mileageCharge = extraMiles * pencePerMile / 100."},
        {"id": "rental_cost", "label": "Calculates rental cost from daily rate × days plus mileage charge", "groups": [["rental"], ["rate"], ["days"], ["mileage|charge|\\+"]], "hint": "rentalCost = rate * days + mileageCharge."},
        {"id": "deposit_separate", "label": "Keeps the refundable deposit separate from rental cost", "groups": [["deposit"], ["refundable|separate|held|payable now|total payable"]], "hint": "Add the refundable deposit separately and show total payable now = rental cost + deposit."},
        {"id": "outputs", "label": "Outputs rental cost, refundable deposit and total payable now", "groups": [["output|display|print"], ["rental cost"], ["deposit"], ["payable now|total payable"]], "hint": "Output all three money values with clear labels."},
    ]
    pseudo_rubric = [
        {"id": "vehicle_validation", "label": "Validates the vehicle type with a loop", "groups": [["while|repeat|until"], ["vehicle"], ["e|c|s|v|invalid|enter"]], "hint": "WHILE vehicleType is not valid, OUTPUT a message and INPUT again."},
        {"id": "period_validation", "label": "Validates the rental period 1–30 days", "groups": [["days"], ["1.{0,8}30"], ["invalid|error|enter|whole"]], "hint": "Loop while days is not a whole number from 1 to 30."},
        {"id": "included_miles", "label": "Calculates included miles", "groups": [["included"], ["includedperday|per day|\\* days"], ["days"]], "hint": "SET included = includedPerDay * days."},
        {"id": "extra_miles", "label": "Charges only extra miles above the allowance", "groups": [["extra"], ["max\\(0|included"], ["pence|/ 100|charge"]], "hint": "SET extraMiles = MAX(0, miles - included) and calculate the mileage charge."},
        {"id": "rental_cost", "label": "Calculates rental cost and keeps the deposit separate", "groups": [["rental"], ["rate"], ["days"], ["deposit"], ["refundable|payable now|total payable|\\+"]], "hint": "rentalCost = rate * days + mileageCharge; deposit is separate and added only for total payable now."},
        {"id": "outputs", "label": "Outputs rental cost, deposit and total payable now", "groups": [["output|print|display"], ["rental"], ["deposit"], ["payable"]], "hint": "Output all three money values with labels."},
    ]
    test_rubric = [
        {"id": "threshold", "label": "Tests the exact mileage threshold and one mile over", "groups": [["exact|300|threshold|included"], ["301|one mile|over|extra"]], "hint": "Add rows at exactly the included mileage (extra charge £0.00) and one mile over."},
        {"id": "vehicle_rules", "label": "Tests more than one vehicle type and its rate/deposit", "groups": [["economy|compact|suv|van|\\bE\\b|\\bC\\b|\\bS\\b|\\bV\\b"], ["deposit"], ["rate|rental"]], "hint": "Include quotes for at least two vehicle types showing their own rates and deposits."},
        {"id": "invalid_inputs", "label": "Tests invalid days, miles and vehicle codes", "groups": [["0 days|31|invalid|negative|-5|abc|\\bX\\b"]], "hint": "Add abnormal rows for 0 days, 31 days, negative miles and an invalid vehicle."},
        {"id": "deposit_separate", "label": "Checks the refundable deposit is separate from rental cost", "groups": [["refundable|deposit"], ["rental cost"], ["payable now"]], "hint": "State the rental cost, refundable deposit and total payable now separately in expected results."},
    ]
    return {
        "id": "u4-practice-car-rental", "family_id": "u4-car-rental", "family_title": "Car rental",
        "title": "Unit 4 · Atlas practice — Car rental", "subtitle": "Atlas-authored practice booklet · Car rental · 68 marks · not a Pearson paper",
        "paper_code": "ATLAS-U4-CAR", "series": "Atlas practice",
        "brief": "A car rental desk quotes a vehicle for 1–30 days. Each vehicle type has a daily rate, included miles per day, pence per extra mile and a refundable deposit. Calculate included miles, extra miles, mileage charge and rental cost. Show the refundable deposit separately and total payable now = rental cost + deposit.",
        "facts": {
            "unit_id": "unit4", "paper_ref": "31771H", "scenario": "car-rental", "min_days": 1, "max_days": 30,
            "vehicles": [
                {"code": "E", "name": "Economy", "rate": 35.0, "included_per_day": 100, "pence_per_extra_mile": 15, "deposit": 150.0},
                {"code": "C", "name": "Compact", "rate": 45.0, "included_per_day": 150, "pence_per_extra_mile": 18, "deposit": 200.0},
                {"code": "S", "name": "SUV", "rate": 65.0, "included_per_day": 200, "pence_per_extra_mile": 22, "deposit": 300.0},
                {"code": "V", "name": "Van", "rate": 75.0, "included_per_day": 250, "pence_per_extra_mile": 25, "deposit": 350.0},
            ],
            "worked_examples": [{"input": "Economy; 3 days; 301 miles", "working": "included 300; extra 1 × 15p = £0.15; rental 3 × £35 + £0.15 = £105.15; deposit £150 separate", "result": "Rental cost £105.15; refundable deposit £150.00; total payable now £255.15"}],
            "inputs": ["vehicle type E, C, S or V", "rental days (whole number 1–30)", "miles to be driven (whole number 0 or more)"],
            "outputs": ["vehicle and days", "included miles and extra miles", "mileage charge, rental cost, refundable deposit and total payable now"],
            "booklet": {
                "heading": "Car rental quote", "brief": "Quote a rental period with included mileage, extra-mile charge and a separate refundable deposit.",
                "rules": [
                    "Economy E: £35/day, 100 miles/day included, 15p per extra mile, £150 refundable deposit.",
                    "Compact C: £45/day, 150 miles/day included, 18p per extra mile, £200 refundable deposit.",
                    "SUV S: £65/day, 200 miles/day included, 22p per extra mile, £300 refundable deposit.",
                    "Van V: £75/day, 250 miles/day included, 25p per extra mile, £350 refundable deposit.",
                    "Rental period is a whole number of days from 1 to 30 inclusive. Miles driven is a whole number of 0 or more.",
                    "Included miles = included miles per day × days. Extra miles = max(0, miles − included). Mileage charge = extra miles × pence rate ÷ 100.",
                    "Rental cost = daily rate × days + mileage charge. The refundable deposit is held separately and is NOT part of rental cost.",
                    "Total payable now = rental cost + refundable deposit. Show every value in £ to 2 decimal places.",
                ],
                "examples": [{"prompt": "Economy, 3 days, 300 miles.", "answer": "Extra miles 0; mileage £0.00; rental £105.00; deposit £150.00; payable now £255.00."}, {"prompt": "Economy, 3 days, 301 miles.", "answer": "Extra miles 1; mileage £0.15; rental £105.15; deposit £150.00; payable now £255.15."}],
            },
        },
        "requirements": reqs, "flow": {"nodes": nodes, "edges": edges, "viewBox": {"w": 1120, "h": 1220}},
        "flow_plan": plan, "pseudo": pseudo, "pseudo_plan": [
            {"n": 1, "title": "Start and validate the vehicle type", "goal": "START, INPUT vehicleType and loop WHILE it is not E, C, S or V, OUTPUT the message and INPUT again.", "first": "r_start", "last": "r_endwhile_vehicle", "reqs": [f"req-{P}-vehicle"], "pause": "retry"},
            {"n": 2, "title": "Load the vehicle's rate, allowance and deposit", "goal": "SET rate, includedPerDay, pencePerMile and deposit from the chosen vehicle type.", "first": "r_details", "last": "r_details", "reqs": [f"req-{P}-vehicle", f"req-{P}-deposit"], "variables": {"rate": 35, "includedPerDay": 100, "pencePerMile": 15, "deposit": 150}},
            {"n": 3, "title": "Validate the rental days", "goal": "INPUT days and loop while it is not a whole number from 1 to 30.", "first": "r_input_days", "last": "r_endwhile_days", "reqs": [f"req-{P}-period"], "pause": "prediction", "prediction": ("A customer enters 31 days. What happens?", "The loop condition is true: the error prints and days is read again.", "31 is above the 30-day maximum.")},
            {"n": 4, "title": "Validate the miles driven", "goal": "INPUT miles and loop while it is not a whole number of 0 or more.", "first": "r_input_miles", "last": "r_endwhile_miles", "reqs": [f"req-{P}-mileage"]},
            {"n": 5, "title": "Calculate included and extra miles", "goal": "SET included = includedPerDay * days and extraMiles = MAX(0, miles - included).", "first": "r_included", "last": "r_extra", "reqs": [f"req-{P}-mileage"], "variables": {"days": 3, "included": 300, "miles": 301, "extraMiles": 1}},
            {"n": 6, "title": "Calculate mileage charge and rental cost", "goal": "SET mileageCharge = extraMiles * pencePerMile / 100 and rentalCost = rate * days + mileageCharge.", "first": "r_charge", "last": "r_rental", "reqs": [f"req-{P}-mileage"], "pause": "prediction", "prediction": ("Economy for 3 days at 301 miles: what is rentalCost?", "£105.15.", "£35 × 3 = £105.00 plus 1 extra mile at 15p."), "variables": {"mileageCharge": 0.15, "rentalCost": 105.15}},
            {"n": 7, "title": "Output rental cost, deposit and payable now", "goal": "OUTPUT rental cost, refundable deposit and total payable now (rentalCost + deposit), then END.", "first": "r_output_rental", "last": "r_end", "reqs": [f"req-{P}-deposit", f"req-{P}-outputs"], "pause": "output", "outputs": ["Rental cost: £105.15", "Refundable deposit: £150.00", "Total payable now: £255.15"]},
        ],
        "code": code, "py_tests": py_tests, "py_plan": py_plan,
        "static_checks": [
            {"id": "deposit", "label": "Keeps the refundable deposit separate from rental cost", "pattern": r"deposit", "min_count": 2, "hint": "Read the deposit from the vehicle rules and add it only for total payable now."},
            {"id": "included", "label": "Calculates included miles from daily allowance × days", "pattern": r"included_per_day[^\n]*\*\s*days", "min_count": 1, "hint": "included = vehicle['included_per_day'] * days."},
            {"id": "extra", "label": "Charges only miles above the included allowance", "pattern": r"max\s*\(\s*0\s*,\s*miles\s*-\s*included\s*\)", "min_count": 1, "hint": "extra_miles = max(0, miles - included)."},
            {"id": "rental", "label": "Calculates rental cost from rate × days plus mileage charge", "pattern": r"rate.*\*\s*days|days\s*\*.*rate", "min_count": 1, "hint": "rental_cost = vehicle['rate'] * days + mileage_charge."},
            {"id": "outputs", "label": "Prints rental cost, refundable deposit and total payable now", "pattern": r"Rental cost:|Refundable deposit:|Total payable now:", "min_count": 3, "hint": "Print all three money values with clear labels."},
        ],
        "testplan_rows": testplan_rows, "testplan_plan": testplan_plan,
        "testplan_rubric": {"boundary_values": ["300", "301", "1", "30", "0", "150", "151", "6000"], "logic": test_rubric},
        "flow_rubric": {"required_types": ["start", "end", "input", "output", "process", "decision"], "must_cycle": True, "logic": flow_rubric},
        "pseudo_rubric": {"requires_loop": True, "logic": pseudo_rubric},
        "worked_eval": (
            "The program meets the car rental rules. choose_vehicle validates E, C, S or V and loads the matching rate, included miles per day, pence per extra mile "
            "and refundable deposit. read_int rejects days outside 1–30 and negative miles. For example, Economy for 3 days includes 300 miles: at exactly 300 miles "
            "the extra charge is £0.00 and rental cost is £105.00; at 301 miles the extra charge is £0.15 and rental cost is £105.15, with the £150.00 deposit shown "
            "separately so total payable now is £255.15. The calculation is efficient and uses small helper functions with snake_case names, UPPER_CASE constants, docstrings and comments. "
            "One limitation is that the mileage input is capped at 100000 by the validator, which is generous for a rental but would reject an unusually large contract; "
            "a future improvement would remove that cap or make it a named constant. During development an early draft added the deposit to rental_cost, which made the "
            "rental cost look £150 higher than the tariff; the exact-threshold test failed, so rental_cost and payable_now were separated and the tests were rerun."
        ),
        "testplan_comparison": "The worked plan has 12 rows covering three vehicle types, the exact mileage threshold and one mile over (300/301 and 150/151), 1/30 day boundaries, 0 miles, invalid days/miles and an invalid vehicle code. Actual Result must come from real runs.",
        "flow_comparison": "Compare with the reviewed car rental chart: validate vehicle, days (1–30) and miles (>= 0), calculate included and extra miles, mileage charge, rental cost, then output rental cost, refundable deposit and total payable now.",
        "pseudo_comparison": "The worked pseudocode validates the vehicle, days and miles with loops, calculates included and extra miles, mileage charge and rental cost, and outputs rental cost, refundable deposit and total payable now separately.",
        "trace_script": {
            "variables": {"rate": 35, "includedPerDay": 100, "pencePerMile": 15, "deposit": 150},
            "steps": [
                {"id": "t1", "nodeId": "r_vehicle", "label": "INPUT vehicleType", "input": {"variable": "vehicleType", "prompt": "Vehicle (E=Economy, C=Compact, S=SUV, V=Van): ", "kind": "text", "parse": "upper"}, "semantic": "input_vehicle"},
                {"id": "t2", "nodeId": "r_days", "label": "INPUT days", "input": {"variable": "days", "prompt": "Rental days (1-30): ", "kind": "count", "parse": "int"}, "semantic": "input_days"},
                {"id": "t3", "nodeId": "r_miles", "label": "INPUT miles", "input": {"variable": "miles", "prompt": "Miles to be driven (0 or more): ", "kind": "count", "parse": "int"}, "semantic": "input_miles"},
                {"id": "t4", "nodeId": "r_included", "label": "included = includedPerDay * days", "set": {"included": 300}, "note": "included = 100 × 3 = 300 miles", "semantic": "calculate"},
                {"id": "t5", "nodeId": "r_extra", "label": "extraMiles = max(0, miles - included)", "set": {"extraMiles": 1}, "note": "301 − 300 = 1 extra mile", "semantic": "calculate"},
                {"id": "t6", "nodeId": "r_charge", "label": "mileageCharge", "set": {"mileageCharge": 0.15}, "note": "1 × 15p = £0.15", "semantic": "calculate"},
                {"id": "t7", "nodeId": "r_rental", "label": "rentalCost", "set": {"rentalCost": 105.15, "payableNow": 255.15}, "note": "rentalCost = 35 × 3 + 0.15 = £105.15; deposit £150.00 separate; payable now £255.15", "semantic": "calculate"},
                {"id": "t8", "nodeId": "r_output", "label": "OUTPUT quote", "output": "Rental cost: £{{rentalCost}} — deposit £{{deposit}} — payable now £{{payableNow}}", "semantic": "output_quote"},
                {"id": "t9", "nodeId": "r_end", "label": "END", "semantic": "end", "end": True},
            ],
        },
        "trace_demo": {"inputs": ["E", "3", "301"], "expected": ["Rental cost: £105.15 — deposit £150 — payable now £255.15"], "note": "Labelled demonstration: Economy, 3 days, one mile over the 300-mile allowance."},
    }



# ---------------------------------------------------------------------------
# Family 4 — Hotel reservations
# ---------------------------------------------------------------------------

def _hotel_spec() -> dict[str, Any]:
    P = "hotel"
    reqs = [
        _req(P, "dates", "Validate check-in and check-out dates", 2,
             "Dates use YYYY-MM-DD and must be real calendar dates. Check-out must be after check-in. Stays longer than 14 nights are not accepted; ask again.",
             "Nights = check-out date − check-in date. A stay may cross a month boundary.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "guests", "Validate adults 1–4 and children 0–4", 2,
             "Adults must be a whole number from 1 to 4 inclusive. Children must be a whole number from 0 to 4 inclusive.",
             "Invalid guest counts are rejected with a message and asked again.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM]),
        _req(P, "rooms", "Validate room category and capacity", 2,
             "Standard S £85.00 per night sleeps 2; Family F £120.00 per night sleeps 4; Suite U £180.00 per night sleeps 3. If total guests exceed the category capacity, reject the category and ask again.",
             "Guests = adults + children. Capacity limits: Standard 2, Family 4, Suite 3.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "services", "Price optional breakfast and parking", 2,
             "Breakfast costs £12.50 per person per night. Parking costs £8.00 per night for the booking. Answer yes or no; anything else is asked again.",
             "Breakfast uses guests × nights × £12.50; parking is a flat £8 per night.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM]),
        _req(P, "outputs", "Print the stay and cost breakdown", 2,
             "Print the stay dates and nights, room cost, breakfast cost, parking cost and total to 2 decimal places.",
             "All money is rounded to 2 decimal places.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "testing", "Plan and record genuine testing", 5,
             "Plan normal, abnormal and boundary tests with specific expected results, then record only real observed outputs.",
             "Boundary values include 14/15 nights, 1/4 adults, 0/4 children and room capacities 2, 4 and 3.", [A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "evaluation", "Evaluate the program with evidence", 6,
             "Evaluate how well the program meets the hotel booking rules, its quality and the changes you made.",
             "Support each judgement with a test or code line.", [A_EVAL]),
    ]
    nodes = [
        _node("h_start", "start", "START", 330, 16, 150, 54),
        _node("h_dates", "input", "INPUT checkIn, checkOut", 280, 96, 280, 58),
        _node("h_date_valid", "decision", "Valid dates and checkOut > checkIn?", 230, 180, 380, 88),
        _node("h_date_err", "output", 'OUTPUT "Invalid date or order"', 730, 190, 280, 64),
        _node("h_max", "decision", "nights <= 14?", 250, 294, 340, 88),
        _node("h_max_err", "output", 'OUTPUT "Stays longer than 14 nights not accepted"', 700, 304, 320, 64),
        _node("h_nights", "process", "nights = checkOut - checkIn", 270, 408, 300, 62),
        _node("h_guests", "input", "INPUT adults, children", 280, 496, 280, 58),
        _node("h_guests_dec", "decision", "1 <= adults <= 4 and 0 <= children <= 4?", 220, 580, 400, 88),
        _node("h_guests_err", "output", 'OUTPUT "Enter valid guest counts"', 730, 590, 280, 64),
        _node("h_room", "input", "INPUT category (S, F or U)", 270, 694, 300, 58),
        _node("h_room_dec", "decision", "Valid category and guests <= capacity?", 220, 778, 400, 88),
        _node("h_room_err", "output", 'OUTPUT "Invalid category or room too small"', 710, 788, 300, 64),
        _node("h_services", "input", "INPUT breakfast, parking (yes/no)", 270, 892, 300, 62),
        _node("h_costs", "process", "roomCost, breakfastCost, parkingCost", 260, 982, 320, 62),
        _node("h_total", "process", "total = roomCost + breakfastCost + parkingCost", 240, 1068, 360, 66),
        _node("h_output", "output", "OUTPUT nights, room, breakfast, parking, total", 230, 1160, 380, 76),
        _node("h_end", "end", "END", 330, 1262, 150, 54),
    ]
    edges = [
        _edge("e1", "h_start", "h_dates"), _edge("e2", "h_dates", "h_date_valid"),
        _edge("e3", "h_date_valid", "h_max", "Yes"), _edge("e4", "h_date_valid", "h_date_err", "No"),
        _edge("e5", "h_date_err", "h_dates", "retry"),
        _edge("e6", "h_max", "h_nights", "Yes"), _edge("e7", "h_max", "h_max_err", "No"),
        _edge("e8", "h_max_err", "h_dates", "retry"),
        _edge("e9", "h_nights", "h_guests"), _edge("e10", "h_guests", "h_guests_dec"),
        _edge("e11", "h_guests_dec", "h_room", "Yes"), _edge("e12", "h_guests_dec", "h_guests_err", "No"),
        _edge("e13", "h_guests_err", "h_guests", "retry"),
        _edge("e14", "h_room", "h_room_dec"),
        _edge("e15", "h_room_dec", "h_services", "Yes"), _edge("e16", "h_room_dec", "h_room_err", "No"),
        _edge("e17", "h_room_err", "h_room", "retry"),
        _edge("e18", "h_services", "h_costs"), _edge("e19", "h_costs", "h_total"),
        _edge("e20", "h_total", "h_output"), _edge("e21", "h_output", "h_end"),
    ]
    plan = [
        {"n": 1, "title": "Start the hotel booking", "goal": "Start with one START oval for the hotel reservation program.", "add_nodes": ["h_start"], "active": ["h_start"], "reqs": [f"req-{P}-dates"]},
        {"n": 2, "title": "Input the check-in and check-out dates", "goal": "Add INPUT checkIn, checkOut so the program reads both dates as YYYY-MM-DD.", "add_nodes": ["h_dates"], "add_edges": ["e1"], "active": ["h_dates", "e1"], "reqs": [f"req-{P}-dates"]},
        {"n": 3, "title": "Validate the dates and their order", "goal": "Ask: are both dates real and is checkOut after checkIn? No prints a clear message and asks for the dates again.", "add_nodes": ["h_date_valid", "h_date_err", "h_max"], "add_edges": ["e2", "e3", "e4"], "active": ["h_date_valid", "e3", "e4"], "reqs": [f"req-{P}-dates"], "pause": "prediction", "prediction": ("A guest enters check-in 2026-03-12 and check-out 2026-03-10. Which exit is taken?", "No → OUTPUT the error → ask for both dates again.", "Check-out is before check-in, so the stay would have negative nights.")},
        {"n": 4, "title": "Return invalid dates to the prompt", "goal": "Connect the date error back to INPUT checkIn, checkOut.", "add_edges": ["e5"], "active": ["h_date_err", "e5"], "reqs": [f"req-{P}-dates"], "pause": "retry"},
        {"n": 5, "title": "Limit the stay to 14 nights", "goal": "Ask: is nights <= 14? Yes calculates the nights; No shows the maximum-stay message and asks for the dates again.", "add_nodes": ["h_max_err", "h_nights"], "add_edges": ["e6", "e7"], "active": ["h_max", "e6", "e7"], "reqs": [f"req-{P}-dates"], "pause": "prediction", "prediction": ("A guest requests 15 nights. What happens?", "No → OUTPUT the maximum-stay message → re-enter the dates.", "The maximum stay is 14 nights inclusive.")},
        {"n": 6, "title": "Return an over-long stay to the dates", "goal": "Connect the maximum-stay error back to INPUT checkIn, checkOut.", "add_edges": ["e8"], "active": ["h_max_err", "e8"], "reqs": [f"req-{P}-dates"], "pause": "retry"},
        {"n": 7, "title": "Calculate the number of nights", "goal": "Subtract check-in from check-out to get nights. A stay may cross a month boundary.", "active": ["h_nights"], "reqs": [f"req-{P}-dates"], "pause": "prediction", "prediction": ("Check-in 2026-01-30, check-out 2026-02-02. How many nights?", "3 nights.", "30→31 Jan (1), 31 Jan→1 Feb (2), 1→2 Feb (3).")},
        {"n": 8, "title": "Input and validate the guests", "goal": "Add INPUT adults, children and a decision for 1 <= adults <= 4 and 0 <= children <= 4. Invalid counts show a message and ask again.", "add_nodes": ["h_guests", "h_guests_dec", "h_guests_err"], "add_edges": ["e9", "e10", "e12"], "active": ["h_guests_dec", "e12"], "reqs": [f"req-{P}-guests"], "pause": "prediction", "prediction": ("A booking enters 5 adults. Which exit is taken?", "No → OUTPUT the error → INPUT adults, children again.", "Adults must be between 1 and 4 inclusive.")},
        {"n": 9, "title": "Return invalid guests to the prompt", "goal": "Connect the guest error back to INPUT adults, children.", "add_edges": ["e13"], "active": ["h_guests_err", "e13"], "reqs": [f"req-{P}-guests"], "pause": "retry"},
        {"n": 10, "title": "Input the room category", "goal": "Add INPUT category for Standard S, Family F or Suite U and connect it from the guest check.", "add_nodes": ["h_room"], "add_edges": ["e11"], "active": ["h_room", "e11"], "reqs": [f"req-{P}-rooms"]},
        {"n": 11, "title": "Check the category and room capacity", "goal": "A valid category must also fit the guests: Standard 2, Family 4, Suite 3. If guests exceed capacity, reject the category and ask again.", "add_nodes": ["h_room_dec", "h_room_err", "h_services"], "add_edges": ["e14", "e15", "e16"], "active": ["h_room_dec", "e15", "e16"], "reqs": [f"req-{P}-rooms"], "pause": "prediction", "prediction": ("2 adults and 1 child choose Standard. What happens?", "Standard sleeps up to 2, so the category is rejected and asked again.", "The total of 3 guests exceeds the Standard capacity of 2.")},
        {"n": 12, "title": "Return an invalid category to the prompt", "goal": "Connect the room error back to INPUT category.", "add_edges": ["e17"], "active": ["h_room_err", "e17"], "reqs": [f"req-{P}-rooms"], "pause": "retry"},
        {"n": 13, "title": "Price the room, breakfast and parking", "goal": "Room cost = nightly rate × nights. Breakfast = guests × nights × £12.50 when chosen. Parking = nights × £8.00 when chosen. Total = all three.", "add_nodes": ["h_costs", "h_total"], "add_edges": ["e18", "e19"], "active": ["h_services", "e18", "h_costs", "e19", "h_total"], "reqs": [f"req-{P}-services"], "pause": "prediction", "prediction": ("Standard for 2 adults, 3 nights, breakfast and parking both yes. What is the total?", "£354.00 — room £255.00 + breakfast £75.00 + parking £24.00.", "Breakfast is per person per night (2 × 3 × £12.50); parking is £8 per night."), "variables": {"nights": 3, "roomCost": 255, "breakfastCost": 75, "parkingCost": 24, "total": 354}},
        {"n": 14, "title": "Output the stay and costs, then finish", "goal": "OUTPUT the stay dates and nights, room cost, breakfast cost, parking cost and total, then END.", "add_nodes": ["h_output", "h_end"], "add_edges": ["e20", "e21"], "active": ["h_output", "h_end", "e20", "e21"], "reqs": [f"req-{P}-outputs"], "pause": "output", "outputs": ["Stay: 3 night(s), 2026-01-30 to 2026-02-02", "Room: Standard £255.00", "Breakfast: £75.00", "Parking: £24.00", "Total: £354.00"]},
    ]
    pseudo = [
        ("h_start", 0, "START", "h_start"), ("h_input_dates", 0, "INPUT checkIn, checkOut", "h_dates"),
        ("h_while_dates", 0, "WHILE NOT validDates(checkIn, checkOut) OR checkOut <= checkIn OR nights(checkIn, checkOut) > 14", "h_date_valid"),
        ("h_err_dates", 1, 'OUTPUT "Invalid dates or stay longer than 14 nights. Use YYYY-MM-DD."', "h_date_err"),
        ("h_again_dates", 1, "INPUT checkIn, checkOut", "h_dates"), ("h_endwhile_dates", 0, "ENDWHILE", "h_max"),
        ("h_nights", 0, "SET nights = checkOut - checkIn", "h_nights"),
        ("h_input_adults", 0, "INPUT adults", "h_guests"), ("h_while_adults", 0, "WHILE NOT isWholeNumber(adults) OR adults < 1 OR adults > 4", "h_guests_dec"),
        ("h_err_adults", 1, 'OUTPUT "Enter adults from 1 to 4"', "h_guests_err"), ("h_again_adults", 1, "INPUT adults", "h_guests"), ("h_endwhile_adults", 0, "ENDWHILE", "h_guests_dec"),
        ("h_input_children", 0, "INPUT children", "h_guests"), ("h_while_children", 0, "WHILE NOT isWholeNumber(children) OR children < 0 OR children > 4", "h_guests_dec"),
        ("h_err_children", 1, 'OUTPUT "Enter children from 0 to 4"', "h_guests_err"), ("h_again_children", 1, "INPUT children", "h_guests"), ("h_endwhile_children", 0, "ENDWHILE", "h_guests_dec"),
        ("h_guests", 0, "SET guests = adults + children", "h_guests"),
        ("h_input_room", 0, "INPUT category", "h_room"),
        ("h_while_room", 0, "WHILE category NOT IN {S, F, U} OR guests > capacity(category)", "h_room_dec"),
        ("h_err_room", 1, 'OUTPUT "Invalid category or room too small. Choose S, F or U."', "h_room_err"),
        ("h_again_room", 1, "INPUT category", "h_room"), ("h_endwhile_room", 0, "ENDWHILE", "h_room_dec"),
        ("h_input_services", 0, "INPUT breakfast, parking", "h_services"),
        ("h_room_cost", 0, "SET roomCost = rate(category) * nights", "h_costs"),
        ("h_breakfast_cost", 0, "SET breakfastCost = guests * nights * 12.50 IF breakfast = yes ELSE 0", "h_costs"),
        ("h_parking_cost", 0, "SET parkingCost = nights * 8.00 IF parking = yes ELSE 0", "h_costs"),
        ("h_total", 0, "SET total = roomCost + breakfastCost + parkingCost", "h_total"),
        ("h_output", 0, 'OUTPUT "Stay: " + nights + " night(s), " + checkIn + " to " + checkOut, roomCost, breakfastCost, parkingCost, total', "h_output"),
        ("h_end", 0, "END", "h_end"),
    ]
    code = '''from datetime import date

ROOMS = {
    "S": {"name": "Standard", "rate": 85.00, "capacity": 2},
    "F": {"name": "Family", "rate": 120.00, "capacity": 4},
    "U": {"name": "Suite", "rate": 180.00, "capacity": 3},
}
BREAKFAST_PER_PERSON_NIGHT = 12.50
PARKING_PER_NIGHT = 8.00
MAX_NIGHTS = 14


def read_date(prompt):
    """Read a real calendar date in YYYY-MM-DD format."""
    while True:
        raw = input(prompt).strip()
        parts = raw.split("-")
        try:
            if len(parts) != 3:
                raise ValueError
            year, month, day = int(parts[0]), int(parts[1]), int(parts[2])
            return date(year, month, day)
        except ValueError:
            print("Invalid date. Use YYYY-MM-DD.")


def read_int(prompt, low, high):
    """Read a whole number within the inclusive range low..high."""
    while True:
        raw = input(prompt).strip()
        try:
            value = int(raw)
        except ValueError:
            print(f"Invalid response. Enter a whole number from {low} to {high}.")
            continue
        if low <= value <= high:
            return value
        print(f"Invalid response. Enter a whole number from {low} to {high}.")


def read_yes_no(prompt):
    """Read yes/y or no/n, asking again for anything else."""
    while True:
        raw = input(prompt).strip().lower()
        if raw in ("yes", "y"):
            return True
        if raw in ("no", "n"):
            return False
        print("Please answer yes or no.")


def read_stay():
    """Read valid dates with check-out after check-in and at most 14 nights."""
    while True:
        check_in = read_date("Check-in date (YYYY-MM-DD): ")
        check_out = read_date("Check-out date (YYYY-MM-DD): ")
        nights = (check_out - check_in).days
        if nights <= 0:
            print("Check-out must be after check-in. Please re-enter the dates.")
            continue
        if nights > MAX_NIGHTS:
            print(f"Stays longer than {MAX_NIGHTS} nights are not accepted. Please re-enter the dates.")
            continue
        return check_in, check_out, nights


def choose_room(guests):
    """Return the room code once it is valid and fits the number of guests."""
    while True:
        code = input("Room category (S=Standard, F=Family, U=Suite): ").strip().upper()
        if code not in ROOMS:
            print("Invalid room category. Enter S, F or U.")
            continue
        room = ROOMS[code]
        if guests > room["capacity"]:
            print(f"{room['name']} sleeps up to {room['capacity']}. Choose another category.")
            continue
        return code


def main():
    check_in, check_out, nights = read_stay()
    adults = read_int("Adults (1-4): ", 1, 4)
    children = read_int("Children (0-4): ", 0, 4)
    guests = adults + children
    code = choose_room(guests)
    room = ROOMS[code]
    breakfast = read_yes_no("Breakfast (yes/no)? ")
    parking = read_yes_no("Parking (yes/no)? ")
    room_cost = round(room["rate"] * nights, 2)
    breakfast_cost = round(guests * nights * BREAKFAST_PER_PERSON_NIGHT, 2) if breakfast else 0.0
    parking_cost = round(PARKING_PER_NIGHT * nights, 2) if parking else 0.0
    total = round(room_cost + breakfast_cost + parking_cost, 2)
    print(f"Stay: {nights} night(s), {check_in.isoformat()} to {check_out.isoformat()}")
    print(f"Room: {room['name']} £{room_cost:.2f}")
    print(f"Breakfast: £{breakfast_cost:.2f}")
    print(f"Parking: £{parking_cost:.2f}")
    print(f"Total: £{total:.2f}")


if __name__ == "__main__":
    main()
'''
    py_tests = [
        {"name": "Normal: stay crossing a month boundary with breakfast and parking", "runs": [{"stdin": "2026-01-30\n2026-02-02\n2\n0\nS\nyes\nyes\n", "stdout_contains": ["Stay: 3 night(s), 2026-01-30 to 2026-02-02", "Room: Standard £255.00", "Breakfast: £75.00", "Parking: £24.00", "Total: £354.00"]}]},
        {"name": "Abnormal then normal: invalid dates, equal dates, too-small room, then Family room", "runs": [{"stdin": "2026-02-30\n2026-13-01\n2026-03-10\n2026-03-10\n2026-03-10\n2026-03-12\n2\n1\nS\nF\nno\nyes\n", "stdout_contains": ["Invalid date. Use YYYY-MM-DD.", "Check-out must be after check-in", "Standard sleeps up to 2", "Stay: 2 night(s), 2026-03-10 to 2026-03-12", "Room: Family £240.00", "Breakfast: £0.00", "Parking: £16.00", "Total: £256.00"]}]},
        {"name": "Boundary: 15 nights rejected, 14 nights accepted", "runs": [{"stdin": "2026-04-01\n2026-04-16\n2026-04-01\n2026-04-15\n1\n0\nS\nno\nno\n", "stdout_contains": ["longer than 14 nights", "Stay: 14 night(s), 2026-04-01 to 2026-04-15", "Room: Standard £1190.00", "Total: £1190.00"]}]},
        {"name": "Boundary: Family room with 2 adults and 2 children (4 guests)", "runs": [{"stdin": "2026-05-01\n2026-05-03\n2\n2\nF\nyes\nno\n", "stdout_contains": ["Stay: 2 night(s), 2026-05-01 to 2026-05-03", "Room: Family £240.00", "Breakfast: £100.00", "Parking: £0.00", "Total: £340.00"]}]},
        {"name": "Boundary: Suite with 3 guests and both services for 1 night", "runs": [{"stdin": "2026-06-01\n2026-06-02\n2\n1\nU\nyes\nyes\n", "stdout_contains": ["Stay: 1 night(s), 2026-06-01 to 2026-06-02", "Room: Suite £180.00", "Breakfast: £37.50", "Parking: £8.00", "Total: £225.50"]}]},
        {"name": "Abnormal: adults 5, category X and answer maybe are rejected", "runs": [{"stdin": "2026-07-01\n2026-07-02\n5\n2\n0\nX\nU\nmaybe\nno\nyes\n", "stdout_contains": ["from 1 to 4", "Invalid room category", "Please answer yes or no", "Room: Suite £180.00", "Breakfast: £0.00", "Parking: £8.00", "Total: £188.00"]}]},
    ]
    py_plan = [
        {"n": 1, "title": "Store the room rates, capacities and service prices", "goal": "Start with ROOMS (Standard S £85 sleeps 2, Family F £120 sleeps 4, Suite U £180 sleeps 3), breakfast £12.50 per person per night, parking £8.00 per night and MAX_NIGHTS = 14.", "start": "ROOMS = {", "end": "MAX_NIGHTS = 14", "reqs": [f"req-{P}-rooms", f"req-{P}-services"]},
        {"n": 2, "title": "Validate real dates", "goal": "read_date() requires exactly three hyphen-separated parts and a real calendar date; 2026-02-30 and 2026-13-01 are rejected.", "start": "def read_date", "end": "Invalid date. Use YYYY-MM-DD.", "reqs": [f"req-{P}-dates"], "pause": "prediction", "prediction": ("The user types 2026-02-30. What happens?", "date(2026, 2, 30) raises ValueError, so the message prints and the prompt repeats.", "February 2026 has 28 days.")},
        {"n": 3, "title": "Validate whole numbers and yes/no answers", "goal": "read_int() loops until a whole number is in range; read_yes_no() accepts yes/y or no/n and asks again otherwise.", "start": "def read_int", "end": "Please answer yes or no.", "reqs": [f"req-{P}-guests", f"req-{P}-services"]},
        {"n": 4, "title": "Validate the stay dates, order and maximum nights", "goal": "read_stay() asks for both dates again when check-out is not after check-in or the stay is longer than 14 nights.", "start": "def read_stay", "end": "return check_in, check_out, nights", "reqs": [f"req-{P}-dates"], "pause": "prediction", "prediction": ("Check-in 2026-01-30 and check-out 2026-02-02: how many nights?", "3 nights.", "Date subtraction counts the days between them across the month boundary.")},
        {"n": 5, "title": "Validate the room category and capacity", "goal": "choose_room() rejects unknown codes and categories whose capacity is smaller than the number of guests.", "start": "def choose_room", "end": "return code", "reqs": [f"req-{P}-rooms"], "pause": "prediction", "prediction": ("2 adults and 1 child (3 guests) choose Standard. What happens?", "Standard sleeps up to 2, so the message prints and the category is asked again.", "Capacity is checked against adults + children.")},
        {"n": 6, "title": "Read the booking details in main()", "goal": "main() reads the stay, adults (1–4), children (0–4), a valid room for the total guests and yes/no breakfast and parking.", "start": "def main", "end": 'parking = read_yes_no("Parking (yes/no)? ")', "reqs": [f"req-{P}-guests", f"req-{P}-rooms", f"req-{P}-services"]},
        {"n": 7, "title": "Calculate the room, breakfast, parking and total", "goal": "Room cost = rate × nights; breakfast = guests × nights × £12.50 when chosen; parking = £8 × nights when chosen; total = the three costs added.", "start": "room_cost = round(", "end": "total = round(room_cost + breakfast_cost + parking_cost, 2)", "reqs": [f"req-{P}-services"], "pause": "prediction", "variables": {"nights": 3, "guests": 2, "room_cost": 255.0, "breakfast_cost": 75.0, "parking_cost": 24.0, "total": 354.0}, "prediction": ("Standard, 2 adults, 3 nights, breakfast and parking yes. What is the total?", "£354.00.", "£255 room + £75 breakfast + £24 parking.")},
        {"n": 8, "title": "Print the stay and cost breakdown", "goal": "Print the stay dates and nights, room name and cost, breakfast cost, parking cost and total to 2 decimal places.", "start": 'print(f"Stay:', "end": 'print(f"Total:', "reqs": [f"req-{P}-outputs"], "pause": "output", "outputs": ["Stay: 3 night(s), 2026-01-30 to 2026-02-02", "Room: Standard £255.00", "Breakfast: £75.00", "Parking: £24.00", "Total: £354.00"]},
        {"n": 9, "title": "Run main() and test genuinely", "goal": "Call main() only when the file is run directly, then run the deterministic tests and save a real run as evidence.", "start": 'if __name__ == "__main__":', "end": "main()", "reqs": [f"req-{P}-testing"], "use_req_page": False},
    ]
    testplan_rows = [
        ("normal", "Normal: 3-night stay crossing a month boundary with both services", "2026-01-30 to 2026-02-02; 2 adults, 0 children; Standard; breakfast yes; parking yes", "Stay: 3 night(s), 2026-01-30 to 2026-02-02; Room: Standard £255.00; Breakfast: £75.00; Parking: £24.00; Total: £354.00"),
        ("normal", "Normal: Family room for 2 adults and 1 child, parking only", "2026-03-10 to 2026-03-12; 2 adults, 1 child; Family; breakfast no; parking yes", "Stay: 2 night(s); Room: Family £240.00; Breakfast: £0.00; Parking: £16.00; Total: £256.00"),
        ("normal", "Normal: Suite for 2 adults and 1 child with breakfast and parking", "2026-06-01 to 2026-06-02; 2 adults, 1 child; Suite; breakfast yes; parking yes", "Stay: 1 night(s); Room: Suite £180.00; Breakfast: £37.50; Parking: £8.00; Total: £225.50"),
        ("extreme", "Boundary: 14 nights accepted", "2026-04-01 to 2026-04-15 (14 nights); 1 adult; Standard; no; no", "Stay: 14 night(s); Room: Standard £1190.00; Breakfast: £0.00; Parking: £0.00; Total: £1190.00"),
        ("extreme", "Boundary: 15 nights rejected, then 14 accepted", "2026-04-01 to 2026-04-16 (15 nights) then 2026-04-01 to 2026-04-15 (14 nights)", "Prompt repeats with maximum 14 nights message; 14 nights accepted at £1190.00"),
        ("extreme", "Boundary: Family room with 4 guests is accepted", "2026-05-01 to 2026-05-03; 2 adults, 2 children (4 guests); Family; breakfast yes; parking no", "Room: Family £240.00; Breakfast: £100.00; Parking: £0.00; Total: £340.00"),
        ("extreme", "Boundary: Standard sleeps 2 accepted; 3 guests in Standard rejected", "2 guests in Standard (capacity 2) accepted; 3 guests in Standard rejected", "2 guests accepted; 3 guests rejected with Standard sleeps up to 2 and asked again"),
        ("extreme", "Boundary: Suite sleeps 3 accepted; 4 guests in Suite rejected", "3 guests in Suite (capacity 3) accepted; 4 guests in Suite rejected", "3 guests accepted; 4 guests rejected with Suite sleeps up to 3 and asked again"),
        ("abnormal", "Abnormal: invalid calendar dates rejected", "2026-02-30 and 2026-13-01 then 2026-03-10 to 2026-03-12", "Invalid date. Use YYYY-MM-DD. twice; then valid 2-night stay"),
        ("abnormal", "Abnormal: check-out on or before check-in rejected", "2026-03-10 to 2026-03-10 then 2026-03-10 to 2026-03-12", "Check-out must be after check-in message; then valid 2-night stay"),
        ("abnormal", "Abnormal: adults 5 and children 5 rejected", "adults 5 then 2; children 5 then 1", "Prompt repeats naming 1 to 4 for adults and 0 to 4 for children"),
        ("abnormal", "Abnormal: unknown category X and answer maybe rejected", "category X then F; breakfast maybe then no; parking yes", "Invalid room category message; Please answer yes or no; valid booking priced"),
    ]
    testplan_plan = [
        {"n": 1, "title": "Plan normal stays and a month boundary", "goal": "Start with a 3-night stay crossing January into February, a Family room with parking only and a Suite with both services.", "rows": 3, "focus": "purpose", "reqs": [f"req-{P}-dates", f"req-{P}-services"]},
        {"n": 2, "title": "Add the 14/15 night and capacity boundaries", "goal": "Add rows for 14 nights accepted, 15 nights rejected, Family with 4 guests, and Standard/Suite capacities at their limits.", "rows": 8, "focus": "data", "reqs": [f"req-{P}-dates", f"req-{P}-rooms"], "pause": "prediction", "prediction": ("A guest requests 15 nights. What is the specific expected result?", "The maximum-stay message appears and the dates are asked again; no booking is priced.", "The maximum stay is 14 nights.")},
        {"n": 3, "title": "Add invalid dates, guests and answers", "goal": "Add rows for 2026-02-30, check-out equal to check-in, adults 5, children 5, category X and answer maybe.", "rows": 12, "focus": "data", "reqs": [f"req-{P}-dates", f"req-{P}-guests"], "pause": "prediction", "prediction": ("Which two date errors should the program reject before calculating nights?", "An impossible calendar date and a check-out that is not after check-in.", "Nights must be a positive number and the dates must exist.")},
        {"n": 4, "title": "Keep actual results for real runs only", "goal": "Leave Actual Result blank until you run the program, then copy only observed output and record the retest after any fix.", "rows": 12, "focus": "actual", "reqs": [f"req-{P}-testing"], "pause": "input", "why": "Expected results come from the rules; actual results must be observed from a genuine run."},
    ]
    flow_rubric = [
        {"id": "date_validation", "label": "Validates real dates, check-out after check-in and the 14-night maximum", "groups": [["date|checkout|check-out"], ["invalid|error|14|after|retry|again"], ["14"]], "hint": "Validate the dates, their order and the 14-night maximum with errors that return to the date input."},
        {"id": "nights", "label": "Calculates nights from the two dates", "groups": [["nights"], ["checkout|check-out|checkIn|check-in|minus|-|subtract"]], "hint": "nights = checkOut − checkIn."},
        {"id": "guest_validation", "label": "Validates adults 1–4 and children 0–4", "groups": [["adults"], ["children"], ["1\\s*<=\\s*adults|adults.{0,10}1|1.{0,4}4"], ["0\\s*<=\\s*children|children.{0,10}0|0.{0,4}4"], ["invalid|error|retry|again"]], "hint": "Check adults 1–4 and children 0–4 and return errors to the guest input."},
        {"id": "room_capacity", "label": "Validates the room category and its capacity", "groups": [["standard|family|suite|s, f|s/f/u"], ["capacity|sleeps|guests >|guests <=|too small|invalid"]], "hint": "Check the category is S, F or U and that guests do not exceed Standard 2, Family 4 or Suite 3."},
        {"id": "services", "label": "Calculates room, breakfast and parking costs", "groups": [["rate|roomcost|room cost|85|120|180"], ["12\\.50|12\\.5|breakfast"], ["8\\.00|8|parking"], ["nights"]], "hint": "Room = rate × nights; breakfast = guests × nights × £12.50; parking = £8 × nights."},
        {"id": "total", "label": "Adds the three costs into a total", "groups": [["total"], ["roomcost|breakfastcost|parkingcost|\\+"]], "hint": "total = roomCost + breakfastCost + parkingCost."},
        {"id": "outputs", "label": "Outputs stay dates, nights, room, breakfast, parking and total", "groups": [["output|display|print"], ["nights|stay"], ["room"], ["breakfast"], ["parking"], ["total"]], "hint": "Output the stay, each cost line and the total."},
    ]
    pseudo_rubric = [
        {"id": "date_validation", "label": "Validates dates, order and the 14-night maximum with a loop", "groups": [["while|repeat|until"], ["checkin|check-out|checkout|date"], ["14"], ["invalid|error|again|use yyyy"]], "hint": "Loop while the dates are invalid, out of order or longer than 14 nights."},
        {"id": "nights", "label": "Calculates nights from the two dates", "groups": [["nights"], ["checkout|check-out|checkin|check-in|minus|-"]], "hint": "SET nights = checkOut - checkIn."},
        {"id": "guest_validation", "label": "Validates adults 1–4 and children 0–4", "groups": [["adults"], ["children"], ["1.{0,8}4"], ["0.{0,8}4"], ["invalid|error|enter|again"]], "hint": "Validate adults 1–4 and children 0–4 with loops."},
        {"id": "room_capacity", "label": "Validates category and capacity", "groups": [["s, f, u|s, f or u|standard|family|suite"], ["capacity|sleeps|guests >|too small"]], "hint": "Loop while the category is invalid or guests exceed its capacity."},
        {"id": "services", "label": "Calculates room, breakfast, parking and total", "groups": [["roomcost"], ["breakfastcost"], ["parkingcost"], ["12\\.50|12\\.5"], ["8"], ["total"]], "hint": "SET roomCost, breakfastCost, parkingCost and total with the stated rates."},
        {"id": "outputs", "label": "Outputs the stay and all costs", "groups": [["output|print|display"], ["nights"], ["room"], ["breakfast"], ["parking"], ["total"]], "hint": "Output the stay dates and nights, room, breakfast, parking and total."},
    ]
    test_rubric = [
        {"id": "month_boundary", "label": "Tests a stay crossing a month boundary", "groups": [["january|jan|february|feb|2026-01-30|2026-02-02|month boundary"]], "hint": "Add a stay such as 2026-01-30 to 2026-02-02 and expect 3 nights."},
        {"id": "invalid_dates", "label": "Tests invalid calendar dates and check-out not after check-in", "groups": [["2026-02-30|2026-13-01|invalid date|impossible"], ["before|equal|same|not after|check-out must be after"]], "hint": "Add rows for an impossible date and for check-out on or before check-in."},
        {"id": "max_nights", "label": "Tests the 14-night boundary (14 accepted, 15 rejected)", "groups": [["14"], ["15"]], "hint": "Add rows for exactly 14 nights and 15 nights."},
        {"id": "capacity", "label": "Tests room capacity limits", "groups": [["standard"], ["family"], ["suite"], ["capacity|sleeps|too small|rejected"]], "hint": "Test Standard (2), Family (4) and Suite (3) at and over capacity."},
    ]
    return {
        "id": "u4-practice-hotel", "family_id": "u4-hotel", "family_title": "Hotel reservations",
        "title": "Unit 4 · Atlas practice — Hotel reservations", "subtitle": "Atlas-authored practice booklet · Hotel reservations · 68 marks · not a Pearson paper",
        "paper_code": "ATLAS-U4-HOTEL", "series": "Atlas practice",
        "brief": "A hotel takes reservations for 1–14 nights. Validate real YYYY-MM-DD dates with check-out after check-in, adults 1–4, children 0–4, and a room category that fits the guests: Standard £85/night sleeps 2, Family £120/night sleeps 4, Suite £180/night sleeps 3. Add breakfast £12.50 per person per night and parking £8 per night when requested.",
        "facts": {
            "unit_id": "unit4", "paper_ref": "31771H", "scenario": "hotel", "max_nights": 14, "min_adults": 1, "max_adults": 4, "min_children": 0, "max_children": 4,
            "rooms": [{"code": "S", "name": "Standard", "rate": 85.0, "capacity": 2}, {"code": "F", "name": "Family", "rate": 120.0, "capacity": 4}, {"code": "U", "name": "Suite", "rate": 180.0, "capacity": 3}],
            "breakfast_per_person_night": 12.5, "parking_per_night": 8.0,
            "worked_examples": [{"input": "2026-01-30 to 2026-02-02; 2 adults; Standard; breakfast yes; parking yes", "working": "3 nights; room 3 × £85 = £255; breakfast 2 × 3 × £12.50 = £75; parking 3 × £8 = £24", "result": "Total £354.00"}],
            "inputs": ["check-in and check-out dates (YYYY-MM-DD)", "adults (1–4) and children (0–4)", "room category S, F or U", "breakfast yes/no and parking yes/no"],
            "outputs": ["stay dates and number of nights", "room name and room cost", "breakfast cost, parking cost and total"],
            "booklet": {
                "heading": "Hotel reservation", "brief": "Validate dates, nights, guests and room capacity, add optional services and print the stay cost.",
                "rules": [
                    "Dates use YYYY-MM-DD and must be real calendar dates. Check-out must be after check-in.",
                    "Maximum stay is 14 nights inclusive. Nights = check-out date − check-in date. A stay may cross a month boundary.",
                    "Adults: whole number 1–4. Children: whole number 0–4. Guests = adults + children.",
                    "Standard S: £85.00 per night, sleeps 2. Family F: £120.00 per night, sleeps 4. Suite U: £180.00 per night, sleeps 3.",
                    "If guests exceed the chosen room's capacity, reject that category and ask again.",
                    "Breakfast: £12.50 per person per night when requested. Parking: £8.00 per night for the booking when requested. Answers are yes or no.",
                    "Room cost = rate × nights. Total = room cost + breakfast cost + parking cost. Round money to 2 decimal places.",
                    "Invalid dates, guest counts, categories or yes/no answers show a clear message and ask again.",
                ],
                "examples": [{"prompt": "2026-01-30 to 2026-02-02, 2 adults, Standard, breakfast and parking.", "answer": "3 nights; room £255.00; breakfast £75.00; parking £24.00; total £354.00."}, {"prompt": "2026-04-01 to 2026-04-16.", "answer": "15 nights is longer than 14 — re-enter the dates."}],
            },
        },
        "requirements": reqs, "flow": {"nodes": nodes, "edges": edges, "viewBox": {"w": 1120, "h": 1340}},
        "flow_plan": plan, "pseudo": pseudo, "pseudo_plan": [
            {"n": 1, "title": "Start and validate the dates and 14-night maximum", "goal": "START, INPUT checkIn, checkOut and loop WHILE the dates are invalid, out of order or longer than 14 nights.", "first": "h_start", "last": "h_endwhile_dates", "reqs": [f"req-{P}-dates"], "pause": "retry", "prediction": ("A guest enters check-in 2026-03-12 and check-out 2026-03-10. What happens?", "The condition is true: the message prints and both dates are read again.", "Check-out is before check-in.")},
            {"n": 2, "title": "Calculate the nights", "goal": "SET nights = checkOut − checkIn so the stay length is known.", "first": "h_nights", "last": "h_nights", "reqs": [f"req-{P}-dates"], "variables": {"nights": 3}},
            {"n": 3, "title": "Validate adults 1–4 and children 0–4", "goal": "Read adults and children with loops that reject non-whole numbers and values outside 1–4 and 0–4.", "first": "h_input_adults", "last": "h_endwhile_children", "reqs": [f"req-{P}-guests"], "pause": "prediction", "prediction": ("A guest enters 5 adults. What happens?", "The adults loop prints the message and asks for adults 1–4 again.", "5 is above the maximum of 4.")},
            {"n": 4, "title": "Calculate total guests", "goal": "SET guests = adults + children before checking the room capacity.", "first": "h_guests", "last": "h_guests", "reqs": [f"req-{P}-guests"], "variables": {"guests": 3}},
            {"n": 5, "title": "Validate the room category and capacity", "goal": "Loop while the category is not S, F or U or the guests exceed its capacity; otherwise continue.", "first": "h_input_room", "last": "h_endwhile_room", "reqs": [f"req-{P}-rooms"], "pause": "prediction", "prediction": ("2 adults and 1 child choose Standard. What happens?", "Standard sleeps up to 2, so the loop prints the message and asks for a category again.", "3 guests exceed the Standard capacity.")},
            {"n": 6, "title": "Read the optional services", "goal": "INPUT breakfast and parking as yes or no.", "first": "h_input_services", "last": "h_input_services", "reqs": [f"req-{P}-services"]},
            {"n": 7, "title": "Calculate room, breakfast and parking costs", "goal": "SET roomCost = rate × nights; breakfastCost = guests × nights × 12.50 when chosen; parkingCost = nights × 8.00 when chosen.", "first": "h_room_cost", "last": "h_parking_cost", "reqs": [f"req-{P}-services"], "pause": "prediction", "variables": {"roomCost": 255, "breakfastCost": 75, "parkingCost": 24}, "prediction": ("2 adults, 3 nights, breakfast and parking yes, Standard. What is breakfastCost and parkingCost?", "Breakfast £75.00 and parking £24.00.", "Breakfast is per person per night: 2 × 3 × £12.50; parking is £8 per night: 3 × £8.")},
            {"n": 8, "title": "Total the costs and output the stay", "goal": "SET total = roomCost + breakfastCost + parkingCost, OUTPUT the stay and every cost line, then END.", "first": "h_total", "last": "h_end", "reqs": [f"req-{P}-outputs"], "pause": "output", "outputs": ["Stay: 3 night(s), 2026-01-30 to 2026-02-02", "Room: Standard £255.00", "Breakfast: £75.00", "Parking: £24.00", "Total: £354.00"]},
        ],
        "code": code, "py_tests": py_tests, "py_plan": py_plan,
        "static_checks": [
            {"id": "dates", "label": "Parses and validates real calendar dates", "pattern": r"datetime|date\(|fromisoformat|read_date", "min_count": 1, "hint": "Parse YYYY-MM-DD into a real date and catch invalid dates."},
            {"id": "max_nights", "label": "Rejects stays longer than 14 nights", "pattern": r"MAX_NIGHTS\s*=\s*14|nights\s*>\s*14", "min_count": 1, "hint": "Reject stays longer than 14 nights and ask for the dates again."},
            {"id": "capacity", "label": "Checks guests against room capacity", "pattern": r"guests\s*>\s*room\[.capacity.\]|capacity", "min_count": 1, "hint": "Reject a category when guests exceed its capacity."},
            {"id": "services", "label": "Calculates breakfast at £12.50 per person per night and parking at £8 per night", "pattern": r"BREAKFAST_PER_PERSON_NIGHT|12\.50|12\.5", "min_count": 1, "hint": "Breakfast = guests × nights × 12.50; parking = nights × 8."},
            {"id": "outputs", "label": "Prints stay dates, nights, room, breakfast, parking and total", "pattern": r"Stay:|Room:|Breakfast:|Parking:|Total:", "min_count": 5, "hint": "Print all five labelled lines to 2 decimal places."},
        ],
        "testplan_rows": testplan_rows, "testplan_plan": testplan_plan,
        "testplan_rubric": {"boundary_values": ["14", "15", "2", "4", "3", "2026-01-30", "2026-02-02"], "logic": test_rubric},
        "flow_rubric": {"required_types": ["start", "end", "input", "output", "process", "decision"], "must_cycle": True, "logic": flow_rubric},
        "pseudo_rubric": {"requires_loop": True, "logic": pseudo_rubric},
        "worked_eval": (
            "The program meets the hotel reservation rules. read_date rejects impossible calendar dates such as 2026-02-30; read_stay rejects check-out on or "
            "before check-in and stays longer than 14 nights. read_int validates adults 1–4 and children 0–4, and choose_room rejects unknown categories and "
            "categories that are too small for the total guests. For example, 2026-01-30 to 2026-02-02 gives 3 nights; Standard costs £255.00, breakfast for "
            "2 adults is 2 × 3 × £12.50 = £75.00, parking is 3 × £8.00 = £24.00 and the total is £354.00. The code is readable, uses helper functions with "
            "snake_case names, UPPER_CASE constants, docstrings and comments, and avoids repeating the validation logic. One limitation is that breakfast is "
            "charged for every guest including children at the same rate; the brief does not define a child rate, so a future improvement would confirm a child "
            "price with the hotel. During development an early draft calculated nights as check-in minus check-out, which gave negative nights across the month "
            "boundary; the 2026-01-30 to 2026-02-02 test failed and the subtraction was corrected and rerun."
        ),
        "testplan_comparison": "The worked plan has 12 rows covering a month-boundary stay, 14/15 nights, room capacities 2/4/3, invalid dates, out-of-order dates and invalid guest counts/answers. Actual Result must come from real runs.",
        "flow_comparison": "Compare with the reviewed hotel chart: validate dates/order and 14-night maximum, calculate nights, validate guests and room capacity, read services, calculate room/breakfast/parking/total and output the breakdown.",
        "pseudo_comparison": "The worked pseudocode validates dates and the 14-night maximum, calculates nights, validates adults, children and room capacity, reads services and outputs the room, breakfast, parking and total.",
        "trace_script": {
            "variables": {"roomRate": 85, "capacity": 2, "nights": 3, "guests": 2},
            "steps": [
                {"id": "t1", "nodeId": "h_dates", "label": "INPUT checkIn, checkOut", "note": "Read 2026-01-30 to 2026-02-02", "set": {"checkIn": "2026-01-30", "checkOut": "2026-02-02", "nights": 3}, "semantic": "input_dates"},
                {"id": "t2", "nodeId": "h_nights", "label": "nights = checkOut - checkIn", "note": "2026-02-02 − 2026-01-30 = 3 nights (crosses the month boundary)", "semantic": "calculate"},
                {"id": "t3", "nodeId": "h_guests", "label": "INPUT adults, children", "note": "Read 2 adults, 0 children → guests = 2", "set": {"adults": 2, "children": 0, "guests": 2}, "semantic": "input_guests"},
                {"id": "t4", "nodeId": "h_room", "label": "INPUT category", "note": "Standard sleeps 2; 2 guests fits → rate £85/night", "set": {"category": "Standard"}, "semantic": "input_room"},
                {"id": "t5", "nodeId": "h_services", "label": "INPUT breakfast, parking", "note": "Breakfast yes, parking yes", "set": {"breakfast": "yes", "parking": "yes"}, "semantic": "input_services"},
                {"id": "t6", "nodeId": "h_costs", "label": "roomCost, breakfastCost, parkingCost", "set": {"roomCost": 255, "breakfastCost": 75, "parkingCost": 24}, "note": "Room 3 × £85 = £255.00; breakfast 2 × 3 × £12.50 = £75.00; parking 3 × £8.00 = £24.00", "semantic": "calculate"},
                {"id": "t7", "nodeId": "h_total", "label": "total", "set": {"total": 354}, "note": "Total = £255.00 + £75.00 + £24.00 = £354.00", "semantic": "calculate"},
                {"id": "t8", "nodeId": "h_output", "label": "OUTPUT stay and costs", "output": "Total: £{{total}}.00 for {{nights}} nights", "semantic": "output_total"},
                {"id": "t9", "nodeId": "h_end", "label": "END", "semantic": "end", "end": True},
            ],
        },
        "trace_demo": {"inputs": [], "expected": ["Total: £354.00 for 3 nights"], "note": "Labelled demonstration: 3 nights across January/February, Standard, 2 adults, breakfast and parking."},
    }



# ---------------------------------------------------------------------------
# Family 5 — Sports competition
# ---------------------------------------------------------------------------

def _sports_spec() -> dict[str, Any]:
    P = "sports"
    reqs = [
        _req(P, "entrants", "Collect 2–8 entrants with valid names", 2,
             "Enter 2 to 8 entrants. Each entrant has a name made of letters, spaces, hyphens or apostrophes; invalid names are rejected and asked again.",
             "Names are stored with capitalised first letters; blank names and digits are rejected.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM]),
        _req(P, "scores", "Collect three valid scores from 0 to 100 per entrant", 2,
             "Each entrant has exactly three scores. Each score must be a whole number from 0 to 100 inclusive; invalid or blank scores show a message and are asked again without being counted.",
             "Incomplete data is never ranked: the entrant only moves on after three valid scores.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "totals", "Calculate total, average and best score", 2,
             "Total = the three scores added. Average = total ÷ 3 shown to 2 decimal places. Best = the highest single score.",
             "Example: 90, 80 and 70 give total 240, average 80.00 and best 90.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM]),
        _req(P, "ranking", "Rank entrants with a stated tie rule", 2,
             "Rank by total highest first. If totals are equal, the higher best single score ranks first. If still equal, rank names alphabetically A–Z.",
             "The tie rule is deterministic and is applied to every entrant before output.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "outputs", "Print the ranked table and the winner", 2,
             "Print each entrant as place, name, total, average and best, then the winner and how many entrants were ranked.",
             "Places start at 1 and every entrant appears once.", [A_FLOW, A_PSEUDO, A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "testing", "Plan and record genuine testing", 5,
             "Plan normal, abnormal and boundary tests with specific expected results, then record only real observed outputs.",
             "Boundary values include 0 and 100 scores, 2 and 8 entrants, a tie on total and a rejected score.", [A_TEST, A_PROGRAM, A_EVAL]),
        _req(P, "evaluation", "Evaluate the program with evidence", 6,
             "Evaluate how well the program meets the competition rules, its quality and the changes you made.",
             "Support each judgement with a test or code line.", [A_EVAL]),
    ]
    nodes = [
        _node("s_start", "start", "START", 330, 16, 150, 54),
        _node("s_count", "input", "INPUT entrants", 300, 96, 240, 58),
        _node("s_count_dec", "decision", "Is 2 <= entrants <= 8?", 250, 180, 340, 88),
        _node("s_count_err", "output", 'OUTPUT "Enter 2 to 8 entrants"', 730, 190, 280, 64),
        _node("s_loop", "decision", "entrant <= entrants?", 250, 294, 340, 88),
        _node("s_name", "input", "INPUT name", 300, 400, 240, 58),
        _node("s_name_dec", "decision", "Valid name?", 250, 484, 340, 88),
        _node("s_name_err", "output", 'OUTPUT "Enter a valid name"', 730, 494, 280, 64),
        _node("s_score_loop", "decision", "attempt <= 3?", 250, 598, 340, 88),
        _node("s_score", "input", "INPUT score", 300, 706, 240, 58),
        _node("s_score_dec", "decision", "Is 0 <= score <= 100?", 250, 790, 340, 88),
        _node("s_score_err", "output", 'OUTPUT "Enter a whole number 0 to 100"', 720, 800, 290, 64),
        _node("s_add_score", "process", "total = total + score; best = max(best, score); attempt = attempt + 1", 220, 904, 400, 72),
        _node("s_store", "process", "average = total / 3; save entrant total, best, average; entrant = entrant + 1", 210, 1002, 420, 72),
        _node("s_rank", "process", "sort by total desc, best desc, name A-Z", 250, 1100, 340, 66),
        _node("s_output", "output", "OUTPUT ranked entrants, averages, winner", 240, 1192, 360, 74),
        _node("s_end", "end", "END", 330, 1292, 150, 54),
    ]
    edges = [
        _edge("e1", "s_start", "s_count"), _edge("e2", "s_count", "s_count_dec"),
        _edge("e3", "s_count_dec", "s_loop", "Yes"), _edge("e4", "s_count_dec", "s_count_err", "No"),
        _edge("e5", "s_count_err", "s_count", "retry"),
        _edge("e6", "s_loop", "s_name", "Yes"), _edge("e7", "s_name", "s_name_dec"),
        _edge("e8", "s_name_dec", "s_score_loop", "Yes"), _edge("e9", "s_name_dec", "s_name_err", "No"),
        _edge("e10", "s_name_err", "s_name", "retry"),
        _edge("e11", "s_score_loop", "s_score", "Yes"), _edge("e12", "s_score", "s_score_dec"),
        _edge("e13", "s_score_dec", "s_add_score", "Yes"), _edge("e14", "s_score_dec", "s_score_err", "No"),
        _edge("e15", "s_score_err", "s_score", "retry"),
        _edge("e16", "s_add_score", "s_score_loop", "next attempt"),
        _edge("e17", "s_score_loop", "s_store", "No"), _edge("e18", "s_store", "s_loop", "next entrant"),
        _edge("e19", "s_loop", "s_rank", "No"), _edge("e20", "s_rank", "s_output"), _edge("e21", "s_output", "s_end"),
    ]
    plan = [
        {"n": 1, "title": "Start the competition program", "goal": "Start with one START oval for the sports competition program.", "add_nodes": ["s_start"], "active": ["s_start"], "reqs": [f"req-{P}-entrants"]},
        {"n": 2, "title": "Input the number of entrants", "goal": "Add INPUT entrants so the organiser says how many competitors there are.", "add_nodes": ["s_count"], "add_edges": ["e1"], "active": ["s_count", "e1"], "reqs": [f"req-{P}-entrants"]},
        {"n": 3, "title": "Validate 2 to 8 entrants", "goal": "Ask: is entrants from 2 to 8? Yes starts the entrant loop; No shows a clear message and asks again.", "add_nodes": ["s_count_dec", "s_count_err", "s_loop"], "add_edges": ["e2", "e3", "e4"], "active": ["s_count_dec", "e3", "e4"], "reqs": [f"req-{P}-entrants"], "pause": "prediction", "prediction": ("The organiser enters 9 entrants. Which exit is taken?", "No → OUTPUT the error → ask for 2 to 8 entrants again.", "9 is outside the supported range 2–8.")},
        {"n": 4, "title": "Return an invalid entrant count to the prompt", "goal": "Connect the count error back to INPUT entrants.", "add_edges": ["e5"], "active": ["s_count_err", "e5"], "reqs": [f"req-{P}-entrants"], "pause": "retry"},
        {"n": 5, "title": "Repeat once per entrant", "goal": "Add the loop condition entrant <= entrants. Yes reads the next entrant; No goes on to rank the entrants.", "add_nodes": ["s_name"], "add_edges": ["e6"], "active": ["s_loop", "e6"], "reqs": [f"req-{P}-entrants"], "pause": "prediction", "prediction": ("entrant = 1 and entrants = 2. Which exit is taken?", "Yes → read entrant 1's name.", "One is within 1–2.")},
        {"n": 6, "title": "Input and validate the entrant's name", "goal": "Add INPUT name and a decision for letters, spaces, hyphens or apostrophes. Invalid names show a message and ask again.", "add_nodes": ["s_name_dec", "s_name_err", "s_score_loop"], "add_edges": ["e7", "e8", "e9"], "active": ["s_name_dec", "e8", "e9"], "reqs": [f"req-{P}-entrants"], "pause": "prediction", "prediction": ("The organiser enters R2D2 as a name. What happens?", "No → OUTPUT the error → INPUT name again.", "Digits are not allowed in a name.")},
        {"n": 7, "title": "Return an invalid name to the prompt", "goal": "Connect the name error back to INPUT name.", "add_edges": ["e10"], "active": ["s_name_err", "e10"], "reqs": [f"req-{P}-entrants"], "pause": "retry"},
        {"n": 8, "title": "Repeat for three scores", "goal": "Add the score loop attempt <= 3. Yes reads the next score; No stores the completed entrant.", "add_nodes": ["s_score"], "add_edges": ["e11"], "active": ["s_score_loop", "e11"], "reqs": [f"req-{P}-scores"]},
        {"n": 9, "title": "Input and validate each score", "goal": "Add INPUT score and a decision for 0 <= score <= 100. Invalid scores show a message and ask for the same attempt again without counting it.", "add_nodes": ["s_score_dec", "s_score_err", "s_add_score"], "add_edges": ["e12", "e13", "e14"], "active": ["s_score_dec", "e13", "e14"], "reqs": [f"req-{P}-scores"], "pause": "prediction", "prediction": ("A judge enters 101 for score 2. What happens?", "No → OUTPUT the error → INPUT score again for score 2; 101 is not counted.", "Scores must be whole numbers from 0 to 100 inclusive.")},
        {"n": 10, "title": "Return an invalid score to the prompt", "goal": "Connect the score error back to INPUT score.", "add_edges": ["e15"], "active": ["s_score_err", "e15"], "reqs": [f"req-{P}-scores"], "pause": "retry"},
        {"n": 11, "title": "Add the score, update best and advance", "goal": "Add score to total, keep best = max(best, score), add 1 to attempt and return to attempt <= 3.", "add_edges": ["e16"], "active": ["s_add_score", "e16"], "reqs": [f"req-{P}-totals"], "pause": "prediction", "prediction": ("An entrant scores 90, 80 and 70. What are total, best and average?", "Total 240, best 90, average 80.00.", "240 ÷ 3 = 80.00."), "variables": {"score": 90, "total": 90, "best": 90, "attempt": 2}},
        {"n": 12, "title": "Store the completed entrant", "goal": "When attempt > 3, calculate average = total ÷ 3 and save the entrant's name, total, best and average.", "add_nodes": ["s_store"], "add_edges": ["e17"], "active": ["s_score_loop", "e17", "s_store"], "reqs": [f"req-{P}-totals"], "variables": {"total": 240, "best": 90, "average": 80.0}},
        {"n": 13, "title": "Move to the next entrant", "goal": "Add 1 to entrant and follow the arrow back to entrant <= entrants.", "add_edges": ["e18"], "active": ["s_store", "e18"], "reqs": [f"req-{P}-entrants"], "pause": "prediction", "prediction": ("After the last entrant, entrant becomes 3 for a 2-entrant competition. Which exit is taken?", "No → rank the entrants.", "3 is greater than 2, so every entrant has three scores.")},
        {"n": 14, "title": "Rank the entrants with the tie rule", "goal": "Sort by total highest first; if totals tie, higher best score first; if still tied, name A–Z.", "add_nodes": ["s_rank"], "add_edges": ["e19"], "active": ["s_loop", "e19", "s_rank"], "reqs": [f"req-{P}-ranking"], "pause": "prediction", "prediction": ("Ada has total 240 and best 90; Ben has total 240 and best 80. Who ranks first?", "Ada — higher best score breaks the tie.", "If both total and best were equal, Amy would rank before Zara alphabetically.")},
        {"n": 15, "title": "Output the ranked table, winner and count", "goal": "OUTPUT each place with name, total, average and best, then the winner and number ranked, then END.", "add_nodes": ["s_output", "s_end"], "add_edges": ["e20", "e21"], "active": ["s_output", "s_end", "e20", "e21"], "reqs": [f"req-{P}-outputs"], "pause": "output", "outputs": ["1. Ada Lovelace - total 240, average 80.00, best 90", "2. Ben Carter - total 240, average 80.00, best 80", "Winner: Ada Lovelace", "Entrants ranked: 2"]},
    ]
    pseudo = [
        ("s_start", 0, "START", "s_start"), ("s_input_entrants", 0, "INPUT entrants", "s_count"),
        ("s_while_entrants", 0, "WHILE NOT isWholeNumber(entrants) OR entrants < 2 OR entrants > 8", "s_count_dec"),
        ("s_err_entrants", 1, 'OUTPUT "Enter 2 to 8 entrants"', "s_count_err"), ("s_again_entrants", 1, "INPUT entrants", "s_count"), ("s_endwhile_entrants", 0, "ENDWHILE", "s_count_dec"),
        ("s_init_entrant", 0, "SET entrant = 1", "s_loop"), ("s_loop", 0, "WHILE entrant <= entrants DO", "s_loop"),
        ("s_input_name", 1, "INPUT name", "s_name"),
        ("s_while_name", 1, "WHILE name is blank OR name has characters other than letters, spaces, hyphens or apostrophes", "s_name_dec"),
        ("s_err_name", 2, 'OUTPUT "Enter a valid name"', "s_name_err"), ("s_again_name", 2, "INPUT name", "s_name"), ("s_endwhile_name", 1, "ENDWHILE", "s_name_dec"),
        ("s_init_scores", 1, "SET total = 0", "s_score_loop"), ("s_init_best", 1, "SET best = 0", "s_score_loop"), ("s_init_attempt", 1, "SET attempt = 1", "s_score_loop"),
        ("s_score_loop", 1, "WHILE attempt <= 3 DO", "s_score_loop"),
        ("s_input_score", 2, "INPUT score", "s_score"),
        ("s_while_score", 2, "WHILE NOT isWholeNumber(score) OR score < 0 OR score > 100", "s_score_dec"),
        ("s_err_score", 3, 'OUTPUT "Enter a whole number 0 to 100"', "s_score_err"), ("s_again_score", 3, "INPUT score", "s_score"), ("s_endwhile_score", 2, "ENDWHILE", "s_score_dec"),
        ("s_total", 2, "SET total = total + score", "s_add_score"),
        ("s_best", 2, "IF score > best THEN best = score", "s_add_score"),
        ("s_attempt", 2, "SET attempt = attempt + 1", "s_add_score"), ("s_score_loop_end", 1, "ENDWHILE", "s_score_loop"),
        ("s_average", 1, "SET average = total / 3", "s_store"),
        ("s_save", 1, "SAVE entrant(name, total, best, average)", "s_store"),
        ("s_next_entrant", 1, "SET entrant = entrant + 1", "s_store"), ("s_loop_end", 0, "ENDWHILE", "s_loop"),
        ("s_sort", 0, "SORT entrants BY total DESC, best DESC, name A-Z", "s_rank"),
        ("s_output", 0, 'OUTPUT place, name, total, average, best for each entrant; "Winner: " + entrants[1].name; "Entrants ranked: " + entrants.length', "s_output"),
        ("s_end", 0, "END", "s_end"),
    ]
    code = '''def read_int(prompt, low, high):
    """Read a whole number within the inclusive range low..high."""
    while True:
        raw = input(prompt).strip()
        try:
            value = int(raw)
        except ValueError:
            print(f"Invalid response. Enter a whole number from {low} to {high}.")
            continue
        if low <= value <= high:
            return value
        print(f"Invalid response. Enter a whole number from {low} to {high}.")


def read_name(prompt):
    """Read a non-blank name made of letters, spaces, hyphens or apostrophes."""
    while True:
        name = input(prompt).strip()
        if name and all(ch.isalpha() or ch in " -'" for ch in name):
            return name.title()
        print("Invalid name. Use letters, spaces, hyphens or apostrophes only.")


def rank_entrants(entrants):
    """Highest total first; ties use best score, then name A-Z."""
    return sorted(entrants, key=lambda e: (-e["total"], -e["best"], e["name"].lower()))


def main():
    count = read_int("Number of entrants (2-8): ", 2, 8)
    entrants = []
    for number in range(1, count + 1):
        name = read_name(f"Entrant {number} name: ")
        scores = []
        for attempt in range(1, 4):
            scores.append(read_int(f"{name} score {attempt} (0-100): ", 0, 100))
        total = sum(scores)
        entrants.append({
            "name": name,
            "scores": scores,
            "total": total,
            "best": max(scores),
            "average": total / 3,
        })
    ranked = rank_entrants(entrants)
    for place, entrant in enumerate(ranked, 1):
        print(f"{place}. {entrant['name']} - total {entrant['total']}, average {entrant['average']:.2f}, best {entrant['best']}")
    print(f"Winner: {ranked[0]['name']}")
    print(f"Entrants ranked: {len(ranked)}")


if __name__ == "__main__":
    main()
'''
    py_tests = [
        {"name": "Normal: tie on total is broken by the higher best score", "runs": [{"stdin": "2\nAda\n90\n80\n70\nBen\n80\n80\n80\n", "stdout_contains": ["1. Ada - total 240, average 80.00, best 90", "2. Ben - total 240, average 80.00, best 80", "Winner: Ada", "Entrants ranked: 2"]}]},
        {"name": "Normal: full tie on total and best is broken alphabetically A-Z", "runs": [{"stdin": "2\nZara\n70\n80\n90\nAmy\n90\n80\n70\n", "stdout_contains": ["1. Amy - total 240, average 80.00, best 90", "2. Zara - total 240, average 80.00, best 90", "Winner: Amy"]}]},
        {"name": "Abnormal: rejected scores 101, -1 and abc are asked again and not counted", "runs": [{"stdin": "2\nAda\n101\n-1\nabc\n100\n0\n100\nBen\n50\n50\n50\n", "stdout_contains": ["from 0 to 100", "1. Ada - total 200, average 66.67, best 100", "2. Ben - total 150, average 50.00, best 50", "Winner: Ada"]}]},
        {"name": "Abnormal: blank score is asked again; incomplete data is never ranked", "runs": [{"stdin": "2\nAda\n80\n\n90\n70\nBen\n60\n60\n60\n", "stdout_contains": ["from 0 to 100", "1. Ada - total 240, average 80.00, best 90", "2. Ben - total 180, average 60.00, best 60", "Entrants ranked: 2"]}]},
        {"name": "Boundary: scores 0 and 100 accepted; average 299/3 rounds to 99.67", "runs": [{"stdin": "2\nAda\n100\n100\n99\nBen\n0\n0\n0\n", "stdout_contains": ["1. Ada - total 299, average 99.67, best 100", "2. Ben - total 0, average 0.00, best 0"]}]},
        {"name": "Boundary: entrant count 1 and 9 rejected, 8 accepted", "runs": [{"stdin": "1\n9\n8\n" + "".join(f"{n}\n10\n20\n30\n" for n in ["Ava", "Ben", "Cara", "Dan", "Eli", "Fay", "Gus", "Hana"]), "stdout_contains": ["from 2 to 8", "Entrants ranked: 8", "Winner: Ava"]}]},
        {"name": "Abnormal: invalid names 123 and blank are rejected", "runs": [{"stdin": "2\n123\n\nAda\n50\n50\n50\nR2D2\nBen\n60\n60\n60\n", "stdout_contains": ["Invalid name", "1. Ben - total 180, average 60.00, best 60", "2. Ada - total 150, average 50.00, best 50"]}]},
    ]
    py_plan = [
        {"n": 1, "title": "Validate whole numbers in a range", "goal": "read_int() loops until the user enters a whole number from low to high inclusive.", "start": "def read_int", "end": "from {low} to {high}.", "reqs": [f"req-{P}-scores", f"req-{P}-entrants"], "pause": "prediction", "prediction": ("A judge enters 101 for a score. What happens?", "The message prints and the prompt repeats until 0–100 is entered.", "Scores must be whole numbers from 0 to 100 inclusive.")},
        {"n": 2, "title": "Validate names", "goal": "read_name() rejects blank names and anything other than letters, spaces, hyphens or apostrophes, and capitalises valid names.", "start": "def read_name", "end": "Invalid name. Use letters, spaces, hyphens or apostrophes only.", "reqs": [f"req-{P}-entrants"]},
        {"n": 3, "title": "Write the ranking tie rule", "goal": "rank_entrants() sorts by total highest first, then best score highest, then name A–Z.", "start": "def rank_entrants", "end": "return sorted(", "reqs": [f"req-{P}-ranking"], "pause": "prediction", "prediction": ("Ada (total 240, best 90) and Ben (total 240, best 80). Who ranks first and why?", "Ada — totals tie, so the higher best score wins.", "If total and best both tied, the name key sorts A–Z.")},
        {"n": 4, "title": "Read the entrant count and each entrant", "goal": "main() reads 2–8 entrants, then for each entrant reads a valid name and three scores.", "start": "def main", "end": "for attempt in range(1, 4):", "reqs": [f"req-{P}-entrants", f"req-{P}-scores"]},
        {"n": 5, "title": "Read three validated scores per entrant", "goal": "Each score is read with read_int(…, 0, 100), so invalid or blank scores are asked again for the same attempt and never counted.", "start": "scores.append(", "end": 'scores.append(read_int(', "reqs": [f"req-{P}-scores"]},
        {"n": 6, "title": "Calculate total, best and average", "goal": "total = sum of the three scores; best = highest score; average = total ÷ 3.", "start": "total = sum(scores)", "end": '"average": total / 3,', "reqs": [f"req-{P}-totals"], "pause": "prediction", "variables": {"total": 240, "best": 90, "average": 80.0}, "prediction": ("Scores 90, 80 and 70: what are total, best and average?", "240, 90 and 80.00.", "240 ÷ 3 = 80.")},
        {"n": 7, "title": "Rank and print the table", "goal": "Call rank_entrants(), then print each place with name, total, average (2 decimal places) and best.", "start": "ranked = rank_entrants(entrants)", "end": "print(f\"{place}.", "reqs": [f"req-{P}-ranking", f"req-{P}-outputs"], "pause": "output", "outputs": ["1. Ada - total 240, average 80.00, best 90", "2. Ben - total 240, average 80.00, best 80"]},
        {"n": 8, "title": "Print the winner and entrant count", "goal": "Print the winner and the number of ranked entrants, then call main() only when run directly.", "start": 'print(f"Winner:', "end": "main()", "reqs": [f"req-{P}-outputs", f"req-{P}-testing"], "pause": "output", "use_req_page": False, "outputs": ["Winner: Ada", "Entrants ranked: 2"]},
    ]
    testplan_rows = [
        ("normal", "Normal: clear winner with highest total", "Ada 90,80,70; Ben 60,60,60", "1. Ada - total 240, average 80.00, best 90; 2. Ben - total 180, average 60.00, best 60; Winner: Ada"),
        ("normal", "Normal: tie on total is broken by higher best score", "Ada 90,80,70; Ben 80,80,80", "1. Ada - total 240, average 80.00, best 90; 2. Ben - total 240, average 80.00, best 80; Winner: Ada"),
        ("normal", "Normal: full tie is broken alphabetically A-Z", "Zara 70,80,90; Amy 90,80,70", "1. Amy - total 240, average 80.00, best 90; 2. Zara - total 240, average 80.00, best 90; Winner: Amy"),
        ("extreme", "Boundary: scores 0 and 100 are accepted", "Ada 100,100,99; Ben 0,0,0", "1. Ada - total 299, average 99.67, best 100; 2. Ben - total 0, average 0.00, best 0"),
        ("extreme", "Boundary: 2 entrants is the minimum accepted", "Ada 50,50,50; Ben 60,60,60", "Entrants ranked: 2; Winner: Ben; total 180 average 60.00 best 60"),
        ("extreme", "Boundary: 8 entrants is the maximum accepted", "8 entrants each scoring 10,20,30", "Entrants ranked: 8; each total 60, average 20.00, best 30"),
        ("extreme", "Boundary: score 101 and -1 are rejected, then 100 and 0 accepted", "Ada 101, -1, 100, 0, 100", "Prompt repeats naming 0 to 100; 1. Ada - total 200, average 66.67, best 100"),
        ("extreme", "Boundary: entrant count 1 and 9 rejected, then 2 accepted", "1, 9, then 2 entrants", "Prompt repeats naming 2 to 8; Entrants ranked: 2"),
        ("abnormal", "Abnormal: non-numeric and blank scores are rejected", "Ada 80, blank, 90, 70; Ben 60,60,60", "Prompt repeats; 1. Ada - total 240, average 80.00, best 90; 2. Ben - total 180, average 60.00, best 60"),
        ("abnormal", "Abnormal: score abc is rejected and not counted", "Ben abc, 50, 50, 50", "Prompt repeats naming 0 to 100; Ben total 150, average 50.00, best 50"),
        ("abnormal", "Abnormal: invalid names 123 and R2D2 are rejected", "Names 123, Ada, R2D2, Ben", "Invalid name message twice; Ada and Ben ranked"),
        ("abnormal", "Abnormal: blank name is rejected", "Blank name then Ada; Ada 50,50,50; Ben 60,60,60", "Invalid name message; 1. Ben - total 180; 2. Ada - total 150"),
    ]
    testplan_plan = [
        {"n": 1, "title": "Plan normal ranking and both tie cases", "goal": "Start with a clear winner, a tie on total broken by best score, and a full tie broken alphabetically.", "rows": 3, "focus": "purpose", "reqs": [f"req-{P}-ranking", f"req-{P}-outputs"]},
        {"n": 2, "title": "Add score, entrant count and rejected score boundaries", "goal": "Add rows for scores 0 and 100, 2 and 8 entrants, score 101 and -1 rejected, and entrant count 1 and 9 rejected.", "rows": 8, "focus": "data", "reqs": [f"req-{P}-scores", f"req-{P}-entrants"], "pause": "prediction", "prediction": ("Which two scores sit exactly on the valid boundaries?", "0 and 100.", "Scores are whole numbers from 0 to 100 inclusive.")},
        {"n": 3, "title": "Add rejected scores, incomplete data and invalid names", "goal": "Add rows for a blank score, non-numeric score, blank name and a name with digits, showing they are asked again and not counted.", "rows": 12, "focus": "data", "reqs": [f"req-{P}-scores", f"req-{P}-entrants"], "pause": "prediction", "prediction": ("An entrant has entered two scores and the third is blank. What is the specific expected result?", "The prompt repeats until a valid third score is entered; only then is the entrant ranked.", "Incomplete data is never ranked.")},
        {"n": 4, "title": "Keep actual results for real runs only", "goal": "Leave Actual Result blank until you run the program, then copy only observed output and record the retest after any fix.", "rows": 12, "focus": "actual", "reqs": [f"req-{P}-testing"], "pause": "input", "why": "Expected results come from the rules; actual results must be observed from a genuine run."},
    ]
    flow_rubric = [
        {"id": "entrant_validation", "label": "Validates 2–8 entrants and valid names", "groups": [["2.{0,8}8|entrants"], ["name"], ["invalid|error|retry|again|valid"]], "hint": "Validate 2–8 entrants and names, returning errors to the matching input."},
        {"id": "score_validation", "label": "Validates each score 0–100 and asks again without counting invalid scores", "groups": [["score"], ["0.{0,8}100|0.{0,4}100"], ["invalid|error|retry|again"]], "hint": "Check 0 <= score <= 100 and return invalid scores to INPUT score for the same attempt."},
        {"id": "three_scores", "label": "Collects exactly three scores per entrant in a loop", "groups": [["attempt"], ["3"], ["loop|next attempt|attempt = attempt \\+|attempt \\+ 1|while|for"]], "hint": "Loop attempt 1..3 so each entrant has exactly three valid scores."},
        {"id": "totals", "label": "Calculates total, best and average", "groups": [["total"], ["best|max"], ["average"], ["/ 3|÷ 3|divide"]], "hint": "total = sum of scores; best = highest score; average = total / 3."},
        {"id": "ranking", "label": "Applies the tie rule: total desc, best desc, name A–Z", "groups": [["sort[^\\n]*total[^\\n]*best[^\\n]*name|sort[^\\n]*total[^\\n]*name[^\\n]*best"]], "hint": "Sort by total descending, then best descending, then name A–Z."},
        {"id": "outputs", "label": "Outputs the ranked table, winner and entrant count", "groups": [["output|display|print"], ["total|average|best"], ["winner"], ["ranked|place"]], "hint": "Output each place with name, total, average and best, then the winner and entrant count."},
    ]
    pseudo_rubric = [
        {"id": "entrant_validation", "label": "Validates 2–8 entrants and valid names with loops", "groups": [["while|repeat|until"], ["2.{0,8}8"], ["name"], ["invalid|error|enter|again"]], "hint": "Loop while the count is outside 2–8 and while a name is invalid."},
        {"id": "score_validation", "label": "Validates each score 0–100 and re-asks invalid scores", "groups": [["while|repeat|until"], ["score"], ["0.{0,8}100|0.{0,4}100"], ["invalid|error|enter|again"]], "hint": "Loop while a score is not a whole number from 0 to 100."},
        {"id": "three_scores", "label": "Collects three scores per entrant", "groups": [["attempt"], ["3"], ["total"], ["best"]], "hint": "Loop attempt 1..3 and update total and best."},
        {"id": "totals", "label": "Calculates average and saves the entrant", "groups": [["average"], ["/ 3|÷ 3|total / 3"], ["save|store|record"]], "hint": "SET average = total / 3 and SAVE the entrant before moving to the next."},
        {"id": "ranking", "label": "Sorts with the stated tie rule", "groups": [["sort[^\\n]*total[^\\n]*best[^\\n]*name|sort[^\\n]*total[^\\n]*name[^\\n]*best"]], "hint": "SORT BY total DESC, best DESC, name A–Z."},
        {"id": "outputs", "label": "Outputs the ranked table and winner", "groups": [["output|print|display"], ["winner"], ["total"], ["average|best"]], "hint": "Output place, name, total, average, best, winner and entrant count."},
    ]
    test_rubric = [
        {"id": "tie_rule", "label": "Tests a tie on total and the tie rule", "groups": [["tie|equal|240|same total"], ["best|alphabet|a-z|a–z"]], "hint": "Add a tie on total resolved by best score and a full tie resolved alphabetically."},
        {"id": "rejected_score", "label": "Tests a rejected score (101, -1, abc or blank) and that it is not counted", "groups": [["101|-1|abc|blank|invalid|reject"], ["not counted|repeat|asked again|total"]], "hint": "Add a rejected score and show the final total excludes it."},
        {"id": "incomplete_data", "label": "Tests incomplete data handling", "groups": [["blank|missing|incomplete|empty"]], "hint": "Add a blank or missing score and show the program re-asks before ranking."},
        {"id": "boundaries", "label": "Tests score 0/100 and entrant count 2/8 boundaries", "groups": [["\\b0\\b"], ["100"], ["\\b2\\b"], ["\\b8\\b"]], "hint": "Include scores 0 and 100 and entrant counts 2 and 8."},
    ]
    return {
        "id": "u4-practice-sports", "family_id": "u4-sports", "family_title": "Sports competition",
        "title": "Unit 4 · Atlas practice — Sports competition", "subtitle": "Atlas-authored practice booklet · Sports competition · 68 marks · not a Pearson paper",
        "paper_code": "ATLAS-U4-SPORTS", "series": "Atlas practice",
        "brief": "A sports competition has 2–8 entrants. Each entrant gives a valid name and three whole-number scores from 0 to 100. Calculate total, average and best score, rank entrants by total (ties: higher best score, then name A–Z) and print the ranked table, winner and entrant count. Invalid or blank scores are asked again and never counted.",
        "facts": {
            "unit_id": "unit4", "paper_ref": "31771H", "scenario": "sports", "min_entrants": 2, "max_entrants": 8, "scores_per_entrant": 3, "min_score": 0, "max_score": 100,
            "tie_rule": ["higher total", "higher best single score", "name alphabetically A-Z"],
            "worked_examples": [{"input": "Ada 90,80,70; Ben 80,80,80", "working": "Both total 240; Ada best 90 beats Ben best 80", "result": "1. Ada, 2. Ben, Winner Ada"}],
            "inputs": ["number of entrants 2–8", "each entrant's name", "three whole-number scores 0–100 per entrant"],
            "outputs": ["ranked lines: place, name, total, average (2 dp), best", "winner", "number of entrants ranked"],
            "booklet": {
                "heading": "Sports competition results", "brief": "Collect scores for 2–8 entrants, handle invalid or missing scores, rank with a stated tie rule and print the results.",
                "rules": [
                    "Entrants: whole number from 2 to 8 inclusive. Names contain letters, spaces, hyphens or apostrophes and cannot be blank.",
                    "Each entrant has exactly 3 scores. Each score is a whole number from 0 to 100 inclusive.",
                    "Invalid or blank scores show a clear message and are asked again for the same attempt. They are never counted, and an entrant with fewer than three valid scores is never ranked.",
                    "Total = the three scores added. Best = the highest single score. Average = total ÷ 3 shown to 2 decimal places.",
                    "Ranking: higher total first. If totals are equal, higher best single score first. If still equal, name alphabetically A–Z.",
                    "Print each entrant as place, name, total, average and best, then Winner and Entrants ranked.",
                ],
                "examples": [{"prompt": "Ada scores 90, 80, 70; Ben scores 80, 80, 80.", "answer": "Both total 240; Ada's best 90 beats Ben's 80, so Ada is 1st and wins."}, {"prompt": "Zara scores 70, 80, 90; Amy scores 90, 80, 70.", "answer": "Same total 240 and same best 90, so alphabetical order puts Amy 1st."}],
            },
        },
        "requirements": reqs, "flow": {"nodes": nodes, "edges": edges, "viewBox": {"w": 1120, "h": 1370}},
        "flow_plan": plan, "pseudo": pseudo, "pseudo_plan": [
            {"n": 1, "title": "Start and validate 2–8 entrants", "goal": "START, INPUT entrants and loop WHILE the count is not a whole number from 2 to 8.", "first": "s_start", "last": "s_endwhile_entrants", "reqs": [f"req-{P}-entrants"], "pause": "retry", "prediction": ("The organiser enters 9. What happens?", "The loop prints the message and asks for 2–8 entrants again.", "9 is outside the supported range.")},
            {"n": 2, "title": "Loop over each entrant", "goal": "SET entrant = 1 and WHILE entrant <= entrants DO process one entrant.", "first": "s_init_entrant", "last": "s_loop", "reqs": [f"req-{P}-entrants"]},
            {"n": 3, "title": "Input and validate the name", "goal": "INPUT name and loop WHILE the name is blank or contains anything other than letters, spaces, hyphens or apostrophes.", "first": "s_input_name", "last": "s_endwhile_name", "reqs": [f"req-{P}-entrants"], "pause": "prediction", "prediction": ("The organiser enters R2D2. What happens?", "The loop prints the message and asks for the name again.", "Digits are not allowed in a name.")},
            {"n": 4, "title": "Initialise total, best and attempt", "goal": "SET total = 0, best = 0 and attempt = 1 before reading the three scores.", "first": "s_init_scores", "last": "s_init_attempt", "reqs": [f"req-{P}-totals"], "variables": {"total": 0, "best": 0, "attempt": 1}},
            {"n": 5, "title": "Input and validate each score", "goal": "WHILE attempt <= 3: INPUT score and loop while it is not a whole number from 0 to 100, OUTPUT the message and INPUT again.", "first": "s_score_loop", "last": "s_endwhile_score", "reqs": [f"req-{P}-scores"], "pause": "prediction", "prediction": ("A judge enters 101 for score 2. What happens?", "The inner WHILE prints the message and reads score 2 again; 101 is not counted.", "Scores must be 0–100 inclusive.")},
            {"n": 6, "title": "Add the score, update best and advance", "goal": "SET total = total + score; IF score > best THEN best = score; SET attempt = attempt + 1.", "first": "s_total", "last": "s_attempt", "reqs": [f"req-{P}-totals"], "variables": {"score": 90, "total": 90, "best": 90, "attempt": 2}},
            {"n": 7, "title": "Calculate average, save the entrant and advance", "goal": "After three scores: ENDWHILE, SET average = total / 3, SAVE the entrant and SET entrant = entrant + 1.", "first": "s_score_loop_end", "last": "s_next_entrant", "reqs": [f"req-{P}-totals"], "variables": {"total": 240, "best": 90, "average": 80.0}},
            {"n": 8, "title": "Close the entrant loop", "goal": "ENDWHILE returns to entrant <= entrants; when every entrant is stored the loop exits.", "first": "s_loop_end", "last": "s_loop_end", "reqs": [f"req-{P}-entrants"]},
            {"n": 9, "title": "Sort with the tie rule and output the table", "goal": "SORT BY total DESC, best DESC, name A–Z, then OUTPUT place, name, total, average, best, the winner and the entrant count.", "first": "s_sort", "last": "s_output", "reqs": [f"req-{P}-ranking", f"req-{P}-outputs"], "pause": "output", "outputs": ["1. Ada - total 240, average 80.00, best 90", "2. Ben - total 240, average 80.00, best 80", "Winner: Ada", "Entrants ranked: 2"]},
            {"n": 10, "title": "End after the results", "goal": "Finish with END after the ranked table and winner.", "first": "s_end", "last": "s_end", "reqs": [f"req-{P}-outputs"]},
        ],
        "code": code, "py_tests": py_tests, "py_plan": py_plan,
        "static_checks": [
            {"id": "entrants", "label": "Validates 2–8 entrants", "pattern": r"read_int\([^\n]*2,\s*8\)|2.{0,8}8", "min_count": 1, "hint": "Read the entrant count with the range 2 to 8."},
            {"id": "scores", "label": "Validates each score from 0 to 100", "pattern": r"read_int\([^\n]*0,\s*100\)|0.{0,8}100", "min_count": 1, "hint": "Read each score with the inclusive range 0 to 100."},
            {"id": "three_scores", "label": "Collects exactly three scores per entrant", "pattern": r"range\s*\(\s*1\s*,\s*4\s*\)|scores\.append", "min_count": 2, "hint": "Loop three times per entrant and collect each valid score."},
            {"id": "totals", "label": "Calculates total, best and average", "pattern": r"sum\s*\(\s*scores\s*\)|max\s*\(\s*scores\s*\)|total\s*/\s*3", "min_count": 3, "hint": "total = sum(scores); best = max(scores); average = total / 3."},
            {"id": "ranking", "label": "Sorts by total, best and name (tie rule)", "pattern": r"-\s*e\[.total.\]\s*,\s*-\s*e\[.best.\]\s*,\s*e\[.name.\]|sorted\s*\(", "min_count": 1, "hint": "Sort by -total, -best, then name.lower()."},
            {"id": "outputs", "label": "Prints the ranked table, winner and entrant count", "pattern": r"Winner:|Entrants ranked:|average", "min_count": 3, "hint": "Print each place with name, total, average and best, then Winner and Entrants ranked."},
        ],
        "testplan_rows": testplan_rows, "testplan_plan": testplan_plan,
        "testplan_rubric": {"boundary_values": ["0", "100", "2", "8", "101", "-1"], "logic": test_rubric},
        "flow_rubric": {"required_types": ["start", "end", "input", "output", "process", "decision"], "must_cycle": True, "logic": flow_rubric},
        "pseudo_rubric": {"requires_loop": True, "logic": pseudo_rubric},
        "worked_eval": (
            "The program meets the sports competition rules. read_int validates 2–8 entrants and three scores per entrant from 0 to 100 inclusive, so an invalid or "
            "blank score is asked again for the same attempt and never counted. read_name rejects blank names and digits. For example, Ada's scores 90, 80 and 70 give "
            "total 240, average 80.00 and best 90, while Ben's 80, 80 and 80 give the same total but best 80; rank_entrants therefore places Ada first. A full tie on "
            "total and best is resolved alphabetically by the name key, which the Zara/Amy test confirmed. The code is readable and efficient: one small ranking function "
            "uses a tuple sort key, and the program uses snake_case names, UPPER_CASE-style constants for limits, docstrings and comments. One limitation is that only the "
            "top three scores per entrant are supported and there is no check for duplicate entrant names; a future improvement would warn when the same name is entered "
            "twice. During development an early draft sorted only by total, so the Zara/Amy test returned Zara first instead of Amy; the best-score and name keys were added "
            "and both tie tests were rerun."
        ),
        "testplan_comparison": "The worked plan has 12 rows covering clear ranking, both tie cases, score boundaries 0/100, entrant counts 2/8, rejected scores 101/-1, blank scores, non-numeric scores and invalid names. Actual Result must come from real runs.",
        "flow_comparison": "Compare with the reviewed sports chart: validate 2–8 entrants, loop per entrant, validate names, loop three scores with 0–100 validation and re-asking, calculate total/best/average, sort by total/best/name and output the table and winner.",
        "pseudo_comparison": "The worked pseudocode validates entrants, names and scores with loops, collects three scores per entrant, calculates average, sorts by total DESC, best DESC, name A–Z and outputs the ranked table and winner.",
        "trace_script": {
            "variables": {"entrants": 2, "entrant": 1},
            "steps": [
                {"id": "t1", "nodeId": "s_count", "label": "INPUT entrants", "input": {"variable": "entrants", "prompt": "Number of entrants (2-8): ", "kind": "count", "parse": "int"}, "semantic": "input_count"},
                {"id": "t2", "nodeId": "s_name", "label": "INPUT name (entrant 1)", "note": "Entrant 1 name Ada; scores 90, 80, 70", "set": {"name1": "Ada", "total1": 240, "best1": 90, "avg1": "80.00"}, "semantic": "input_entrant"},
                {"id": "t3", "nodeId": "s_name", "label": "INPUT name (entrant 2)", "note": "Entrant 2 name Ben; scores 80, 80, 80", "set": {"name2": "Ben", "total2": 240, "best2": 80, "avg2": "80.00"}, "semantic": "input_entrant"},
                {"id": "t4", "nodeId": "s_rank", "label": "sort by total desc, best desc, name A-Z", "note": "Totals tie at 240; Ada best 90 beats Ben best 80 → Ada 1st", "semantic": "rank"},
                {"id": "t5", "nodeId": "s_output", "label": "OUTPUT ranked entrants", "output": "1. {{name1}} - total {{total1}}, average {{avg1}}, best {{best1}}", "semantic": "output_ranked"},
                {"id": "t6", "nodeId": "s_output", "label": "OUTPUT winner", "output": "Winner: {{name1}}", "semantic": "output_winner"},
                {"id": "t7", "nodeId": "s_end", "label": "END", "semantic": "end", "end": True},
            ],
        },
        "trace_demo": {"inputs": ["2"], "expected": ["1. Ada - total 240, average 80.00, best 90", "Winner: Ada"], "note": "Labelled demonstration: Ada 90/80/70 vs Ben 80/80/80 — tie broken by best score."},
    }


FAMILY_BUILDERS: dict[str, Any] = {
    "u4-parcel": _parcel_spec, "u4-cinema": _cinema_spec, "u4-car-rental": _car_spec,
    "u4-hotel": _hotel_spec, "u4-sports": _sports_spec,
}
