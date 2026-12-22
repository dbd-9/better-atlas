"""Costing trainer for Unit 3: invented projects, rebuilt from a seed, marked with exact arithmetic."""

from __future__ import annotations

import math
import random
import re
from datetime import date, timedelta
from typing import Any

DAY_HOURS = 8
STEPS = {
    "hours": "Hours",
    "days": "Days",
    "wages": "Wages",
    "total": "Project total",
    "dates": "Order and dates",
    "partb": "Part B delays",
}

_COMPANIES = [
    ("Brackenfold Vets", "a veterinary practice", "booking system"),
    ("Pennywell Print", "a small print shop", "order system"),
    ("Kestrel Lane Dental", "a dental surgery", "patient records system"),
    ("Oakridge Lettings", "a letting agency", "property database"),
    ("Saltmarsh Cycles", "a bicycle retailer", "stock system"),
    ("Tallow & Finch", "a homeware wholesaler", "warehouse system"),
    ("Juniper Tutors", "a tuition centre", "timetable system"),
    ("Mallory Freight", "a courier firm", "parcel tracking system"),
]
_NAMES = ["Asha", "Ben", "Carys", "Dmitri", "Esme", "Farid", "Gwen", "Hamza", "Isla", "Jonah", "Kemi", "Lewis", "Mei", "Nadia", "Owen", "Priya", "Rhys", "Sofia"]
_ROLES = {
    "infra": "Infrastructure engineer",
    "network": "Network technician",
    "dev": "Developer",
    "tester": "Tester",
    "trainer": "Trainer",
}
# id, name, role, general or complex (None = sized by faults), tasks it must follow
_TASKS = [
    ("testplan", "Write the test plan", "tester", "general", ()),
    ("server", "Install a physical server", "infra", "complex", ()),
    ("network", "Set up the network and Wi-Fi", "network", "complex", ()),
    ("computers", "Set up the staff computers", "network", "general", ("network",)),
    ("software", "Install the new {system}", "infra", "general", ("server",)),
    ("data", "Move the old data across", "dev", "complex", ("software",)),
    ("test", "Test the whole system", "tester", "complex", ("testplan", "computers", "software", "data")),
    ("fix", "Fix the faults found in testing", "dev", None, ("test",)),
    ("retest", "Regression test the fixes", "tester", None, ("fix",)),
    ("deploy", "Deploy the system", "network", "general", ("retest",)),
    ("train", "Train the staff", "trainer", "general", ("deploy",)),
]


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------

def is_workday(day: date) -> bool:
    return day.weekday() < 5


def add_workdays(day: date, extra: int) -> date:
    while extra > 0:
        day += timedelta(days=1)
        if is_workday(day):
            extra -= 1
    return day


def valid_order(order: list[str], after: dict[str, list[str]]) -> bool:
    if sorted(order) != sorted(after):
        return False
    done: set[str] = set()
    for task_id in order:
        if not set(after[task_id]) <= done:
            return False
        done.add(task_id)
    return True


def _n(value: float) -> str:
    return f"{value:,.0f}" if value == int(value) else f"{value:,.2f}".rstrip("0")


def money(value: float) -> str:
    return f"£{value:,.0f}" if value == int(value) else f"£{value:,.2f}"


def _plural(count: float, word: str) -> str:
    return f"{_n(count)} {word}{'' if count == 1 else 's'}"


def _date(day: date) -> str:
    return f"{day:%a} {day.day} {day:%b %Y}"


def build(seed: int) -> dict[str, Any]:
    """The whole drill, answers included. The same seed always gives the same drill."""
    rng = random.Random(f"costing-1-{seed}")
    company, kind, system = rng.choice(_COMPANIES)

    staff = {}
    for (role, title), name in zip(_ROLES.items(), rng.sample(_NAMES, len(_ROLES))):
        staff[role] = {
            "name": name, "role": title,
            "rate": rng.randrange(32, 65) / 2,  # £16 to £32 in 50p steps
            "general_hpp": rng.choice([0.5, 1, 1.5, 2]),
            "complex_hpp": rng.choice([2.5, 3, 4, 5]),
        }

    faults = {
        "major": rng.randint(1, 2), "major_days": 2,
        "minor": rng.randint(2, 4), "minor_days": 1,
        "regression_days": rng.randint(1, 3),
    }
    fault_count = faults["major"] + faults["minor"]

    dropped = rng.choice([None, "computers", "data"])
    tasks = []
    for task_id, name, role, size, after in _TASKS:
        if task_id == dropped:
            continue
        task = {"id": task_id, "name": name.format(system=system), "role": role, "size": size,
                "after": [a for a in after if a != dropped]}
        person = staff[role]
        if size:
            points = rng.randint(3, 10) if size == "complex" else rng.randint(6, 16)
            hpp = person[f"{size}_hpp"]
            task.update(points=points, hpp=hpp, hours=points * hpp,
                        work=f"{points} {size} function points",
                        hours_working=f"{points} points × {_n(hpp)} hours = {_n(points * hpp)} hours ({person['name']}, {size} rate)")
        else:
            if task_id == "fix":
                days = faults["major"] * faults["major_days"] + faults["minor"] * faults["minor_days"]
                sum_text = f"({faults['major']} major × {faults['major_days']} days) + ({faults['minor']} minor × {faults['minor_days']} day) = {days} days"
                work = "Sized by the faults expected"
            else:
                days = fault_count * faults["regression_days"]
                sum_text = f"{fault_count} faults × {_plural(faults['regression_days'], 'day')} = {_plural(days, 'day')}"
                work = "Sized by the faults expected"
            task.update(points=None, hpp=None, hours=days * DAY_HOURS, work=work,
                        hours_working=f"{sum_text}; × {DAY_HOURS} hours = {days * DAY_HOURS} hours ({person['name']})")
        task["days"] = math.ceil(task["hours"] / DAY_HOURS)
        task["cost"] = task["hours"] * person["rate"]
        tasks.append(task)

    items = [
        {"name": "Server", "qty": 1, "price": rng.randrange(1600, 3200, 50)},
        {"name": "Laptop", "qty": rng.randint(4, 12), "price": rng.randrange(380, 660, 10)},
        {"name": "Network switch", "qty": rng.randint(1, 3), "price": rng.randrange(90, 260, 5)},
        {"name": "Wi-Fi access point", "qty": rng.randint(2, 4), "price": rng.randrange(70, 180, 5)},
    ]
    buy = sum(i["qty"] * i["price"] for i in items)
    months = rng.choice([24, 36])
    monthly = round(buy * rng.choice([0.78, 0.86, 0.92, 1.1, 1.18, 1.3]) / months)
    lease = monthly * months
    choice = "buy" if buy < lease else "lease"
    equipment = {"items": items, "months": months, "lease_monthly": monthly}

    staff_total = sum(t["cost"] for t in tasks)
    total = min(buy, lease) + staff_total
    budget = math.ceil(total / 100) * 100 + rng.randrange(100, 1600, 100)

    start = date(2027, 1, 18) + timedelta(days=rng.randrange(0, 100))
    while not is_workday(start):
        start += timedelta(days=1)
    total_days = sum(t["days"] for t in tasks)
    finish = add_workdays(start, total_days - 1)
    deadline = add_workdays(finish, rng.randint(2, 8))

    delays = _delays(rng, tasks, staff, faults)
    extra_days = sum(d["days"] for d in delays)
    extra_wages = sum(d["cost"] for d in delays)

    # Show the tasks jumbled, so putting them in order is real work.
    after = {t["id"]: t["after"] for t in tasks}
    shown = list(tasks)
    while valid_order([t["id"] for t in shown], after):
        rng.shuffle(shown)

    return {
        "drill_id": f"c1-{seed}", "seed": seed, "company": company, "kind": kind, "system": system,
        "staff": staff, "tasks": shown, "order": [t["id"] for t in tasks], "after": after, "faults": faults,
        "equipment": equipment, "buy": buy, "lease": lease, "choice": choice,
        "staff_total": staff_total, "total": total, "budget": budget,
        "start": start, "deadline": deadline, "total_days": total_days, "finish": finish,
        "delays": delays, "extra_days": extra_days, "extra_wages": extra_wages,
        "new_finish": add_workdays(finish, extra_days), "final_cost": total + extra_wages,
    }


def _delays(rng: random.Random, tasks: list[dict], staff: dict, faults: dict) -> list[dict[str, Any]]:
    def paid(role: str, days: int) -> tuple[float, str]:
        p = staff[role]
        cost = days * DAY_HOURS * p["rate"]
        return cost, f"{p['name']}: {_plural(days, 'day')} × {DAY_HOURS} hours × {money(p['rate'])} = {money(cost)}"

    task = rng.choice([t for t in tasks if t["id"] in ("server", "network", "software", "data")])
    days = rng.randint(1, 4)
    cost, working = paid(task["role"], days)
    delays = [{
        "text": f"“{task['name']}” takes {_plural(days, 'more working day')} than planned. {staff[task['role']]['name']} is paid for the extra time.",
        "days": days, "cost": cost, "working": working,
    }]

    wait = rng.randint(2, 6)
    delivery = {
        "text": f"A delivery is late. All work stops for {wait} working days. Nobody is paid for the wait.",
        "days": wait, "cost": 0, "working": f"{wait} working days added, no extra wages",
    }
    r = faults["regression_days"]
    fix_cost, fix_working = paid("dev", faults["major_days"])
    re_cost, re_working = paid("tester", r)
    fault = {
        "text": f"Testing finds one more major fault: {faults['major_days']} days to fix, then {_plural(r, 'day')} of regression testing. Both are paid.",
        "days": faults["major_days"] + r, "cost": fix_cost + re_cost, "working": f"{fix_working}; {re_working}",
    }
    others = [delivery, fault]
    rng.shuffle(others)
    return delays + others[: rng.randint(1, 2)]


def brief(drill: dict[str, Any]) -> dict[str, Any]:
    """What the student sees. No answers, and no Part B delays."""
    f = drill["faults"]
    names = {t["id"]: t["name"] for t in drill["tasks"]}
    return {
        "drill_id": drill["drill_id"],
        "seed": drill["seed"],
        "company": drill["company"],
        "summary": f"{drill['company']}, {drill['kind']}, wants a new {drill['system']}. Plan and cost the project.",
        "staff": [{**p, "does": [t["name"] for t in drill["tasks"] if t["role"] == role]} for role, p in drill["staff"].items()],
        "tasks": [{"id": t["id"], "name": t["name"], "work": t["work"], "after": [names[a] for a in t["after"]]} for t in drill["tasks"]],
        "faults": [
            f"Expect {_plural(f['major'], 'major fault')}, {f['major_days']} days each to fix.",
            f"Expect {f['minor']} minor faults, {f['minor_days']} day each to fix.",
            f"Every fault then needs {_plural(f['regression_days'], 'more day')} of regression testing.",
        ],
        "equipment": drill["equipment"],
        "start_date": drill["start"].isoformat(),
        "deadline": drill["deadline"].isoformat(),
        "budget": drill["budget"],
        "rules": [
            "A working day is 8 hours. A week is Monday to Friday. Ignore bank holidays.",
            "Round each task up to whole days. Pay wages for hours worked, not rounded days.",
            "One task at a time, one after another. A new task starts on a new day.",
            "The start date is day 1 of the work.",
            "Plan the tests before testing. Train staff after deployment.",
        ],
    }


# ---------------------------------------------------------------------------
# Marking
# ---------------------------------------------------------------------------

def parse_number(raw: Any) -> float | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        value = float(raw) if abs(raw) < 1e12 else math.nan
    else:
        text = re.sub(r"[£,\s]", "", str(raw or "").lower())
        match = re.fullmatch(r"([+-]?(?:\d{1,12}(?:\.\d{0,6})?|\.\d{1,6}))(?:h|hr|hrs|hour|hours|d|day|days)?", text)
        value = float(match.group(1)) if match else math.nan
    return value if math.isfinite(value) else None


def parse_date(raw: Any) -> date | None:
    text = str(raw or "").strip()
    uk = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
    try:
        return date(int(uk[3]), int(uk[2]), int(uk[1])) if uk else date.fromisoformat(text)
    except ValueError:
        return None


def mark(drill: dict[str, Any], step: str, answers: dict[str, Any]) -> list[dict[str, Any]]:
    """One line per thing asked: right or wrong, the right value and the working for it."""
    lines: list[dict[str, Any]] = []

    def number(key: str, label: str, value: float, shown: str, working: str) -> None:
        got = parse_number(answers.get(key))
        ok = got is not None and abs(got - value) <= 0.01 + 1e-9
        lines.append({"id": key, "label": label, "correct": ok, "value": value, "answer": shown, "working": working})

    def exact(key: str, label: str, ok: bool, value: Any, shown: str, working: str) -> None:
        lines.append({"id": key, "label": label, "correct": ok, "value": value, "answer": shown, "working": working})

    tasks, staff = drill["tasks"], drill["staff"]
    if step == "hours":
        for t in tasks:
            number(t["id"], t["name"], t["hours"], f"{_n(t['hours'])} hours", t["hours_working"])
    elif step == "days":
        for t in tasks:
            exact_days = t["hours"] / DAY_HOURS
            rounding = "" if exact_days == t["days"] else f" = {exact_days:g}, rounded up to {t['days']}"
            working = f"{_n(t['hours'])} hours ÷ {DAY_HOURS}{rounding or ' = ' + str(t['days'])}"
            number(t["id"], t["name"], t["days"], _plural(t["days"], "day"), working)
    elif step == "wages":
        for t in tasks:
            rate = staff[t["role"]]["rate"]
            number(t["id"], t["name"], t["cost"], money(t["cost"]), f"{_n(t['hours'])} hours × {money(rate)} = {money(t['cost'])}")
        number("staff_total", "Staff total", drill["staff_total"], money(drill["staff_total"]),
               " + ".join(money(t["cost"]) for t in tasks) + f" = {money(drill['staff_total'])}")
    elif step == "total":
        eq, buy, lease, choice = drill["equipment"], drill["buy"], drill["lease"], drill["choice"]
        buy_sum = " + ".join(f"{i['qty']} × {money(i['price'])}" for i in eq["items"])
        compare = f"Buy: {buy_sum} = {money(buy)}. Lease: {money(eq['lease_monthly'])} × {eq['months']} months = {money(lease)}"
        exact("equipment_choice", "Buy or lease?", str(answers.get("equipment_choice", "")).strip().lower() == choice,
              choice, choice.title(), compare)
        cost = min(buy, lease)
        number("equipment_cost", "Equipment cost", cost, money(cost), compare)
        total = drill["total"]
        number("project_total", "Project total", total, money(total),
               f"{money(cost)} equipment + {money(drill['staff_total'])} staff = {money(total)}")
        gap = drill["budget"] - total
        number("budget_gap", "Amount under budget", gap, money(gap),
               f"{money(drill['budget'])} budget − {money(total)} = {money(gap)} under")
    elif step == "dates":
        order = answers.get("order")
        order = order if isinstance(order, list) else []
        names = {t["id"]: t["name"] for t in tasks}
        rules = "; ".join(f"{names[i]} after {', '.join(names[a] for a in drill['after'][i])}" for i in drill["order"] if drill["after"][i])
        exact("order", "Task order", valid_order([str(i) for i in order], drill["after"]), drill["order"],
              " → ".join(names[i] for i in drill["order"]), f"Any order works if it keeps these: {rules}.")
        finish = drill["finish"]
        exact("finish", "Finish date", parse_date(answers.get("finish")) == finish, finish.isoformat(), _date(finish),
              f"{' + '.join(str(t['days']) for t in tasks)} = {drill['total_days']} working days. Day 1 is {_date(drill['start'])}; skip weekends; day {drill['total_days']} is {_date(finish)}.")
    elif step == "partb":
        new_finish, final, extra = drill["new_finish"], drill["final_cost"], drill["extra_wages"]
        exact("new_finish", "New finish date", parse_date(answers.get("new_finish")) == new_finish, new_finish.isoformat(), _date(new_finish),
              f"{' + '.join(str(d['days']) for d in drill['delays'])} = {drill['extra_days']} more working days after {_date(drill['finish'])}, skipping weekends")
        number("extra_wages", "Extra wages", extra, money(extra), ". ".join(d["working"] for d in drill["delays"]) + f". Total {money(extra)}")
        number("final_cost", "Final cost", final, money(final), f"{money(drill['total'])} + {money(extra)} = {money(final)}")
        gap = drill["budget"] - final
        side = "over" if gap < 0 else "under"
        budget_sum = f"{money(drill['budget'])} budget compared with {money(final)} = {money(abs(gap))} {side}"
        exact("side", "Over or under budget?", str(answers.get("side", "")).strip().lower() == side or gap == 0, side, side.title(), budget_sum)
        got = parse_number(answers.get("gap"))  # "-250" and "250" both fine; the side is marked above
        exact("gap", "By how much?", got is not None and abs(abs(got) - abs(gap)) <= 0.01 + 1e-9, abs(gap), money(abs(gap)), budget_sum)
    else:
        raise ValueError("Unknown step")
    return lines


def justification(drill: dict[str, Any]) -> str:
    gap = drill["budget"] - drill["final_cost"]
    late = drill["new_finish"] > drill["deadline"]
    causes = " ".join(d["text"] for d in drill["delays"])
    return (
        f"The final cost is {money(drill['final_cost'])}, {money(abs(gap))} {'over' if gap < 0 else 'under'} the {money(drill['budget'])} budget. "
        f"The delays added {money(drill['extra_wages'])} in wages and {drill['extra_days']} working days. {causes} "
        + ("The extra spend is justified because the work is needed for a system that works; agree it with the client. " if gap < 0
           else "The spare budget planned at the start covered the extra work. ")
        + f"It finishes on {_date(drill['new_finish'])}, {'after' if late else 'within'} the {_date(drill['deadline'])} deadline"
        + (", so tell the client early and agree a new date." if late else ".")
    )


def cost_plan(drill: dict[str, Any]) -> list[dict[str, Any]]:
    by_id = {t["id"]: t for t in drill["tasks"]}
    rows = []
    for task_id in drill["order"]:
        t = by_id[task_id]
        p = drill["staff"][t["role"]]
        rows.append({"task": t["name"], "person": p["name"], "points": t["points"], "size": t["size"], "hpp": t["hpp"],
                     "hours": t["hours"], "rate": p["rate"], "cost": t["cost"]})
    return rows
