"""Atlas-authored Unit 4 practice families — contract, execution and API flow."""
from __future__ import annotations

import json

import pytest

from app import hm_contract, hm_lessons, hm_practice, holdmyhand as hm, python_runner as pr

FAMILIES = [
    ("u4-practice-parcel", "u4-parcel", hm_practice._parcel_spec),
    ("u4-practice-cinema", "u4-cinema", hm_practice._cinema_spec),
    ("u4-practice-hotel", "u4-hotel", hm_practice._hotel_spec),
    ("u4-practice-car-rental", "u4-car-rental", hm_practice._car_spec),
    ("u4-practice-sports", "u4-sports", hm_practice._sports_spec),
]


def worked_state(lesson: dict) -> dict:
    state = {"answers": {}, "run_evidence": [{"id": "run-1", "source": "server", "stdout": "ok"}]}
    for a in lesson["activities"]:
        t, w = a["tool"], a["worked"]
        if t == "flowchart":
            state["answers"][a["id"]] = {"flowchart": w["flowchart"]}
        elif t == "pseudocode":
            state["answers"][a["id"]] = {"pseudocode": "\n".join("  " * l["indent"] + l["text"] for l in w["pseudocode"])}
        elif t == "testplan":
            state["answers"][a["id"]] = {"rows": w["rows"]}
        elif t == "python":
            state["answers"][a["id"]] = {"code": w["python"]["code"]}
        elif t == "evaluation":
            state["answers"][a["id"]] = {"sections": {k: w["text"] for k in ("requirements", "quality", "conventions", "changes", "limitations")}}
    return state


@pytest.mark.parametrize("lesson_id,family_id,spec_fn", FAMILIES)
def test_family_lesson_is_complete_and_valid(lesson_id, family_id, spec_fn):
    lesson = hm_lessons.get_lesson(lesson_id)
    assert lesson and lesson["id"] == lesson_id
    assert lesson["source_kind"] == "generated" and lesson["family_id"] == family_id
    assert lesson["family_title"] and lesson["requirements"]
    assert hm_contract.validate_lesson(lesson) == []
    assert [a["id"] for a in lesson["activities"]] == hm_practice.U4_ACTS
    for act in lesson["activities"]:
        assert act["mark_bands"] == [] and act["examiner_evidence"] == []
        assert "Atlas-authored practice scenario" in act["assessment_note"]
        assert act["steps"] and all(s.get("frame") for s in act["steps"])
        # Guided + Exam + Watch all rely on the same steps/worked/grading.
        assert act["worked"] and act["checks"]
    # Generated booklets have no PDF annotations but keep linked requirements.
    assert lesson["annotations"] == []
    for r in lesson["requirements"]:
        assert r["activity_ids"] and r["annotation_ids"] == []
        assert r["quote"] and r["page"] >= 1
    # Every activity requirement is referenced by at least one step.
    used = {rid for act in lesson["activities"] for s in act["steps"] for rid in s["requirement_ids"]}
    for r in lesson["requirements"]:
        assert r["id"] in used, r["id"]
    # Offline pack metadata is completed by enrich_lesson (checked through the API below).
    assert lesson["source_docs"][0]["status"] == "generated"


@pytest.mark.parametrize("lesson_id,family_id,spec_fn", FAMILIES)
def test_family_python_program_passes_reviewed_tests_and_worked_evaluation(lesson_id, family_id, spec_fn):
    lesson = hm_lessons.get_lesson(lesson_id)
    py = next(a for a in lesson["activities"] if a["tool"] == "python")["worked"]["python"]
    res = pr.grade_python({"tests": py["tests"], "static_checks": py["static_checks"]}, py["code"])
    assert res["passed"] == res["total_checks"] and res["total_checks"] >= 10, [c for c in res["checks"] if c["status"] != "pass"]
    assert res["score"] == 10
    out = hm.evaluate_submission(lesson, worked_state(lesson), "exam", "full", "")
    assert out["summary"]["complete"] is True, [(a["activity_id"], [c for c in a["checks"] if c["status"] != "pass"]) for a in out["activities"] if a["status"] != "complete"]
    assert out["summary"]["passed"] == out["summary"]["checks_total"] >= 40
    for a in out["activities"]:
        assert a["status"] == "complete"
        assert a["official_marks"]["awarded"] is None
        assert a["estimate"]["available"] is False
    assert out["overall_estimate"]["available"] is False


def _stdout(lesson_id: str, stdin: str) -> str:
    lesson = hm_lessons.get_lesson(lesson_id)
    code = next(a for a in lesson["activities"] if a["tool"] == "python")["worked"]["python"]["code"]
    res = pr.run_code(code, stdin)
    assert res["exit_code"] == 0 and not res["timed_out"], res
    return res["stdout"]


def test_independent_expected_results_for_each_family():
    # Parcel: 90 cm and 10 kg chooses £20 over £5; tracking adds £5 to give £25.
    out = _stdout("u4-practice-parcel", "1\n30,30,30,10,no,yes\n")
    assert "base £20.00, extras £5.00, total £25.00" in out and "Total: £25.00" in out
    # Parcel: over 450 cm or 30 kg is rejected and adds nothing.
    out = _stdout("u4-practice-parcel", "2\n200,200,100,10,no,no\n30,20,20,1.5,no,no\n")
    assert "Parcel 1: not collected" in out and "Collected 1 of 2 parcels." in out and "Total: £5.00" in out

    # Cinema: 5 mixed tickets get 10% discount; 4 get none; overbooking declined and seats unchanged.
    out = _stdout("u4-practice-cinema", "5\n8\n15\n40\n70\n30\n4\n30\n30\n30\n30\n0\n")
    assert "Subtotal: £45.00" in out and "Discount: £4.50" in out and "Total: £40.50" in out
    assert "Seats remaining: 35" in out and "Subtotal: £44.00" in out and "Discount: £0.00" in out
    assert "Seats remaining: 31" in out and "Bookings complete. Seats remaining: 31" in out
    out = _stdout("u4-practice-cinema", "8\n30\n30\n30\n30\n30\n30\n30\n30\n" * 5 + "1\n30\n0\n")
    assert "Seats remaining: 0" in out and "Declined: only 0 seats available." in out and "Bookings complete. Seats remaining: 0" in out

    # Hotel: month boundary; invalid date; 15 nights rejected; Family 4 guests; breakfast per person per night.
    out = _stdout("u4-practice-hotel", "2026-01-30\n2026-02-02\n2\n0\nS\nyes\nyes\n")
    assert "Stay: 3 night(s), 2026-01-30 to 2026-02-02" in out and "Total: £354.00" in out
    out = _stdout("u4-practice-hotel", "2026-02-30\n2026-03-10\n2026-03-10\n2026-03-10\n2026-03-12\n2\n1\nS\nF\nno\nyes\n")
    assert "Invalid date. Use YYYY-MM-DD." in out and "Check-out must be after check-in" in out and "Standard sleeps up to 2" in out
    assert "Room: Family £240.00" in out and "Total: £256.00" in out
    out = _stdout("u4-practice-hotel", "2026-04-01\n2026-04-16\n2026-04-01\n2026-04-15\n1\n0\nS\nno\nno\n")
    assert "longer than 14 nights" in out and "Stay: 14 night(s)" in out and "Total: £1190.00" in out
    out = _stdout("u4-practice-hotel", "2026-05-01\n2026-05-03\n2\n2\nF\nyes\nno\n")
    assert "Room: Family £240.00" in out and "Breakfast: £100.00" in out and "Total: £340.00" in out

    # Car rental: exact mileage threshold and one mile over; deposit separate from rental cost.
    out = _stdout("u4-practice-car-rental", "E\n3\n300\n")
    assert "Extra miles: 0" in out and "Mileage charge: £0.00" in out and "Rental cost: £105.00" in out and "Total payable now: £255.00" in out
    out = _stdout("u4-practice-car-rental", "E\n3\n301\n")
    assert "Extra miles: 1" in out and "Mileage charge: £0.15" in out and "Rental cost: £105.15" in out
    assert "Refundable deposit: £150.00" in out and "Total payable now: £255.15" in out
    out = _stdout("u4-practice-car-rental", "V\n2\n600\n")
    assert "Rental cost: £175.00" in out and "Refundable deposit: £350.00" in out and "Total payable now: £525.00" in out

    # Sports: tie on total broken by best score; full tie alphabetical; rejected score not counted; incomplete data re-asked.
    out = _stdout("u4-practice-sports", "2\nAda\n90\n80\n70\nBen\n80\n80\n80\n")
    assert out.index("1. Ada - total 240, average 80.00, best 90") < out.index("2. Ben - total 240, average 80.00, best 80")
    assert "Winner: Ada" in out
    out = _stdout("u4-practice-sports", "2\nZara\n70\n80\n90\nAmy\n90\n80\n70\n")
    assert out.index("1. Amy - total 240, average 80.00, best 90") < out.index("2. Zara - total 240, average 80.00, best 90")
    out = _stdout("u4-practice-sports", "2\nAda\n101\n-1\nabc\n100\n0\n100\nBen\n50\n50\n50\n")
    assert "1. Ada - total 200, average 66.67, best 100" in out and "2. Ben - total 150, average 50.00, best 50" in out
    out = _stdout("u4-practice-sports", "2\nAda\n80\n\n90\n70\nBen\n60\n60\n60\n")
    assert "1. Ada - total 240, average 80.00, best 90" in out and "Entrants ranked: 2" in out


def test_negative_cases_are_flagged_not_praised():
    # Parcel flowchart adding both band prices fails the price rule.
    lesson = hm_lessons.get_lesson("u4-practice-parcel")
    flow_act = lesson["activities"][0]
    flow = json.loads(json.dumps(flow_act["worked"]["flowchart"]))
    next(n for n in flow["nodes"] if n["id"] == "p_price")["label"] = "base = sizePrice + weightPrice"
    res = hm.evaluate_activity(lesson, flow_act, {"answers": {"u4-a1-flowchart": {"flowchart": flow}}}, "guided")
    assert next(c for c in res["checks"] if c["id"] == "price_bands")["status"] != "pass"

    # Cinema pseudocode without the 10% discount rule fails.
    cinema = hm_lessons.get_lesson("u4-practice-cinema")
    pseudo_act = cinema["activities"][1]
    res = hm.evaluate_activity(cinema, pseudo_act, {"answers": {"u4-a2-pseudocode": {"pseudocode": "START\nINPUT tickets\nOUTPUT total\nEND"}}}, "guided")
    assert next(c for c in res["checks"] if c["id"] == "discount")["status"] != "pass"

    # Hotel test plan with generic expected results and invented actual evidence is flagged.
    hotel = hm_lessons.get_lesson("u4-practice-hotel")
    test_act = hotel["activities"][2]
    rows = [dict(r) for r in test_act["worked"]["rows"][:3]]
    for r in rows:
        r["expected"] = "works"
    rows[0]["actual"] = "It worked"
    res = hm.evaluate_activity(hotel, test_act, {"answers": {"u4-a3-testplan": {"rows": rows}}, "run_evidence": [{"source": "illustrative", "stdout": "demo"}]}, "guided")
    by_id = {c["id"]: c for c in res["checks"]}
    assert by_id["specific_expected"]["status"] == "missing"
    assert by_id["evidence_integrity"]["status"] == "partial"
    assert by_id["coverage"]["status"] != "pass"

    # Sports pseudocode that sorts by total only fails the tie-rule check.
    sports = hm_lessons.get_lesson("u4-practice-sports")
    pseudo_act = sports["activities"][1]
    bad_pseudo = "\n".join("  " * l["indent"] + l["text"] for l in pseudo_act["worked"]["pseudocode"]).replace("BY total DESC, best DESC, name A-Z", "BY total DESC")
    res = hm.evaluate_activity(sports, pseudo_act, {"answers": {"u4-a2-pseudocode": {"pseudocode": bad_pseudo}}}, "guided")
    assert next(c for c in res["checks"] if c["id"] == "ranking")["status"] != "pass"

    # Car test plan that treats the deposit as part of rental cost fails the separate-deposit check.
    car = hm_lessons.get_lesson("u4-practice-car-rental")
    test_act = car["activities"][2]
    rows = [dict(r) for r in test_act["worked"]["rows"]]
    for r in rows:
        r["expected"] = str(r["expected"]).replace("Refundable deposit", "Extra").replace("Total payable now", "Total")
    res = hm.evaluate_activity(car, test_act, {"answers": {"u4-a3-testplan": {"rows": rows}}}, "guided")
    assert next(c for c in res["checks"] if c["id"] == "deposit_separate")["status"] != "pass"


def test_practice_families_are_in_catalog_and_flow_through_modes(client):
    cat = client.get("/api/holdmyhand/catalog").json()
    by_id = {l["id"]: l for l in cat["lessons"]}
    for lid, family_id, _ in FAMILIES:
        assert lid in by_id and by_id[lid]["family_id"] == family_id and by_id[lid]["source_kind"] == "generated"
        assert by_id[lid]["has_mark_scheme"] is False and by_id[lid]["has_examiner_report"] is False
    # Watch records nothing; Guided instant check returns feedback without recording; Exam withholds until manual submission.
    lesson = client.get("/api/holdmyhand/lessons/u4-practice-parcel").json()
    manifest = lesson["download_manifest"]
    assert manifest["generated"] is True and manifest["python"] is True and manifest["files"] == []
    state = worked_state(lesson)
    watch = client.post("/api/holdmyhand/sessions", json={"lesson_id": "u4-practice-parcel", "mode": "watch", "scope": "focused", "activity_id": "u4-a1-flowchart", "device_id": "pytest-practice"}).json()["session"]
    sub_w = client.post(f"/api/holdmyhand/sessions/{watch['id']}/submit", json={"state": state}).json()
    assert sub_w["recorded"] is False and sub_w["result"]["kind"] == "watch_completion"
    guided = client.post("/api/holdmyhand/sessions", json={"lesson_id": "u4-practice-parcel", "mode": "guided", "scope": "focused", "activity_id": "u4-a1-flowchart", "device_id": "pytest-practice"}).json()["session"]
    chk = client.post("/api/holdmyhand/check", json={"lesson_id": "u4-practice-parcel", "activity_id": "u4-a1-flowchart", "answer": state["answers"]["u4-a1-flowchart"], "state": state, "mode": "guided"})
    assert chk.status_code == 200 and chk.json()["recorded"] is False and chk.json()["status"] == "complete"
    exam = client.post("/api/holdmyhand/sessions", json={"lesson_id": "u4-practice-parcel", "mode": "exam", "scope": "focused", "activity_id": "u4-a1-flowchart", "device_id": "pytest-practice"}).json()["session"]
    assert client.post("/api/holdmyhand/check", json={"lesson_id": "u4-practice-parcel", "activity_id": "u4-a1-flowchart", "answer": state["answers"]["u4-a1-flowchart"], "state": state, "mode": "exam"}).status_code == 403
    blocked = client.get(f"/api/holdmyhand/sessions/{exam['id']}/export?type=revision")
    assert blocked.status_code == 400 and "locked during an unsubmitted Exam attempt" in blocked.json()["detail"]
    assert client.get(f"/api/holdmyhand/sessions/{exam['id']}/export?type=clean").status_code == 200
    sub = client.post(f"/api/holdmyhand/sessions/{exam['id']}/submit", json={"state": state}).json()
    assert sub["recorded"] is True and sub["result"]["summary"]["complete"] is True
    assert sub["result"]["mastery"]["independent"] is True
    assert client.get(f"/api/holdmyhand/sessions/{exam['id']}/export?type=revision").status_code == 200
    # Coach works offline for a practice family step and withholds in unsubmitted Exam.
    old_ai = client.get("/api/settings").json()["ai"]
    try:
        client.put("/api/settings/ai", json={"mode": "offline"})
        step = next(a for a in lesson["activities"] if a["id"] == "u4-a1-flowchart")["steps"][10]
        base = {"lesson_id": "u4-practice-parcel", "activity_id": "u4-a1-flowchart", "step_id": step["id"], "depth": "standard", "question": "Why the higher price?"}
        r = client.post("/api/holdmyhand/coach", json={**base, "mode": "guided"}).json()
        assert r["allowed"] is True and r["source"] == "reviewed_offline" and "higher" in r["answer"].lower()
        exam2 = client.post("/api/holdmyhand/sessions", json={"lesson_id": "u4-practice-parcel", "mode": "exam", "scope": "focused", "activity_id": "u4-a1-flowchart", "device_id": "pytest-practice"}).json()["session"]
        withheld = client.post("/api/holdmyhand/coach", json={**base, "mode": "exam", "session_id": exam2["id"]}).json()
        assert withheld["allowed"] is False and withheld["source"] == "withheld_exam"
    finally:
        client.put("/api/settings/ai", json={"mode": old_ai.get("mode", "online")})
