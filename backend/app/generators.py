"""Infinite exam scenario generator for Units 3 & 4.

Builds consistent, self-contained variants of the solar-quotation scenario with new
names, limits, area bands, panel counts, power outputs and prices — plus the paired
flowchart, test-plan and Python lab scenarios, and a clean structured "exam" brief
for the Exam Questions view. Unit 3 project scenarios are generated alongside.
"""
from __future__ import annotations

import json
import random
import sqlite3
from typing import Any


COMPANIES = ["SunHarvest", "BrightRoof Solar", "HelioQuote", "NorthStar Energy", "Solaris Home", "VoltRoof", "Aurora Panels"]
PRODUCTS = ["solar panel systems", "rooftop solar arrays", "home solar kits", "solar roof packages"]

DEFAULT_SOLAR_PARAMS: dict[str, Any] = {
    "company": "TechSolar",
    "product": "roof solar systems",
    "length": {"min": 5, "max": 15},
    "width": {"min": 3, "max": 5},
    "panel_price": 195,
    "inverter_price": 1200,
    "bands": [
        {"min": 15, "max": 21, "panels": 8, "power": 3.0, "install": 2300, "sample": {"length": 5, "width": 4, "area": 20}},
        {"min": 22, "max": 29, "panels": 12, "power": 4.5, "install": 2300, "sample": {"length": 5, "width": 5, "area": 25}},
        {"min": 30, "max": 39, "panels": 16, "power": 6.4, "install": 4200, "sample": {"length": 8, "width": 4, "area": 32}},
        {"min": 40, "max": None, "panels": 20, "power": 8.0, "install": 4200, "sample": {"length": 10, "width": 4, "area": 40}},
    ],
    "no_match": {"length": 7, "width": 3.1, "area": 21.7},
    "source": "Unit 4 solar quotation scenario (June 2026 examiner report)",
}


def fmt_num(value: float | int) -> str:
    v = float(value)
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.2f}".rstrip("0").rstrip(".")


def gbp(value: float | int) -> str:
    v = float(value)
    if abs(v - round(v)) < 1e-9:
        return f"£{int(round(v)):,}"
    return f"£{v:,.2f}"


def band_total(params: dict[str, Any], band: dict[str, Any]) -> int:
    return int(round(params["panel_price"] * band["panels"] + params["inverter_price"] + band["install"]))


def band_label(band: dict[str, Any]) -> str:
    lo = fmt_num(band["min"])
    if band.get("max") is None:
        return f"{lo}+ m²"
    return f"{lo}–{fmt_num(band['max'])} m²"


def power_pattern(power: float | int) -> str:
    """Regex that matches a power value with optional .0 and optional kW suffix."""
    v = float(power)
    if abs(v - round(v)) < 1e-9:
        num = f"{int(round(v))}(?:\\.0)?"
    else:
        escaped = fmt_num(v).replace(".", "\\.")
        num = escaped
    return rf"(?<![\d.]){num}\s*(?:kw|kW|KW)?(?![\d.])"


def _sample_for_range(areas: list[int], lo: int, hi: int | None, lmin: int, lmax: int, wmin: int, wmax: int) -> dict[str, Any] | None:
    for area in areas:
        if area < lo or (hi is not None and area > hi):
            continue
        for l in range(lmin, lmax + 1):
            for w in range(wmin, wmax + 1):
                if l * w == area:
                    return {"length": l, "width": w, "area": area}
    return None


def _find_no_match_dims(bands: list[dict[str, Any]], lmin: int, lmax: int, wmin: int, wmax: int) -> dict[str, Any] | None:
    def matches(area: float) -> bool:
        for b in bands:
            if area >= b["min"] and (b["max"] is None or area <= b["max"]):
                return True
        return False

    best: dict[str, Any] | None = None
    for li in range(lmin * 2, lmax * 2 + 1):
        l = li / 2
        for wi in range(wmin * 4, wmax * 4 + 1):
            w = wi / 4
            area = round(l * w, 2)
            if lmin <= l <= lmax and wmin <= w <= wmax and not matches(area):
                cand = {"length": l, "width": w, "area": area}
                if best is None:
                    best = cand
                # Prefer a gap near the first band boundary
                if bands[0]["max"] is not None and bands[1]["min"] > bands[0]["max"] + 1 and bands[0]["max"] < area < bands[1]["min"]:
                    return cand
    return best


def generate_solar_params(rng: random.Random) -> dict[str, Any]:
    company = rng.choice(COMPANIES)
    product = rng.choice(PRODUCTS)
    lmin = rng.choice([4, 5, 6])
    lmax = lmin + rng.choice([8, 9, 10, 11, 12])
    wmin = rng.choice([2, 3, 4])
    wmax = wmin + rng.choice([2, 3])
    if wmin == 2:
        wmax = 5

    areas = sorted({l * w for l in range(lmin, lmax + 1) for w in range(wmin, wmax + 1)})
    ranges: list[tuple[int, int | None]] | None = None
    for _ in range(200):
        n = len(areas)
        if n < 10:
            break
        i1 = rng.randint(max(1, int(n * 0.20)), max(1, int(n * 0.32)))
        t1 = areas[i1]
        candidates2 = [a for a in areas if a >= t1 + 2]
        if len(candidates2) < 3:
            continue
        i2 = rng.randint(max(0, int(len(candidates2) * 0.25)), max(0, int(len(candidates2) * 0.5)))
        i2 = min(i2, len(candidates2) - 1)
        t2 = candidates2[i2]
        candidates3 = [a for a in areas if a >= t2 + 2 and a + 2 <= areas[-1]]
        if not candidates3:
            continue
        i3 = rng.randint(0, max(0, int(len(candidates3) * 0.65)))
        t3 = candidates3[min(i3, len(candidates3) - 1)]
        cand_ranges: list[tuple[int, int | None]] = [(areas[0], t1), (t1 + 2, t2), (t2 + 2, t3), (t3 + 2, None)]
        if all(_sample_for_range(areas, lo, hi, lmin, lmax, wmin, wmax) for lo, hi in cand_ranges):
            ranges = cand_ranges
            break
    if ranges is None:
        # Deterministic fallback that always works for common limits
        lmin, lmax, wmin, wmax = 5, 15, 3, 5
        areas = sorted({l * w for l in range(lmin, lmax + 1) for w in range(wmin, wmax + 1)})
        ranges = [(15, 21), (23, 30), (32, 42), (44, None)]

    start_panels = rng.choice([6, 8, 10])
    increments = [rng.choice([2, 3, 4]), rng.choice([3, 4, 5]), rng.choice([4, 5])]
    panels_list = [start_panels]
    for inc in increments:
        panels_list.append(panels_list[-1] + inc)
    multipliers = [rng.uniform(0.36, 0.42) for _ in range(4)]
    powers: list[float] = []
    for panels, mult in zip(panels_list, multipliers):
        p = round(panels * mult, 1)
        if powers and p <= powers[-1]:
            p = round(powers[-1] + 0.4, 1)
        powers.append(p)

    panel_price = rng.choice([165, 175, 185, 195, 205, 215])
    inverter_price = rng.choice([1000, 1100, 1200, 1300, 1400])
    low_install = rng.choice([1800, 2000, 2200, 2300])
    high_install = low_install + rng.choice([1500, 1700, 1900, 2000])

    bands: list[dict[str, Any]] = []
    for idx, ((lo, hi), panels, power) in enumerate(zip(ranges, panels_list, powers)):
        sample = _sample_for_range(areas, lo, hi, lmin, lmax, wmin, wmax)
        assert sample is not None
        bands.append({
            "min": lo, "max": hi, "panels": panels, "power": power,
            "install": low_install if idx < 2 else high_install, "sample": sample,
        })
    no_match = _find_no_match_dims(bands, lmin, lmax, wmin, wmax)
    return {
        "company": company, "product": product,
        "length": {"min": lmin, "max": lmax}, "width": {"min": wmin, "max": wmax},
        "panel_price": panel_price, "inverter_price": inverter_price,
        "bands": bands, "no_match": no_match, "source": "Atlas generated exam scenario",
    }


def public_bands(params: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for b in params["bands"]:
        out.append({
            "label": band_label(b), "min": b["min"], "max": b["max"], "panels": b["panels"],
            "power": b["power"], "install": b["install"], "total": band_total(params, b),
            "example": f"{fmt_num(b['sample']['length'])} m × {fmt_num(b['sample']['width'])} m = {fmt_num(b['sample']['area'])} m²",
            "sample": b["sample"],
        })
    return out


def _bands_sentence(params: dict[str, Any]) -> str:
    parts = []
    for b in public_bands(params):
        parts.append(f"{b['label']} → {b['panels']} panels, {fmt_num(b['power'])} kW, {gbp(b['install'])} install")
    return "; ".join(parts) + "."


def _flow_brief(params: dict[str, Any]) -> str:
    l, w = params["length"], params["width"]
    return (
        f"{params['company']} quotes customers for {params['product']}. Ask for customer name and address, then roof length "
        f"({fmt_num(l['min'])}–{fmt_num(l['max'])} m inclusive) and roof width ({fmt_num(w['min'])}–{fmt_num(w['max'])} m inclusive). "
        f"Reject invalid values and loop back to ask again. Calculate roof area = length × width and pick the band: {_bands_sentence(params)} "
        f"Quote = {gbp(params['panel_price'])} per panel + {gbp(params['inverter_price'])} inverter + installation fee. "
        f"Output the customer details, panels, max power, total and cost breakdown. If no band matches, output 'No matching band'."
    )


def _testplan_brief(params: dict[str, Any]) -> str:
    return (
        f"Build a thorough test plan for the {params['company']} quotation program. Cover normal, abnormal and extreme data. "
        f"Every band must be checked (including panels, max power and final total), alongside roof length/width validation, bad data types and boundary values."
    )


def _flow_exam(params: dict[str, Any], testplan: bool = False) -> dict[str, Any]:
    l, w = params["length"], params["width"]
    facts = [
        "**Customers:** ask for customer name and address (presence checks recommended).",
        f"**Roof length:** {fmt_num(l['min'])}–{fmt_num(l['max'])} m inclusive — reject non-numeric or out-of-range values and loop back to ask again.",
        f"**Roof width:** {fmt_num(w['min'])}–{fmt_num(w['max'])} m inclusive — same validation loop.",
        "**Area:** roof length × roof width.",
        f"**Quote formula:** {gbp(params['panel_price'])} per panel + {gbp(params['inverter_price'])} inverter + installation fee.",
        "**No matching band:** output `No matching band` and reach END.",
    ]
    tasks = [
        {"label": "Activity 1 · Flowchart", "marks": 10, "prompt": "Design a BCS flowchart for the scenario. Every decision needs labelled Yes/No exits; invalid entries must loop back to the matching input."},
        {"label": "Activity 2 · Pseudocode", "marks": 10, "prompt": "Write language-agnostic pseudocode with consistent names, clear hierarchy and every calculation shown."},
    ]
    if testplan:
        tasks = [
            {"label": "Activity 3 · Test plan", "marks": 6, "prompt": "Produce a thorough test plan covering normal, abnormal and extreme data, every band, both validation ranges, bad data types and boundary values."},
            {"label": "Activity 4 · Testing evidence", "marks": 6, "prompt": "Show an iterative testing record: a real failure, the change made, why it works and evidence from the retest."},
        ]
    return {
        "title": f"{params['company']} — {params['product']}",
        "context": f"{params['company']} sells and installs {params['product']} for homeowners. You are building the quotation tool that produces a fixed quote from roof measurements.",
        "key_facts": facts,
        "bands": public_bands(params),
        "tasks": tasks,
        "mark_scheme": [
            "**Band 3:** all BCS symbols accurate; complete, efficient links; full input validation with retry loops; clear handling of unexpected values.",
            "**All inputs, processes and outputs:** customer details, length/width validation, area, every band's panels/power/fee, price formula and final quote.",
            "**Test data:** normal tests for every band with exact totals, abnormal length/width and bad-type tests, extreme boundary values.",
            "**Examiner traps:** unlabelled or reversed Yes/No exits, dead ends after errors, and cramming everything onto one page.",
        ],
    }


def make_flow_scenario(params: dict[str, Any], scenario_id: str, *, generated: bool = True, difficulty: str = "Generated exam scenario", title: str | None = None) -> dict[str, Any]:
    return {
        "id": scenario_id,
        "title": title or f"{params['company']} — full flowchart",
        "unit_id": "unit4",
        "difficulty": difficulty,
        "minutes": 25,
        "priority": False,
        "generated": generated,
        "source": params.get("source", "Atlas generated exam scenario"),
        "brief": _flow_brief(params),
        "params": params,
        "prices": {"panel": params["panel_price"], "inverter": params["inverter_price"]},
        "bands": [
            {"range": b["label"], "panels": b["panels"], "power": b["power"], "install": b["install"], "total": b["total"]}
            for b in public_bands(params)
        ],
        "checklist": [
            "Start and End symbols",
            "Input name & address",
            f"Input length & width ({fmt_num(params['length']['min'])}–{fmt_num(params['length']['max'])} m; {fmt_num(params['width']['min'])}–{fmt_num(params['width']['max'])} m)",
            f"Validate length {fmt_num(params['length']['min'])}–{fmt_num(params['length']['max'])} with retry loop",
            f"Validate width {fmt_num(params['width']['min'])}–{fmt_num(params['width']['max'])} with retry loop",
            "Calculate area = length × width",
            f"Choose one of the four bands ({'/'.join(str(b['panels']) for b in params['bands'])} panels)",
            f"Calculate price = {fmt_num(params['panel_price'])} × panels + {fmt_num(params['inverter_price'])} + installation fee",
            "Output the quote",
            "No-match path or error handling",
        ],
        "starter_nodes": [{"id": "n1", "type": "start", "label": "START", "x": 420, "y": 40}],
        "starter_edges": [],
        "exam": _flow_exam(params, testplan=False),
    }


def make_testplan_scenario(params: dict[str, Any], scenario_id: str, *, generated: bool = True, title: str | None = None) -> dict[str, Any]:
    return {
        "id": scenario_id,
        "title": title or f"{params['company']} — full test plan",
        "unit_id": "unit4",
        "difficulty": "Generated exam scenario" if generated else "Exam scenario",
        "minutes": 25,
        "generated": generated,
        "source": params.get("source", "Atlas generated exam scenario"),
        "brief": _testplan_brief(params),
        "params": params,
        "prices": {"panel": params["panel_price"], "inverter": params["inverter_price"]},
        "bands": public_bands(params),
        "starter_rows": [{"id": "r1", "type": "normal", "purpose": "", "data": "", "expected": "", "actual": "", "comments": ""}],
        "checklist": [
            "At least 8 tests with normal, abnormal and extreme rows",
            f"Each band ({'/'.join(str(b['panels']) for b in params['bands'])} panels) tested with accurate total",
            "Max power and panel count included in expected results",
            f"Length validation below {fmt_num(params['length']['min'])} and above {fmt_num(params['length']['max'])}",
            f"Width validation below {fmt_num(params['width']['min'])} and above {fmt_num(params['width']['max'])}",
            "Non-numeric input (e.g. abc) handled",
            "Boundary values on all four limits tested",
            "Expected results are specific, not 'error' or 'works'",
        ],
        "exam": _flow_exam(params, testplan=True),
    }


def _python_brief(params: dict[str, Any]) -> str:
    return (
        f"{params['company']} needs a quotation calculator. Read roof length and roof width as numbers (assume they are valid). "
        f"Calculate area = length × width and choose ONE band: {_bands_sentence(params)} "
        f"Price = {fmt_num(params['panel_price'])} × panels + {fmt_num(params['inverter_price'])} + installation fee. "
        f"Print exactly (values change per band):\nPanels: {params['bands'][1]['panels']}\nMax power: {fmt_num(params['bands'][1]['power'])}kW\nQuote: £{band_total(params, params['bands'][1])}\n"
        f"If no band matches, print `No matching band.`"
    )


def make_python_scenario(params: dict[str, Any], scenario_id: str) -> dict[str, Any]:
    pp, ip = params["panel_price"], params["inverter_price"]
    bands = params["bands"]
    samples = [b["sample"] for b in bands]
    tests: list[dict[str, Any]] = []
    for idx, (b, sample) in enumerate(zip(bands, samples)):
        total = band_total(params, b)
        tests.append({
            "name": f"{fmt_num(sample['length'])}×{fmt_num(sample['width'])} = {fmt_num(sample['area'])} m² → {b['panels']} panels, {fmt_num(b['power'])} kW, {gbp(total)}",
            "runs": [{
                "stdin": f"{fmt_num(sample['length'])}\n{fmt_num(sample['width'])}\n",
                "stdout_regex": [
                    rf"Panels\s*:\s*{b['panels']}\b",
                    rf"Max power\s*:\s*{power_pattern(b['power'])}",
                    rf"Quote\s*:\s*£?\s*{total:,}".replace(",", ",?") + r"\b",
                ],
            }],
        })
    no_match = params.get("no_match")
    if no_match:
        tests.append({
            "name": f"{fmt_num(no_match['length'])}×{fmt_num(no_match['width'])} = {fmt_num(no_match['area'])} m² → no matching band",
            "runs": [{"stdin": f"{fmt_num(no_match['length'])}\n{fmt_num(no_match['width'])}\n", "stdout_contains": ["No matching band"]}],
        })
    sample = samples[1]
    example_out = f"Panels: {bands[1]['panels']}\nMax power: {fmt_num(bands[1]['power'])}kW\nQuote: £{band_total(params, bands[1])}"
    exam = {
        "title": f"{params['company']} — quote calculator",
        "context": f"Write a Python program for {params['company']} that turns roof length and width into a single fixed quote. The examiner runs and reads your code.",
        "key_facts": [
            "**Assume valid numbers** for length and width in this lab (validation is tested separately).",
            f"**Bands:** {_bands_sentence(params)}",
            f"**Price formula:** {fmt_num(pp)} × panels + {fmt_num(ip)} inverter + installation fee.",
            "**Output format:** `Panels: …`, `Max power: …kW`, `Quote: £…` on separate lines. One band only — no duplicate quotes.",
        ],
        "bands": public_bands(params),
        "tasks": [{"label": "Activity 4 · Program", "marks": 24, "prompt": "Write the quotation program. Use one if/elif chain, correct constants and exact formatted output."}],
        "mark_scheme": [
            "**High band:** accurate syntax, clear names, constants at the top, informative comments, one band chosen with `if/elif`, exact totals.",
            "**Common error:** separate `if` statements can print two quotes; overlapping bands break the total.",
            "**Full exam extension:** wrap inputs in validation loops with `try/except ValueError`, output a full breakdown and append quotes to `quotation.txt`.",
        ],
    }
    return {
        "id": scenario_id,
        "title": f"{params['company']} — roof area → panels, power & price",
        "unit_id": "unit4",
        "level": "Generated · Core",
        "minutes": 20,
        "generated": True,
        "concepts": ["if / elif / else", "arithmetic", "formatting"],
        "description": "Generated variant: choose exactly one band and calculate the quote with fresh limits and prices.",
        "brief": _python_brief(params),
        "params": params,
        "requirements": [
            "Use one if / elif / else chain — never two separate ifs that could both print a quote.",
            f"Use panel price {pp}, inverter price {ip} and the correct installation fee ({params['bands'][0]['install']} or {params['bands'][2]['install']}).",
            "Print the three output lines in the format shown (the £ sign is optional).",
            "Print `No matching band.` if no band applies.",
        ],
        "examples": [{"input": f"{fmt_num(sample['length'])}\n{fmt_num(sample['width'])}", "output": example_out}],
        "starter": "length = float(input(\"Roof length: \"))\nwidth = float(input(\"Roof width: \"))\narea = length * width\n\n# Choose ONE band and calculate the quote\n",
        "tests": tests + [{
            "name": "Only one quote line is printed (no duplicate)",
            "runs": [{"stdin": f"{fmt_num(sample['length'])}\n{fmt_num(sample['width'])}\n", "stdout_count": {"pattern": "Quote\\s*:", "max": 1}}],
        }],
        "static_checks": [
            {"id": "elif", "label": "Uses elif to pick one band", "pattern": "\\belif\\b", "hint": "Chain your bands with if / elif / else so only one can run."},
            {"id": "constants", "label": f"Uses the scenario prices ({pp}, {ip}, {params['bands'][2]['install']})", "pattern": str(params["bands"][2]["install"]), "hint": "Use the scenario prices from the brief."},
            {"id": "no_double_if", "label": "No second top-level if chain for bands", "pattern": "", "custom": "single_chain", "hint": "Use one if/elif chain; separate `if area...` blocks can print two quotes."},
        ],
        "exam": exam,
    }


def _add_months(date_str: str, days: int) -> str:
    from datetime import date, timedelta
    start = date.fromisoformat(date_str)
    end = start + timedelta(days=days)
    return end.strftime("%d %B %Y").lstrip("0")


def generate_unit3_scenario(rng: random.Random) -> dict[str, Any]:
    orgs = ["Northbridge NHS Trust", "Kestrel Retail Group", "Harbour City Council", "Marlow Logistics", "Brightline College", "Alder & Co. Accountants"]
    systems = ["patient booking system", "stock ordering platform", "resident parking portal", "warehouse tracking system", "student records dashboard", "invoice approval system"]
    org = rng.choice(orgs)
    system = rng.choice(systems)
    budget = rng.choice([24000, 28000, 32000, 36000, 42000, 48000])
    start = rng.choice(["2027-02-01", "2027-02-08", "2027-02-15", "2027-03-01"])
    go_live = _add_months(start, rng.choice([56, 63, 70, 77]))
    users = rng.choice([18, 24, 30, 45, 60])
    team_dev = rng.choice(["senior developer", "database administrator", "lead tester", "business analyst"])
    absence_days = rng.choice([2, 3, 4])
    issue2 = rng.choice([
        "the supplier delivered 5 laptops three days late, so testing slipped by two days",
        "a key stakeholder requested an extra reporting dashboard after sign-off, so two low-priority features were moved out of scope",
        "the training room was double-booked, so two face-to-face sessions were replaced with four short online sessions",
    ])
    facts = [
        f"**Client:** {org} — replacing its legacy {system}.",
        f"**Budget:** {gbp(budget)}. **Go-live:** {go_live}. **Users:** {users} staff.",
        f"**Team:** project manager, two developers, a tester and a {team_dev}.",
        f"**Issue in Part B:** the {team_dev} was absent for {absence_days} days during the build phase.",
        f"**Also in Part B:** {issue2}.",
        f"**Success criteria:** go live by {go_live} within {gbp(budget)}; at least 95% of {users} staff trained; no critical defects at handover.",
    ]
    tasks = [
        {"label": "Activity 1 · PID", "marks": 22, "prompt": "Complete the Project Initiation Document: business case, SMART objectives, scope, deliverables, constraints/assumptions with justification, risks with matrix and contingency, stakeholders and communication plan."},
        {"label": "Activity 2 · Gantt, resources & costs", "marks": 14, "prompt": "Produce a lifecycle-ordered Gantt chart with resources allocated to every task, milestones, a resource list and an itemised cost plan that totals within budget."},
        {"label": "Activity 3 · Checkpoint report", "marks": 8, "prompt": "Report progress against the plan, the real Part B issues with impact/action/owner/date/status, quality review, lifecycle review and transferable lessons learned."},
        {"label": "Activity 4 · Sponsor email", "marks": 22, "prompt": "Email the sponsor evaluating success criteria with evidence, performance and quality, lifecycle links, lessons and forward-looking recommendations."},
    ]
    mark_scheme = [
        "**Scenario-specific, never generic:** use the client's real dates, budget, users, team roles and the exact Part B issues.",
        "**SMART objectives:** 4–6 objectives with measurable targets and dates mapped across the lifecycle.",
        "**Gantt + costs:** 8+ logical tasks, testing before go-live, resources on every task, all cost categories and a checked total.",
        "**Lessons learned ≠ evaluation:** explain cause → impact → what you will do differently on future projects.",
    ]
    context = f"{org} has approved a project to replace its {system} for {users} staff."
    return {"org": org, "system": system, "budget": budget, "start": start, "go_live": go_live, "users": users, "team_dev": team_dev, "absence_days": absence_days, "issue2": issue2, "context": context, "key_facts": facts, "tasks": tasks, "mark_scheme": mark_scheme}


def _persist(conn: sqlite3.Connection, kind: str, item: dict[str, Any]) -> None:
    row = conn.execute("SELECT COALESCE(MAX(sort), 0) AS m FROM content_items WHERE kind=?", (kind,)).fetchone()
    sort = int(row["m"] or 0) + 1
    conn.execute("INSERT OR REPLACE INTO content_items(kind, id, sort, data) VALUES(?,?,?,?)", (kind, item["id"], sort, json.dumps(item, ensure_ascii=False)))
    # Keep generated items bounded so lists stay tidy
    gen_rows = conn.execute("SELECT id FROM content_items WHERE kind=? AND id LIKE 'gen-%' ORDER BY sort DESC", (kind,)).fetchall()
    for old in gen_rows[30:]:
        conn.execute("DELETE FROM content_items WHERE kind=? AND id=?", (kind, old["id"]))


def generate_bundle(
    conn: sqlite3.Connection,
    seed: int | None = None,
    template: str | None = None,
    tool: str = "exam",
    papers: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Generate a varied Unit 4 past-paper scenario/bundle.

    The original solar-only generator now lives in the solar template of the
    past-paper bank, alongside 14 other Unit 4 scenarios and any newly uploaded
    past papers discovered from the Library.
    """
    from .past_papers import generate_varied_bundle

    return generate_varied_bundle(conn, tool=tool, seed=seed, template=template, papers=papers)
