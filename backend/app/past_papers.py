"""Unit 4 past-paper scenario bank + varied exam generator.

Every generator used to produce the same solar-quotation scenario with fresh
numbers.  This module keeps that solar variant, adds curated variants of the
real Unit 4 past-paper scenarios (currency, pizza, property, lawn, parcels...),
and discovers newly uploaded past papers from the Library on every call so a
new ZIP becomes available without a code change.

Templates are plain dictionaries so generated scenarios can be persisted in
``content_items`` like the original solar scenarios.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import sqlite3
import time
import uuid
from typing import Any, Callable

from .db import get_setting, now_iso, set_setting
from .exam_papers import PAPER_SOURCE_META, attach_paper_documents, extract_paper_meta


# ---------------------------------------------------------------------------
# Small builders shared by the past-paper templates
# ---------------------------------------------------------------------------

def _task(
    number: int,
    label: str,
    marks: int,
    prompt: str,
) -> dict[str, Any]:
    return {"label": f"Activity {number} · {label}", "marks": marks, "prompt": prompt}


def _tasks(subject: str, *, flow_extra: str = "", test_extra: str = "", code_extra: str = "") -> list[dict[str, Any]]:
    return [
        _task(1, "Flowchart", 10, f"Design a BCS flowchart for the {subject}. Use accurate symbols, label every decision Yes/No, loop invalid input back to the matching input, and connect every path to END. {flow_extra}".strip()),
        _task(2, "Pseudocode", 10, f"Write language-agnostic pseudocode for the {subject}. Keep names consistent, show the hierarchy and include every calculation and validation check."),
        _task(3, "Test plan", 6, f"Plan normal, abnormal and extreme tests for the {subject}. Give exact test data and specific expected results (not just 'error' or 'works'). {test_extra}".strip()),
        _task(4, "Program", 30, f"Implement the {subject} in Python 3 (or a C-family language). Handle invalid data types and out-of-range values without crashing, and format all output clearly. {code_extra}".strip()),
        _task(5, "Evaluation", 12, "Evaluate how well the completed program meets the scenario requirements, the quality and robustness of the code, the coding conventions used and the changes made while developing it. Make supported judgements with evidence."),
    ]


def _mark_scheme(*specific: str) -> list[str]:
    return [
        *specific,
        "**Activity 5:** supported judgements about requirements, robustness, quality, conventions and development changes — not a step-by-step diary.",
        "**Examiner traps:** reversed or missing Yes/No labels, dead ends after errors, hard-coded test values instead of calculations, and vague expected results.",
    ]


def _fc(cid: str, label: str, hint: str, patterns: list[str], scope: str = "all", weight: float = 1.0) -> dict[str, Any]:
    return {"id": cid, "label": label, "hint": hint, "patterns": patterns, "scope": scope, "weight": weight}


def _pc(cid: str, label: str, pattern: str, hint: str, weight: float = 1.0) -> dict[str, Any]:
    return {"id": cid, "label": label, "pattern": pattern, "hint": hint, "weight": weight}


def _plan(rubric_cases: list[dict[str, Any]], checklist: list[str], boundaries: list[str] | None = None) -> dict[str, Any]:
    return {
        "checklist": checklist,
        "rubric": {
            "cases": rubric_cases,
            "boundaries": boundaries or [],
        },
    }


def _flow(title: str, brief: str, checklist: list[str], rubric: list[dict[str, Any]]) -> dict[str, Any]:
    return {"title": title, "brief": brief, "checklist": checklist, "rubric": rubric}


def _python(
    *,
    title: str,
    description: str,
    brief: str,
    requirements: list[str],
    examples: list[dict[str, str]],
    starter: str,
    tests: list[dict[str, Any]],
    static_checks: list[dict[str, Any]],
    concepts: list[str],
    facts: list[str],
    marks: int = 30,
) -> dict[str, Any]:
    return {
        "title": title,
        "description": description,
        "brief": brief,
        "requirements": requirements,
        "examples": examples,
        "starter": starter,
        "tests": tests,
        "static_checks": static_checks,
        "concepts": concepts,
        "facts": facts,
        "marks": marks,
    }


def _line_test(name: str, stdin: str, *contains: str, regex: list[str] | None = None, files: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    run: dict[str, Any] = {"stdin": stdin, "stdout_contains": list(contains)}
    if regex:
        run["stdout_regex"] = list(regex)
    test: dict[str, Any] = {"name": name, "runs": [run]}
    if files:
        test["files"] = files
    return test


# ---------------------------------------------------------------------------
# Past-paper templates (matching, context, rubrics & Python practice)
# ---------------------------------------------------------------------------

def _tpl_currency() -> dict[str, Any]:
    context = (
        "A local travel agent converts pounds sterling (GBP) into one of five currencies for customers. "
        "Staff enter the GBP amount, choose the currency and say whether the customer is a member of staff. "
        "The program works out the converted amount, a tiered transaction fee, any staff discount and the total cost in GBP."
    )
    facts = [
        "**Exchange rates (1 GBP =):** USD $1.40 · EUR €1.14 · BRL R$4.77 · JPY ¥151.05 · TRY ₺5.68.",
        "**Limit:** maximum £2,500 per transaction — reject amounts outside 0–2500.",
        "**Transaction fee:** up to £300 → 3.5% · over £300 → 3% · over £750 → 2.5% · over £1,000 → 2% · over £2,000 → 1.5%.",
        "**Staff discount:** 5% off the total cost (amount converted + fee) when the customer is a member of staff.",
        "**Output:** the foreign currency amount, transaction fee, discount amount and total cost in GBP — all currency values to 2 decimal places.",
    ]
    flow = _flow(
        "Currency exchange — flowchart",
        "Design the flowchart for the travel agent currency converter. Validate the GBP amount (0–2500), allow the five currencies, apply the correct fee tier and 5% staff discount, then output the converted amount, fee, discount and total cost.",
        [
            "Start and End symbols",
            "Input GBP amount, currency and staff status",
            "Validate amount is a number between 0 and 2500 with retry loop",
            "Choose the correct exchange rate (USD/EUR/BRL/JPY/TRY)",
            "Calculate converted amount = GBP × rate",
            "Select the fee tier (3.5%, 3%, 2.5%, 2%, 1.5%)",
            "Apply 5% discount when staff = yes",
            "Output foreign amount, fee, discount and total cost",
        ],
        [
            _fc("amount", "INPUT the GBP amount", "Add an Input shape such as 'INPUT GBP amount'.", [r"\b(amount|gbp|pounds?)\b"], "io"),
            _fc("currency", "INPUT / select the currency", "Add an input or process for USD, EUR, BRL, JPY or TRY.", [r"\b(usd|eur|brl|jpy|try|dollar|euro|yen|lira|currency)\b"], "all"),
            _fc("limit", "Validate the maximum £2,500 limit", "Add a decision rejecting amounts over 2500 (and non-positive values).", [r"2,?500", r"(max|limit|≤|<=|>|valid|between|0)"], "decision"),
            _fc("rate", "Choose the exchange rate", "Include a decision or process that selects the rate for the chosen currency.", [r"(rate|exchange|1\.40|1\.14|4\.77|151\.05|5\.68)"], "all"),
            _fc("convert", "Calculate the converted currency amount", "Add a process: converted = GBP amount × exchange rate.", [r"(convert|receiv|amount\s*[×*x]|rate\s*[×*x]|gbp\s*[×*x])"], "process"),
            _fc("fee", "Select the tiered transaction fee", "Show the fee tiers: 3.5%, 3%, 2.5%, 2% and 1.5%.", [r"(3\.5|0\.035)", r"(2\.5|0\.025|1\.5|0\.015|fee)"], "all"),
            _fc("discount", "Apply the 5% staff discount", "Add a decision for staff membership and deduct 5% discount.", [r"(staff|member)", r"(5\s*%|0\.05|discount)"], "all"),
            _fc("total", "Output converted amount, fee, discount and total", "Add output shapes for the converted amount, fee, discount and total cost.", [r"(output|display|print)", r"(total|cost|fee|discount|convert)"], "io"),
        ],
    )
    plan = _plan(
        [
            _pc("normal_usd", "Normal: USD conversion using 1.40", r"usd|dollar|\$", "Add a normal USD test showing the converted amount at 1.40."),
            _pc("normal_other", "Normal: EUR/BRL/JPY/TRY rates tested", r"eur|euro|brl|real|jpy|yen|try|lira", "Add normal tests for the other currencies (€1.14, R$4.77, ¥151.05, ₺5.68)."),
            _pc("fee_tiers", "Normal/extreme: fee tiers and thresholds", r"(300.*3\.5|3\.5.*300|300\s*gbp|£300)", "Test the fee tier boundaries: £300 (3.5%), £750 (3%/2.5%), £1000 (2%) and £2000 (1.5%)."),
            _pc("staff", "Normal: 5% staff discount applied", r"staff|discount|member", "Add a test for a staff member receiving 5% off the total cost."),
            _pc("limit", "Abnormal: amount over £2,500 rejected", r"2,?500|2500|limit|maximum|over|above", "Test an amount above the £2,500 limit and expect an error/re-prompt."),
            _pc("bad_type", "Abnormal: non-numeric GBP amount", r"\babc\b|non[- ]?numeric|not a number|text|letters", "Test non-numeric input such as 'abc' and expect a number/re-prompt message."),
        ],
        [
            "8+ tests with normal, abnormal and extreme types",
            "Each currency rate (USD, EUR, BRL, JPY, TRY) covered",
            "All fee tiers and thresholds (300, 750, 1000, 2000, 2500)",
            "5% staff discount tested",
            "Amount over £2,500 and non-numeric input rejected",
            "Expected results show exact converted amounts and totals to 2 dp",
        ],
        ["2500", "2000", "1000", "750", "300"],
    )
    py = _python(
        title="Currency exchange calculator",
        description="Convert GBP to a chosen currency, apply the tiered fee and a 5% staff discount.",
        brief=(
            "Write a Python program for the travel agent. Read the GBP amount, a currency code "
            "(USD, EUR, BRL, JPY or TRY) and whether the customer is staff (yes/no).\n"
            "Rates: USD 1.40, EUR 1.14, BRL 4.77, JPY 151.05, TRY 5.68. Maximum amount 2500.\n"
            "Fee: up to 300 → 3.5%; over 300 → 3%; over 750 → 2.5%; over 1000 → 2%; over 2000 → 1.5%.\n"
            "Staff get 5% off the total cost (amount + fee). Reject amounts outside 0–2500 or unknown currency "
            "with a clear error message.\n"
            "Print exactly these labels (2 decimal places):\nConverted: <amount>\nFee: £<fee>\nDiscount: £<discount>\nTotal: £<total>"
        ),
        requirements=[
            "Validate the GBP amount (0–2500) and currency code (USD/EUR/BRL/JPY/TRY).",
            "Store the five exchange rates in a dictionary or a clean if/elif chain.",
            "Calculate the fee using the correct tier (3.5%, 3%, 2.5%, 2%, 1.5%).",
            "Apply 5% discount to amount + fee only when the customer is staff.",
            "Print the four labelled outputs to two decimal places.",
        ],
        examples=[{"input": "2000\nUSD\nno", "output": "Converted: 2800.00\nFee: £40.00\nDiscount: £0.00\nTotal: £2040.00"}],
        starter=(
            "amount = float(input(\"GBP amount: \"))\ncurrency = input(\"Currency (USD/EUR/BRL/JPY/TRY): \").strip().upper()\n"
            "staff = input(\"Staff member? (yes/no): \").strip().lower()\n\n"
            "# Convert, calculate the fee, apply any staff discount and print the four lines.\n"
        ),
        tests=[
            _line_test("2000 GBP to USD, no discount", "2000\nUSD\nno\n", "Converted: 2800.00", "Fee: £40.00", "Discount: £0.00", "Total: £2040.00"),
            _line_test("2000 GBP to USD with staff discount", "2000\nUSD\nyes\n", "Converted: 2800.00", "Fee: £40.00", "Discount: £102.00", "Total: £1938.00"),
            _line_test("Fee boundary £300 to EUR", "300\nEUR\nno\n", "Converted: 342.00", "Fee: £10.50", "Total: £310.50"),
            _line_test("JPY at the £1000 fee boundary (2.5%)", "1000\nJPY\nno\n", "Converted: 151050.00", "Fee: £25.00", "Total: £1025.00"),
            _line_test("Amount over 2500 rejected", "3000\nUSD\nno\n", "2500"),
        ],
        static_checks=[
            {"id": "rates", "label": "Uses the five exchange rates", "pattern": r"1\.40|1\.14|4\.77|151\.05|5\.68", "min_count": 4, "hint": "Keep all five rates (1.40, 1.14, 4.77, 151.05, 5.68) in a dictionary."},
            {"id": "fee_tiers", "label": "Includes the fee tiers", "pattern": r"3\.5|0\.035|0\.03|2\.5|0\.025|1\.5|0\.015", "min_count": 3, "hint": "Apply 3.5%, 3%, 2.5%, 2% and 1.5% for the amount bands."},
            {"id": "discount", "label": "Handles the staff discount", "pattern": r"discount|staff", "min_count": 2, "hint": "Check staff == 'yes' and deduct 5% of amount + fee."},
            {"id": "outputs", "label": "Prints the four labelled outputs", "pattern": r"Converted:|Fee:|Discount:|Total:", "min_count": 4, "hint": "Print Converted, Fee, Discount and Total labels."},
        ],
        concepts=["if / elif", "dictionaries", "arithmetic", "f-strings"],
        facts=facts,
    )
    return {
        "key": "currency-exchange",
        "topic": "Currency Exchange",
        "series": "January 2019",
        "source": "Unit 4 January 2019 past paper · travel agent currency conversion",
        "exam_title": "Currency Exchange — travel money calculator",
        "context": context,
        "key_facts": facts,
        "tasks": _tasks("currency exchange calculator", code_extra="Use a dictionary for rates and validate the input."),
        "mark_scheme": _mark_scheme(
            "**Currency accuracy:** converted amount = GBP × rate, formatted to 2 decimal places; all five rates correct.",
            "**Fees:** select exactly one tier using the > boundaries; discount applies only to staff and is 5% of amount + fee.",
            "**Validation:** amounts over £2,500, negative values, non-numeric text and unknown currency codes are rejected cleanly.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": py,
    }


def _tpl_pizza() -> dict[str, Any]:
    context = (
        "The owner of a local pizza restaurant wants a program for staff to calculate takeaway orders. "
        "An order can mix pizza sizes, optional extra toppings, delivery and a discount on larger orders."
    )
    facts = [
        "**Pizza sizes & base prices:** Small £3.25 · Medium £5.50 · Large £7.15.",
        "**Extra toppings:** 1 topping £0.75 · 2 toppings £1.35 · 3 toppings £2.00 · 4 or more £2.50.",
        "**Quantity limits:** minimum 1 pizza, maximum 6 pizzas per order.",
        "**Discount:** 10% off the pizzas when the order is over £20 before delivery.",
        "**Delivery:** £2.50 if requested. **Output:** personalised itemised bill with each pizza, toppings, discount, delivery and total.",
    ]
    flow = _flow(
        "Pizza order — flowchart",
        "Design the flowchart for the pizza ordering program. Collect customer details and 1–6 pizzas (size and toppings), add delivery if requested, apply 10% discount when the pizza total is over £20, then output the itemised bill.",
        [
            "Start and End symbols",
            "Input customer name, address and phone number",
            "Input quantity (1–6) and each pizza's size and toppings",
            "Validate choices and loop invalid entries back",
            "Calculate each pizza cost (base price + topping tier)",
            "Apply 10% discount if pizzas total > £20",
            "Add £2.50 delivery when requested",
            "Output the itemised bill and total",
        ],
        [
            _fc("customer", "INPUT customer name, address and phone", "Add Input shapes for customer name, address and phone number.", [r"(name|address|phone)", r"(customer|input)"], "all"),
            _fc("quantity", "INPUT and validate quantity 1–6", "Add a decision rejecting quantities below 1 or above 6.", [r"(quantity|number of pizzas|pizzas)", r"(1|one|6|six|min|max|between)"], "decision"),
            _fc("sizes", "Choose Small/Medium/Large prices", "Include the three sizes and base prices (£3.25, £5.50, £7.15).", [r"(small|medium|large)", r"(3\.25|5\.50|5\.5|7\.15)"], "all"),
            _fc("toppings", "Calculate extra topping cost", "Add a process/decision for toppings: 1=£0.75, 2=£1.35, 3=£2.00, 4+=£2.50.", [r"(topping)", r"(0\.75|1\.35|2\.00|2\.50)"], "all"),
            _fc("discount", "Apply 10% discount over £20", "Add a decision for pizza total > £20 and calculate 10% discount.", [r"(20|£20)", r"(10\s*%|0\.10|discount)"], "all"),
            _fc("delivery", "Add £2.50 delivery when requested", "Add delivery choice and £2.50 charge.", [r"(delivery|deliver)", r"(2\.50|2\.5)"], "all"),
            _fc("bill", "Output itemised customer bill and total", "Add OUTPUT shapes for customer details, pizzas, discount, delivery and total.", [r"(output|display|print)", r"(total|bill|cost|discount)"], "io"),
        ],
    )
    plan = _plan(
        [
            _pc("normal_small", "Normal: Small pizza base price £3.25", r"small|3\.25", "Add a normal Small pizza test."),
            _pc("normal_medium_large", "Normal: Medium £5.50 / Large £7.15", r"medium|large|5\.50|7\.15", "Test Medium and/or Large pizza prices."),
            _pc("toppings", "Normal: extra topping tiers", r"topping", "Test 1 (£0.75), 2 (£1.35), 3 (£2.00) and 4+ (£2.50) topping tiers."),
            _pc("discount", "Boundary: 10% discount over £20", r"(over\s*£?20|>\s*20|10\s*%|discount)", "Test an order just over £20 (discount) and check discount amount."),
            _pc("delivery", "Normal: £2.50 delivery charge", r"delivery|2\.50", "Test orders with and without delivery."),
            _pc("invalid", "Abnormal: quantity outside 1–6 / invalid size", r"(0|7|eight|invalid|error|quantity)", "Add abnormal tests for quantity 0 or 7 and an invalid pizza size."),
        ],
        [
            "8+ tests with normal, abnormal and extreme types",
            "Small, Medium and Large base prices covered",
            "Topping tiers £0.75 / £1.35 / £2.00 / £2.50 covered",
            "10% discount over £20 tested before delivery",
            "£2.50 delivery charge checked",
            "Quantity limits 1 and 6 and invalid choices tested",
        ],
        ["20", "1", "6", "4"],
    )
    py = _python(
        title="Pizza order calculator",
        description="Calculate an itemised takeaway pizza bill with topping tiers, discount and delivery.",
        brief=(
            "Write a Python program for the pizza restaurant. Read the number of pizzas (1–6). Then read one "
            "line per pizza containing the size (S, M or L) and the number of extra toppings (0–4). "
            "Finally read delivery (yes/no).\n"
            "Prices: S £3.25, M £5.50, L £7.15. Toppings: 1 £0.75, 2 £1.35, 3 £2.00, 4+ £2.50. "
            "Apply 10% discount if the pizza subtotal is over £20 (before delivery); add £2.50 delivery if requested. "
            "Validate quantity (1–6), sizes and topping counts with clear error messages.\n"
            "Print exactly (2 decimal places):\nPizza total: £<subtotal>\nDiscount: £<discount>\nDelivery: £<delivery>\nTotal: £<total>"
        ),
        requirements=[
            "Read 1–6 pizzas, each with size S/M/L and 0+ toppings.",
            "Use the topping tier cost: 1 → 0.75, 2 → 1.35, 3 → 2.00, 4 or more → 2.50 per pizza.",
            "Apply 10% discount only when the pizza subtotal is over £20.",
            "Add £2.50 delivery only when requested.",
            "Reject invalid quantity (outside 1–6) or unknown sizes.",
        ],
        examples=[{"input": "2\nL 4\nL 4\nyes", "output": "Pizza total: £19.30\nDiscount: £0.00\nDelivery: £2.50\nTotal: £21.80"}],
        starter=(
            "quantity = int(input(\"Number of pizzas (1-6): \"))\n\n"
            "# Read each pizza: size (S/M/L) and number of extra toppings\n"
            "# Work out subtotal, discount, delivery and total\n"
        ),
        tests=[
            _line_test("One small pizza with one topping", "1\nS 1\nno\n", "Pizza total: £4.00", "Discount: £0.00", "Delivery: £0.00", "Total: £4.00"),
            _line_test("Two large pizzas with four toppings and delivery", "2\nL 4\nL 4\nyes\n", "Pizza total: £19.30", "Discount: £0.00", "Delivery: £2.50", "Total: £21.80"),
            _line_test("Discount applies over £20 before delivery", "3\nL 2\nL 2\nL 2\nyes\n", "Pizza total: £25.50", "Discount: £2.55", "Delivery: £2.50", "Total: £25.45"),
            _line_test("No discount at exactly £20 or below", "1\nM 3\nno\n", "Pizza total: £7.50", "Discount: £0.00", "Total: £7.50"),
            _line_test("Invalid quantity rejected", "7\nS 0\nno\n", "between 1 and 6"),
        ],
        static_checks=[
            {"id": "sizes", "label": "Contains all three pizza prices", "pattern": r"3\.25|5\.50|5\.5|7\.15", "min_count": 3, "hint": "Use 3.25 (S), 5.50 (M) and 7.15 (L)."},
            {"id": "toppings", "label": "Uses the topping tiers", "pattern": r"0\.75|1\.35|2\.00|2\.0|2\.50|2\.5", "min_count": 3, "hint": "Top tiers: 0.75, 1.35, 2.00 and 2.50."},
            {"id": "discount", "label": "Applies the 10% discount over 20", "pattern": r"0\.1\b|10\s*%|10\s*/\s*100|\*\s*0\.1", "min_count": 1, "hint": "Deduct 10% when subtotal > 20."},
            {"id": "delivery", "label": "Uses the £2.50 delivery charge", "pattern": r"2\.50|2\.5", "min_count": 1, "hint": "Add 2.50 when delivery is requested."},
        ],
        concepts=["loops", "if / elif", "arithmetic", "validation"],
        facts=facts,
    )
    return {
        "key": "pizza-calculator",
        "topic": "Pizza Calculator",
        "series": "June 2019",
        "source": "Unit 4 June 2019 past paper · takeaway pizza calculator",
        "exam_title": "Pizza Calculator — takeaway orders",
        "context": context,
        "key_facts": facts,
        "tasks": _tasks("pizza order calculator", code_extra="Loop through each pizza and apply the topping tiers."),
        "mark_scheme": _mark_scheme(
            "**Prices:** Small £3.25, Medium £5.50, Large £7.15; topping tiers £0.75/£1.35/£2.00/£2.50.",
            "**Discount:** 10% applies to the pizza total above £20 — before delivery is added.",
            "**Validation:** quantity 1–6, valid size choices and delivery option; delivery adds £2.50.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": py,
    }


def _tpl_property() -> dict[str, Any]:
    context = (
        "A local property agency employs you to write a weekly program for its Sales Manager. "
        "Between two and five employees each sell properties. The program calculates commission at £500 per property, "
        "ranks employees by properties sold, totals the week's sales and adds a 15% bonus to the top seller's commission."
    )
    facts = [
        "**Employees:** 2–5 employees work each week. Input each employee's name, ID number and number of properties sold (whole numbers).",
        "**Commission:** £500 for each property sold; commission = properties × £500 (currency to 2 decimal places).",
        "**Ranking:** display employees in order of properties sold, highest to lowest.",
        "**Bonus:** add 15% to the commission of the employee with the most sales (the top seller).",
        "**Totals:** total properties sold in the week and total commission the company must pay; show the top seller's name and number of properties.",
    ]
    flow = _flow(
        "Property commission — flowchart",
        "Design the flowchart for the property agency commission program. Collect 2–5 employees' names, IDs and properties sold, calculate £500 commission per property, rank them highest to lowest and add the 15% bonus to the top seller.",
        [
            "Start and End symbols",
            "Input number of employees (2–5)",
            "Input each employee's name, ID and properties sold",
            "Validate employee count and whole-number sales",
            "Calculate commission = properties × £500",
            "Rank employees highest to lowest",
            "Add 15% bonus to the top seller",
            "Output sorted list, total commission, total properties and bonus",
        ],
        [
            _fc("employees", "INPUT 2–5 employees", "Add a decision validating the number of employees is 2–5.", [r"(employee|staff)", r"(2|two|5|five|between|valid)"], "all"),
            _fc("details", "INPUT name, ID and properties sold", "Add input shapes for name, employee ID and properties sold.", [r"(name|id)", r"(propert|sales|sold)"], "io"),
            _fc("commission", "Calculate £500 commission per property", "Add a process: commission = properties × 500.", [r"500", r"(commission|propert|×|\*|x)"], "process"),
            _fc("rank", "Sort employees from highest to lowest", "Add a process/sort for ranking employees by properties sold (descending).", [r"(sort|rank|order|highest|descending|lowest)"], "all"),
            _fc("top", "Find the top seller", "Select the employee with the most properties sold.", [r"(top|most|highest|max|winner|best)"], "all"),
            _fc("bonus", "Apply the 15% bonus", "Calculate 15% of the top seller's commission and add it.", [r"15\s*%|0\.15|1\.15", r"bonus"], "all"),
            _fc("totals", "Output totals and top seller", "Output each employee's commission, total commission, total properties and bonus.", [r"(output|display|print)", r"(total|commission|bonus)"], "io"),
        ],
    )
    plan = _plan(
        [
            _pc("normal_employees", "Normal: 2–5 employees with commission £500/property", r"(2|3|4|5).*(employee|staff)|employee.*(2|3|4|5)|500", "Add a normal case with 2–5 employees and exact £500-per-property commission."),
            _pc("rank", "Normal: employees ranked highest to lowest", r"(rank|sort|highest|order|descending)", "Check the sorted output order from most to least properties."),
            _pc("bonus", "Normal: 15% bonus for top seller", r"15\s*%|0\.15|1\.15|bonus", "Include expected 15% bonus on the top seller's commission."),
            _pc("totals", "Totals: properties and commission", r"total", "Expect the total properties and total commission for the week."),
            _pc("invalid_count", "Abnormal: fewer than 2 / more than 5 employees", r"(0|1|6|below|above|too few|too many|invalid).*employee|employee.*(0|1|6|below|above|invalid)", "Add abnormal tests for 1 or 6 employees."),
            _pc("bad_type", "Abnormal: non-numeric / negative properties", r"(abc|non[- ]?numeric|negative|-1|text|whole)", "Test non-numeric or negative/whole-number violations in properties sold."),
        ],
        [
            "8+ tests with normal, abnormal and extreme types",
            "2, 3, 4 and 5 employee boundaries covered",
            "Commission £500/property and exact pounds to 2 dp",
            "Ranking order and top seller checked",
            "15% bonus calculated and shown",
            "Totals for properties and commission verified",
        ],
        ["2", "5", "500", "15"],
    )
    py = _python(
        title="Property commission calculator",
        description="Calculate weekly property sales commission, rank employees and apply the 15% top-seller bonus.",
        brief=(
            "Write a Python program for the property agency. Read the number of employees (2–5). Then read one "
            "line per employee: `name,id,properties` (for example `Alex,P101,6`).\n"
            "Commission is £500 per property. Add a 15% bonus to the top seller's commission. Reject an employee "
            "count outside 2–5 or a negative/non-whole property count with an error message.\n"
            "Print the employees ranked highest to lowest as:\n"
            "`1. <name> (<id>): <properties> properties, £<commission>` (commission includes bonus for the top seller)\n"
            "Then print:\nTotal properties: <total>\nTotal commission: £<total>\nTop seller: <name> (<properties>)\nBonus: £<bonus>"
        ),
        requirements=[
            "Validate 2–5 employees and non-negative whole-number properties sold.",
            "Calculate each commission as properties × 500; add a 15% bonus to the top seller.",
            "Sort the employees from highest to lowest properties sold.",
            "Print the ranked list, total properties, total commission, top seller and bonus to 2 decimal places.",
        ],
        examples=[{"input": "2\nAlex,P101,6\nSam,P102,4", "output": "1. Alex (P101): 6 properties, £3450.00\n2. Sam (P102): 4 properties, £2000.00\nTotal properties: 10\nTotal commission: £4300.00\nTop seller: Alex (6)\nBonus: £450.00"}],
        starter=(
            "count = int(input(\"Number of employees (2-5): \"))\n"
            "employees = []\n"
            "for _ in range(count):\n    name, emp_id, sold = input(\"name,id,properties: \").split(\",\")\n"
            "    # store and calculate commission\n"
        ),
        tests=[
            _line_test("Two employees with top-seller bonus", "2\nAlex,P101,6\nSam,P102,4\n", "Alex (P101): 6 properties, £3450.00", "Sam (P102): 4 properties, £2000.00", "Total properties: 10", "Total commission: £5450.00", "Bonus: £450.00"),
            _line_test("Ranking sorts highest first", "3\nSam,P102,2\nAlex,P101,7\nJo,P103,4\n", "1. Alex (P101): 7 properties, £4025.00", "2. Jo (P103): 4 properties, £2000.00", "3. Sam (P102): 2 properties, £1000.00", "Total properties: 13", "Total commission: £7025.00", "Bonus: £525.00"),
            _line_test("Zero sales accepted", "2\nAlex,P101,0\nSam,P102,3\n", "Alex (P101): 0 properties, £0.00", "Sam (P102): 3 properties, £1725.00", "Total properties: 3", "Bonus: £225.00"),
            _line_test("Invalid employee count rejected", "1\nAlex,P101,2\n", "between 2 and 5"),
        ],
        static_checks=[
            {"id": "rate", "label": "Uses £500 per property", "pattern": r"500", "min_count": 1, "hint": "commission = properties * 500"},
            {"id": "bonus", "label": "Applies the 15% bonus", "pattern": r"0\.15|15\s*/\s*100|1\.15|15\s*%", "min_count": 1, "hint": "Multiply the top seller's commission by 1.15 or add 15%."},
            {"id": "sort", "label": "Sorts employees by properties sold", "pattern": r"sort|sorted|\.sort\(", "min_count": 1, "hint": "Sort the employee list by properties sold descending."},
            {"id": "loop", "label": "Uses a loop to collect employees", "pattern": r"\bfor\b|\bwhile\b", "min_count": 1, "hint": "Read each employee inside a loop."},
        ],
        concepts=["lists", "sorting", "loops", "formatting"],
        facts=facts,
    )
    return {
        "key": "property-commission",
        "topic": "Property Agency Commission Calculator",
        "series": "January 2020",
        "source": "Unit 4 January 2020 past paper · property agency commission",
        "exam_title": "Property Agency Commission — weekly sales report",
        "context": context,
        "key_facts": facts,
        "tasks": _tasks("property agency commission calculator", code_extra="Rank employees and apply the 15% bonus to the top seller."),
        "mark_scheme": _mark_scheme(
            "**Commission:** £500 per property, currency formatted to two decimal places; totals add up.",
            "**Ranking & bonus:** employees ordered highest to lowest properties; 15% added only to the top seller's commission.",
            "**Data structure & validation:** 2–5 employees, whole-number sales; suitable list/dictionary used.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": py,
    }


def _tpl_students() -> dict[str, Any]:
    context = (
        "A local school asks for a program to record test results for a class and display them from highest to lowest. "
        "Teachers enter the number of students (at least 6), then each student's name and test result (0–100). "
        "The program shows the grade with the student's name, alerts the teacher when a distinction is achieved and saves the results to a text file."
    )
    facts = [
        "**Class size:** at least 6 students. **Score range:** 0–100.",
        "**Grade boundaries:** less than 40 → Fail · 40 to 50 → Pass · 51 to 69 → Merit · 70 and over → Distinction.",
        "**Order:** test results from highest mark to lowest mark with the grade and student's name.",
        "**Alert:** display a message if a distinction has been achieved, including which student(s).",
        "**File output:** write all test results to a text file.",
    ]
    flow = _flow(
        "Student test results — flowchart",
        "Design the flowchart for the school test-results program. Read at least 6 students with scores 0–100, grade each result (Fail <40, Pass 40–50, Merit 51–69, Distinction 70+), sort highest to lowest, flag distinctions and write results to a file.",
        [
            "Start and End symbols",
            "INPUT number of students (≥ 6)",
            "INPUT each student's name and score (0–100)",
            "Validate score range and loop invalid scores back",
            "Assign grade using the four boundaries",
            "Sort results highest to lowest",
            "Alert if any distinction was achieved",
            "Display results and write results to a file",
        ],
        [
            _fc("count", "INPUT at least 6 students", "Add a decision rejecting fewer than 6 students.", [r"(student|class|number)", r"(6|six|minimum|at least|≥|>=|>)"], "all"),
            _fc("score_input", "INPUT name and test result (0–100)", "Add inputs for student name and score, with a 0–100 validation decision.", [r"(score|result|mark)", r"(100|0|range|valid|between)"], "all"),
            _fc("grades", "Apply all four grade boundaries", "Include Fail <40, Pass 40–50, Merit 51–69 and Distinction 70+.", [r"(40|fail)", r"(50|pass)", r"(69|51|merit)", r"(70|distinction)"], "all"),
            _fc("sort", "Sort results highest to lowest", "Add a process to sort results from highest mark to lowest.", [r"(sort|order|highest|descending|lowest)"], "all"),
            _fc("distinction", "Alert when a distinction is achieved", "Add an output/decision flagging distinctions and naming the student.", [r"(distinction|alert|message|achieved)"], "all"),
            _fc("file", "Write results to a text file", "Add a document/file-output shape for writing the results file.", [r"(file|write|save|document|txt)"], "all"),
            _fc("display", "Display sorted name, score and grade", "Add output shapes for the sorted student name, score and grade.", [r"(output|display|print)", r"(grade|name|score|result)"], "io"),
        ],
    )
    plan = _plan(
        [
            _pc("normal_pass", "Normal: Pass boundary 40 and 50", r"\b(40|50)\b|pass", "Add tests at scores 40 and 50 expecting Pass."),
            _pc("normal_merit", "Normal: Merit boundary 51 and 69", r"\b(51|69)\b|merit", "Test scores 51 and 69 expecting Merit."),
            _pc("normal_distinction", "Normal: Distinction 70+ and alert", r"\b(70|100)\b|distinction", "Test scores 70+ with a Distinction alert naming the student."),
            _pc("normal_fail", "Normal/abnormal: Fail below 40", r"\b(39|0|fail)\b", "Test a failing score below 40 and the 0 boundary."),
            _pc("sort", "Normal: sorted highest to lowest", r"(sort|highest|order|descending)", "Check the output order is highest mark first."),
            _pc("file", "File output written", r"(\.txt|file|results\.txt)", "Expect the results to be written to a text file."),
            _pc("invalid", "Abnormal: fewer than 6 students / score over 100", r"(5|101|150|-1|over 100|below 0|invalid).*(student|score|mark)|student.*(5|invalid)", "Add abnormal tests for fewer than 6 students and score outside 0–100."),
        ],
        [
            "8+ tests with normal, abnormal and extreme types",
            "Boundaries 0, 39, 40, 50, 51, 69, 70 and 100 covered",
            "Sorted output highest to lowest with grade and name",
            "Distinction alert displayed",
            "Text file output verified",
            "Invalid student count and score range rejected",
        ],
        ["6", "0", "40", "50", "51", "70", "100"],
    )
    py = _python(
        title="Student test results sorter",
        description="Grade, sort and save a class's test results with a distinction alert.",
        brief=(
            "Write a Python program for the school. Read the number of students (at least 6). Then read one line "
            "per student: `name,score` (score 0–100).\n"
            "Grades: below 40 Fail · 40–50 Pass · 51–69 Merit · 70+ Distinction.\n"
            "Sort students from highest score to lowest. Print:\n"
            "`1. <name>: <score> — <grade>` for each student,\n"
            "`Distinction achieved by: <names>` (comma-separated) or `No distinction achieved.`\n"
            "Also write the same numbered result lines to `results.txt`."
        ),
        requirements=[
            "Validate at least 6 students and each score between 0 and 100.",
            "Use the exact grade boundaries: <40 Fail, 40–50 Pass, 51–69 Merit, 70+ Distinction.",
            "Sort results highest to lowest and number the output.",
            "Display the distinction alert and write results to results.txt.",
        ],
        examples=[{"input": "6\nAlex,72\nSam,55\nJo,40\nLee,39\nKai,50\nMax,69", "output": "1. Alex: 72 — Distinction\n2. Max: 69 — Merit\n3. Sam: 55 — Merit\n4. Kai: 50 — Pass\n5. Jo: 40 — Pass\n6. Lee: 39 — Fail\nDistinction achieved by: Alex"}],
        starter=(
            "count = int(input(\"Number of students (at least 6): \"))\n"
            "students = []\n"
            "for _ in range(count):\n    name, score = input(\"name,score: \").split(\",\")\n"
            "    students.append((name.strip(), int(score)))\n"
            "# grade, sort, print and save\n"
        ),
        tests=[
            _line_test(
                "Six students sorted with grade boundaries and file",
                "6\nAlex,72\nSam,55\nJo,40\nLee,39\nKai,50\nMax,69\n",
                "1. Alex: 72 — Distinction", "2. Max: 69 — Merit", "3. Sam: 55 — Merit", "4. Kai: 50 — Pass", "5. Jo: 40 — Pass", "6. Lee: 39 — Fail",
                "Distinction achieved by: Alex",
                files=[{"path": "results.txt", "contains": ["Alex", "72", "Fail"]}],
            ),
            _line_test(
                "No distinction at boundary 69",
                "6\nAva,69\nBen,51\nCal,50\nDan,40\nEli,39\nFay,0\n",
                "1. Ava: 69 — Merit", "No distinction achieved.", "6. Fay: 0 — Fail",
            ),
            _line_test(
                "Multiple distinctions listed",
                "6\nAva,100\nBen,70\nCal,60\nDan,45\nEli,30\nFay,10\n",
                "Distinction achieved by: Ava, Ben", "1. Ava: 100 — Distinction", "2. Ben: 70 — Distinction",
            ),
            _line_test("Too few students rejected", "5\nAva,70\nBen,60\nCal,50\nDan,40\nEli,30\n", "at least 6"),
        ],
        static_checks=[
            {"id": "grades", "label": "Contains the grade boundaries", "pattern": r"\b40\b|\b50\b|\b51\b|\b69\b|\b70\b", "min_count": 3, "hint": "Check 40, 50, 51, 69 and 70 for the four grades."},
            {"id": "sort", "label": "Sorts results by score", "pattern": r"sort|sorted|\.sort\(", "min_count": 1, "hint": "Sort by score descending."},
            {"id": "file", "label": "Writes results to results.txt", "pattern": r"results\.txt|open\s*\(", "min_count": 1, "hint": "Write the results with open('results.txt', 'w')."},
            {"id": "distinction", "label": "Prints a distinction alert", "pattern": r"[Dd]istinction", "min_count": 1, "hint": "Check for grades of Distinction and print who achieved it."},
        ],
        concepts=["lists", "sorting", "if / elif", "file output"],
        facts=facts,
    )
    return {
        "key": "student-test-results",
        "topic": "Student Test Results Calculator",
        "series": "January 2021",
        "source": "Unit 4 January 2021 past paper · school test results",
        "exam_title": "Student Test Results — class report",
        "context": context,
        "key_facts": facts,
        "tasks": _tasks("student test results program", code_extra="Sort results, alert on distinctions and write results.txt."),
        "mark_scheme": _mark_scheme(
            "**Grades:** Fail <40, Pass 40–50, Merit 51–69, Distinction 70+; boundary values land in the correct bands.",
            "**Output:** sorted highest to lowest with name, score and grade; distinction message names the student(s).",
            "**File & validation:** results written to a text file; class size ≥ 6 and scores 0–100 checked.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": py,
    }


def _tpl_lawn() -> dict[str, Any]:
    context = (
        "A local gardener cuts lawns and treats them with lawn care products. Customers give their details, "
        "the lawn width and length, and optionally choose a lawn care product. The program produces an itemised bill "
        "showing area, labour, lawn care, total excluding VAT and total including VAT."
    )
    facts = [
        "**Lawn bounds:** width 2–30 m, length 2–50 m (reject values outside the range).",
        "**Labour:** £0.50 per square metre (excluding VAT); no additional labour cost for lawn care products.",
        "**Lawn care products (per m², excl. VAT):** Luxury £1.15 · Standard £0.80 · Economy £0.45 — or none requested.",
        "**Area & totals:** area = width × length; total excl. VAT = labour + lawn care; VAT = 20% of total excl. VAT.",
        "**Output:** customer details, area, cost of labour, cost of lawn care (if requested), total excl. VAT and total incl. VAT — all to 2 decimal places.",
    ]
    flow = _flow(
        "Lawn care bill — flowchart",
        "Design the flowchart for the gardener's lawn cost calculator. Read customer details, validate width 2–30 m and length 2–50 m, choose labour (£0.50/m²) and optional product (Luxury £1.15, Standard £0.80, Economy £0.45 per m²), calculate area, subtotal, 20% VAT and total.",
        [
            "Start and End symbols",
            "Input customer name, address and phone",
            "Input and validate lawn width 2–30 and length 2–50",
            "Input optional product: Luxury, Standard, Economy or none",
            "Calculate area = width × length",
            "Calculate labour = area × £0.50 and product cost",
            "Calculate total excluding VAT and 20% VAT",
            "Output itemised bill and total including VAT",
        ],
        [
            _fc("dimensions", "INPUT width and length", "Add inputs for the lawn width and length.", [r"(width|length)", r"(width|length)"], "io"),
            _fc("range", "Validate width 2–30 and length 2–50", "Add decisions rejecting width outside 2–30 and length outside 2–50.", [r"(2|30)", r"(2|50)"], "decision"),
            _fc("product", "Choose optional lawn care product", "Include Luxury £1.15, Standard £0.80, Economy £0.45 or none.", [r"(luxury|standard|economy|none)", r"(1\.15|0\.80|0\.8|0\.45)"], "all"),
            _fc("area", "Calculate area = width × length", "Add a process: area = width × length.", [r"area", r"(width|length|×|\*|x)"], "process"),
            _fc("labour", "Calculate labour at £0.50 per m²", "Add a process: labour = area × 0.50.", [r"(0\.50|0\.5)", r"(labour|labor|cost|area)"], "process"),
            _fc("vat", "Calculate 20% VAT", "Add a process for VAT = 20% of the total excluding VAT.", [r"(20\s*%|0\.2\b|1\.2\b|vat)"], "all"),
            _fc("bill", "Output customer details and itemised bill", "Add OUTPUT shapes for customer details, area, labour, product cost, ex-VAT, VAT and total.", [r"(output|display|print)", r"(total|vat|cost|bill)"], "io"),
        ],
    )
    plan = _plan(
        [
            _pc("normal_luxury", "Normal: Luxury product at £1.15/m²", r"luxury|1\.15", "Test Luxury lawn care and check the per-m² cost."),
            _pc("normal_standard", "Normal: Standard product at £0.80/m²", r"standard|0\.80|0\.8", "Test Standard lawn care."),
            _pc("normal_economy", "Normal: Economy at £0.45/m²", r"economy|0\.45", "Test Economy lawn care."),
            _pc("normal_none", "Normal: no lawn care product", r"\bnone\b|no product|without product|cut only", "Test a cutting-only job."),
            _pc("labour", "Labour £0.50/m² included", r"0\.50|0\.5\b|labour|labor", "Check labour cost at £0.50 per square metre."),
            _pc("vat", "VAT at 20% applied", r"20\s*%|vat", "Expect VAT at 20% of the total excluding VAT."),
            _pc("bounds", "Boundary/extreme: width 30 / length 50 and below 2 invalid", r"(30|50|below 2|1\b|31\b|51\b)", "Add extreme valid boundaries and invalid width/length tests."),
        ],
        [
            "8+ tests with normal, abnormal and extreme types",
            "All four product options (Luxury, Standard, Economy, none)",
            "Labour £0.50/m² and 20% VAT checked",
            "Width 2–30 m and length 2–50 m boundaries tested",
            "Invalid width/length and non-numeric input rejected",
            "Expected results exact to 2 decimal places",
        ],
        ["2", "30", "50", "0.50"],
    )
    py = _python(
        title="Lawn care bill calculator",
        description="Calculate a lawn cutting and care bill with area, labour, product, VAT and total.",
        brief=(
            "Write a Python program for the gardener. Read the lawn width and length in metres, and the product "
            "(`luxury`, `standard`, `economy` or `none`).\n"
            "Width must be 2–30 and length 2–50. Labour is £0.50/m². Products: luxury £1.15, standard £0.80, "
            "economy £0.45 per m². VAT is 20% of the total excluding VAT. Reject invalid ranges/product with a clear message.\n"
            "Print exactly (2 decimal places):\nArea: <area> m²\nLabour: £<labour>\nLawn care: £<care>\nTotal (ex VAT): £<ex>\nVAT: £<vat>\nTotal (inc VAT): £<total>"
        ),
        requirements=[
            "Validate width 2–30 m and length 2–50 m.",
            "Accept luxury, standard, economy or none (case-insensitive).",
            "Calculate area, labour at £0.50/m², product cost, total ex VAT and 20% VAT.",
            "Print all six labelled outputs to 2 decimal places.",
        ],
        examples=[{"input": "5\n10\nluxury", "output": "Area: 50.00 m²\nLabour: £25.00\nLawn care: £57.50\nTotal (ex VAT): £82.50\nVAT: £16.50\nTotal (inc VAT): £99.00"}],
        starter=(
            "width = float(input(\"Lawn width (m): \"))\nlength = float(input(\"Lawn length (m): \"))\n"
            "product = input(\"Product (luxury/standard/economy/none): \").strip().lower()\n\n"
            "# Validate, calculate and print the bill\n"
        ),
        tests=[
            _line_test("Luxury 5m × 10m", "5\n10\nluxury\n", "Area: 50.00 m²", "Labour: £25.00", "Lawn care: £57.50", "Total (ex VAT): £82.50", "VAT: £16.50", "Total (inc VAT): £99.00"),
            _line_test("Standard with no rounding drift", "4\n6\nstandard\n", "Area: 24.00 m²", "Labour: £12.00", "Lawn care: £19.20", "Total (ex VAT): £31.20", "VAT: £6.24", "Total (inc VAT): £37.44"),
            _line_test("Cut only, no product", "3\n4\nnone\n", "Area: 12.00 m²", "Labour: £6.00", "Lawn care: £0.00", "Total (ex VAT): £6.00", "VAT: £1.20", "Total (inc VAT): £7.20"),
            _line_test("Upper boundaries 30m × 50m economy", "30\n50\neconomy\n", "Area: 1500.00 m²", "Labour: £750.00", "Lawn care: £675.00", "Total (ex VAT): £1425.00", "VAT: £285.00", "Total (inc VAT): £1710.00"),
            _line_test("Width below 2m rejected", "1\n10\neconomy\n", "between 2 and 30"),
        ],
        static_checks=[
            {"id": "products", "label": "Uses all three product rates", "pattern": r"1\.15|0\.80|0\.8\b|0\.45", "min_count": 3, "hint": "Luxury 1.15, Standard 0.80, Economy 0.45."},
            {"id": "labour", "label": "Uses £0.50 labour per m²", "pattern": r"0\.5\b|0\.50", "min_count": 1, "hint": "Multiply area by 0.50 for labour."},
            {"id": "vat", "label": "Applies 20% VAT", "pattern": r"0\.2\b|0\.20|20\s*/\s*100|1\.2\b|\*\s*1\.2", "min_count": 1, "hint": "VAT = total_ex_vat * 0.20."},
            {"id": "validation", "label": "Validates the lawn dimensions", "pattern": r"<\s*2|>\s*30|<\s*30|>\s*50|2\s*<=|<\s*50|<=?\s*50", "min_count": 1, "hint": "Check width 2–30 and length 2–50."},
        ],
        concepts=["functions", "validation", "arithmetic", "f-strings"],
        facts=facts,
    )
    return {
        "key": "lawn-work",
        "topic": "Lawn Work Calculator",
        "series": "January 2022",
        "source": "Unit 4 January 2022 past paper · gardener lawn bill",
        "exam_title": "Lawn Work Calculator — itemised garden bill",
        "context": context,
        "key_facts": facts,
        "tasks": _tasks("lawn work bill calculator", code_extra="Validate lawn dimensions and format money to two decimal places."),
        "mark_scheme": _mark_scheme(
            "**Calculations:** area = width × length; labour £0.50/m²; product rate per m²; 20% VAT on the ex-VAT total.",
            "**Validation:** width 2–30 m and length 2–50 m, optional product choice; invalid input is rejected.",
            "**Output:** itemised bill with customer details, area, labour, lawn care, ex-VAT, VAT and inc-VAT totals to 2 dp.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": py,
    }


def _tpl_password() -> dict[str, Any]:
    context = (
        "A data storage company wants staff to rate password security. The program accepts one password, checks "
        "it is between 8 and 15 characters and only uses allowed characters, then calculates a points score and a security rating."
    )
    facts = [
        "**Length:** minimum 8, maximum 15 characters. Reject passwords outside this range.",
        "**Allowed characters:** lowercase letters, uppercase letters, digits 0–9, and specials `! % & * + =`.",
        "**Positive points:** lowercase +5 each · uppercase +5 each · digits +10 each · specials +10 each · length 10+ adds +20.",
        "**Deductions:** lowercase-only −3 per character · uppercase-only −3 per character · digits-only −5 per character.",
        "**Ratings:** ≤20 Very low · 21–40 Low · 41–70 Medium · 71–80 High · 81+ Very high. Show too short/long, points breakdown, total and rating.",
    ]
    flow = _flow(
        "Password rating — flowchart",
        "Design the flowchart for the password rating program. Check length 8–15 and allowed characters, add points per character type and the +20 length bonus, subtract deductions for single-type passwords, total the score and output the rating.",
        [
            "Start and End symbols",
            "INPUT password",
            "Validate length 8–15 and allowed characters",
            "Count lowercase, uppercase, digits and specials",
            "Add points (+5, +5, +10, +10, +20 for length 10+)",
            "Apply deductions for lowercase-only / uppercase-only / digits-only",
            "Total the points score",
            "Map score to rating and output the breakdown",
        ],
        [
            _fc("input", "INPUT password", "Add an Input shape for the password.", [r"\bpassword\b"], "io"),
            _fc("length", "Validate length 8–15", "Add a decision rejecting passwords shorter than 8 or longer than 15.", [r"\b8\b", r"\b15\b"], "decision"),
            _fc("allowed", "Validate allowed characters", "Add a check for allowed letters, digits and ! % & * + =.", [r"(allowed|valid|character|special|!|&|%)"], "decision"),
            _fc("points", "Score letters, digits and specials", "Add processes for 5/10 points per character type.", [r"(lower|upper)", r"(digit|number|numeric)", r"(special)"], "process"),
            _fc("bonus", "Add +20 when length is 10+", "Add a decision/process for the 10+ character bonus of 20 points.", [r"(10|ten)", r"(20|bonus)"], "all"),
            _fc("deduct", "Apply single-type deductions", "Show -3 per character for all-lower/all-upper and -5 for all-digit passwords.", [r"(deduct|subtract|minus|-\s*3|-\s*5|only)"], "all"),
            _fc("rating", "Map score to a security rating", "Include the five ratings: Very low ≤20, Low 21–40, Medium 41–70, High 71–80, Very high 81+.", [r"(very low|low)", r"(medium|high)", r"(very high)"], "all"),
            _fc("output", "Output score breakdown and rating", "Add outputs for too short/long, points breakdown, total score and rating.", [r"(output|display|print)", r"(score|rating|points)"], "io"),
        ],
    )
    plan = _plan(
        [
            _pc("normal_mixed", "Normal: mixed password strengths and points", r"mixed|strong|weak|lower|upper|digit|special", "Add normal password tests with a breakdown of points."),
            _pc("length_bonus", "Normal: 10+ character bonus (+20)", r"(10|ten).*(character|length|bonus)|bonus.*20|20.*bonus", "Test that a password of 10+ characters gets +20."),
            _pc("deductions", "Normal: lowercase-only / uppercase-only / digits-only deductions", r"(lowercase|uppercase|digit|numeric).*only|only.*(lower|upper|digit|number)", "Test all-lower, all-upper and all-digit deductions."),
            _pc("ratings", "Boundaries: 20, 21, 40, 41, 70, 71, 80, 81 ratings", r"(20|21|40|41|70|71|80|81)", "Test rating boundaries: ≤20 Very low, 21–40 Low, 41–70 Medium, 71–80 High, 81+ Very high."),
            _pc("length_invalid", "Abnormal: too short (<8) and too long (>15)", r"(7|8|15|16|too short|too long|short|long)", "Test passwords shorter than 8 and longer than 15."),
            _pc("chars_invalid", "Abnormal: disallowed character", r"(invalid|disallowed|illegal|@|#|space|character)", "Test a password containing a character not in the allowed set."),
        ],
        [
            "8+ tests with normal, abnormal and extreme types",
            "Length boundaries 8 and 15, too short and too long",
            "All character scoring rules (+5, +10, +20) tested",
            "Single-type deductions (-3 / -5) tested",
            "All five rating boundaries checked",
            "Invalid characters rejected",
        ],
        ["8", "15", "10", "20", "81"],
    )
    py = _python(
        title="Password strength rater",
        description="Validate and score a password using the Unit 4 scoring rules and output its rating.",
        brief=(
            "Write a Python program to rate a password. Read one password (no spaces).\n"
            "Length must be 8–15; allowed characters are letters, digits and `! % & * + =`. If too short print "
            "`Password too short.`; if too long print `Password too long.`; if a character is disallowed print "
            "`Invalid character.` and stop.\n"
            "Scoring: lowercase +5 each, uppercase +5 each, digit +10 each, special +10 each; +20 if length ≥ 10. "
            "If the password is lowercase-only deduct 3 per character; uppercase-only deduct 3 per character; "
            "digits-only deduct 5 per character.\n"
            "Print exactly:\nLower case: <points>\nUpper case: <points>\nNumeric: <points>\nSpecial: <points>\n"
            "Length bonus: <0 or 20>\nDeductions: -<amount>\nTotal score: <total>\nRating: <Very low|Low|Medium|High|Very high>\n"
            "Ratings: <=20 Very low, 21–40 Low, 41–70 Medium, 71–80 High, 81+ Very high."
        ),
        requirements=[
            "Validate length 8–15 and only allow letters, digits and ! % & * + =.",
            "Count each character type and calculate positive points, the 10+ bonus and single-type deductions.",
            "Total score = positive points + bonus − deductions.",
            "Map the score to the exact rating and print the labelled breakdown.",
        ],
        examples=[{"input": "Abcdef1234", "output": "Lower case: 25\nUpper case: 5\nNumeric: 40\nSpecial: 0\nLength bonus: 20\nDeductions: -0\nTotal score: 90\nRating: Very high"}],
        starter=(
            "password = input(\"Password: \")\n\n"
            "# Validate length and allowed characters, score each type, apply deductions and print the rating.\n"
        ),
        tests=[
            _line_test("Mixed 10-character password is Very high", "Abcdef1234\n", "Lower case: 25", "Upper case: 5", "Numeric: 40", "Special: 0", "Length bonus: 20", "Deductions: -0", "Total score: 90", "Rating: Very high"),
            _line_test("Lowercase-only 8 characters", "abcdefgh\n", "Lower case: 40", "Length bonus: 0", "Deductions: -24", "Total score: 16", "Rating: Very low"),
            _line_test("Digits-only 8 characters", "12345678\n", "Numeric: 80", "Deductions: -40", "Total score: 40", "Rating: Low"),
            _line_test("Mixed 8 characters Medium", "Abcdef12\n", "Total score: 50", "Rating: Medium"),
            _line_test("Too short rejected", "Abc123\n", "Password too short."),
            _line_test("Too long rejected", "Abcdef1234567890\n", "Password too long."),
            _line_test("Disallowed character rejected", "Abcdef1@\n", "Invalid character."),
        ],
        static_checks=[
            {"id": "types", "label": "Checks all character types", "pattern": r"islower|isupper|isdigit|lower|upper|digit", "min_count": 2, "hint": "Count lowercase, uppercase, digits and special characters."},
            {"id": "bonus", "label": "Adds 20 for length 10+", "pattern": r"20", "min_count": 1, "hint": "Add 20 points when len(password) >= 10."},
            {"id": "ratings", "label": "Includes the rating thresholds", "pattern": r"Very low|Very high|Medium|High", "min_count": 4, "hint": "Return Very low/Low/Medium/High/Very high from the score."},
            {"id": "deductions", "label": "Applies single-type deductions", "pattern": r"\*\s*3|\*\s*5|-\s*3|-\s*5|only|deduct", "min_count": 1, "hint": "Deduct 3 per char for all-lower/all-upper and 5 per digit for numeric-only."},
        ],
        concepts=["strings", "loops", "conditionals", "validation"],
        facts=facts,
    )
    return {
        "key": "password-rating",
        "topic": "Password Rating",
        "series": "June 2022",
        "source": "Unit 4 June 2022 past paper · password security rating",
        "exam_title": "Password Rating — security scorer",
        "context": context,
        "key_facts": facts,
        "tasks": _tasks("password rating program", code_extra="Check allowed characters and handle every score boundary."),
        "mark_scheme": _mark_scheme(
            "**Length & characters:** reject outside 8–15 and any character outside letters, digits and ! % & * + =.",
            "**Scoring:** +5 lowercase/uppercase, +10 digit/special, +20 for length 10+; −3 lowercase/uppercase-only, −5 digits-only; correct total.",
            "**Rating:** ≤20 Very low, 21–40 Low, 41–70 Medium, 71–80 High, 81+ Very high; breakdown shown.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": py,
    }


def _tpl_supercar() -> dict[str, Any]:
    context = (
        "A supercar experience company wants staff to calculate the cost of experience days. Customers choose up to "
        "5 cars to drive, each including three laps, plus any additional laps at £15 each. The program prints a "
        "personalised itemised bill from the car price list."
    )
    facts = [
        "**Cars & 3-lap price:** Lamborghini Gallardo £59 · Lamborghini Huracan £59 · Ferrari F40 £49 · Porsche Boxster £39 · Audi A5 £39 · BMW i8 £39 · Lotus Elise £30.",
        "**Additional laps:** £15 per additional lap.",
        "**Limits:** maximum 5 cars per customer; customer name, address and phone number required.",
        "**Output:** personalised itemised bill showing customer details, number of cars, which cars were chosen, total additional laps (if any) and total cost to 2 decimal places.",
    ]
    flow = _flow(
        "Supercar experience bill — flowchart",
        "Design the flowchart for the supercar experience calculator. Enter customer details, validate up to 5 cars, look up each car's 3-lap price, add £15 per additional lap and output the itemised bill and total.",
        [
            "Start and End symbols",
            "Input customer name, address and phone",
            "Input number of cars (maximum 5)",
            "Input each chosen car and validate it",
            "Look up the 3-lap car price",
            "Input additional laps and calculate £15 each",
            "Calculate total cost",
            "Output customer details, cars, laps and itemised total",
        ],
        [
            _fc("customer", "INPUT customer name, address and phone", "Add input shapes for customer details.", [r"(name|address|phone)", r"(customer|input)"], "all"),
            _fc("count", "INPUT up to 5 cars", "Validate the number of cars is 1–5.", [r"(car|vehicle)", r"(5|five|max|maximum|between|valid)"], "all"),
            _fc("carlist", "Choose cars from the price list", "Include the supercar names and 3-lap prices.", [r"(lamborghini|ferrari|porsche|audi|bmw|lotus)", r"(59|49|39|30)"], "all"),
            _fc("lookup", "Look up the chosen car price", "Add a process to retrieve each car's cost from the price list.", [r"(price|cost|lookup|list|dictionary|choose|select)"], "process"),
            _fc("laps", "Calculate additional laps at £15 each", "Add input/process for additional laps × £15.", [r"(lap|extra|additional)", r"15"], "all"),
            _fc("total", "Calculate the total cost", "Add a process summing the car costs and additional lap costs.", [r"total", r"(\+|\badd\b|sum|cost)"], "process"),
            _fc("bill", "Output itemised customer bill", "Add OUTPUT shapes for customer details, car count, car names, extra laps and total.", [r"(output|display|print)", r"(total|bill|cost)"], "io"),
        ],
    )
    plan = _plan(
        [
            _pc("normal_car", "Normal: valid car choices at listed prices", r"(Lamborghini|Ferrari|Porsche|Audi|BMW|Lotus)|59|49|39|30", "Add normal tests for listed cars (e.g. Ferrari F40 £49, Lotus Elise £30)."),
            _pc("normal_multiple", "Normal: multiple cars up to 5", r"(2|3|4|5).*(car|vehicle)|car.*(2|3|4|5)|multiple", "Test multiple cars and the 5-car upper limit."),
            _pc("laps", "Normal: additional laps at £15 each", r"(lap|extra|additional).*15|15.*(lap|extra|additional)", "Test zero laps and one or more extra laps at £15."),
            _pc("total", "Total calculated and formatted to 2 dp", r"total|£", "Expect exact itemised totals to 2 decimal places."),
            _pc("invalid_car", "Abnormal: unknown car rejected", r"(unknown|invalid|not on list|unrecognised|unrecognized|not found)", "Test a car not on the price list."),
            _pc("invalid_count", "Abnormal: 0 or more than 5 cars rejected", r"(0|6|more than 5|over 5|maximum|max).*(car|vehicle)?|car.*(0|6|more than 5)", "Test 0 and 6 cars and expect validation feedback."),
        ],
        [
            "8+ tests with normal, abnormal and extreme types",
            "Every car price from the list covered",
            "Boundary 1 car and 5 cars",
            "Zero and multiple additional laps at £15",
            "Unknown car and over-limit rejected",
            "Expected totals exact to 2 decimal places",
        ],
        ["1", "5", "15", "59"],
    )
    py = _python(
        title="Supercar experience calculator",
        description="Calculate an itemised supercar driving experience bill with car prices and extra laps.",
        brief=(
            "Write a Python program for the supercar experience company. Read the number of cars (1–5), then one "
            "line per car with the car name, then the total number of additional laps (0 or more).\n"
            "Prices: Lamborghini Gallardo 59, Lamborghini Huracan 59, Ferrari F40 49, Porsche Boxster 39, Audi A5 39, "
            "BMW i8 39, Lotus Elise 30. Each additional lap is £15. Match car names case-insensitively and reject "
            "unknown cars or counts outside 1–5.\n"
            "Print exactly (2 decimal places):\nCars: <count>\nExtra laps: <laps>\nTotal: £<total>"
        ),
        requirements=[
            "Use a dictionary/price list for the seven cars (case-insensitive matching).",
            "Allow 1–5 cars; reject unknown cars or counts outside the limit.",
            "Add £15 for every additional lap and calculate the total.",
            "Print the Cars, Extra laps and Total labels to 2 decimal places.",
        ],
        examples=[{"input": "2\nFerrari F40\nLotus Elise\n3", "output": "Cars: 2\nExtra laps: 3\nTotal: £124.00"}],
        starter=(
            "prices = {\"lamborghini gallardo\": 59, \"lamborghini huracan\": 59, \"ferrari f40\": 49, "
            "\"porsche boxster\": 39, \"audi a5\": 39, \"bmw i8\": 39, \"lotus elise\": 30}\n"
            "count = int(input(\"Number of cars (1-5): \"))\n"
            "# read each car, validate, add extra laps and print the total\n"
        ),
        tests=[
            _line_test("Ferrari F40 and Lotus Elise plus 3 laps", "2\nFerrari F40\nLotus Elise\n3\n", "Cars: 2", "Extra laps: 3", "Total: £124.00"),
            _line_test("Case-insensitive matching and no extra laps", "2\nlamborghini huracan\nAUDI A5\n0\n", "Cars: 2", "Extra laps: 0", "Total: £98.00"),
            _line_test("Single car with one extra lap", "1\nLotus Elise\n1\n", "Cars: 1", "Extra laps: 1", "Total: £45.00"),
            _line_test("Five cars at the upper limit", "5\nLamborghini Gallardo\nLamborghini Huracan\nFerrari F40\nPorsche Boxster\nBMW i8\n0\n", "Cars: 5", "Total: £245.00"),
            _line_test("Unknown car rejected", "1\nBatmobile\n0\n", "Unknown car"),
        ],
        static_checks=[
            {"id": "prices", "label": "Includes the car price list", "pattern": r"gallardo|huracan|ferrari|porsche|lotus|59|49|39|30", "min_count": 4, "hint": "Store all seven car prices (59, 59, 49, 39, 39, 39, 30)."},
            {"id": "laps", "label": "Charges £15 per extra lap", "pattern": r"\b15\b", "min_count": 1, "hint": "Multiply additional laps by 15."},
            {"id": "loop", "label": "Reads each car in a loop", "pattern": r"\bfor\b|\bwhile\b", "min_count": 1, "hint": "Loop over the number of cars."},
            {"id": "validation", "label": "Rejects counts outside 1–5 / unknown cars", "pattern": r"<\s*1|>\s*5|not in|not found|unknown|1\s*<=|between", "min_count": 1, "hint": "Validate 1–5 cars and check each name is in the price list."},
        ],
        concepts=["dictionaries", "loops", "validation", "formatting"],
        facts=facts,
    )
    return {
        "key": "supercar-hire",
        "topic": "Supercar Hire Calculator",
        "series": "January 2023",
        "source": "Unit 4 January 2023 past paper · supercar experience days",
        "exam_title": "Supercar Hire Calculator — experience bill",
        "context": context,
        "key_facts": facts,
        "tasks": _tasks("supercar experience bill calculator", code_extra="Use a dictionary for the seven car prices and charge extra laps per lap."),
        "mark_scheme": _mark_scheme(
            "**Price list:** all seven 3-lap prices correct; unknown cars rejected; case-insensitive matching is a plus.",
            "**Additional laps:** £15 per lap multiplied correctly and shown on the bill.",
            "**Limits & output:** 1–5 cars, customer details and itemised bill with total to 2 dp.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": py,
    }


def _tpl_parcel() -> dict[str, Any]:
    context = (
        "A parcel collection and delivery service needs a program for staff to calculate the cost of each parcel "
        "in a collection. For each of up to 6 parcels, staff enter dimensions, weight and optional signature/tracking. "
        "The size is the sum of height, length and width; the highest of the size-band and weight-band price is charged."
    )
    facts = [
        "**Parcels:** 1–6 parcels per collection. Size = height + length + width in whole cm.",
        "**Size bands & max weight:** Small <95 cm, max 2 kg → £5.00 · Medium 95–150 cm, max 15 kg → £20.00 · Large 151–450 cm, max 30 kg → £30.00.",
        "**Not collected:** more than 30 kg or size over 450 cm.",
        "**If size and weight imply different prices, apply the highest price.**",
        "**Extras:** signature on delivery £2.00 per parcel · parcel tracking £5.00 per parcel.",
        "**Output:** customer details, number of parcels, each parcel's cost, extras and total collection cost.",
    ]
    flow = _flow(
        "Parcel collection — flowchart",
        "Design the flowchart for the parcel collection calculator. For 1–6 parcels calculate size = height + length + width, check size ≤450 cm and weight ≤30 kg, pick the higher of the size-band and weight-band prices, add optional signature (£2) and tracking (£5), then output the itemised receipt total.",
        [
            "Start and End symbols",
            "Input customer name, address and phone",
            "Input number of parcels (1–6)",
            "For each parcel input height, length, width, weight and extras",
            "Calculate size = height + length + width",
            "Reject parcels over 30 kg or size over 450 cm",
            "Choose the highest of size-band and weight-band prices",
            "Add signature £2 / tracking £5 and output total receipt",
        ],
        [
            _fc("customer", "INPUT customer details", "Add inputs for name, address and phone number.", [r"(name|address|phone)", r"(customer|input)"], "all"),
            _fc("count", "INPUT 1–6 parcels", "Validate number of parcels is 1–6.", [r"(parcel|number)", r"(1|one|6|six|max|between|valid)"], "all"),
            _fc("dimensions", "INPUT height, length and width", "Add inputs for the three dimensions per parcel.", [r"height", r"length", r"width"], "io"),
            _fc("size", "Calculate size = height + length + width", "Add a process summing height, length and width.", [r"size|total", r"(\+|\badd\b|sum)"], "process"),
            _fc("limit", "Reject >30 kg or size >450 cm", "Add a decision rejecting weight over 30 kg or size over 450 cm.", [r"(30|450)", r"(>|over|more than|exceed|reject|not collect|max)"], "decision"),
            _fc("bands", "Choose higher of size and weight prices", "Include the price bands (£5, £20, £30) and highest-price rule.", [r"(small|medium|large|5|20|30)", r"(highest|highest price|max|both|weight|size)"], "all"),
            _fc("extras", "Add signature £2 and tracking £5", "Add optional signature (£2) and tracking (£5) per parcel.", [r"(signature)", r"(tracking)", r"(2|5)"], "all"),
            _fc("receipt", "Output itemised receipt and total", "Add outputs for customer details, parcel count, each parcel and total cost.", [r"(output|display|print)", r"(total|receipt|cost)"], "io"),
        ],
    )
    plan = _plan(
        [
            _pc("small", "Normal: Small parcel under 95 cm / up to 2 kg = £5", r"small|below 95|under 95|< ?95|2\s*kg", "Test a small parcel at £5."),
            _pc("medium", "Normal: Medium 95–150 cm / 15 kg = £20", r"medium|95|150|15\s*kg", "Test a medium parcel at £20."),
            _pc("large", "Normal: Large 151–450 cm / 30 kg = £30", r"large|151|450|30\s*kg", "Test a large parcel at £30."),
            _pc("highest_rule", "Normal: higher of size vs weight price applied", r"(highest|higher|whichever is greater|max).*(price|cost)|(price|cost).*(highest|higher)", "Show a parcel where size and weight give different bands and apply the higher price."),
            _pc("extras", "Optional signature (£2) and tracking (£5)", r"signature|tracking", "Test extras: signature £2, tracking £5 and both."),
            _pc("reject", "Abnormal: parcel over 450 cm or over 30 kg not collected", r"(450|30\s*kg|over 450|above 450|over 30|more than 30).*(reject|not collect|error|refus)|(reject|not collect|error).*(450|30)", "Add abnormal cases over 450 cm and over 30 kg expecting rejection."),
            _pc("bad_type", "Abnormal: non-numeric / invalid quantity", r"(abc|non[- ]?numeric|text|0|7|invalid)", "Test non-numeric input and parcel count outside 1–6."),
        ],
        [
            "8+ tests with normal, abnormal and extreme types",
            "Small, Medium and Large price bands checked",
            "Higher of size-band and weight-band price rule tested",
            "Signature £2 and tracking £5 per parcel checked",
            "Over 30 kg / over 450 cm rejected",
            "Boundary values 95, 150, 450, 2, 15 and 30 kg tested",
        ],
        ["95", "150", "450", "30", "15"],
    )
    py = _python(
        title="Parcel collection receipt calculator",
        description="Price up to six parcels by size and weight, add signature/tracking and print a receipt.",
        brief=(
            "Write a Python program for the parcel service. Read the number of parcels (1–6). Then one line per "
            "parcel: `height,length,width,weight,signature,tracking` where dimensions are cm, weight is kg and the "
            "last two are yes/no.\n"
            "Size = height + length + width. Bands: Small <95 cm or ≤2 kg = £5; Medium 95–150 cm or >2–15 kg = £20; "
            "Large 151–450 cm or >15–30 kg = £30. Use the higher of the size-band and weight-band prices. Reject any "
            "parcel over 30 kg or size >450 cm. Add signature £2 and tracking £5 per parcel when requested.\n"
            "Print one line per parcel: `Parcel <n>: base £<base>, extras £<extras>, total £<total>` then `Total: £<total>`."
        ),
        requirements=[
            "Validate 1–6 parcels; reject size over 450 cm or weight over 30 kg.",
            "Calculate size = height + length + width and find the size-band and weight-band prices.",
            "Charge the higher price, plus £2 signature and £5 tracking per parcel.",
            "Print each parcel line and the overall total to 2 decimal places.",
        ],
        examples=[{"input": "2\n30,20,20,1.5,no,no\n50,30,20,20,yes,yes", "output": "Parcel 1: base £5.00, extras £0.00, total £5.00\nParcel 2: base £30.00, extras £7.00, total £37.00\nTotal: £42.00"}],
        starter=(
            "count = int(input(\"Number of parcels (1-6): \"))\n\n"
            "# For each parcel read h,l,w,weight,signature,tracking\n"
            "# Calculate the higher of size-band and weight-band price, extras and total\n"
        ),
        tests=[
            _line_test("Small parcel and large-by-weight parcel with extras", "2\n30,20,20,1.5,no,no\n50,30,20,20,yes,yes\n", "Parcel 1: base £5.00, extras £0.00, total £5.00", "Parcel 2: base £30.00, extras £7.00, total £37.00", "Total: £42.00"),
            _line_test("Medium size 100 with weight 3kg uses higher medium price", "1\n50,30,20,3,no,no\n", "Parcel 1: base £20.00, extras £0.00, total £20.00", "Total: £20.00"),
            _line_test("Weight band raises price above size band", "1\n20,20,20,20,no,yes\n", "Parcel 1: base £30.00, extras £5.00, total £35.00", "Total: £35.00"),
            _line_test("Tracking only on small parcel", "1\n30,20,20,1.5,no,yes\n", "Parcel 1: base £5.00, extras £5.00, total £10.00"),
            _line_test("Parcel over 30 kg rejected", "1\n30,20,20,35,no,no\n", "not collected"),
            _line_test("Parcel over 450 cm rejected", "2\n200,200,100,10,no,no\n30,20,20,1.5,no,no\n", "not collected"),
        ],
        static_checks=[
            {"id": "bands", "label": "Uses £5, £20 and £30 price bands", "pattern": r"\b(5|20|30)(\.0+)?\b", "min_count": 3, "hint": "Use the Small £5, Medium £20 and Large £30 prices."},
            {"id": "extras", "label": "Adds signature £2 and tracking £5", "pattern": r"signature|tracking|sig\b|track", "min_count": 2, "hint": "Add 2 for signature and 5 for tracking per parcel."},
            {"id": "size", "label": "Sums height, length and width", "pattern": r"height.*length.*width|h\s*\+\s*l\s*\+\s*w|width\s*\+", "min_count": 1, "hint": "size = height + length + width."},
            {"id": "highest", "label": "Uses the higher price", "pattern": r"max\s*\(|>\s*.*price|if.*>\s*.*:", "min_count": 1, "hint": "Take the maximum of the size-band price and weight-band price."},
        ],
        concepts=["loops", "if / elif", "arithmetic", "validation"],
        facts=facts,
    )
    return {
        "key": "parcel-calculator",
        "topic": "Parcel Calculator",
        "series": "June 2023",
        "source": "Unit 4 June 2023 past paper · parcel collection receipt",
        "exam_title": "Parcel Calculator — collection receipt",
        "context": context,
        "key_facts": facts,
        "tasks": _tasks("parcel collection calculator", code_extra="Calculate size from three dimensions and apply the highest band price."),
        "mark_scheme": _mark_scheme(
            "**Bands:** size <95 cm / ≤2 kg £5; 95–150 cm / >2–15 kg £20; 151–450 cm / >15–30 kg £30; highest price wins.",
            "**Limits:** parcels over 30 kg or over 450 cm are not collected; 1–6 parcels per collection.",
            "**Receipt:** customer details, each parcel base/extras with signature £2 and tracking £5, and total.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": py,
    }


def _tpl_games() -> dict[str, Any]:
    context = (
        "A computer games club wants a program to keep a record of a player's scores and show statistics. "
        "The user enters a player ID, the number of games (5–10), then each game's score and time in whole minutes (5–60). "
        "The program displays the player ID, highest score and average time, and writes all the data to a text file."
    )
    facts = [
        "**Player ID** identifies the player. **Games played:** minimum 5, maximum 10.",
        "**Each game:** score achieved and time taken in whole minutes — minimum 5, maximum 60 minutes.",
        "**Output:** display the player ID, the player's highest score and the average length of time spent playing.",
        "**File:** write all data (player ID, scores, times, highest score and average time) to a text file.",
    ]
    flow = _flow(
        "Games club scores — flowchart",
        "Design the flowchart for the computer games club program. Enter the player ID, validate 5–10 games, input each score and time (5–60 whole minutes), find the highest score and average time, output the statistics and write the data to a file.",
        [
            "Start and End symbols",
            "Input player ID",
            "Input and validate number of games 5–10",
            "For each game input score and time (5–60 whole minutes)",
            "Find the highest score",
            "Calculate average time = total minutes ÷ games",
            "Output player ID, highest score and average time",
            "Write all data to a text file",
        ],
        [
            _fc("player", "INPUT player ID", "Add an input shape for the player ID.", [r"(player|id)"], "io"),
            _fc("count", "Validate number of games 5–10", "Add a decision rejecting games outside 5–10.", [r"(game|number)", r"(5|five|10|ten|max|between|valid)"], "decision"),
            _fc("scores", "INPUT score and time for each game", "Add inputs inside a loop for each game's score and time.", [r"(score|points)", r"(time|minutes|mins)"], "io"),
            _fc("time_range", "Validate time 5–60 whole minutes", "Add a decision rejecting times outside 5–60 or non-whole minutes.", [r"(5|60|min|max|range|valid)"], "decision"),
            _fc("highest", "Find the highest score", "Add a process/decision to track the maximum score.", [r"(highest|max|top|best)"], "process"),
            _fc("average", "Calculate the average time", "Add a process: average time = total time ÷ number of games.", [r"(average|mean|total)", r"(÷|/|divide)"], "process"),
            _fc("file", "Write all data to a text file", "Add a document/file-output shape for the text file.", [r"(file|write|save|document|txt)"], "all"),
            _fc("output", "Output player ID, highest score and average time", "Add output shapes for the three required statistics.", [r"(output|display|print)", r"(highest|average|score)"], "io"),
        ],
    )
    plan = _plan(
        [
            _pc("normal_scores", "Normal: 5–10 games with scores and times", r"(5|6|7|8|9|10).*(game)|game.*(5|10)|score", "Add normal games with scores and times in the valid range."),
            _pc("highest", "Highest score identified", r"highest|max|top", "Expect the highest score from the entered games."),
            _pc("average", "Average time calculated", r"average|mean", "Expect average time in whole/decimal minutes."),
            _pc("file", "Data written to a text file", r"\.txt|file|write|scores", "Check all data is written to a text file."),
            _pc("bounds_games", "Boundary: 5 and 10 games; invalid 4/11", r"(4|11|too few|too many|below 5|over 10|invalid).*(game)|game.*(4|11|invalid)", "Test 5, 10 and invalid 4/11 games."),
            _pc("bounds_time", "Boundary: time 5 and 60; invalid 4/61 or decimal", r"(4|61|below 5|over 60|5\s*min|60\s*min|whole).*(time|minute)|time.*(4|61|invalid)", "Test time 5, 60, 4, 61 and a non-integer minute value."),
        ],
        [
            "8+ tests with normal, abnormal and extreme types",
            "Game count boundaries 5 and 10 plus invalid 4/11",
            "Time boundaries 5 and 60 plus invalid 4/61/decimal",
            "Highest score and average time checked",
            "Player ID shown and file output verified",
            "Zero scores and equal scores handled",
        ],
        ["5", "10", "60"],
    )
    py = _python(
        title="Computer games score tracker",
        description="Record a player's game scores and times, then display and save the statistics.",
        brief=(
            "Write a Python program for the computer games club. Read the player ID, the number of games (5–10), "
            "then one line per game: `score,minutes` (minutes must be a whole number 5–60).\n"
            "Calculate the highest score and average time. Reject a game count outside 5–10 or a time outside 5–60.\n"
            "Print exactly:\nPlayer ID: <id>\nScores: <comma-separated scores>\nHighest score: <max>\nAverage time: <avg> minutes\n"
            "Also write the player ID, scores, highest score and average time to `scores.txt`."
        ),
        requirements=[
            "Validate 5–10 games and whole-minute times from 5 to 60.",
            "Store each score and time in a suitable data structure.",
            "Find the highest score and calculate the average time (2 dp).",
            "Print the four lines and save the data to scores.txt.",
        ],
        examples=[{"input": "P123\n5\n120,20\n450,30\n300,25\n200,15\n100,10", "output": "Player ID: P123\nScores: 120, 450, 300, 200, 100\nHighest score: 450\nAverage time: 20.00 minutes"}],
        starter=(
            "player_id = input(\"Player ID: \")\ncount = int(input(\"Number of games (5-10): \"))\n"
            "scores = []\ntimes = []\nfor _ in range(count):\n    score, minutes = input(\"score,minutes: \").split(\",\")\n"
            "    # store and validate\n"
        ),
        tests=[
            _line_test(
                "Five games with exact average and file",
                "P123\n5\n120,20\n450,30\n300,25\n200,15\n100,10\n",
                "Player ID: P123", "Scores: 120, 450, 300, 200, 100", "Highest score: 450", "Average time: 20.00 minutes",
                files=[{"path": "scores.txt", "contains": ["P123", "450", "20.00"]}],
            ),
            _line_test("Ten games at upper limit", "P9\n10\n" + "\n".join(f"{i * 10},{5 if i % 2 == 0 else 60}" for i in range(1, 11)) + "\n", "Player ID: P9", "Highest score: 100", "Average time: 32.50 minutes"),
            _line_test("All zero scores", "Z1\n5\n0,5\n0,5\n0,5\n0,5\n0,5\n", "Highest score: 0", "Average time: 5.00 minutes"),
            _line_test("Four games rejected", "P1\n4\n10,10\n20,10\n30,10\n40,10\n", "between 5 and 10"),
            _line_test("Time 61 rejected", "P1\n5\n10,10\n20,61\n30,10\n40,10\n50,10\n", "between 5 and 60"),
        ],
        static_checks=[
            {"id": "games_range", "label": "Validates games 5–10", "pattern": r"<\s*5|>\s*10|5\s*<=|between 5 and 10", "min_count": 1, "hint": "Reject counts below 5 or above 10."},
            {"id": "time_range", "label": "Validates time 5–60", "pattern": r"<\s*5|>\s*60|5\s*<=.*60|between 5 and 60", "min_count": 1, "hint": "Reject times below 5 or above 60."},
            {"id": "highest", "label": "Finds the highest score", "pattern": r"max\s*\(|highest", "min_count": 1, "hint": "Use max(scores) or track the highest score."},
            {"id": "average", "label": "Averages the times", "pattern": r"sum\s*\(.*\)\s*/\s*len|average", "min_count": 1, "hint": "average = sum(times) / count."},
            {"id": "file", "label": "Writes scores.txt", "pattern": r"scores\.txt|open\s*\(", "min_count": 1, "hint": "Write the data to scores.txt."},
        ],
        concepts=["lists", "loops", "aggregation", "file output"],
        facts=facts,
    )
    return {
        "key": "computer-games-scores",
        "topic": "Computer Games Scores",
        "series": "January 2024",
        "source": "Unit 4 January 2024 past paper · computer games club stats",
        "exam_title": "Computer Games Scores — player statistics",
        "context": context,
        "key_facts": facts,
        "tasks": _tasks("computer games score tracker", code_extra="Validate game count and minutes, then write scores.txt."),
        "mark_scheme": _mark_scheme(
            "**Inputs & limits:** player ID, 5–10 games, each with score and whole-minute time 5–60; invalid data rejected.",
            "**Statistics:** highest score and average time calculated accurately; zero/equal scores handled.",
            "**Output & file:** player ID, highest score, average time displayed; all data written to a text file.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": py,
    }


def _tpl_mobile() -> dict[str, Any]:
    context = (
        "A telecommunications company wants staff to quote businesses for buying smartphones. "
        "Staff enter company name, contact number, quantity (5–100 in multiples of 5), phone type and set-up option. "
        "The program prints a detailed itemised quotation including VAT at 20%."
    )
    facts = [
        "**Quantity:** minimum 5, maximum 100 smartphones, bought in multiples of 5.",
        "**Phone prices (each):** Basic £250 · Standard £450 · Superior £950.",
        "**Set-up options (per smartphone):** Option A (up to 5 apps) £30 · Option B (up to 10 apps) £50.",
        "**Totals:** phone price = quantity × phone cost; set-up cost = quantity × option cost; subtotal = phones + set-up.",
        "**VAT:** 20% of subtotal. **Output:** company details, quantity, phone price, set-up cost, total, VAT and total incl. VAT.",
    ]
    flow = _flow(
        "Smartphone quotation — flowchart",
        "Design the flowchart for the business smartphone quotation program. Input company details, validate quantity 5–100 in multiples of 5, look up phone and set-up costs, calculate phone cost, set-up cost, subtotal, 20% VAT and grand total, then output an itemised quotation.",
        [
            "Start and End symbols",
            "Input company name and contact number",
            "Input quantity and validate 5–100 multiple of 5",
            "Input phone type (Basic/Standard/Superior)",
            "Input set-up option A or B",
            "Calculate phone cost and set-up cost",
            "Calculate subtotal, 20% VAT and total incl. VAT",
            "Output detailed itemised quotation",
        ],
        [
            _fc("details", "INPUT company name and contact number", "Add input shapes for company name and contact number.", [r"(company|business)", r"(contact|phone|number)"], "io"),
            _fc("quantity", "Validate quantity 5–100 multiple of 5", "Add a decision rejecting quantities outside 5–100 or not in multiples of 5.", [r"(5|100|multiple|quantity)"], "decision"),
            _fc("phonetype", "Choose Basic/Standard/Superior prices", "Include £250 Basic, £450 Standard and £950 Superior.", [r"(basic|standard|superior)", r"(250|450|950)"], "all"),
            _fc("setup", "Choose set-up Option A £30 or B £50", "Include Option A (£30) and Option B (£50).", [r"(option\s*[ab]|setup|set-up|apps)", r"(30|50)"], "all"),
            _fc("phonecost", "Calculate phone cost = quantity × price", "Add a process multiplying quantity by the phone price.", [r"(phone|handset|quantity).*(\*|×|x)|(\*|×|x).*(phone|price)"], "process"),
            _fc("setupcost", "Calculate set-up cost = quantity × option", "Add a process multiplying quantity by the set-up option cost.", [r"(setup|set-up).*(\*|×|x)|(\*|×|x).*(setup|option)"], "process"),
            _fc("vat", "Calculate 20% VAT and grand total", "Add processes for VAT at 20% of subtotal and total including VAT.", [r"(20\s*%|0\.2\b|1\.2\b|vat)", r"(total|subtotal)"], "all"),
            _fc("quote", "Output itemised quotation", "Add outputs for company details, quantity, phone cost, set-up, total, VAT and total incl. VAT.", [r"(output|display|print)", r"(total|vat|quote)"], "io"),
        ],
    )
    plan = _plan(
        [
            _pc("normal_basic", "Normal: Basic £250 phone quote", r"basic|250", "Add a normal Basic phone quote test."),
            _pc("normal_standard", "Normal: Standard £450 phone quote", r"standard|450", "Add a normal Standard phone quote test."),
            _pc("normal_superior", "Normal: Superior £950 phone quote", r"superior|950", "Add a normal Superior phone quote test."),
            _pc("setup", "Set-up Option A £30 and B £50", r"(option\s*[ab]|setup|set-up)", "Test both set-up options and check per-phone set-up cost."),
            _pc("vat", "VAT at 20% and total incl. VAT", r"vat|20\s*%|1\.2", "Expect subtotal, VAT at 20% and total including VAT."),
            _pc("bounds", "Boundaries: quantity 5, 100; invalid 4, 101, non-multiple", r"(5|100|4|7|11|101|multiple).*(smartphone|phone|quantity)?|quantity.*(4|7|101|multiple)", "Test quantities 5 and 100, and invalid 4, 101 and non-multiples of 5."),
            _pc("invalid", "Abnormal: invalid phone type / set-up option", r"(invalid|unknown|option c|phone type|not valid)", "Add tests for an unknown phone type or set-up option."),
        ],
        [
            "8+ tests with normal, abnormal and extreme types",
            "All three phone prices £250 / £450 / £950 covered",
            "Set-up Option A £30 and Option B £50 checked",
            "Quantity boundaries 5, 100 and multiple-of-5 rule",
            "VAT 20% and itemised totals exact to 2 dp",
            "Invalid type/option rejected",
        ],
        ["5", "100", "250", "450", "950"],
    )
    py = _python(
        title="Business smartphone quotation",
        description="Build an itemised smartphone quote with phone prices, set-up costs and 20% VAT.",
        brief=(
            "Write a Python program for the telecoms company. Read the company name, contact number, quantity "
            "(5–100 in multiples of 5), phone type (`Basic`, `Standard` or `Superior`) and set-up option (`A` or `B`).\n"
            "Prices per phone: Basic 250, Standard 450, Superior 950. Set-up per phone: A 30, B 50. "
            "VAT is 20% of the subtotal. Reject an invalid quantity (outside 5–100 or not a multiple of 5), phone type or option.\n"
            "Print exactly (2 decimal places):\nCompany: <name> (<contact>)\nQuantity: <qty>\nPhone price: £<phones>\n"
            "Set-up: £<setup>\nSubtotal: £<subtotal>\nVAT: £<vat>\nTotal including VAT: £<total>"
        ),
        requirements=[
            "Validate quantity 5–100 and divisible by 5, plus valid phone type and option.",
            "Calculate phone price = quantity × phone cost and set-up = quantity × option cost.",
            "Calculate subtotal, VAT at 20% and total including VAT.",
            "Print all seven labelled lines to 2 decimal places.",
        ],
        examples=[{"input": "Acme Ltd\n01234 567890\n10\nSuperior\nB", "output": "Company: Acme Ltd (01234 567890)\nQuantity: 10\nPhone price: £9500.00\nSet-up: £500.00\nSubtotal: £10000.00\nVAT: £2000.00\nTotal including VAT: £12000.00"}],
        starter=(
            "company = input(\"Company name: \").strip()\ncontact = input(\"Contact number: \").strip()\n"
            "quantity = int(input(\"Quantity (5-100 in multiples of 5): \"))\nphone_type = input(\"Phone type (Basic/Standard/Superior): \").strip().lower()\n"
            "option = input(\"Set-up option (A/B): \").strip().upper()\n\n# Validate, calculate and print the quotation\n"
        ),
        tests=[
            _line_test("10 Superior phones option B", "Acme Ltd\n01234 567890\n10\nSuperior\nB\n", "Company: Acme Ltd (01234 567890)", "Quantity: 10", "Phone price: £9500.00", "Set-up: £500.00", "Subtotal: £10000.00", "VAT: £2000.00", "Total including VAT: £12000.00"),
            _line_test("5 Basic phones option A", "Small Co\n555\n5\nBasic\nA\n", "Phone price: £1250.00", "Set-up: £150.00", "Subtotal: £1400.00", "VAT: £280.00", "Total including VAT: £1680.00"),
            _line_test("100 Standard phones option A", "Big Co\n999\n100\nStandard\nA\n", "Phone price: £45000.00", "Set-up: £3000.00", "Subtotal: £48000.00", "VAT: £9600.00", "Total including VAT: £57600.00"),
            _line_test("Quantity not a multiple of 5 rejected", "Acme\n123\n7\nBasic\nA\n", "multiples of 5"),
            _line_test("Unknown option rejected", "Acme\n123\n10\nBasic\nC\n", "Option A or B"),
        ],
        static_checks=[
            {"id": "phone_prices", "label": "Uses all phone prices", "pattern": r"250|450|950", "min_count": 3, "hint": "Basic 250, Standard 450, Superior 950."},
            {"id": "setup_prices", "label": "Uses both set-up option prices", "pattern": r"30|50", "min_count": 2, "hint": "Option A costs 30 and Option B costs 50 per phone."},
            {"id": "multiple5", "label": "Checks quantity is a multiple of 5", "pattern": r"%\s*5|%\s*5\s*==|divisible|multiple of 5", "min_count": 1, "hint": "Reject quantities where quantity % 5 != 0."},
            {"id": "vat", "label": "Applies 20% VAT", "pattern": r"0\.2\b|20\s*/\s*100|\*\s*1\.2", "min_count": 1, "hint": "VAT = subtotal * 0.20."},
        ],
        concepts=["dictionaries", "validation", "arithmetic", "f-strings"],
        facts=facts,
    )
    return {
        "key": "mobile-phone-price",
        "topic": "Mobile Phone Price Calculator",
        "series": "June 2024",
        "source": "Unit 4 June 2024 past paper · business smartphone quotes",
        "exam_title": "Mobile Phone Price Calculator — business quote",
        "context": context,
        "key_facts": facts,
        "tasks": _tasks("smartphone quotation calculator", code_extra="Validate the quantity (5–100 in multiples of 5), phone type and set-up option."),
        "mark_scheme": _mark_scheme(
            "**Prices:** Basic £250, Standard £450, Superior £950; set-up A £30, B £50 per phone; quantity 5–100 in multiples of 5.",
            "**Totals:** phone cost + set-up = subtotal; VAT 20%; total incl. VAT correct to 2 dp.",
            "**Output & validation:** detailed itemised quote with company details; invalid quantity/type/option rejected.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": py,
    }


def _tpl_username() -> dict[str, Any]:
    context = (
        "A company wants a program to create a user ID and temporary password for a new customer. "
        "The customer enters first name, last name and date of birth (dd/mm/yyyy) and must be at least 18. "
        "The user ID combines the first three letters of each name (padded with x if shorter) and the birth year; "
        "the temporary password is eight random characters with upper case, lower case and a digit."
    )
    facts = [
        "**Customer details:** first name, last name and date of birth in `dd/mm/yyyy` format.",
        "**Age:** customer must be at least 18 (no maximum age). Reject younger customers.",
        "**User ID:** first 3 letters of first name + first 3 letters of last name + 4-digit birth year. Names shorter than 3 characters are padded with `x`.",
        "**Temporary password:** 8 characters, random, containing at least one uppercase letter, one lowercase letter and one digit (e.g. `Ab3kP9xz`).",
        "**Output:** customer's full name, user ID and temporary password.",
    ]
    flow = _flow(
        "Username & password generator — flowchart",
        "Design the flowchart for the new-customer account generator. Read first name, last name and date of birth, validate the format and age (18+), build the user ID (3 letters + 3 letters + year, padding short names with x), generate an 8-character password with upper, lower and digit, then output full name, user ID and password.",
        [
            "Start and End symbols",
            "INPUT first name, last name and date of birth (dd/mm/yyyy)",
            "Validate date format and age at least 18",
            "Build first 3 letters of first name (pad with x)",
            "Build first 3 letters of last name (pad with x)",
            "Append 4-digit birth year to user ID",
            "Generate 8-character password with upper, lower and digit",
            "Output full name, user ID and temporary password",
        ],
        [
            _fc("details", "INPUT first name, last name and DOB", "Add inputs for first name, last name and date of birth.", [r"(first|surname|last)", r"(birth|dob|date)"], "io"),
            _fc("age", "Validate age at least 18", "Add a decision rejecting customers younger than 18.", [r"(age|18|year|dob|birth)"], "decision"),
            _fc("first3", "Take first 3 letters of first name", "Add a process for the first three letters, padding with x if shorter.", [r"(first|3|three|substring|left|prefix|pad|x)"], "process"),
            _fc("last3", "Take first 3 letters of last name", "Add a process for the last name's first three letters with x padding.", [r"(last|surname|3|three|substring|left|prefix|pad)"], "process"),
            _fc("year", "Append the birth year", "Add a process appending the 4-digit year to the user ID.", [r"(year|yyyy|birth)"], "process"),
            _fc("password", "Generate 8-character password with upper, lower and digit", "Add a process generating 8 random chars including upper, lower and digit.", [r"(password|8|eight|random|upper|lower|digit)"], "process"),
            _fc("output", "Output full name, user ID and password", "Add output shapes for full name, user ID and temporary password.", [r"(output|display|print)", r"(user\s*id|password|full name)"], "io"),
        ],
    )
    plan = _plan(
        [
            _pc("normal_userid", "Normal: user ID = 3 letters + 3 letters + year", r"user\s*id|first three|first 3|year", "Add a normal case with exact user ID."),
            _pc("short_names", "Boundary: short names padded with x", r"(short|pad|x{1,3}|less than 3|fewer than 3)", "Test names shorter than 3 letters and x padding."),
            _pc("password", "Normal: 8-character password with upper, lower and digit", r"password|8\s*char|uppercase|lowercase|digit", "Check password length 8 and mixed character types."),
            _pc("age_valid", "Boundary: customer exactly 18 accepted", r"18|eighteen|birthday", "Test a customer exactly 18 (valid) versus 17 (rejected)."),
            _pc("date_invalid", "Abnormal: invalid date / date format", r"(31/02|invalid date|format|dd/mm/yyyy|wrong format)", "Test an invalid date or wrong date format."),
            _pc("age_invalid", "Abnormal: under-18 customer rejected", r"(17|under 18|below 18|too young|underage)", "Test a customer under 18 and expect rejection."),
        ],
        [
            "8+ tests with normal, abnormal and extreme types",
            "User ID exact for normal names",
            "Short name x-padding boundary tested",
            "Age 18 boundary, 17 rejected and no maximum age",
            "Invalid date format rejected",
            "Password 8 characters with upper, lower and digit",
        ],
        ["18", "17", "8", "3"],
    )
    py = _python(
        title="Username and password generator",
        description="Create a customer user ID from their name and birth year, and generate an 8-character temporary password.",
        brief=(
            "Write a Python program for new customer accounts. Read the first name, last name and date of birth "
            "(`dd/mm/yyyy`) on separate lines.\n"
            "Reject invalid dates (including months outside 1–12 or impossible days) and customers under 18 with an "
            "error message. Build the user ID as lowercase: first three letters of the first name + first three "
            "letters of the last name (pad any short name with `x`) + 4-digit birth year.\n"
            "Generate an 8-character password containing at least one uppercase letter, one lowercase letter and one "
            "digit (letters and digits only).\n"
            "Print exactly:\nFull name: <first> <last>\nUser ID: <userid>\nTemporary password: <password>"
        ),
        requirements=[
            "Parse dd/mm/yyyy, reject invalid dates and customers younger than 18 (use today's date).",
            "Build the lowercase user ID with 3+3 letters and x padding for short names, plus the birth year.",
            "Generate an 8-character password with at least one upper, lower and digit.",
            "Print Full name, User ID and Temporary password exactly once.",
        ],
        examples=[{"input": "Alex\nSmith\n15/08/1990", "output": "Full name: Alex Smith\nUser ID: alesmi1990\nTemporary password: Ab3kP9xz"}],
        starter=(
            "from datetime import date\nimport random\n\nfirst = input(\"First name: \").strip()\n"
            "last = input(\"Last name: \").strip()\ndob = input(\"Date of birth (dd/mm/yyyy): \").strip()\n\n"
            "# Validate date and age, build the user ID and generate an 8-character password\n"
        ),
        tests=[
            _line_test("Adult with standard names", "Alex\nSmith\n15/08/1990\n", "Full name: Alex Smith", "User ID: alesmi1990", regex=[r"Temporary password:\s*(?=[A-Za-z0-9]{8}\b)(?=.*(?-i:[A-Z]))(?=.*(?-i:[a-z]))(?=.*\d)[A-Za-z0-9]{8}"]),
            _line_test("Short names padded with x", "Jo\nLi\n01/01/2000\n", "Full name: Jo Li", "User ID: joxlix2000", regex=[r"Temporary password:\s*(?=[A-Za-z0-9]{8}\b)(?=.*(?-i:[A-Z]))(?=.*(?-i:[a-z]))(?=.*\d)[A-Za-z0-9]{8}"]),
            _line_test("Lowercase input normalised for ID", "alex\nSMITH\n15/08/1990\n", "Full name: alex SMITH", "User ID: alesmi1990"),
            _line_test("Under 18 rejected", "Alex\nSmith\n01/01/2015\n", "at least 18"),
            _line_test("Invalid date format rejected", "Alex\nSmith\n99/13/1990\n", "valid date"),
        ],
        static_checks=[
            {"id": "datetime", "label": "Parses the date of birth", "pattern": r"datetime|strptime|split\(\"/\"\)|split\('/'\)", "min_count": 1, "hint": "Parse dd/mm/yyyy with datetime.strptime(..., '%d/%m/%Y') or split."},
            {"id": "age", "label": "Checks age at least 18", "pattern": r"\b18\b", "min_count": 1, "hint": "Compare the customer's age to 18."},
            {"id": "pad", "label": "Pads short names with x", "pattern": r"ljust|\.x|ljust\s*\(\s*3|pad|:\s*<3|x\"\s*\*", "min_count": 1, "hint": "Use name[:3].ljust(3, 'x') for each part."},
            {"id": "password", "label": "Generates an 8-character password", "pattern": r"random|choice|randint|sample", "min_count": 1, "hint": "Use random.choice/randint to build an 8-character password."},
            {"id": "password_mix", "label": "Ensures uppercase, lowercase and digit", "pattern": r"isupper|islower|isdigit|ascii_uppercase|string\.ascii_letters|any\(", "min_count": 2, "hint": "Include at least one uppercase, one lowercase and one digit, or retry until checks pass."},
        ],
        concepts=["dates", "strings", "random", "validation"],
        facts=facts,
    )
    return {
        "key": "username-password",
        "topic": "Username Password Generator",
        "series": "January 2025",
        "source": "Unit 4 January 2025 past paper · new customer account generator",
        "exam_title": "Username Password Generator — customer accounts",
        "context": context,
        "key_facts": facts,
        "tasks": _tasks("username and password generator", code_extra="Parse and validate the date of birth and pad short names with x."),
        "mark_scheme": _mark_scheme(
            "**User ID:** first 3 letters + first 3 letters + birth year; short names padded with x; lowercase/consistent case.",
            "**Age & date:** dd/mm/yyyy parsed and validated; under-18 rejected; exactly 18 accepted.",
            "**Password:** 8 random characters containing at least one uppercase, one lowercase and one digit; outputs shown.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": py,
    }


def _tpl_race() -> dict[str, Any]:
    context = (
        "A local elite athletics academy wants a program for the coach to record 100 m race times "
        "for 4–8 athletes in lane order, choose male or female athletes, display finishing times from fastest to slowest "
        "to two decimal places and alert the coach when a World, European or British record is achieved."
    )
    facts = [
        "**Athletes:** minimum 4, maximum 8 per race. Choose male or female athletes.",
        "**Men's records:** World 9.58 · European 9.86 · British 9.87 seconds.",
        "**Women's records:** World 10.49 · European 10.73 · British 10.99 seconds.",
        "**Times:** entered in lane order and displayed from fastest (lowest) to slowest to two decimal places.",
        "**Record alert:** display a message when a time equals or beats the World, European or British record for that gender.",
    ]
    flow = _flow(
        "Race times record — flowchart",
        "Design the flowchart for the 100 m race program. Choose male/female, validate 4–8 athletes, enter times in lane order, sort fastest to slowest to 2 dp, check each time against the World/European/British records and output the sorted times plus any record alert.",
        [
            "Start and End symbols",
            "INPUT gender (male/female) and athlete count 4–8",
            "INPUT finishing times in lane order",
            "Validate times are positive numbers",
            "Sort times fastest to slowest",
            "Compare against World/European/British record times",
            "Display alert when a record is achieved",
            "Output sorted times to 2 decimal places and END",
        ],
        [
            _fc("gender", "INPUT male or female", "Add an input/decision for choosing male or female athletes.", [r"(male|female|gender)"], "all"),
            _fc("count", "Validate 4–8 athletes", "Add a decision rejecting counts outside 4–8.", [r"(4|four|8|eight|min|max|between)"], "decision"),
            _fc("times", "INPUT finishing times in lane order", "Add input shapes for each athlete's finishing time.", [r"(time|finish|second)", r"(lane|athlete|runner)"], "io"),
            _fc("sort", "Sort fastest to slowest", "Add a process sorting times ascending (lowest time is fastest).", [r"(sort|order|fastest|ascending|slowest)"], "all"),
            _fc("format", "Format times to 2 decimal places", "Show two decimal places in the output.", [r"(2\s*dp|two decimal|2 decimal|decimal places|\.2f|round\()"], "all"),
            _fc("records", "Compare with World/European/British records", "Include the six record times (9.58/10.49, 9.86/10.73, 9.87/10.99).", [r"(world|european|british|9\.58|10\.49|9\.86|10\.73|9\.87|10\.99)"], "all"),
            _fc("alert", "Display a record alert", "Add an output when a time beats or equals a record.", [r"(output|display|print|alert|record|message)"], "io"),
        ],
    )
    plan = _plan(
        [
            _pc("normal_times", "Normal: 4–8 athletes times sorted fastest to slowest", r"(4|5|6|7|8).*(athlete|runner)|athlete.*(4|8)|sort|fastest", "Add normal races with 4–8 athletes and check sorted 2 dp times."),
            _pc("men_records", "Record: men's 9.58 / 9.86 / 9.87 record", r"9\.58|9\.86|9\.87|world.*men|men.*record", "Test a men's record time and expect the correct record alert."),
            _pc("women_records", "Record: women's 10.49 / 10.73 / 10.99 record", r"10\.49|10\.73|10\.99|women.*record", "Test a women's record time and expect the correct record alert."),
            _pc("no_record", "Normal: no record achieved", r"no record|not.*record|slower", "Test a time slower than the British record and ensure no alert."),
            _pc("bounds_count", "Boundary: 3 and 9 athletes rejected", r"(3|9|too few|too many|below 4|over 8|outside).*(athlete|runner)|athlete.*(3|9|invalid)", "Add abnormal tests for fewer than 4 or more than 8 athletes."),
            _pc("bad_type", "Abnormal: non-numeric / negative time", r"(abc|non[- ]?numeric|negative|-\d|text|invalid.*time)", "Test non-numeric and negative times."),
        ],
        [
            "8+ tests with normal, abnormal and extreme types",
            "Sorted finish order to 2 decimal places",
            "Men's and women's record thresholds tested",
            "No-record case tested",
            "4 and 8 athlete boundaries plus 3/9 rejected",
            "Non-numeric input rejected",
        ],
        ["9.58", "9.86", "9.87", "10.49", "10.73", "10.99", "4", "8"],
    )
    py = _python(
        title="100m race times recorder",
        description="Sort 100 m finishing times and alert when a World, European or British record is achieved.",
        brief=(
            "Write a Python program for the athletics coach. Read the race gender (`male` or `female`), the number "
            "of athletes (4–8) and one finishing time per line in lane order.\n"
            "Print the times sorted fastest to slowest to 2 decimal places, one per line as `1. 9.58`. "
            "For each time that equals or beats a record, print a record message: "
            "`World, European and British record!` if <= World, `European and British record!` if <= European but > World, "
            "`British record!` if <= British but > European. Reject bad gender, counts outside 4–8 and non-positive times.\n"
            "Records — Men: World 9.58, European 9.86, British 9.87. Women: World 10.49, European 10.73, British 10.99."
        ),
        requirements=[
            "Validate gender, athlete count (4–8) and positive numeric times.",
            "Use the correct men's and women's record thresholds.",
            "Sort ascending (fastest first) and format each time to 2 decimal places.",
            "Print the appropriate World/European/British record message for qualifying times.",
        ],
        examples=[{"input": "male\n4\n10.12\n9.86\n9.90\n9.58", "output": "1. 9.58\n2. 9.86\n3. 9.90\n4. 10.12\nWorld, European and British record!\nEuropean and British record!"}],
        starter=(
            "gender = input(\"Gender (male/female): \").strip().lower()\ncount = int(input(\"Number of athletes (4-8): \"))\n"
            "times = []\nfor _ in range(count):\n    times.append(float(input(\"Finishing time: \")))\n\n"
            "# Sort, print and check records\n"
        ),
        tests=[
            _line_test("Men's records and sorted times", "male\n4\n10.12\n9.86\n9.90\n9.58\n", "1. 9.58", "2. 9.86", "3. 9.90", "4. 10.12", "World, European and British record!", "European and British record!"),
            _line_test("Women's British record alert", "female\n4\n11.20\n10.99\n11.40\n11.00\n", "1. 10.99", "2. 11.00", "3. 11.20", "4. 11.40", "British record!"),
            _line_test("No record achieved", "female\n4\n11.50\n11.80\n12.00\n11.90\n", "1. 11.50", "4. 12.00"),
            _line_test("Three athletes rejected", "male\n3\n10.1\n10.2\n10.3\n", "between 4 and 8"),
            _line_test("Bad gender rejected", "mixed\n4\n10.1\n10.2\n10.3\n10.4\n", "male or female"),
        ],
        static_checks=[
            {"id": "men_records", "label": "Uses the men's record times", "pattern": r"9\.58|9\.86|9\.87", "min_count": 3, "hint": "Men's records: 9.58, 9.86, 9.87."},
            {"id": "women_records", "label": "Uses the women's record times", "pattern": r"10\.49|10\.73|10\.99", "min_count": 3, "hint": "Women's records: 10.49, 10.73, 10.99."},
            {"id": "sort", "label": "Sorts times fastest first", "pattern": r"sort|sorted|\.sort\(", "min_count": 1, "hint": "Sort the times ascending."},
            {"id": "format", "label": "Formats times to 2 decimal places", "pattern": r":\.2f|round\([^)]*,\s*2\)", "min_count": 1, "hint": "Print times with :.2f formatting."},
        ],
        concepts=["lists", "sorting", "conditionals", "formatting"],
        facts=facts,
    )
    return {
        "key": "race-times",
        "topic": "Race Times Record",
        "series": "June 2018",
        "source": "Unit 4 June 2018 past paper · 100 m race times",
        "exam_title": "Race Times Record — 100 m results",
        "context": context,
        "key_facts": facts,
        "tasks": _tasks("100 m race times program", code_extra="Compare each time against the six record thresholds for the chosen gender."),
        "mark_scheme": _mark_scheme(
            "**Records:** men's 9.58/9.86/9.87 and women's 10.49/10.73/10.99; alert when a time equals or beats a record.",
            "**Order & format:** times sorted fastest to slowest, displayed to 2 decimal places.",
            "**Validation:** 4–8 athletes, male/female choice, numeric positive times; record message is clear.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": py,
    }


def _tpl_maths_quiz() -> dict[str, Any]:
    context = (
        "A school wants a program to help pupils learn simple mathematics. A pupil enters their name and age (6–10) "
        "and chooses addition or subtraction. The program asks five questions using numbers from 1 to 10, ensures "
        "subtraction never gives a negative answer, marks each response, and reports the pupil's name, age and total correct."
    )
    facts = [
        "**Pupil details:** name and age — minimum 6, maximum 10.",
        "**Test choice:** addition or subtraction.",
        "**Questions:** five questions; each number on either side of the calculation is from 1 to 10 inclusive.",
        "**No negatives:** subtraction questions must never result in a negative number.",
        "**Feedback & summary:** show correct/incorrect after each answer, then display the pupil's name, age and total number answered correctly (0–5).",
    ]
    flow = _flow(
        "Maths quiz — flowchart",
        "Design the flowchart for the simple maths quiz. Input pupil name and age (6–10), choose addition or subtraction, generate five questions using numbers 1–10 (no negative subtraction results), accept answers, give feedback and display name, age and score at the end.",
        [
            "Start and End symbols",
            "INPUT pupil name and age (validate 6–10)",
            "INPUT test type addition or subtraction",
            "Generate/ask five questions using 1–10",
            "Ensure subtraction results are not negative",
            "Accept answer and show correct/incorrect",
            "Track total correct answers out of 5",
            "Output pupil name, age and total correct",
        ],
        [
            _fc("pupil", "INPUT pupil name and age", "Add inputs for the pupil's name and age.", [r"(name|age|pupil)"], "io"),
            _fc("age", "Validate age 6–10", "Add a decision rejecting ages outside 6–10.", [r"(6|10|min|max|between)"], "decision"),
            _fc("type", "Choose addition or subtraction", "Add an input/decision for addition or subtraction (or both if mixed).", [r"(addition|subtraction|add|subtract|\+|-)"], "all"),
            _fc("five", "Ask five questions", "Add a loop/counter for five questions.", [r"(five|5|question|count)"], "all"),
            _fc("numbers", "Use numbers 1–10", "Generate each operand between 1 and 10 inclusive.", [r"(10|1|random|number)"], "all"),
            _fc("nonnegative", "Prevent negative subtraction answers", "Add a decision/process ensuring subtraction results are never negative.", [r"(negative|non-negative|>=|≥|swap|larger|smaller|bigger)"], "decision"),
            _fc("feedback", "Show correct/incorrect feedback", "Output feedback after each answer.", [r"(correct|incorrect|feedback|right|wrong)"], "all"),
            _fc("summary", "Output name, age and total correct", "Add outputs for name, age and total answered correctly.", [r"(output|display|print)", r"(total|correct|score|age)"], "io"),
        ],
    )
    plan = _plan(
        [
            _pc("normal_addition", "Normal: addition questions within 1–10", r"addition|add|\+", "Add a normal addition test with operands 1–10."),
            _pc("normal_subtraction", "Normal: subtraction with no negative result", r"subtraction|subtract|-|negative", "Test subtraction and check no question gives a negative answer."),
            _pc("answers", "Correct and incorrect answers give feedback", r"correct|incorrect|right|wrong|feedback", "Check feedback for both correct and incorrect responses."),
            _pc("final_score", "Final summary: name, age and score out of 5", r"(0|1|2|3|4|5).*(correct|score)|out of 5|total", "Expect name, age and total correct out of 5."),
            _pc("bounds_age", "Boundary: age 6 and 10; invalid 5/11", r"(6|10|5|11|under|over).*(age|year)|age.*(5|6|10|11)", "Test age 6 and 10, and invalid 5 and 11."),
            _pc("invalid_type", "Abnormal: invalid test type rejected", r"(multiplication|division|invalid|unknown).*(test|type|option)|invalid.*(test|choice)", "Add an invalid test type choice."),
        ],
        [
            "8+ tests with normal, abnormal and extreme types",
            "Addition and subtraction paths covered",
            "No negative subtraction result bounds",
            "Five questions and 0–5 score checked",
            "Age 6–10 boundaries and invalid age rejected",
            "Feedback after each answer plus final summary",
        ],
        ["6", "10", "5", "1"],
    )
    return {
        "key": "maths-quiz",
        "topic": "Primary Maths Quiz",
        "series": "June 2025",
        "source": "Unit 4 June 2025 past paper · simple maths quiz",
        "exam_title": "Primary Maths Quiz — addition & subtraction",
        "context": context,
        "key_facts": facts,
        "tasks": _tasks("primary maths quiz program", code_extra="Track the number of correct answers and print a final summary."),
        "mark_scheme": _mark_scheme(
            "**Quiz logic:** five questions, operands 1–10, subtraction never negative, correct/incorrect feedback.",
            "**Pupil data:** name and age validated 6–10, test type addition/subtraction.",
            "**Summary:** display pupil's name, age and total correct out of five at the end.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": None,
    }


def _tpl_typing() -> dict[str, Any]:
    context = (
        "A company wants a program to test a user's typing speed and accuracy. "
        "The user enters first name, last name and how many random characters to generate. "
        "The program shows the random characters, lets the user type them, times the response and reports the full name, "
        "time taken and number of characters entered correctly."
    )
    facts = [
        "**User details:** first name, last name and the number of random characters the program should generate.",
        "**Random group:** generate and display the requested number of random characters.",
        "**Typing step:** user types the characters; calculate the time taken to enter the group.",
        "**Accuracy:** calculate the number of characters entered correctly.",
        "**Output:** display the user's full name, time taken and number of characters entered correctly.",
    ]
    flow = _flow(
        "Typing speed test — flowchart",
        "Design the flowchart for the typing test. Input first name, last name and number of characters; generate and display random characters; time the user's entry; count correct characters; output full name, time taken and correct characters.",
        [
            "Start and End symbols",
            "INPUT first name, last name and character count",
            "Validate character count is a positive whole number",
            "Generate and display random characters",
            "Start timer and INPUT user's typed characters",
            "Stop timer and count matching characters",
            "Output full name, time taken and correct count",
        ],
        [
            _fc("names", "INPUT first name and last name", "Add inputs for first and last name.", [r"(first|last|name)"], "io"),
            _fc("count", "INPUT number of characters", "Add input for the number of characters and validate it is positive.", [r"(character|number|count|length)"], "io"),
            _fc("random", "Generate random characters", "Add a process to generate the random group of characters.", [r"(random|generate|character)"], "process"),
            _fc("display", "Display the characters", "Add an output shape showing the generated characters.", [r"(output|display|print|screen)", r"(character|group|display)"], "io"),
            _fc("timer", "Time the user's entry", "Add start/stop timing around the input.", [r"(time|timer|start|stop|second)"], "process"),
            _fc("accuracy", "Count correctly entered characters", "Add a process comparing each typed character with the generated character.", [r"(correct|match|accuracy|compare|count)"], "process"),
            _fc("output", "Output full name, time and correct count", "Add outputs for full name, time taken and number correct.", [r"(output|display|print)", r"(time|correct|name)"], "io"),
        ],
    )
    plan = _plan(
        [
            _pc("normal_match", "Normal: characters typed correctly", r"correct|match|all.*correct", "Add a normal test where all characters are entered correctly."),
            _pc("wrong_chars", "Normal: some characters incorrect", r"(incorrect|wrong|mismatch|typo)", "Test a partly incorrect entry and check the correct count."),
            _pc("time", "Time taken captured", r"time|second|elapsed", "Check the time taken is recorded and displayed."),
            _pc("full_name", "Full name displayed", r"full name|first name|last name|name", "Expect the user's full name in the output."),
            _pc("bounds", "Boundary: minimum/maximum / zero or negative character count", r"(0|-\d|negative|too small|too large|maximum|minimum|1|50).*(char|length|count)|character.*(0|negative)", "Test positive minimum, a larger count and invalid zero/negative counts."),
            _pc("invalid", "Abnormal: non-numeric character count rejected", r"(abc|non[- ]?numeric|text|letters?).*(char|number|count)|invalid.*(number|count)", "Test non-numeric character count."),
        ],
        [
            "8+ tests with normal, abnormal and extreme types",
            "All-correct and partly-incorrect typing paths",
            "Time taken displayed",
            "Full name and correct count displayed",
            "Character count boundaries and invalid counts tested",
            "Case-sensitivity or exact match behaviour specified",
        ],
        ["1", "0"],
    )
    return {
        "key": "typing-speed",
        "topic": "Typing Speed Test",
        "series": "January 2026",
        "source": "Unit 4 January 2026 past paper · typing speed & accuracy",
        "exam_title": "Typing Speed Test — accuracy & timing",
        "context": context,
        "key_facts": facts,
        "tasks": _tasks("typing speed and accuracy tester", code_extra="Time the entry and count only matching characters."),
        "mark_scheme": _mark_scheme(
            "**Random group:** character count validated; generated group displayed clearly.",
            "**Timing & accuracy:** time measured around the user's entry; correct characters counted accurately.",
            "**Output:** full name, time taken and number of correct characters displayed.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": None,
    }


def _solar_template() -> dict[str, Any]:
    # Solar keeps the original dynamic parameter generator (fresh limits, bands, prices).
    return {
        "key": "solar-quotation",
        "topic": "Solar Quotation",
        "series": "June 2026",
        "source": "Unit 4 solar quotation scenario · June 2026 examiner report",
        "exam_title": "Solar Quotation — roof panel quote",
        "context": "TechSolar sells roof solar systems. Customers give their name, address, roof length and roof width. Design the program for the quotation.",
        "key_facts": [
            "**Roof limits:** length 5–15 m and width 3–5 m inclusive.",
            "**Bands:** 15–21 m² → 8 panels, 3 kW, £2,300 install · 22–29 m² → 12 panels, 4.5 kW, £2,300 · 30–39 m² → 16 panels, 6.4 kW, £4,200 · 40+ m² → 20 panels, 8 kW, £4,200.",
            "**Price:** £195 per panel + £1,200 inverter + installation fee; no matching band outputs `No matching band`.",
            "**Generated variant:** fresh limits, bands and prices are produced for every generated solar paper.",
        ],
        "tasks": _tasks("solar quotation program", flow_extra="Validate length 5–15 and width 3–5 with retry loops."),
        "mark_scheme": _mark_scheme(
            "**Structure:** BCS symbols accurate throughout; complete inputs, processes, outputs and error handling.",
            "**Validation:** type and range checks for length/width with error output and return to input; no dead ends.",
            "**Quote logic:** exactly one band selected, correct panel count, power, install fee and total formula.",
        ),
        "is_solar": True,
        "flow": None,
        "testplan": None,
        "python": None,
    }


TEMPLATE_FACTORIES: dict[str, Callable[[], dict[str, Any]]] = {
    "solar-quotation": _solar_template,
    "currency-exchange": _tpl_currency,
    "pizza-calculator": _tpl_pizza,
    "property-commission": _tpl_property,
    "student-test-results": _tpl_students,
    "lawn-work": _tpl_lawn,
    "password-rating": _tpl_password,
    "supercar-hire": _tpl_supercar,
    "parcel-calculator": _tpl_parcel,
    "computer-games-scores": _tpl_games,
    "mobile-phone-price": _tpl_mobile,
    "username-password": _tpl_username,
    "race-times": _tpl_race,
    "maths-quiz": _tpl_maths_quiz,
    "typing-speed": _tpl_typing,
}

# Matching terms used against extracted past-paper text.  A template matches
# when every regex in its list is present (case-insensitive).
TEMPLATE_MATCHERS: dict[str, list[str]] = {
    "currency-exchange": [r"travel agent", r"currency", r"transaction fee"],
    "pizza-calculator": [r"pizza restaurant", r"takeaway pizza"],
    "property-commission": [r"property agency", r"commission", r"properties sold"],
    "student-test-results": [r"test results for students", r"distinction"],
    "lawn-work": [r"gardener", r"lawn"],
    "password-rating": [r"secure passwords", r"security rating"],
    "supercar-hire": [r"supercar", r"additional lap"],
    "parcel-calculator": [r"parcel collection", r"parcel delivery|delivery service"],
    "computer-games-scores": [r"computer games club", r"highest score"],
    "mobile-phone-price": [r"smartphones", r"set-up option"],
    "username-password": [r"user id", r"temporary password"],
    "race-times": [r"race times", r"world record|european record"],
    "maths-quiz": [r"simple mathematics", r"addition and subtraction"],
    "typing-speed": [r"typing speed", r"randomly generated group of characters"],
}

_SERIES_RE = re.compile(r"(jan|january|jun|june|summer|autumn)\s*(20\d{2})", re.I)


def _normalise_series(label: str) -> str:
    raw = re.sub(r"\s+", " ", label or "").strip(" /_-")
    m = _SERIES_RE.search(raw)
    if not m:
        return raw.title() if raw else "Past paper"
    month = {"jan": "January", "january": "January", "jun": "June", "june": "June", "summer": "June", "autumn": "November"}.get(m.group(1).lower(), m.group(1).title())
    return f"{month} {m.group(2)}"


def _series_from_path(rel_path: str, text: str) -> str:
    for source in (rel_path or "", (text or "")[:2500]):
        m = _SERIES_RE.search(source)
        if m:
            # Use the path's series first; text search for "June 2026" can pick up copyright headers.
            return _normalise_series(m.group(0))
    return "Past paper"


# ---------------------------------------------------------------------------
# Past-paper discovery (uploaded Library / materials)
# ---------------------------------------------------------------------------

def _extract_brief(text: str) -> str:
    if not text:
        return ""
    m = re.search(r"Set\s+Task\s+Brief\s*[:]?", text, re.I)
    if not m:
        return ""
    tail = text[m.end():]
    stop = re.search(r"\b(?:Activity\s*1\b|Set\s+Task\s*\n)", tail)
    if stop and stop.start() > 80:
        tail = tail[:stop.start()]
    tail = re.sub(r"[ \t]+", " ", tail)
    tail = re.sub(r"\n\s*\n+", "\n", tail)
    return tail.strip()[:5000]


def classify_paper(text: str, name: str, rel_path: str) -> dict[str, Any] | None:
    """Return topic metadata for a Unit 4 question paper, or None if not one.

    Pure function (no DB) so it is easy to unit-test with new uploads.
    """
    if not text or len(text) < 400:
        return None
    lower_name = (name or "").lower()
    lower_rel = (rel_path or "").lower()
    if lower_name.startswith("~$") or any(k in lower_name for k in ("pef", "rms", "mark scheme", "mark-scheme", "examiner", "report")):
        return None
    if any(k in lower_name for k in ("student book", "textbook", "revision guide", "specification", "handbook")):
        return None
    # Never treat Unit 3 (31770H) project briefs as Unit 4 programming papers.
    if any(k in lower_name or k in lower_rel for k in ("31770", "unit3", "unit-3", "unit 3")):
        return None
    head = text[:2500].lower()
    if "examiners" in head and "report" in head and "set task brief" not in head:
        return None
    if "set task brief" not in text.lower():
        return None
    has_cover_marker = "window for supervised period" in text.lower() or "supervised hours" in text.lower()
    paperish_name = bool(re.search(r"31771|unit[\s_-]?4|u4|part[\s_-]?s|past[\s_-]?paper|set[\s_-]?task|\bque\b", f"{lower_name} {lower_rel}"))
    if not (has_cover_marker or paperish_name):
        return None
    brief = _extract_brief(text)
    if len(brief) < 120:
        return None
    flat_brief = re.sub(r"\s+", " ", brief).strip()
    if re.search(r"project planning and management|unit\s*3|31770h", flat_brief[:600], re.I):
        return None
    haystack = f"{name}\n{rel_path}\n{flat_brief}".lower()
    matched_key: str | None = None
    for key, patterns in TEMPLATE_MATCHERS.items():
        if all(re.search(p, haystack, re.I) for p in patterns):
            matched_key = key
            break
    series = _series_from_path(rel_path, name)
    if matched_key:
        tpl = TEMPLATE_FACTORIES[matched_key]()
        source_meta = PAPER_SOURCE_META.get(matched_key, {})
        return {
            "key": matched_key,
            "topic": tpl["topic"],
            "series": series,
            "unseen": False,
            "paper_name": name,
            "rel_path": rel_path,
            "paper_title": f"{series} · {tpl['topic']}",
            "paper_meta": {
                **extract_paper_meta(text, name, rel_path),
                **({"window": source_meta["window"]} if source_meta.get("window") else {}),
                **({"paper_code": source_meta["code"]} if source_meta.get("code") else {}),
            },
        }
    # A genuinely new past paper: derive a stable key and brief so it can be shown/generated.
    digest = hashlib.sha256(((name or "") + "|" + brief[:1200]).encode("utf-8", "ignore")).hexdigest()[:8]
    context = " ".join(brief.split())[:420]
    bullets = []
    for line in brief.splitlines():
        clean = re.sub(r"^[•\-\u2022]\s*", "", line.strip())
        if len(clean) > 28 and not clean.lower().startswith(("you are asked", "you must design", "when you are", "information")):
            bullets.append(clean[:220])
        if len(bullets) >= 6:
            break
    if not bullets:
        bullets = ["Follow every requirement and constraint in the past-paper brief."]
    topic = _topic_from_brief(name, brief)
    title = f"Unseen past paper — {topic}" if topic else f"Unseen past paper — {name or 'new upload'}"
    return {
        "key": f"unseen-{digest}",
        "topic": title,
        "series": series,
        "unseen": True,
        "paper_name": name,
        "rel_path": rel_path,
        "paper_title": f"{series} · {topic or name}",
        "context": context,
        "brief": brief,
        "key_facts": [f"**{series} past paper:** {b}" for b in bullets[:5]],
        "paper_meta": extract_paper_meta(text, name, rel_path),
    }


def _topic_from_brief(name: str, brief: str) -> str:
    first = " ".join(brief.split()[:80])
    m = re.search(r"(?:write|create)\s+(?:a\s+)?program(?:\s+that[^.]*?)?\s+(?:to|for|that)\s+([^.]{6,90})", first, re.I)
    if m:
        phrase = re.sub(r"\s+", " ", m.group(1)).strip(" .,:;")
        phrase = re.sub(r"^(help|allow|calculate|record|create|produce|manage|display|generate)\s+", "", phrase, flags=re.I)
        return phrase[:70].capitalize()
    stem = re.sub(r"(?i)(btec|l3|computing|31771h|unit[-_ ]?4|part[-_ ]?s|que|jan|jun|june|20\d{2})", " ", name or "")
    stem = re.sub(r"[_\-]+", " ", stem)
    stem = re.sub(r"\s+", " ", stem).strip(" .")
    return stem[:70].title() if stem else "New upload"


def _unseen_template(paper: dict[str, Any]) -> dict[str, Any]:
    key = paper["key"]
    topic = paper["topic"]
    brief = paper.get("brief") or paper.get("context") or ""
    facts = paper.get("key_facts") or [f"**Brief:** {brief[:400]}"]
    # Lightweight generic rubric built from the extracted bullet facts.
    words = []
    for fact in facts[:4]:
        clean = re.sub(r"\*\*.*?\*\*:?", "", fact).strip()
        for token in re.findall(r"[A-Za-z][A-Za-z0-9_-]{4,}", clean):
            low = token.lower()
            if low not in {"which", "there", "their", "about", "program", "customer", "should", "using"} and low not in words:
                words.append(low)
            if len(words) >= 12:
                break
        if len(words) >= 12:
            break
    rubric = []
    for idx, word in enumerate(words[:6]):
        rubric.append(_fc(f"req_{idx}", f"Covers requirement: {word}", f"Include a shape/output covering '{word}'.", [re.escape(word)], "all", 0.75))
    rubric += [
        _fc("input", "INPUT data from the scenario", "Add Input shapes for the data the program reads.", [r"\binput\b"], "io"),
        _fc("output", "OUTPUT results to the user", "Add Output shapes for the required results.", [r"\boutput\b|\bdisplay\b|\bprint\b"], "io"),
    ]
    flow = _flow(
        f"{topic} — flowchart",
        brief[:900],
        [f"Cover every requirement in the {paper['series']} past paper", "Inputs, validation, processing and outputs", "Start/End and Yes/No decisions"],
        rubric,
    )
    rubric = {"cases": [], "boundaries": []}
    for idx, word in enumerate(words[:4]):
        rubric["cases"].append(_pc(f"case_{idx}", f"Normal: covers {word}", re.escape(word), f"Add a test whose data/expected result covers '{word}'."))
    rubric["cases"].append(_pc("invalid", "Abnormal: invalid input rejected", r"invalid|error|reject|non[- ]?numeric|abc", "Add an abnormal test expecting a clear error/re-prompt."))
    plan = _plan(
        rubric["cases"],
        ["8+ tests with normal, abnormal and extreme types", "Every requirement from the past-paper brief covered", "Boundary values and bad data types tested", "Expected results specific and exact"],
    )
    return {
        "key": key,
        "topic": topic,
        "series": paper["series"],
        "source": f"Uploaded past paper · {paper.get('paper_name') or paper['series']}",
        "exam_title": f"{topic} — {paper['series']} past paper",
        "context": paper.get("context") or brief[:500],
        "key_facts": facts,
        "tasks": _tasks(f"{topic} program", code_extra="Use the exact rules and data from the uploaded past paper."),
        "mark_scheme": _mark_scheme(
            f"**Past-paper coverage:** address every requirement from the {paper['series']} brief.",
            "**Validation & logic:** accurate calculations, clear validation with retry loops and no dead ends.",
            "**Testing & evaluation:** normal, abnormal and extreme tests; supported evaluation judgements.",
        ),
        "flow": flow,
        "testplan": plan,
        "python": None,
        "unseen": True,
        "paper_name": paper.get("paper_name"),
        "paper_meta": paper.get("paper_meta") or {},
    }


def _candidate_paper_rows(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    try:
        rows = conn.execute(
            "SELECT id, name, rel_path, ext, unit_id, doc_type, topic, text_content "
            "FROM files WHERE length(text_content) > 400 AND lower(text_content) LIKE '%set task brief%' "
            "AND unit_id != 'inbox' "
            "ORDER BY created_at DESC, id DESC LIMIT 400"
        ).fetchall()
    except sqlite3.Error:
        return []
    return [dict(r) for r in rows]


def check_papers(conn: sqlite3.Connection, *, scan_inbox_now: bool = True) -> dict[str, Any]:
    """Scan uploaded materials/Library and return the available Unit 4 paper topics.

    Called on every ``/api/practice/exam`` read and every generation so a newly
    uploaded ZIP/paper is picked up immediately.  ``scan_inbox_now`` ingests new
    files dropped into ``data/materials`` (or its ``inbox``) before checking.
    """
    scan_error = ""
    if scan_inbox_now:
        try:
            from .ingestion import scan_inbox
            scan_inbox(conn)
        except Exception as exc:  # never let an optional inbox scan break exam practice
            scan_error = f"{type(exc).__name__}: {exc}"
    papers: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    seen_fingerprints: set[str] = set()
    for row in _candidate_paper_rows(conn):
        if row.get("unit_id") == "unit3":
            continue
        text = row.get("text_content") or ""
        classified = classify_paper(text, row.get("name") or "", row.get("rel_path") or "")
        if not classified:
            continue
        # One entry per topic; if the same paper is stored twice (seed + upload) skip duplicates.
        fp = f"{classified['key']}|{classified['series']}|{classified.get('paper_name','')}"
        if fp in seen_fingerprints:
            continue
        seen_fingerprints.add(fp)
        classified["paper_id"] = row.get("id")
        if classified["key"] in seen_keys:
            continue
        seen_keys.add(classified["key"])
        papers.append(classified)
    # Catalog is always available (built-in scenarios); uploaded papers confirm/enrich it.
    catalog_keys = set(TEMPLATE_FACTORIES.keys())
    seen_catalog: set[str] = set()
    ordered_papers = []
    for p in papers:
        if p["key"] in catalog_keys:
            seen_catalog.add(p["key"])
        ordered_papers.append(p)
    topics: list[dict[str, Any]] = []
    for key in TEMPLATE_FACTORIES:
        tpl = TEMPLATE_FACTORIES[key]()
        matched = next((p for p in ordered_papers if p["key"] == key), None)
        topics.append({
            "key": key,
            "topic": tpl["topic"],
            "series": matched["series"] if matched else tpl["series"],
            "source": tpl["source"],
            "built_in": True,
            "from_upload": bool(matched),
            "paper_name": matched.get("paper_name") if matched else None,
            "python": bool(tpl.get("is_solar") or (tpl.get("python") is not None)),
        })
    for p in ordered_papers:
        if p["key"] in catalog_keys:
            continue
        topics.append({
            "key": p["key"],
            "topic": p["topic"],
            "series": p["series"],
            "source": f"Unseen uploaded past paper · {p.get('paper_name') or ''}".strip(),
            "built_in": False,
            "from_upload": True,
            "paper_name": p.get("paper_name"),
            "unseen": True,
            "python": False,
        })
    return {
        "checked_at": now_iso(),
        "paper_count": len(ordered_papers),
        "uploaded_paper_count": sum(1 for p in ordered_papers if p["key"] in catalog_keys),
        "unseen_count": sum(1 for p in ordered_papers if p["key"] not in catalog_keys),
        "topics": topics,
        "papers": [
            {
                **{k: p.get(k) for k in ("key", "topic", "series", "unseen", "paper_name", "rel_path", "paper_id")},
                **({"brief": p.get("brief", ""), "context": p.get("context", ""), "key_facts": p.get("key_facts", [])} if p.get("unseen") else {}),
            }
            for p in ordered_papers
        ],
        "scan_error": scan_error,
    }


def public_past_papers(info: dict[str, Any]) -> dict[str, Any]:
    """Strip long extracted paper text before sending the scan summary to the browser."""
    return {
        **info,
        "papers": [
            {k: p.get(k) for k in ("key", "topic", "series", "unseen", "paper_name", "rel_path", "paper_id")}
            for p in info.get("papers", [])
        ],
    }


def build_template(key: str, papers: list[dict[str, Any]] | None = None) -> dict[str, Any] | None:
    if key in TEMPLATE_FACTORIES:
        return TEMPLATE_FACTORIES[key]()
    for p in papers or []:
        if p.get("key") == key and p.get("unseen"):
            return _unseen_template(p)
    return None


def _pick_template(conn: sqlite3.Connection, rng: random.Random, tool: str, requested: str | None, papers: list[dict[str, Any]], require_python: bool = False) -> dict[str, Any]:
    usage = get_setting(conn, f"generator_usage_{tool}", {}) or {}
    if requested:
        tpl = build_template(requested, papers)
        if not tpl:
            raise ValueError(f"Unknown past-paper template: {requested}")
        if require_python and not (tpl.get("is_solar") or tpl.get("python")):
            raise ValueError(f"The {tpl['topic']} scenario does not have a Python lab variant")
        return tpl
    candidates: list[tuple[str, dict[str, Any]]] = []
    for key in TEMPLATE_FACTORIES:
        tpl = TEMPLATE_FACTORIES[key]()
        if require_python and not (tpl.get("is_solar") or tpl.get("python")):
            continue
        candidates.append((key, tpl))
    for p in papers:
        if not p.get("unseen"):
            continue
        tpl = _unseen_template(p)
        candidates.append((p["key"], tpl))
    if not candidates:
        raise ValueError("No scenarios available")
    # Least-used rotation keeps the selection general (no solar-only loop); ties are shuffled.
    counts = {k: int(usage.get(k, 0)) for k, _ in candidates}
    least = min(counts.values())
    pool = [item for item in candidates if counts.get(item[0], 0) == least]
    recency = get_setting(conn, f"generator_recent_{tool}", []) or []
    last = recency[-1] if recency else None
    if len(pool) > 1 and last:
        pool = [item for item in pool if item[0] != last] or pool
    chosen_key, tpl = rng.choice(pool)
    counts[chosen_key] = counts.get(chosen_key, 0) + 1
    # Bound the stored counts/history.
    ordered_keys = sorted(counts, key=lambda k: (counts[k], k))
    counts = {k: counts[k] for k in ordered_keys[-60:]}
    set_setting(conn, f"generator_usage_{tool}", counts)
    set_setting(conn, f"generator_recent_{tool}", (recency + [chosen_key])[-12:])
    return tpl


# ---------------------------------------------------------------------------
# Scenario construction (solar reuses the original generator)
# ---------------------------------------------------------------------------

def _base_exam_fields(tpl: dict[str, Any]) -> dict[str, Any]:
    return {
        "title": tpl["exam_title"],
        "context": tpl["context"],
        "key_facts": tpl["key_facts"],
        "bands": [],
        "tasks": tpl["tasks"],
        "mark_scheme": tpl["mark_scheme"],
    }


def _make_generic_scenarios(tpl: dict[str, Any], base_id: str, rng: random.Random) -> dict[str, Any]:
    flow_def = tpl["flow"]
    flow = {
        "id": f"{base_id}-flow",
        "title": f"{flow_def['title']}",
        "unit_id": "unit4",
        "difficulty": f"Past paper · {tpl['series']}",
        "minutes": 25,
        "priority": False,
        "generated": True,
        "template": tpl["key"],
        "template_topic": tpl["topic"],
        "series": tpl["series"],
        "source": tpl["source"],
        "brief": flow_def["brief"],
        "params": {},
        "prices": {},
        "bands": [],
        "checklist": flow_def["checklist"],
        "rubric": flow_def["rubric"],
        "starter_nodes": [{"id": "n1", "type": "start", "label": "START", "x": 420, "y": 40}],
        "starter_edges": [],
        "exam": _base_exam_fields(tpl),
    }
    plan_def = tpl["testplan"]
    testplan = {
        "id": f"{base_id}-testplan",
        "title": f"{tpl['topic']} — full test plan",
        "unit_id": "unit4",
        "difficulty": f"Past paper · {tpl['series']}",
        "minutes": 25,
        "generated": True,
        "template": tpl["key"],
        "template_topic": tpl["topic"],
        "series": tpl["series"],
        "source": tpl["source"],
        "brief": f"Build a thorough test plan for the {tpl['topic']} program. Cover normal, abnormal and extreme data, all key calculations, validation checks, bad data types and boundary values.",
        "params": {},
        "prices": {},
        "bands": [],
        "starter_rows": [{"id": "r1", "type": "normal", "purpose": "", "data": "", "expected": "", "actual": "", "comments": ""}],
        "checklist": plan_def["checklist"],
        "plan_rubric": plan_def["rubric"],
        "exam": _base_exam_fields(tpl),
    }
    python = None
    py_def = tpl.get("python")
    if py_def:
        python = {
            "id": f"{base_id}-python",
            "title": f"{py_def['title']} (generated)",
            "unit_id": "unit4",
            "level": "Generated · Core",
            "minutes": 30,
            "generated": True,
            "template": tpl["key"],
            "template_topic": tpl["topic"],
            "series": tpl["series"],
            "concepts": py_def["concepts"],
            "description": py_def["description"],
            "brief": py_def["brief"],
            "params": {},
            "requirements": py_def["requirements"],
            "examples": py_def["examples"],
            "starter": py_def["starter"],
            "tests": py_def["tests"],
            "static_checks": py_def["static_checks"],
            "exam": {
                "title": f"{tpl['topic']} — Python program",
                "context": f"{tpl['context']} This lab focuses on Activity 4: the Python program.",
                "key_facts": tpl["key_facts"],
                "bands": [],
                "tasks": [_task(4, "Program", py_def["marks"], f"Implement the {tpl['topic']} program in Python. Follow the exact input/output contract in the brief and validate invalid input.")],
                "mark_scheme": [line for line in tpl["mark_scheme"] if "Activity" not in line][:3],
            },
        }
    return {"flow": flow, "testplan": testplan, "python": python}


def _persist(conn: sqlite3.Connection, kind: str, item: dict[str, Any]) -> None:
    row = conn.execute("SELECT COALESCE(MAX(sort), 0) AS m FROM content_items WHERE kind=?", (kind,)).fetchone()
    sort = int(row["m"] or 0) + 1
    conn.execute("INSERT OR REPLACE INTO content_items(kind, id, sort, data) VALUES(?,?,?,?)", (kind, item["id"], sort, json.dumps(item, ensure_ascii=False)))
    gen_rows = conn.execute("SELECT id FROM content_items WHERE kind=? AND id LIKE 'gen-%' ORDER BY sort DESC", (kind,)).fetchall()
    for old in gen_rows[30:]:
        conn.execute("DELETE FROM content_items WHERE kind=? AND id=?", (kind, old["id"]))


def _make_generated_exam(tpl: dict[str, Any], tpl_fields: dict[str, Any], tpl_extra: dict[str, Any] | None, rng: random.Random, base_id: str) -> dict[str, Any]:
    from .generators import generate_unit3_scenario

    unit3 = generate_unit3_scenario(rng)
    unit4 = _base_exam_fields(tpl) if not tpl_extra else dict(tpl_extra)
    unit4.update({
        "flow_id": f"{base_id}-flow",
        "testplan_id": f"{base_id}-testplan",
        "python_id": f"{base_id}-python" if tpl_fields.get("python") is not None else "",
        "template": tpl["key"],
        "topic": tpl["topic"],
        "series": tpl["series"],
        "source": tpl["source"],
        "generated_variant": True,
        **({"paper_meta": tpl["paper_meta"]} if tpl.get("paper_meta") else {}),
    })
    bundle = {
        "id": f"{base_id}-exam",
        "title": f"Generated exam paper · {tpl['topic']} + {unit3['org']}",
        "unit_id": "unit4",
        "generated": True,
        "created_at": now_iso(),
        "template": tpl["key"],
        "topic": tpl["topic"],
        "series": tpl["series"],
        "source": tpl["source"],
        "unit4": unit4,
        "unit3": {
            "title": f"Unit 3 · {unit3['org']} — {unit3['system']}",
            "context": unit3["context"],
            "key_facts": unit3["key_facts"],
            "tasks": unit3["tasks"],
            "mark_scheme": unit3["mark_scheme"],
        },
    }
    return attach_paper_documents(bundle)


def generate_varied_bundle(
    conn: sqlite3.Connection,
    *,
    tool: str = "exam",
    seed: int | None = None,
    template: str | None = None,
    papers: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Generate a Unit 4 scenario (or full exam bundle) from the past-paper bank."""
    from .generators import (
        generate_solar_params, make_flow_scenario, make_python_scenario, make_testplan_scenario,
    )
    rng = random.Random(seed if seed is not None else int(time.time() * 1000) ^ uuid.uuid4().int)
    if papers is None:
        papers = check_papers(conn, scan_inbox_now=False)["papers"]
    tpl = _pick_template(conn, rng, tool, template, papers, require_python=(tool == "python"))
    base_id = "gen-" + uuid.uuid4().hex[:8]
    if tpl.get("is_solar"):
        params = generate_solar_params(rng)
        flow = make_flow_scenario(params, f"{base_id}-flow", generated=True, difficulty=f"Generated exam scenario · {tpl['series']}", title=f"{params['company']} — full flowchart (generated)")
        flow["template"] = tpl["key"]
        flow["series"] = tpl["series"]
        testplan = make_testplan_scenario(params, f"{base_id}-testplan", generated=True, title=f"{params['company']} — full test plan (generated)")
        testplan["template"] = tpl["key"]
        testplan["series"] = tpl["series"]
        python = make_python_scenario(params, f"{base_id}-python")
        python["template"] = tpl["key"]
        python["series"] = tpl["series"]
        # Keep the original rich solar briefs but give the generator a full five-activity task list.
        unit4_extra = {
            "title": f"Solar Quotation — {params['company']} {params['product']}",
            "context": flow["exam"]["context"],
            "key_facts": flow["exam"]["key_facts"],
            "bands": flow["exam"].get("bands", []),
            "tasks": _tasks("solar quotation program", flow_extra="Validate length and width with retry loops and handle no matching band."),
            "mark_scheme": flow["exam"]["mark_scheme"],
        }
        python["exam"] = {
            **flow["exam"],
            "title": f"Solar Quotation — Python program ({params['company']})",
            "tasks": [_task(4, "Program", 30, "Implement the full solar quotation program with validation, one band per quote and appended quotation.txt output.")],
        }
        scenarios = {"flow": flow, "testplan": testplan, "python": python}
        exam_bundle = _make_generated_exam({"key": tpl["key"], "topic": tpl["topic"], "series": tpl["series"], "source": params.get("source", tpl["source"])}, scenarios, unit4_extra, rng, base_id)
        exam_bundle["params"] = params
        exam_bundle["unit4"]["prices"] = {"panel": params["panel_price"], "inverter": params["inverter_price"]}
    else:
        scenarios = _make_generic_scenarios(tpl, base_id, rng)
        exam_bundle = _make_generated_exam(tpl, scenarios, None, rng, base_id)
    for kind, item in (("flow_scenarios", scenarios["flow"]), ("testplan_scenarios", scenarios["testplan"]), ("python_scenarios", scenarios["python"]), ("exam_bundles", exam_bundle)):
        if item is not None:
            _persist(conn, kind, item)
    return {
        "bundle": exam_bundle,
        "flow": scenarios["flow"],
        "testplan": scenarios["testplan"],
        "python": scenarios["python"],
        "template": tpl,
    }
