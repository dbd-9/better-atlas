"""Contract tests for HoldMyHand lesson packs, teaching frames and annotations."""
from __future__ import annotations

import sqlite3

import pytest

from app import db, hm_contract, hm_lessons, holdmyhand as hm


def mem_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(db.SCHEMA)
    return conn


LESSON_BUILDERS = [
    ("u4-jan2026-typing", lambda: hm_lessons.build_u4_lesson(None)),
    ("u4-typing-variant-1", lambda: hm_lessons.build_u4_lesson(1)),
    ("u4-typing-variant-2", lambda: hm_lessons.build_u4_lesson(2)),
    ("u3-jan2023-smart-town", lambda: hm_lessons.build_u3_lesson(None)),
    ("u3-smart-town-variant-1", lambda: hm_lessons.build_u3_lesson(1)),
    ("u3-smart-town-variant-2", lambda: hm_lessons.build_u3_lesson(2)),
]


@pytest.mark.parametrize("lesson_id,builder", LESSON_BUILDERS)
def test_lesson_pack_contract_is_valid(lesson_id, builder):
    lesson = builder()
    assert lesson["id"] == lesson_id
    assert hm_contract.validate_lesson(lesson) == []
    assert lesson["pack_version"].startswith("hm-pack-")
    assert lesson["family_id"] and lesson["family_title"]


def test_u4_flowchart_teaches_each_branch_before_end():
    lesson = hm_lessons.build_u4_lesson(None)
    act = next(a for a in lesson["activities"] if a["id"] == "u4-a1-flowchart")
    steps = act["steps"]
    flow = act["worked"]["flowchart"]
    all_edges = {e["id"] for e in flow["edges"]}
    # Retry arrows appear immediately after their error outputs, long before END.
    first_with_end = next(i for i, s in enumerate(steps) if "end" in s["frame"]["node_ids"])
    assert first_with_end == len(steps) - 1
    for edge in ("e7", "e10"):
        idx = next(i for i, s in enumerate(steps) if edge in s["frame"]["edge_ids"])
        assert idx < first_with_end
    # The frame that introduces each retry edge is the one that teaches the retry.
    for sid, edge in (("u4-flow-06", "e7"), ("u4-flow-08", "e10")):
        step = next(s for s in steps if s["id"] == sid)
        assert edge in step["frame"]["active_ids"]
        assert step["pause_for"] == "retry"
    # Comparison branch, position increment and loop return all appear before END.
    for edge in ("e19", "e20", "e21", "e22"):
        idx = next(i for i, s in enumerate(steps) if edge in s["frame"]["edge_ids"])
        assert idx < first_with_end, edge
    end_step = steps[first_with_end]
    assert set(end_step["frame"]["edge_ids"]) == all_edges
    # At the mismatch step the correct count stays at 2 and position advances.
    mismatch = next(s for s in steps if s["id"] == "u4-flow-18")
    assert mismatch["frame"]["variables"]["correct"] == 2
    assert "position" in mismatch["goal"].lower() and "without increasing" in mismatch["goal"]
    assert mismatch["pause_for"] == "prediction"
    # The final output step shows real values.
    out = next(s for s in steps if s["id"] == "u4-flow-21")
    assert out["pause_for"] == "output"
    assert out["frame"]["outputs"] == ["Ada Lovelace", "7.5 seconds", "3 of 5"]


def test_u4_activity4_links_programming_requirements_on_pages_6_7_and_9():
    lesson = hm_lessons.build_u4_lesson(None)
    act = next(a for a in lesson["activities"] if a["id"] == "u4-a4-program")
    linked = [a for a in lesson["annotations"] if "u4-a4-program" in (a.get("activity_ids") or [])]
    pages = {a["page"] for a in linked}
    assert {6, 7, 9} <= pages, pages
    req_ids = {r for a in linked for r in a.get("requirement_ids") or []}
    assert {"req-u4-inputs", "req-u4-limits", "req-u4-generate", "req-u4-display", "req-u4-timing",
            "req-u4-accuracy", "req-u4-outputs", "req-u4-program-task", "req-u4-testing-task"} <= req_ids
    # The page 9 testing cue is no longer the only highlight for Activity 4.
    ann11 = next(a for a in lesson["annotations"] if a["id"] == "u4-ann-11")
    assert ann11["page"] == 9 and "u4-a4-program" in ann11["activity_ids"]
    assert "req-u4-testing-task" in ann11["requirement_ids"]
    # Step requirement ids for Activity 4 resolve to annotations on the right page.
    step_req_pages: dict[str, set[int]] = {}
    for s in act["steps"]:
        for rid in s["requirement_ids"]:
            for a in lesson["annotations"]:
                if rid in (a.get("requirement_ids") or []) and "u4-a4-program" in a["activity_ids"]:
                    step_req_pages.setdefault(rid, set()).add(a["page"])
    assert 7 in step_req_pages["req-u4-limits"]
    assert 6 in step_req_pages["req-u4-timing"]
    assert 9 in step_req_pages["req-u4-program-task"]
    # Every requirement has at least one annotation with the exact anchor quote.
    for r in lesson["requirements"]:
        assert r["annotation_ids"], r["id"]
        for aid in r["annotation_ids"]:
            ann = next(a for a in lesson["annotations"] if a["id"] == aid)
            assert ann["anchor"]["quote"]
            assert ann["anchor"]["page"] == ann["page"]
            assert ann["page"] == r["page"], (r["id"], aid)


def test_measured_annotation_rects_and_line_rects():
    lesson = hm_lessons.build_u4_lesson(None)
    anns = {a["id"]: a for a in lesson["annotations"]}
    inputs = anns["u4-ann-13"]
    assert inputs["page"] == 6 and inputs["rect"]["y"] < 0.26 and inputs["rect"]["h"] > 0.10
    assert len(inputs["rects"]) == 4 and all(r["h"] == 0.018 for r in inputs["rects"])
    outputs = anns["u4-ann-5"]
    assert len(outputs["rects"]) == 3
    assert outputs["anchor"]["quote"] == "the user’s full name"
    # Every rect stays inside its page.
    for a in lesson["annotations"]:
        for r in [a["rect"]] + list(a.get("rects") or []):
            assert 0 <= r["x"] <= 1 and 0 <= r["y"] <= 1
            assert r["x"] + r["w"] <= 1.001 and r["y"] + r["h"] <= 1.001
    # New p9 program cue is measured to the actual phrase.
    prog = anns["u4-ann-15"]
    assert prog["page"] == 9 and prog["quote"] == "write a program that meets the scenario requirements"
    assert 0.44 < prog["rect"]["w"] < 0.47
    assert anns["u4-ann-14"]["quote"] == "allow the user to enter the characters"
    # U3 annotations keep their shared requirement links.
    u3 = hm_lessons.build_u3_lesson(None)
    u3a = {a["id"]: a for a in u3["annotations"]}
    assert "u3-a2-planning" in u3a["u3-ann-12"]["activity_ids"]
    assert "u3-a4-email" in u3a["u3-ann-12"]["activity_ids"]
    assert u3a["u3-ann-5"]["requirement_ids"] == ["req-u3-rates"]


def test_steps_are_single_short_actions_without_boilerplate():
    lesson = hm_lessons.build_u4_lesson(None)
    forbidden = ["your sources confirm", "this document", "as mentioned above", "in conclusion"]
    for act in lesson["activities"]:
        for s in act["steps"]:
            low = s["goal"].lower()
            assert len(s["goal"]) <= 240, (s["id"], len(s["goal"]))
            assert all(p not in low for p in forbidden), s["id"]
            assert s["title"] and len(s["title"]) <= 80
            assert s["depth"]["concise"] and s["depth"]["standard"]
    # The flow decision steps include a retry pause and the range-check wording is specific.
    flow = next(a for a in lesson["activities"] if a["id"] == "u4-a1-flowchart")
    retry = next(s for s in flow["steps"] if s["id"] == "u4-flow-08")
    assert "Ada chose 4" in retry["goal"] and "ask for the number again" in retry["goal"]
    mismatch = next(s for s in flow["steps"] if s["id"] == "u4-flow-18")
    assert "X differs from C" in mismatch["goal"]


def test_u3_planning_teaches_from_brief_to_report_with_real_values():
    lesson = hm_lessons.build_u3_lesson(None)
    act = next(a for a in lesson["activities"] if a["id"] == "u3-a2-planning")
    stages = [s["frame"]["tool_state"]["stage"] for s in act["steps"]]
    assert stages == ["brief", "calendar", "task", "effort", "resource", "duration", "assignment_cost",
                      "dependency", "schedule", "milestone", "summary", "conflict", "report"]
    effort = next(s for s in act["steps"] if s["frame"]["tool_state"]["stage"] == "effort")
    assert effort["frame"]["tool_state"]["work_hours"] == 80
    assert "10 × 8 = 80" in effort["goal"]
    duration = next(s for s in act["steps"] if s["frame"]["tool_state"]["stage"] == "duration")
    assert duration["frame"]["tool_state"]["duration_days"] == 10
    cost = next(s for s in act["steps"] if s["frame"]["tool_state"]["stage"] == "assignment_cost")
    assert cost["frame"]["tool_state"]["labour"] == 2800.0
    assert cost["frame"]["tool_state"]["equipment"] == 10000.0
    assert cost["frame"]["tool_state"]["subtotal"] == 12800.0
    summary = next(s for s in act["steps"] if s["frame"]["tool_state"]["stage"] == "summary")
    assert summary["frame"]["tool_state"]["over_budget"] is True
    assert summary["frame"]["tool_state"]["budget"] == 90000.0
    assert summary["frame"]["tool_state"]["forecast"] == 101227.43
    conflict = next(s for s in act["steps"] if s["frame"]["tool_state"]["stage"] == "conflict")
    assert conflict["frame"]["tool_state"]["infeasible_baseline"] is True
    assert conflict["frame"]["tool_state"]["requires_explicit_decision"] is True
    # Variant facts flow through every planning step.
    variant = hm_lessons.build_u3_lesson(1)
    vact = next(a for a in variant["activities"] if a["id"] == "u3-a2-planning")
    text = " ".join(s["goal"] + " " + s["why"] + " " + str(s.get("prediction")) for s in vact["steps"])
    assert "£95,000" in text and "£42" in text and "£90,000" not in text


def test_annotation_anchors_and_line_rects_survive_save_conflict_and_keep_both():
    conn = mem_db()
    lesson = hm.get_lesson(conn, "u4-jan2026-typing")
    base = hm.create_session(conn, {"lesson_id": lesson["id"], "mode": "guided", "scope": "focused", "activity_id": "u4-a4-program", "device_id": "laptop"})
    ann = {
        "id": "mine-1", "page": 6, "kind": "highlight", "layer": "learner", "text": "remember timing",
        "quote": "calculate the time taken by the user to enter the group of characters",
        "rect": {"x": 0.1167, "y": 0.4855, "w": 0.5687, "h": 0.018},
        "rects": [{"x": 0.1167, "y": 0.4855, "w": 0.5687, "h": 0.018}],
        "anchor": {"quote": "calculate the time taken by the user to enter the group of characters", "prefix": "r to enter the characters • ", "suffix": " • calculate the number of c", "page": 6},
        "requirement_ids": ["req-u4-timing"], "activity_ids": ["u4-a1-flowchart", "u4-a4-program"], "source": "learner",
    }
    saved = hm.save_annotations(conn, base["id"], [ann])
    assert saved[0]["anchor"]["prefix"].startswith("r to enter")
    assert saved[0]["rects"][0]["w"] == 0.5687
    assert saved[0]["requirement_ids"] == ["req-u4-timing"]
    # Another device edits the session; the offline phone edit conflicts and keep_both preserves the annotation.
    hm.update_session(conn, base["id"], {"state": {"answers": {"u4-a4-program": {"code": "SERVER"}}}, "device_id": "tablet"})
    local_state = {"answers": {"u4-a4-program": {"code": "LOCAL"}}, "annotations": saved}
    res = hm.sync(conn, {"device_id": "phone", "ops": [{
        "op_id": "op_anchor_1", "entity": "session", "entity_id": base["id"],
        "payload": {"status": "in_progress", "state": local_state, "base_version": 1},
    }]})
    assert res["results"][0]["status"] == "conflict"
    conflict_id = res["results"][0]["conflict_id"]
    both = hm.resolve_conflict(conn, conflict_id, "keep_both")
    copy = hm.get_session(conn, both["copied_session_id"])
    kept = copy["state"]["annotations"][0]
    assert kept["anchor"]["quote"] == ann["anchor"]["quote"]
    assert kept["anchor"]["page"] == 6 and kept["rects"][0]["h"] == 0.018
    assert kept["requirement_ids"] == ["req-u4-timing"]
    conn.close()


def test_retry_fixture_frames_match_backend_pack():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    fixture = json.loads((root / "frontend/src/holdmyhand/fixtures/retryFrames.json").read_text(encoding="utf-8"))
    lesson = hm_lessons.build_u4_lesson(None)
    flow = next(a for a in lesson["activities"] if a["id"] == "u4-a1-flowchart")
    built = []
    for s in flow["steps"]:
        item = {"id": s["id"], "title": s["title"], "requirement_ids": s["requirement_ids"], "frame": s["frame"]}
        if s.get("pause_for"):
            item["pause_for"] = s["pause_for"]
        built.append(item)
    assert fixture == built
    # The typed flow fixture matches the backend worked flowchart.
    flow_ts = (root / "frontend/src/holdmyhand/fixtures/retryExample.ts").read_text(encoding="utf-8")
    for n in flow["worked"]["flowchart"]["nodes"]:
        assert f"id: '{n['id']}'" in flow_ts
    for e in flow["worked"]["flowchart"]["edges"]:
        assert f"id: '{e['id']}', from: '{e['from']}', to: '{e['to']}'" in flow_ts


def test_old_downloaded_pack_and_old_session_state_still_work():
    conn = mem_db()
    # Simulate an older downloaded pack: no pack_version, requirements, frames or anchors.
    legacy = hm_lessons.build_u4_lesson(None)
    for key in ("pack_version", "requirements", "family_id", "family_title"):
        legacy.pop(key, None)
    for act in legacy["activities"]:
        for s in act["steps"]:
            for key in ("frame", "requirement_ids", "pause_for"):
                s.pop(key, None)
        act.pop("grading", None)
    for a in legacy["annotations"]:
        for key in ("anchor", "rects", "requirement_ids", "activity_ids"):
            a.pop(key, None)
    enriched = hm.enrich_lesson(conn, legacy)
    assert enriched["download_manifest"]["lesson_id"] == "u4-jan2026-typing"
    assert enriched["activities"][0]["steps"][0]["id"] == "u4-flow-01"
    # Legacy evaluators still grade worked answers without grading metadata.
    state = {"answers": {}, "run_evidence": [{"id": "run-1", "source": "server", "stdout": "ok"}]}
    for a in legacy["activities"]:
        t, w = a["tool"], a["worked"]
        if t == "flowchart": state["answers"][a["id"]] = {"flowchart": w["flowchart"]}
        elif t == "pseudocode": state["answers"][a["id"]] = {"pseudocode": "\n".join("  " * l["indent"] + l["text"] for l in w["pseudocode"])}
        elif t == "testplan": state["answers"][a["id"]] = {"rows": w["rows"]}
        elif t == "python": state["answers"][a["id"]] = {"code": w["python"]["code"]}
        elif t == "evaluation": state["answers"][a["id"]] = {"sections": {
            "requirements": "The program meets the requirement to validate the character count because test 1 shows 4 is rejected and 5 is accepted. It generates the target and outputs name, time and correct count. A limitation is history is not saved.",
            "quality": "The comparison loop is efficient because it checks each position once in O(n). It is robust because invalid input is rejected and readable with helper functions.",
            "conventions": "I used snake_case naming, docstrings and constants such as MIN_CHARS so a third party can maintain the code; comments explain intent and PEP 8 indentation is consistent.",
            "changes": "During testing, test 4 failed because the loop used > 5 instead of >= 5. I fixed the bug and retested; test 2 then showed the boundary accepted.",
            "limitations": "A limitation is the timer depends on perf_counter and history is not saved. This affects the user; I would improve it next time by saving results.",
        }}
    res = hm.evaluate_submission(legacy, state, "exam", "full", "")
    assert res["summary"]["complete"] is True and res["summary"]["passed"] == 42
    # Old session state (answers only, no teaching_steps or annotations) restores, submits and syncs.
    sess = hm.create_session(conn, {"lesson_id": "u4-jan2026-typing", "mode": "guided", "scope": "focused", "activity_id": "u4-a1-flowchart", "device_id": "old-device"})
    hm.update_session(conn, sess["id"], {"state": {"answers": {"u4-a1-flowchart": state["answers"]["u4-a1-flowchart"]}}, "device_id": "old-device"})
    sub = hm.submit_session(conn, sess["id"], {"state": {"answers": {"u4-a1-flowchart": state["answers"]["u4-a1-flowchart"]}}})
    assert sub["recorded"] is True and sub["result"]["summary"]["complete"] is True
    op = {"op_id": "op_old_state_1", "entity": "session", "entity_id": "hm_local_legacy", "payload": {"lesson_id": "u4-typing-variant-1", "mode": "exam", "scope": "focused", "activity_id": "u4-a1-flowchart", "status": "submitted", "state": {"answers": {"u4-a1-flowchart": state["answers"]["u4-a1-flowchart"]}}, "result": hm.evaluate_submission(hm.get_lesson(conn, "u4-typing-variant-1"), {"answers": {"u4-a1-flowchart": state["answers"]["u4-a1-flowchart"]}}, "exam", "focused", "u4-a1-flowchart"), "base_version": None, "submission_id": "sub_legacy"}}
    synced = hm.sync(conn, {"device_id": "old-device", "ops": [op]})
    assert synced["results"][0]["status"] == "applied"
    conn.close()
