from __future__ import annotations

import json
import sqlite3

import pytest

from app import db, hm_lessons, holdmyhand as hm, study_policy


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def mem_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(db.SCHEMA)
    return conn


def worked_answers(lesson: dict) -> dict:
    answers = {}
    for a in lesson["activities"]:
        t, w = a["tool"], a["worked"]
        if t == "flowchart":
            answers[a["id"]] = {"flowchart": w["flowchart"]}
        elif t == "pseudocode":
            answers[a["id"]] = {"pseudocode": "\n".join("  " * (l.get("indent") or 0) + l["text"] for l in w["pseudocode"])}
        elif t == "testplan":
            answers[a["id"]] = {"rows": w["rows"]}
        elif t == "python":
            answers[a["id"]] = {"code": w["python"]["code"]}
        elif t == "evaluation":
            answers[a["id"]] = {"sections": {
                "requirements": "The program meets the requirement to validate the character count because test 1 shows 4 is rejected and 5 is accepted. It generates the target and outputs name, time and correct count. A limitation is history is not saved.",
                "quality": "The comparison loop is efficient because it checks each position once in O(n). It is robust because invalid input is rejected and readable with helper functions.",
                "conventions": "I used snake_case naming, docstrings and constants such as MIN_CHARS so a third party can maintain the code; comments explain intent and PEP 8 indentation is consistent.",
                "changes": "During testing, test 4 failed because the loop used > 5 instead of >= 5. I fixed the bug and retested; test 2 then showed the boundary accepted.",
                "limitations": "A limitation is the timer depends on perf_counter and history is not saved. This affects the user; I would improve it next time by saving results.",
            }}
        elif t == "pid":
            answers[a["id"]] = {s["id"]: s["worked"] for s in w["sections"]}
        elif t == "gantt":
            answers[a["id"]] = {"project": w["project"]}
        elif t == "checkpoint":
            answers[a["id"]] = {"products": w["products"], "issues_log": w["issues_log"], "quality": w["quality"], "lessons": w["lessons"]}
        elif t == "email":
            answers[a["id"]] = {"from": w["from"], "to": w["to"], "subject": w["subject"], "body": w["text"], "text": w["text"]}
    return answers


def worked_state(lesson: dict) -> dict:
    return {
        "answers": worked_answers(lesson),
        "run_evidence": [{"id": "run-1", "source": "server", "stdout": "ok"}] if any(a["tool"] == "python" for a in lesson["activities"]) else [],
        "exports": ["gantt", "resources", "cost"],
    }


# ---------------------------------------------------------------------------
# Lesson library: facts, variants, worked solutions
# ---------------------------------------------------------------------------

def test_catalog_lists_pilots_variants_and_modes(client):
    data = client.get("/api/holdmyhand/catalog").json()
    ids = {l["id"]: l for l in data["lessons"]}
    assert {"u4-jan2026-typing", "u3-jan2023-smart-town", "u4-typing-variant-1", "u3-smart-town-variant-1"} <= set(ids)
    assert ids["u4-jan2026-typing"]["source_kind"] == "original" and ids["u4-jan2026-typing"]["has_mark_scheme"] is True
    assert ids["u3-jan2023-smart-town"]["has_mark_scheme"] is False and ids["u3-jan2023-smart-town"]["has_examiner_report"] is False
    assert ids["u4-typing-variant-1"]["source_kind"] == "generated" and ids["u4-typing-variant-1"]["has_mark_scheme"] is False
    assert data["modes"] == ["watch", "guided", "exam"]
    assert data["timer_defaults"]["timer_enabled"] is False


def test_u3_original_facts_and_baseline_match_paper(client):
    lesson = client.get("/api/holdmyhand/lessons/u3-jan2023-smart-town").json()
    facts = lesson["facts"]
    assert facts["senior_network_rate"] == 35.0
    assert facts["server_task"]["hours"] == 80
    assert facts["server_task"]["working_days"] == 10
    assert facts["server_task"]["labour"] == 2800.0
    assert facts["server_task"]["subtotal"] == 12800.0
    assert facts["server_task"]["budget_remaining"] == 77200.0
    gantt = next(a for a in lesson["activities"] if a["id"] == "u3-a2-planning")
    summary = gantt["worked"]["computed"]["summary"]
    assert summary["labour_cost"] == 43102.0
    assert summary["equipment_cost"] == 58125.43
    assert summary["total_cost"] == 101227.43
    assert summary["budget"] == 90000.0
    assert summary["over_budget"] is True
    assert summary["finish_date"] == "2023-05-10"
    assert summary["late_working_days"] == 32
    assert "r-ssw" in summary["overloaded_resources"]
    assert "£35/hour" in lesson["planning_note_correction"]
    assert lesson["source_status"]["mark_scheme"] == "missing"
    assert lesson["source_status"]["examiner_report"] == "missing"
    # No official band/submark estimates for January 2023.
    for a in lesson["activities"]:
        assert a["mark_bands"] == []
        note = a["assessment_note"].lower()
        assert ("no matched" in note or "no official" in note or "no verified" in note) and "2023" in note
        for ev in a.get("examiner_evidence") or []:
            assert ev.get("cross_series") is True


def test_variants_are_labelled_and_internally_consistent(client):
    u4v = client.get("/api/holdmyhand/lessons/u4-typing-variant-1").json()
    assert u4v["source_kind"] == "generated"
    assert u4v["facts"]["min_chars"] == 6 and u4v["facts"]["max_chars"] == 12
    flow_labels = [n["label"] for n in next(a for a in u4v["activities"] if a["tool"] == "flowchart")["worked"]["flowchart"]["nodes"]]
    assert any("6" in l and "12" in l for l in flow_labels)
    assert u4v["source_status"]["mark_scheme"] == "none" and u4v["source_status"]["examiner_report"] == "none"
    assert u4v["variation_notes"]

    u3v = client.get("/api/holdmyhand/lessons/u3-smart-town-variant-1").json()
    assert u3v["source_kind"] == "generated"
    assert u3v["facts"]["senior_network_rate"] == 42.0 and u3v["facts"]["budget"] == 95000.0
    pid = next(a for a in u3v["activities"] if a["id"] == "u3-a1-pid")
    obj1 = pid["worked"]["sections"][2]["worked"]["rows"][0]["objective"]
    assert "£95,000" in obj1 and "£90,000" not in obj1
    gantt = next(a for a in u3v["activities"] if a["id"] == "u3-a2-planning")
    planning_goals = " ".join(s["goal"] for s in gantt["steps"])
    assert "£95,000" in planning_goals and "£90,000" not in planning_goals
    assert "£42" in planning_goals and "£35" not in planning_goals
    assert gantt["worked"]["cost_summary"]["budget"] == 95000.0
    assert "£42/hour" in u3v["planning_note_correction"]
    assert "£90,000" not in u3v["planning_note_correction"]

    u3v2 = client.get("/api/holdmyhand/lessons/u3-smart-town-variant-2").json()
    assert u3v2["facts"]["budget"] == 92000.0 and u3v2["facts"]["start_date"] == "2023-01-16" and u3v2["facts"]["deadline"] == "2023-04-03"
    cp = next(a for a in u3v2["activities"] if a["id"] == "u3-a3-checkpoint")
    assert "5 days" in cp["worked"]["products"][0]["work"]
    assert "3 April 2023" in cp["worked"]["quality"]["time"]


@pytest.mark.parametrize("seed", [None, 1, 2, 3])
def test_worked_solutions_pass_every_check_for_both_units_and_variants(seed):
    for builder, expected_checks in ((hm_lessons.build_u4_lesson, 42), (hm_lessons.build_u3_lesson, 28)):
        lesson = builder(seed)
        result = hm.evaluate_submission(lesson, worked_state(lesson), "exam", "full", "")
        assert result["summary"]["complete"] is True, (lesson["id"], result["summary"])
        assert result["summary"]["checks_total"] == expected_checks
        assert result["summary"]["passed"] == expected_checks
        for act in result["activities"]:
            assert act["status"] == "complete", (act["activity_id"], [c for c in act["checks"] if c["status"] != "pass"])
            assert act["official_marks"]["awarded"] is None
            if lesson["unit_id"] == "unit3" or lesson["source_kind"] == "generated":
                assert act["estimate"]["available"] is False


def test_negative_checks_are_honest_not_fabricated():
    u4 = hm_lessons.build_u4_lesson(None)
    u3 = hm_lessons.build_u3_lesson(None)

    # Test plan with typed actual results but no saved run evidence is flagged.
    tp = next(a for a in u4["activities"] if a["tool"] == "testplan")
    rows = [dict(r) for r in tp["worked"]["rows"]]
    rows[0]["actual"] = "It worked"
    res = hm.evaluate_activity(u4, tp, {"answers": {tp["id"]: {"rows": rows}}, "run_evidence": []}, "guided")
    ev = next(c for c in res["checks"] if c["id"] == "evidence_integrity")
    assert ev["status"] == "partial" and "never invent" in ev["detail"].lower()

    # Checkpoint with confused roles and invented finish date.
    cp = next(a for a in u3["activities"] if a["tool"] == "checkpoint")
    bad = {
        "products": [{"product": "Server", "work": "Server installed and network tested; app completed.", "status": "Complete"}],
        "issues_log": [{"description": "Senior Software Engineer (Sophia Hurrell, network engineer) was absent. Cabling delayed 4 days. Security shutdown scripts caused 8 days.", "action": "Done", "status": "Closed"}],
        "quality": {"time": "Completed on 1 April 2023", "cost": "Final cost is £90,000", "quality": "Testing done"},
        "lessons": [{"lesson": "Be better", "cause": "x", "impact": "y", "transfer": "z"}],
    }
    res = hm.evaluate_activity(u3, cp, {"answers": {cp["id"]: bad}}, "guided")
    by_id = {c["id"]: c for c in res["checks"]}
    assert by_id["roles"]["status"] != "pass"
    assert by_id["no_invented"]["status"] == "partial"

    # Email claiming unmeasured 40% saving is flagged, never praised as proven evidence.
    em = next(a for a in u3["activities"] if a["tool"] == "email")
    body = ("Dear Imran, final cost forecast is £101,227.43 against the £90,000 budget, over budget by £11,227.43. "
            "The project achieved a verified 40% saving on utility bills. Success criteria met. "
            "Lifecycle: initiation, planning, execution, monitoring and closure. Lessons learned: security and delivery improved. Recommend approve next phase.")
    res = hm.evaluate_activity(u3, em, {"answers": {em["id"]: {"body": body}}}, "guided")
    by_id = {c["id"]: c for c in res["checks"]}
    assert by_id["evidence"]["status"] == "partial"

    # Flowchart with decision exits missing labels is partial.
    fc = next(a for a in u4["activities"] if a["tool"] == "flowchart")
    flow = json.loads(json.dumps(fc["worked"]["flowchart"]))
    for e in flow["edges"]:
        if e["from"] == "num_dec":
            e["label"] = ""
    res = hm.evaluate_activity(u4, fc, {"answers": {fc["id"]: {"flowchart": flow}}}, "guided")
    by_id = {c["id"]: c for c in res["checks"]}
    assert by_id["labels"]["status"] != "pass"


def test_empty_answers_produce_missing_checks_not_marks():
    for lesson in (hm_lessons.build_u4_lesson(None), hm_lessons.build_u3_lesson(None)):
        res = hm.evaluate_submission(lesson, {"answers": {}}, "guided", "full", "")
        assert res["summary"]["complete"] is False
        assert res["summary"]["passed"] == 0
        for act in res["activities"]:
            assert act["official_marks"]["awarded"] is None
            assert act["status"] != "complete"


# ---------------------------------------------------------------------------
# Sessions, progress, mastery, idempotency (API)
# ---------------------------------------------------------------------------

def _create(client, lesson_id: str, mode: str, scope: str = "full", activity_id: str = "", device: str = "pytest-device"):
    r = client.post("/api/holdmyhand/sessions", json={"lesson_id": lesson_id, "mode": mode, "scope": scope, "activity_id": activity_id, "device_id": device})
    assert r.status_code == 200, r.text
    return r.json()["session"]


def test_guided_exam_watch_mastery_and_idempotent_submit(client):
    u4 = client.get("/api/holdmyhand/lessons/u4-jan2026-typing").json()
    state = worked_state(u4)

    # Guided full paper: assisted, never independent; duplicate submit idempotent.
    s = _create(client, "u4-jan2026-typing", "guided")
    client.patch(f"/api/holdmyhand/sessions/{s['id']}", json={"state": state, "device_id": "pytest-device"})
    sub = client.post(f"/api/holdmyhand/sessions/{s['id']}/submit", json={"state": state}).json()
    assert sub["recorded"] is True and sub["duplicate"] is False
    assert sub["result"]["summary"]["complete"] is True and sub["result"]["summary"]["passed"] == 42
    assert sub["result"]["mastery"]["independent"] is False
    assert sub["result"]["mastery"]["assisted"] is True
    assert sub["result"]["mastery"]["transfer_required"] is True
    assert sub["result"]["mastery"]["transfer_lesson_id"].startswith("u4-typing-variant-")
    prog = client.get("/api/holdmyhand/progress?lesson_id=u4-jan2026-typing").json()["progress"]
    p_ev = next(p for p in prog if p["activity_id"] == "u4-a5-evaluation")
    assert p_ev["attempted"] is True and p_ev["solved_with_help"] is True and p_ev["independently_demonstrated"] is False
    attempts_before = p_ev["attempts"]
    dup = client.post(f"/api/holdmyhand/sessions/{s['id']}/submit", json={"state": state}).json()
    assert dup["duplicate"] is True
    p_after = next(p for p in client.get("/api/holdmyhand/progress?lesson_id=u4-jan2026-typing").json()["progress"] if p["activity_id"] == "u4-a5-evaluation")
    assert p_after["attempts"] == attempts_before

    # Exam full paper with no hints: independently demonstrated for every activity.
    s2 = _create(client, "u4-jan2026-typing", "exam")
    sub2 = client.post(f"/api/holdmyhand/sessions/{s2['id']}/submit", json={"state": state}).json()
    assert sub2["result"]["summary"]["complete"] is True
    assert sub2["result"]["mastery"]["independent"] is True
    prog2 = client.get("/api/holdmyhand/progress?lesson_id=u4-jan2026-typing").json()["progress"]
    assert all(p["independently_demonstrated"] for p in prog2 if p["lesson_id"] == "u4-jan2026-typing" and p["attempted"])

    # Exam with hints used: recorded as assisted, not independent (use a fresh lesson to isolate progress).
    u3 = client.get("/api/holdmyhand/lessons/u3-jan2023-smart-town").json()
    s3 = _create(client, "u3-jan2023-smart-town", "exam")
    hinted = {**worked_state(u3), "hints_used": 1}
    sub3 = client.post(f"/api/holdmyhand/sessions/{s3['id']}/submit", json={"state": hinted}).json()
    assert sub3["result"]["mastery"]["independent"] is False
    assert sub3["result"]["mastery"]["assisted"] is True
    prog3 = client.get("/api/holdmyhand/progress?lesson_id=u3-jan2023-smart-town").json()["progress"]
    assert all(p["independently_demonstrated"] is False and p["solved_with_help"] is True for p in prog3 if p["attempted"])

    # Watch never records an attempt, mark, streak or mastery (fresh variant lesson).
    before = client.get("/api/holdmyhand/progress?lesson_id=u4-typing-variant-1").json()["progress"]
    sw = _create(client, "u4-typing-variant-1", "watch")
    subw = client.post(f"/api/holdmyhand/sessions/{sw['id']}/submit", json={"state": worked_state(hm_lessons.build_u4_lesson(1))}).json()
    assert subw["recorded"] is False and subw["session"]["status"] == "completed"
    assert subw["result"]["kind"] == "watch_completion" and subw["result"]["recorded"] is False
    after = client.get("/api/holdmyhand/progress?lesson_id=u4-typing-variant-1").json()["progress"]
    assert all(not p["attempted"] for p in after) and all(not p["attempted"] for p in before)


def test_instant_check_withheld_in_exam_and_records_nothing(client):
    u4 = client.get("/api/holdmyhand/lessons/u4-jan2026-typing").json()
    state = worked_state(u4)
    r = client.post("/api/holdmyhand/check", json={"lesson_id": "u4-jan2026-typing", "activity_id": "u4-a5-evaluation", "answer": state["answers"]["u4-a5-evaluation"], "state": state, "mode": "exam"})
    assert r.status_code == 403
    r = client.post("/api/holdmyhand/check", json={"lesson_id": "u4-jan2026-typing", "activity_id": "u4-a5-evaluation", "answer": state["answers"]["u4-a5-evaluation"], "state": state, "mode": "guided"})
    assert r.status_code == 200
    body = r.json()
    assert body["recorded"] is False and body["kind"] == "instant_check"
    assert body["passed"] == 6 and body["total_checks"] == 6
    assert body["official_marks"]["awarded"] is None


def test_annotations_downloads_and_exports(client):
    s = _create(client, "u4-jan2026-typing", "guided", "focused", "u4-a5-evaluation")
    state = worked_state(client.get("/api/holdmyhand/lessons/u4-jan2026-typing").json())
    client.patch(f"/api/holdmyhand/sessions/{s['id']}", json={"state": state, "device_id": "pytest-device"})
    anns = [{"id": "a1", "page": 1, "type": "highlight", "label": "Note", "text": "My note", "x": 0.1, "y": 0.2, "w": 0.2, "h": 0.05}]
    saved = client.put(f"/api/holdmyhand/sessions/{s['id']}/annotations", json={"annotations": anns}).json()
    assert saved["annotations"][0]["text"] == "My note"
    assert client.get(f"/api/holdmyhand/sessions/{s['id']}/annotations").json()["annotations"][0]["id"] == "a1"

    sub = client.post(f"/api/holdmyhand/sessions/{s['id']}/submit", json={"state": state}).json()
    assert sub["recorded"] is True
    rev = client.get(f"/api/holdmyhand/sessions/{s['id']}/export?type=revision")
    clean = client.get(f"/api/holdmyhand/sessions/{s['id']}/export?type=clean")
    assert rev.status_code == 200 and clean.status_code == 200
    assert rev.content[:5] == b"%PDF-" and clean.content[:5] == b"%PDF-"
    assert len(rev.content) > len(clean.content)
    assert client.get(f"/api/holdmyhand/sessions/{s['id']}/export?type=other").status_code == 400

    reg = client.post("/api/holdmyhand/downloads", json={"lesson_id": "u4-jan2026-typing", "version": "2026-12-21.1", "size_bytes": 1234, "device_id": "pytest-device"})
    assert reg.status_code == 200
    listed = client.get("/api/holdmyhand/downloads").json()["downloads"]
    assert any(d["lesson_id"] == "u4-jan2026-typing" for d in listed)


# ---------------------------------------------------------------------------
# Sync, conflicts, idempotency (in-memory DB)
# ---------------------------------------------------------------------------

def test_offline_created_submission_syncs_once_and_is_idempotent():
    conn = mem_db()
    lesson = hm.get_lesson(conn, "u4-typing-variant-1")
    state = worked_state(hm_lessons.build_u4_lesson(1))
    result = hm.evaluate_submission(lesson, state, "exam", "full", "")
    op = {
        "op_id": "op_offline_1", "entity": "session", "entity_id": "hm_local_abc",
        "payload": {"lesson_id": "u4-typing-variant-1", "mode": "exam", "scope": "full", "activity_id": "", "status": "submitted", "state": state, "result": result, "base_version": None, "submission_id": "sub_x"},
    }
    first = hm.sync(conn, {"device_id": "phone", "ops": [op]})
    r1 = first["results"][0]
    assert r1["status"] == "applied" and r1["submitted"] is True
    sess = hm.get_session(conn, "hm_local_abc")
    assert sess["status"] == "submitted" and sess["result"]["summary"]["complete"] is True
    prog = hm.get_progress_for(conn, "u4-typing-variant-1")["progress"]
    assert all(p["attempted"] and p["independently_demonstrated"] for p in prog)
    attempts = {p["activity_id"]: p["attempts"] for p in prog}
    assert all(v == 1 for v in attempts.values())

    # Replaying the exact same op_id is a no-op: no duplicate session, attempts or progress.
    second = hm.sync(conn, {"device_id": "phone", "ops": [op]})
    assert second["results"][0]["status"] == "already_applied"
    prog2 = hm.get_progress_for(conn, "u4-typing-variant-1")["progress"]
    assert {p["activity_id"]: p["attempts"] for p in prog2} == attempts
    assert len(hm.list_sessions(conn, "u4-typing-variant-1")) == 1
    conn.close()


def test_offline_existing_session_submission_records_progress_after_conflict_free_sync():
    conn = mem_db()
    lesson = hm.get_lesson(conn, "u3-smart-town-variant-1")
    created = hm.create_session(conn, {"lesson_id": lesson["id"], "mode": "guided", "scope": "focused", "activity_id": "u3-a4-email", "device_id": "laptop"})
    state = worked_state(hm_lessons.build_u3_lesson(1))
    # Device edits offline against v1; server is still at v1 -> submission applies and records progress.
    op = {"op_id": "op_offline_2", "entity": "session", "entity_id": created["id"], "payload": {"status": "submitted", "state": state, "submission_id": "sub_y", "base_version": 1}}
    res = hm.sync(conn, {"device_id": "phone", "ops": [op]})
    assert res["results"][0]["status"] == "applied" and res["results"][0]["submitted"] is True
    sess = hm.get_session(conn, created["id"])
    assert sess["status"] == "submitted" and sess["result"]["summary"]["complete"] is True
    prog = hm.get_progress_for(conn, lesson["id"])["progress"]
    row = next(p for p in prog if p["activity_id"] == "u3-a4-email")
    assert row["attempted"] is True and row["solved_with_help"] is True and row["independently_demonstrated"] is False
    # Re-submitting same submission id is idempotent (no conflict, attempts unchanged).
    dup = hm.sync(conn, {"device_id": "phone", "ops": [{**op, "op_id": "op_offline_2b"}]})
    assert dup["results"][0]["status"] in ("already_applied", "applied")
    assert dup["results"][0].get("status") != "conflict"
    conn.close()


def test_conflicts_preserve_both_versions_and_support_all_resolutions():
    conn = mem_db()
    lesson = hm.get_lesson(conn, "u4-jan2026-typing")
    base = hm.create_session(conn, {"lesson_id": lesson["id"], "mode": "guided", "scope": "focused", "activity_id": "u4-a5-evaluation", "device_id": "laptop"})
    # Another device advances the server session to v2.
    hm.update_session(conn, base["id"], {"state": {"answers": {"u4-a5-evaluation": {"text": "SERVER VERSION C"}}}, "device_id": "tablet"})
    # Offline phone syncs an edit based on v1 -> conflict preserved, server unchanged.
    local_state = {"answers": {"u4-a5-evaluation": {"text": "LOCAL OFFLINE B"}}}
    op = {"op_id": "op_conf_1", "entity": "session", "entity_id": base["id"], "payload": {"status": "in_progress", "state": local_state, "base_version": 1}}
    res = hm.sync(conn, {"device_id": "phone", "ops": [op]})
    assert res["results"][0]["status"] == "conflict"
    conflict_id = res["results"][0]["conflict_id"]
    assert len(hm.list_conflicts(conn)) == 1
    server = hm.get_session(conn, base["id"])
    assert server["state"]["answers"]["u4-a5-evaluation"]["text"] == "SERVER VERSION C"

    # keep_both: server stays C, local B becomes a separate preserved draft.
    both = hm.resolve_conflict(conn, conflict_id, "keep_both")
    assert both["resolved"] is True and both["copied_session_id"]
    copy = hm.get_session(conn, both["copied_session_id"])
    assert copy["status"] == "in_progress" and copy["result"]["conflict_copy_of"] == base["id"]
    assert copy["state"]["answers"]["u4-a5-evaluation"]["text"] == "LOCAL OFFLINE B"
    assert hm.get_session(conn, base["id"])["state"]["answers"]["u4-a5-evaluation"]["text"] == "SERVER VERSION C"
    assert hm.list_conflicts(conn) == []

    # Second conflict resolved with keep_local applies the local version.
    hm.update_session(conn, base["id"], {"state": {"answers": {"u4-a5-evaluation": {"text": "SERVER D"}}}, "device_id": "tablet"})
    op2 = {"op_id": "op_conf_2", "entity": "session", "entity_id": base["id"], "payload": {"status": "in_progress", "state": {"answers": {"u4-a5-evaluation": {"text": "LOCAL E"}}}, "base_version": 1}}
    r2 = hm.sync(conn, {"device_id": "phone", "ops": [op2]})
    assert r2["results"][0]["status"] == "conflict"
    hm.resolve_conflict(conn, r2["results"][0]["conflict_id"], "keep_local")
    assert hm.get_session(conn, base["id"])["state"]["answers"]["u4-a5-evaluation"]["text"] == "LOCAL E"

    # Third conflict resolved with keep_server leaves the server version intact.
    hm.update_session(conn, base["id"], {"state": {"answers": {"u4-a5-evaluation": {"text": "SERVER F"}}}, "device_id": "tablet"})
    op3 = {"op_id": "op_conf_3", "entity": "session", "entity_id": base["id"], "payload": {"status": "in_progress", "state": {"answers": {"u4-a5-evaluation": {"text": "LOCAL G"}}}, "base_version": 1}}
    r3 = hm.sync(conn, {"device_id": "phone", "ops": [op3]})
    assert r3["results"][0]["status"] == "conflict"
    hm.resolve_conflict(conn, r3["results"][0]["conflict_id"], "keep_server")
    assert hm.get_session(conn, base["id"])["state"]["answers"]["u4-a5-evaluation"]["text"] == "SERVER F"
    with pytest.raises(KeyError):
        hm.resolve_conflict(conn, "missing", "keep_server")
    conn.close()


def test_sync_progress_op_never_lowers_mastery():
    conn = mem_db()
    hm._upsert_progress(conn, "u4-jan2026-typing", "u4-a1-flowchart", viewed=True, attempted=True, helped=False, independent=True, best=12.0)
    res = hm.sync(conn, {"device_id": "phone", "ops": [{
        "op_id": "op_prog_1", "entity": "progress", "entity_id": "u4-jan2026-typing::u4-a1-flowchart",
        "payload": {"lesson_id": "u4-jan2026-typing", "activity_id": "u4-a1-flowchart", "viewed": True, "attempted": True, "solved_with_help": False, "independently_demonstrated": False, "attempts": 0},
    }]})
    assert res["results"][0]["status"] == "applied"
    row = next(p for p in hm.get_progress_for(conn, "u4-jan2026-typing")["progress"] if p["activity_id"] == "u4-a1-flowchart")
    assert row["independently_demonstrated"] is True
    assert row["attempts"] == 1
    conn.close()


# ---------------------------------------------------------------------------
# Coach guardrails
# ---------------------------------------------------------------------------

def test_coach_offline_reviewed_exam_withheld_and_policy_refusal(client):
    lesson = client.get("/api/holdmyhand/lessons/u4-jan2026-typing").json()
    act = lesson["activities"][0]
    step_id = act["steps"][0]["id"]
    base = {"lesson_id": "u4-jan2026-typing", "activity_id": act["id"], "step_id": step_id, "mode": "guided", "depth": "standard"}
    old_ai = client.get("/api/settings").json()["ai"]
    try:
        client.put("/api/settings/ai", json={"mode": "offline"})
        r = client.post("/api/holdmyhand/coach", json={**base, "question": "Why does 4 fail but 5 pass?"}).json()
        assert r["allowed"] is True and r["source"] == "reviewed_offline"
        assert f"**Evidence** — page {act['steps'][0]['evidence']['page']}" in r["answer"]
        assert act["steps"][0]["evidence"]["quote"] and act["steps"][0]["hints"]
        assert r["citations"] and r["citations"][0]["page"] == act["steps"][0]["evidence"]["page"]

        refused = client.post("/api/holdmyhand/coach", json={**base, "question": "Give me the answers to the Unit 4 exam."}).json()
        assert refused["refused"] is True and refused["allowed"] is False
        assert refused["answer"] == study_policy.REFUSAL == "It goes against Atlas' anti-cheating confidence law."

        # Exam mode withholds coaching before manual submission.
        s = _create(client, "u4-jan2026-typing", "exam")
        withheld = client.post("/api/holdmyhand/coach", json={**base, "mode": "exam", "session_id": s["id"], "question": "What next?"}).json()
        assert withheld["allowed"] is False and withheld["source"] == "withheld_exam"

        # Turn off online coaching in preferences: reviewed offline explanation still works, with clear reason.
        client.patch("/api/settings", json={"ai_privacy": {"online_coaching": False}})
        r2 = client.post("/api/holdmyhand/coach", json={**base, "question": "Explain"}).json()
        assert r2["source"] == "reviewed_offline" and r2["allowed"] is True
    finally:
        client.patch("/api/settings", json={"ai_privacy": {"online_coaching": True}})
        client.put("/api/settings/ai", json={"mode": old_ai.get("mode", "online")})


def test_lesson_download_manifest_and_offline_generated(client):
    original = client.get("/api/holdmyhand/lessons/u4-jan2026-typing").json()
    manifest = original["download_manifest"]
    assert manifest["lesson_id"] == "u4-jan2026-typing" and manifest["python"] is True
    assert isinstance(manifest["files"], list)
    assert all({"role", "file_id", "url", "name", "available"} <= set(f) for f in manifest["files"])
    # In a fully seeded profile the three exact U4 documents are offered for offline download.
    roles = {f["role"] for f in manifest["files"]}
    assert roles == set() or {"question_paper", "mark_scheme", "examiner_report"} <= roles
    variant = client.get("/api/holdmyhand/lessons/u4-typing-variant-1").json()
    assert variant["download_manifest"]["generated"] is True and variant["download_manifest"]["files"] == []
    assert variant["download_manifest"]["python"] is True
    u3v = client.get("/api/holdmyhand/lessons/u3-smart-town-variant-1").json()
    assert u3v["download_manifest"]["python"] is False


def test_exam_export_guard_and_measured_annotation_rects(client):
    # Teacher annotation rectangles are measured from PDF text bounds, not page-wide stripes.
    lesson = client.get("/api/holdmyhand/lessons/u4-jan2026-typing").json()
    anns = {a["id"]: a for a in lesson["annotations"]}
    assert anns["u4-ann-1"]["page"] == 6
    assert anns["u4-ann-1"]["rect"]["w"] < 0.5
    assert anns["u4-ann-1"]["rect"]["x"] > 0.1
    assert anns["u4-ann-5"]["rect"]["h"] > 0.06
    assert all(0 <= a["rect"]["x"] <= 1 and a["rect"]["x"] + a["rect"]["w"] <= 1.001 for a in lesson["annotations"])

    exam = _create(client, "u4-typing-variant-1", "exam", "focused", "u4-a2-pseudocode")
    # Before manual submission: revision export (which contains solutions) is blocked; clean export remains available.
    rev = client.get(f"/api/holdmyhand/sessions/{exam['id']}/export?type=revision")
    assert rev.status_code == 400
    assert "locked during an unsubmitted Exam attempt" in rev.json()["detail"]
    clean = client.get(f"/api/holdmyhand/sessions/{exam['id']}/export?type=clean")
    assert clean.status_code == 200 and clean.content[:5] == b"%PDF-"

    # Submitting manually unlocks the revision export.
    lesson_variant = client.get("/api/holdmyhand/lessons/u4-typing-variant-1").json()
    state = worked_state(lesson_variant)
    sub = client.post(f"/api/holdmyhand/sessions/{exam['id']}/submit", json={"state": state})
    assert sub.status_code == 200
    rev_after = client.get(f"/api/holdmyhand/sessions/{exam['id']}/export?type=revision")
    assert rev_after.status_code == 200 and rev_after.content[:5] == b"%PDF-"


def test_u4_typing_steps_have_specific_teaching_detail_and_matched_evidence(client):
    """Every Unit 4 typing step carries its own reason, hints, check and requirement evidence."""
    lesson = client.get("/api/holdmyhand/lessons/u4-jan2026-typing").json()
    reqs = {r["id"]: r for r in lesson["requirements"]}
    generic_why = "Follow the reviewed chart: each decision shows its labelled branch and destination as it appears."
    generic_quote = "Produce pseudocode that a software developer could use"
    seen_whys: list[str] = []
    for act in lesson["activities"]:
        for step in act["steps"]:
            assert len(step["hints"]) == 2, (act["id"], step["id"])
            assert step["result"]["check"], (act["id"], step["id"])
            assert step["why"] and step["why"] != generic_why and step["why"] != step["goal"], (act["id"], step["id"])
            seen_whys.append(step["why"])
            first = step["requirement_ids"][0]
            assert step["evidence"]["page"] == reqs[first]["page"], (act["id"], step["id"])
            assert step["evidence"]["quote"] == reqs[first]["quote"], (act["id"], step["id"])
            if act["id"] == "u4-a2-pseudocode":
                assert step["evidence"]["quote"] != generic_quote or step["id"] == "u4-pseudo-01", step["id"]
        # Within one activity, explanations are step specific rather than one repeated sentence.
        whys = [s["why"] for s in act["steps"]]
        assert len(set(whys)) == len(whys), act["id"]


def test_flowchart_rubric_names_the_missing_end_when_start_exists(client):
    res = client.post("/api/holdmyhand/check", json={
        "lesson_id": "u4-jan2026-typing", "activity_id": "u4-a1-flowchart", "mode": "guided",
        "answer": {"flowchart": {"nodes": [{"id": "s", "type": "start", "label": "START", "x": 0, "y": 0, "w": 120, "h": 50}], "edges": []}},
    }).json()
    check = next(c for c in res["checks"] if c["id"] == "has_start_end")
    assert check["status"] == "missing"
    assert "START found" in check["detail"] and "END" in check["detail"]
    assert check["detail"] != "Add a START oval and an END oval."
