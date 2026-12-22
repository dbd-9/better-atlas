from __future__ import annotations

import json
import math
from datetime import date, timedelta

from app import costing
from app.db import get_db

API = "/api/practice/costing"


def workdays(first: date, last: date) -> int:
    return sum((first + timedelta(n)).weekday() < 5 for n in range((last - first).days + 1))


def solve(drill: dict) -> dict:
    """Model answers, worked out here from the brief's numbers and the delay costs."""
    brief = costing.brief(drill)
    f = drill["faults"]
    person = {name: p for p in brief["staff"] for name in p["does"]}
    hours, days, wages = {}, {}, {}
    for t in brief["tasks"]:
        p = person[t["name"]]
        if t["id"] == "fix":
            h = 8 * (f["major"] * f["major_days"] + f["minor"] * f["minor_days"])
        elif t["id"] == "retest":
            h = 8 * f["regression_days"] * (f["major"] + f["minor"])
        else:
            points, size, *_ = t["work"].split()
            h = int(points) * p[f"{size}_hpp"]
        hours[t["id"]], days[t["id"]], wages[t["id"]] = h, math.ceil(h / 8), h * p["rate"]
    staff_total = sum(wages.values())
    eq = brief["equipment"]
    buy = sum(i["qty"] * i["price"] for i in eq["items"])
    lease = eq["lease_monthly"] * eq["months"]
    total = min(buy, lease) + staff_total

    day = date.fromisoformat(brief["start_date"])
    left = sum(days.values())
    while True:
        left -= day.weekday() < 5
        if not left:
            break
        day += timedelta(1)
    new = day
    more = sum(d["days"] for d in drill["delays"])
    while more:
        new += timedelta(1)
        more -= new.weekday() < 5
    extra = sum(d["cost"] for d in drill["delays"])
    gap = brief["budget"] - total - extra
    return {
        "hours": hours,
        "days": days,
        "wages": {**wages, "staff_total": f"£{staff_total:,.2f}"},
        "total": {"equipment_choice": "buy" if buy < lease else "lease", "equipment_cost": min(buy, lease),
                  "project_total": total, "budget_gap": brief["budget"] - total},
        "dates": {"order": drill["order"], "finish": day.isoformat()},
        "partb": {"new_finish": new.isoformat(), "extra_wages": extra, "final_cost": total + extra,
                  "side": "over" if gap < 0 else "under", "gap": abs(gap)},
    }


def test_200_seeds_are_valid_and_solvable():
    over = 0
    for seed in range(200):
        drill = costing.build(seed)
        answers = solve(drill)
        for step in costing.STEPS:
            wrong = [line for line in costing.mark(drill, step, answers[step]) if not line["correct"]]
            assert not wrong, (seed, step, wrong)
        finish = date.fromisoformat(answers["dates"]["finish"])
        assert answers["total"]["project_total"] <= drill["budget"]
        assert drill["start"].weekday() < 5 and finish.weekday() < 5 and finish <= drill["deadline"]
        assert workdays(drill["start"], finish) == sum(answers["days"].values())
        assert drill["buy"] != drill["lease"]
        assert len(drill["delays"]) in (2, 3) and drill["extra_wages"] > 0
        assert not costing.valid_order([t["id"] for t in drill["tasks"]], drill["after"])
        assert costing.build(seed) == drill
        over += answers["partb"]["side"] == "over"
    assert 0 < over < 200


def test_any_order_that_keeps_the_dependencies():
    drill = costing.build(3)

    def ok(order):
        return costing.mark(drill, "dates", {"order": order})[0]["correct"]

    order = drill["order"]
    early = ["testplan", "network", "server"]
    assert ok(order) and ok(early + [i for i in order if i not in early])
    assert ok(["server", "network", "testplan"] + [i for i in order if i not in early])
    assert not ok(order[::-1]) and not ok(order[:-1]) and not ok(order + [order[0]]) and not ok([])
    swapped = order[:-2] + [order[-1], order[-2]]  # training before deployment
    assert not ok(swapped)


def test_weekends_are_skipped():
    friday = date(2027, 1, 22)
    assert costing.add_workdays(friday, 0) == friday
    assert costing.add_workdays(friday, 1) == date(2027, 1, 25)
    assert costing.add_workdays(friday, 6) == date(2027, 2, 1)


def test_number_and_date_formats():
    for raw, value in [("£1,200", 1200), ("1200.00", 1200), (" 60 h ", 60), ("3 days", 3), (7.5, 7.5)]:
        assert costing.parse_number(raw) == value
    for raw in ["", None, "abc", "nan", "inf", "1e9", True, "12x"]:
        assert costing.parse_number(raw) is None
    assert costing.parse_date("05/02/2027") == costing.parse_date("2027-02-05") == date(2027, 2, 5)
    assert costing.parse_date("31/02/2027") is None and costing.parse_date("soon") is None


def test_new_check_finish(client):
    brief = client.post(f"{API}/new", json={"seed": 11}).json()
    assert brief == client.post(f"{API}/new", json={"seed": 11}).json()
    assert set(brief) == {"drill_id", "seed", "company", "summary", "staff", "tasks", "faults", "equipment", "start_date", "deadline", "budget", "rules"}
    assert all(set(t) == {"id", "name", "work", "after"} for t in brief["tasks"])
    drill = costing.build(11)
    for secret in (drill["finish"].isoformat(), drill["delays"][0]["text"]):
        assert secret not in json.dumps(brief, ensure_ascii=False)

    answers = solve(drill)
    first = brief["tasks"][0]["id"]
    answers["hours"][first] += 1
    res = client.post(f"{API}/check", json={"drill_id": "c1-11", "step": "hours", "answers": answers["hours"]}).json()
    assert res["right"] == res["total"] - 1
    assert "hours" in next(line for line in res["lines"] if line["id"] == first)["working"]

    res = client.post(f"{API}/finish", json={"drill_id": "c1-11", "answers": answers, "justification": "Delays."}).json()
    assert res["right"] == res["total"] - 1 and 9 <= res["score"] < 10
    assert res["reward"] is not None and len(res["plan"]) == len(brief["tasks"])
    with get_db() as conn:
        row = conn.execute("SELECT * FROM attempts WHERE id=?", (res["attempt"]["id"],)).fetchone()
    assert row["tool"] == "costing" and row["scenario_id"] == "c1-11" and row["score"] == res["score"]


def test_bad_input_is_rejected(client):
    for path, body in [
        ("new", {"seed": -1}), ("new", {"seed": "3"}), ("new", {"seed": True}),
        ("check", {"drill_id": "c1-x", "step": "hours", "answers": {}}),
        ("check", {"drill_id": "c1-1", "step": "nope", "answers": {}}),
        ("check", {"drill_id": "c1-1", "step": ["hours"], "answers": {}}),
        ("check", {"drill_id": "c1-1", "step": "hours", "answers": []}),
        ("check", {"drill_id": "c1-1", "step": "hours", "answers": {"test": "9" * 100}}),
        ("check", {"drill_id": "c1-1", "step": "dates", "answers": {"order": ["a"] * 99}}),
        ("finish", {"drill_id": "c1-1", "answers": {"other": {}}}),
        ("finish", {"drill_id": "c1-1", "answers": {}, "justification": "x" * 4000}),
    ]:
        assert client.post(f"{API}/{path}", json=body).status_code == 400, (path, body)
