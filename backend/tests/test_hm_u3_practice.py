"""Atlas-authored Unit 3 practice projects, budget suggestions and recalculation."""
from __future__ import annotations

import copy

import pytest

from app import gantt_engine, hm_contract, hm_lessons, holdmyhand as hm

PROJECTS = [
    ("u3-practice-school-network", "u3-school-network", "Tom Okafor"),
    ("u3-practice-cinema-platform", "u3-cinema-platform", "Aisha Khan"),
    ("u3-practice-hospital-appointments", "u3-hospital-appointments", "Ravi Shah"),
    ("u3-practice-retail-stock", "u3-retail-stock", "Daniel Fox"),
]


def worked_state(lesson: dict) -> dict:
    st = {"answers": {}, "exports": ["gantt", "resources", "cost"]}
    for a in lesson["activities"]:
        t, w = a["tool"], a["worked"]
        if t == "pid":
            st["answers"][a["id"]] = {s["id"]: s["worked"] for s in w["sections"]}
        elif t == "gantt":
            st["answers"][a["id"]] = {"project": w["project"]}
        elif t == "checkpoint":
            st["answers"][a["id"]] = {"products": w["products"], "issues_log": w["issues_log"], "quality": w["quality"], "lessons": w["lessons"]}
        elif t == "email":
            st["answers"][a["id"]] = {"from": w["from"], "to": w["to"], "subject": w["subject"], "body": w["text"], "text": w["text"]}
    return st


@pytest.mark.parametrize("lesson_id,family_id,engineer", PROJECTS)
def test_u3_practice_project_is_complete_valid_and_worked_answers_pass(lesson_id, family_id, engineer):
    lesson = hm_lessons.get_lesson(lesson_id)
    assert lesson and lesson["source_kind"] == "generated" and lesson["family_id"] == family_id
    assert hm_contract.validate_lesson(lesson) == []
    assert [a["id"] for a in lesson["activities"]] == ["u3-a1-pid", "u3-a2-planning", "u3-a3-checkpoint", "u3-a4-email"]
    for act in lesson["activities"]:
        assert act["mark_bands"] == [] and act["examiner_evidence"] == []
        assert "Atlas-authored practice project" in act["assessment_note"]
        assert act["steps"] and all(s.get("frame") for s in act["steps"])
    planning = next(a for a in lesson["activities"] if a["id"] == "u3-a2-planning")
    stages = [s["frame"]["tool_state"]["stage"] for s in planning["steps"]]
    assert stages == ["brief", "calendar", "task", "effort", "resource", "duration", "assignment_cost", "dependency", "schedule", "milestone", "summary", "conflict", "report"]
    facts = lesson["facts"]
    anchor = facts["anchor_task"]
    server = facts["server_task"]
    assert engineer in anchor["resource_name"] and anchor["resource_name"] == engineer
    assert server["hours"] == anchor["points"] * anchor["hours_per_point"]
    assert server["working_days"] == server["hours"] // 8
    assert server["labour"] == server["hours"] * facts["senior_network_rate"]
    # Part B issues, roles and benefits are scenario-specific and not copied from smart town.
    assert "Imran Hussain" not in str(facts) and "Kia Hails" not in str(facts) and "Sophia Hurrell" not in str(facts)
    assert "smart town" not in str(lesson).lower()
    out = hm.evaluate_submission(lesson, worked_state(lesson), "exam", "full", "")
    assert out["summary"]["complete"] is True and out["summary"]["passed"] == out["summary"]["checks_total"] == 28
    assert out["overall_estimate"]["available"] is False
    for a in out["activities"]:
        assert a["official_marks"]["awarded"] is None and a["estimate"]["available"] is False
    manifest = hm.get_lesson(client_conn(), lesson_id)["download_manifest"]
    assert manifest["generated"] is True and manifest["python"] is False and manifest["files"] == []


def client_conn():
    import sqlite3
    from app import db
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(db.SCHEMA)
    return conn


def test_u3_practice_negative_cases_are_flagged():
    # Checkpoint with invented completion date is flagged.
    lesson = hm_lessons.get_lesson("u3-practice-school-network")
    cp = next(a for a in lesson["activities"] if a["tool"] == "checkpoint")
    state = worked_state(lesson)
    bad = copy.deepcopy(state["answers"][cp["id"]])
    bad["quality"] = {"time": "The project completed on 30 October 2024.", "cost": "Final cost is £24,000.", "quality": "Testing done"}
    res = hm.evaluate_activity(lesson, cp, {"answers": {cp["id"]: bad}}, "guided")
    by_id = {c["id"]: c for c in res["checks"]}
    assert by_id["no_invented"]["status"] == "partial"
    assert by_id["overlap"]["status"] != "pass"

    # Email claiming a verified saving is flagged.
    email = next(a for a in lesson["activities"] if a["tool"] == "email")
    body = ("Dear Priya, the final cost forecast is £25,656.00 against the £24,000 budget, over by £1,656.00. "
            "The project achieved a verified 40% saving and is proven. Lifecycle: initiation, planning, execution, monitoring, closure. "
            "Lessons learned: improve planning. Recommend approve next phase.")
    res = hm.evaluate_activity(lesson, email, {"answers": {email["id"]: {"body": body}}}, "guided")
    by_id = {c["id"]: c for c in res["checks"]}
    assert by_id["evidence"]["status"] == "partial"
    assert by_id["criteria"]["status"] != "pass"

    # PID without risks or quality fails those checks.
    pid = next(a for a in lesson["activities"] if a["tool"] == "pid")
    answers = dict(state["answers"][pid["id"]])
    answers["risks"] = {"rows": []}
    res = hm.evaluate_activity(lesson, pid, {"answers": {pid["id"]: answers}}, "guided")
    by_id = {c["id"]: c for c in res["checks"]}
    assert by_id["risks"]["status"] != "pass"

    # Gantt with an unassigned task and missing exports is partial/missing, not complete.
    gantt = next(a for a in lesson["activities"] if a["tool"] == "gantt")
    project = copy.deepcopy(gantt["worked"]["project"])
    for t in project["tasks"]:
        if t["id"] == "t6":
            t.pop("resource_ids", None)
            t.pop("assignments", None)
    res = hm.evaluate_activity(lesson, gantt, {"answers": {gantt["id"]: {"project": project}}, "exports": []}, "guided")
    by_id = {c["id"]: c for c in res["checks"]}
    assert by_id["resources"]["status"] != "pass"
    assert by_id["three_outputs"]["status"] == "missing"


def test_budget_analysis_and_recalculation_for_practice_and_smart_town():
    lesson = hm_lessons.get_lesson("u3-practice-school-network")
    gantt = next(a for a in lesson["activities"] if a["id"] == "u3-a2-planning")
    project = gantt["worked"]["project"]
    computed = gantt["worked"]["computed"]
    analysis = gantt["worked"]["budget_analysis"]
    assert analysis["over_budget"] is True and analysis["feasible"] is False
    assert analysis["budget"] == 24000.0 and analysis["forecast"] == 25656.0 and analysis["shortfall"] == 1656.0
    assert "infeasible" in analysis["explanation"] and "24,000" in analysis["explanation"]
    assert analysis["requires_explicit_decision"] is True and analysis["constraints_preserved"]
    assert analysis["alternatives"], "qualified reassignments should be proposed"
    best = analysis["alternatives"][0]
    assert best["delta_cost"] < 0 and best["cost"] < analysis["forecast"]
    # Proposals preserve required work, staff rates and the deadline; nothing is applied automatically.
    assert len(best["project"]["tasks"]) == len(project["tasks"])
    assert best["project"]["deadline"] == project["deadline"]
    assert [r["rate_per_hour"] for r in best["project"]["resources"]] == [r["rate_per_hour"] for r in project["resources"]]
    assert best["trade_off"] and best["finish_date"]
    assert best["over_budget"] is True and best["fits_budget"] is False and best["shortfall"] > 0
    assert analysis["feasible_after_best_alternative"] is False and analysis["remaining_shortfall"] == best["shortfall"]
    # Applying the reviewed alternative changes the forecast and can be recomputed; no scope is removed.
    alt_project = copy.deepcopy(best["project"])
    alt_computed = gantt_engine.compute_project(alt_project)
    assert alt_computed["summary"]["total_cost"] == best["cost"]
    assert len(alt_computed["tasks"]) == len(computed["tasks"])
    assert all(t["name"] for t in alt_computed["tasks"])
    # Recalculation: changing a rate changes cost but not dates; moving the start shifts dates but not hours.
    rate_changed = copy.deepcopy(project)
    rate_changed["resources"][1]["rate_per_hour"] += 10
    comp_rate = gantt_engine.compute_project(rate_changed)
    assert comp_rate["summary"]["finish_date"] == computed["summary"]["finish_date"]
    assert comp_rate["summary"]["total_cost"] > computed["summary"]["total_cost"]
    moved = copy.deepcopy(project)
    moved["start_date"] = "2024-09-09"
    comp_moved = gantt_engine.compute_project(moved)
    assert comp_moved["summary"]["finish_date"] > computed["summary"]["finish_date"]
    assert comp_moved["summary"]["labour_cost"] == computed["summary"]["labour_cost"]
    assert comp_moved["summary"]["finish_date"] == "2024-10-21"
    # Smart-town £90,000 budget is infeasible and staff-only changes cannot close the gap.
    smart = hm_lessons.get_lesson("u3-jan2023-smart-town")
    smart_gantt = next(a for a in smart["activities"] if a["id"] == "u3-a2-planning")
    sm = gantt_engine.analyse_budget(smart_gantt["worked"]["project"])
    assert sm["budget"] == 90000.0 and sm["forecast"] == 101227.43 and sm["feasible"] is False
    assert "infeasible" in sm["explanation"] and "90,000" in sm["explanation"] and "10,747.43" in sm["explanation"]
    assert sm["alternatives"] and sm["alternatives"][0]["delta_cost"] < 0


def test_budget_analysis_in_compute_api_and_practice_modes(client):
    cat = client.get("/api/holdmyhand/catalog").json()
    by_id = {l["id"]: l for l in cat["lessons"]}
    for lid, fam, _ in PROJECTS:
        assert lid in by_id and by_id[lid]["family_id"] == fam and by_id[lid]["practice"] is True
        assert by_id[lid]["has_mark_scheme"] is False and by_id[lid]["has_examiner_report"] is False
    lesson = client.get("/api/holdmyhand/lessons/u3-practice-retail-stock").json()
    assert lesson["download_manifest"]["generated"] is True and lesson["download_manifest"]["python"] is False
    state = worked_state(lesson)
    # Gantt compute endpoint returns the budget analysis with trade-offs.
    gantt = next(a for a in lesson["activities"] if a["id"] == "u3-a2-planning")
    computed = client.post("/api/holdmyhand/gantt/compute", json={"project": gantt["worked"]["project"]}).json()
    analysis = computed["budget_analysis"]
    assert analysis["over_budget"] is True and analysis["alternatives"] and "infeasible" in analysis["explanation"]
    assert analysis["forecast"] == 28354.0 and analysis["budget"] == 27500.0
    # Watch records nothing; Guided instant check gives feedback; Exam withholds checks/exports until submission.
    watch = client.post("/api/holdmyhand/sessions", json={"lesson_id": "u3-practice-retail-stock", "mode": "watch", "scope": "focused", "activity_id": "u3-a1-pid", "device_id": "pytest-u3"}).json()["session"]
    sub_w = client.post(f"/api/holdmyhand/sessions/{watch['id']}/submit", json={"state": state}).json()
    assert sub_w["recorded"] is False and sub_w["result"]["kind"] == "watch_completion"
    chk = client.post("/api/holdmyhand/check", json={"lesson_id": "u3-practice-retail-stock", "activity_id": "u3-a1-pid", "answer": state["answers"]["u3-a1-pid"], "state": state, "mode": "guided"})
    assert chk.status_code == 200 and chk.json()["recorded"] is False and chk.json()["status"] == "complete"
    exam = client.post("/api/holdmyhand/sessions", json={"lesson_id": "u3-practice-retail-stock", "mode": "exam", "scope": "full", "device_id": "pytest-u3"}).json()["session"]
    assert client.post("/api/holdmyhand/check", json={"lesson_id": "u3-practice-retail-stock", "activity_id": "u3-a1-pid", "answer": state["answers"]["u3-a1-pid"], "state": state, "mode": "exam"}).status_code == 403
    assert client.get(f"/api/holdmyhand/sessions/{exam['id']}/export?type=revision").status_code == 400
    assert client.get(f"/api/holdmyhand/sessions/{exam['id']}/export?type=clean").status_code == 200
    sub = client.post(f"/api/holdmyhand/sessions/{exam['id']}/submit", json={"state": state}).json()
    assert sub["recorded"] is True and sub["result"]["summary"]["complete"] is True
    assert sub["result"]["mastery"]["independent"] is True
    assert sub["result"]["overall_estimate"]["available"] is False
    # Coach withheld in Exam before submission, works offline in Guided.
    old_ai = client.get("/api/settings").json()["ai"]
    try:
        client.put("/api/settings/ai", json={"mode": "offline"})
        step = next(a for a in lesson["activities"] if a["id"] == "u3-a2-planning")["steps"][3]
        base = {"lesson_id": "u3-practice-retail-stock", "activity_id": "u3-a2-planning", "step_id": step["id"], "depth": "standard", "question": "Why 88 hours?"}
        r = client.post("/api/holdmyhand/coach", json={**base, "mode": "guided"}).json()
        assert r["allowed"] is True and r["source"] == "reviewed_offline" and "88" in r["answer"]
        exam2 = client.post("/api/holdmyhand/sessions", json={"lesson_id": "u3-practice-retail-stock", "mode": "exam", "scope": "focused", "activity_id": "u3-a2-planning", "device_id": "pytest-u3"}).json()["session"]
        withheld = client.post("/api/holdmyhand/coach", json={**base, "mode": "exam", "session_id": exam2["id"]}).json()
        assert withheld["allowed"] is False and withheld["source"] == "withheld_exam"
    finally:
        client.put("/api/settings/ai", json={"mode": old_ai.get("mode", "online")})
