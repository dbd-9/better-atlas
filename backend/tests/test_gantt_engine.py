from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from app import gantt_engine as ge
from app import gantt_io, hm_lessons, holdmyhand as hm


def synthetic_project() -> dict:
    return {
        "id": "proj-synth",
        "name": "Synthetic dependency test",
        "start_date": "2026-01-05",  # Monday
        "deadline": "2026-01-20",
        "budget": 5000,
        "calendar": {"workdays": [0, 1, 2, 3, 4], "hours_per_day": 8, "holidays": ["2026-01-07"]},
        "resources": [
            {"id": "r1", "name": "Alex", "role": "Engineer", "rate_per_hour": 50},
            {"id": "r2", "name": "Blake", "role": "Engineer", "rate_per_hour": 30},
        ],
        "tasks": [
            {"id": "t1", "name": "One", "resource_ids": ["r1"], "work_hours": 8, "predecessors": []},
            {"id": "t2", "name": "Two FS", "resource_ids": ["r1"], "work_hours": 8, "predecessors": [{"id": "t1", "type": "FS", "lag": 0}]},
            {"id": "t3", "name": "Three SS", "resource_ids": ["r2"], "work_hours": 8, "predecessors": [{"id": "t1", "type": "SS", "lag": 1}]},
            {"id": "t4", "name": "Four FF", "resource_ids": ["r2"], "work_hours": 16, "predecessors": [{"id": "t2", "type": "FF", "lag": 0}]},
            {"id": "t5", "name": "Five SF", "resource_ids": ["r2"], "work_hours": 8, "predecessors": [{"id": "t3", "type": "SF", "lag": 0}]},
            {"id": "t6", "name": "Milestone", "milestone": True, "work_hours": 0, "predecessors": [{"id": "t2", "type": "FS", "lag": 0}, {"id": "t4", "type": "FS", "lag": 0}]},
        ],
        "cost_items": [{"id": "c1", "name": "Server hardware", "amount": 1000, "task_id": "t1"}],
    }


def test_calendar_helpers_skip_weekends_and_holidays():
    workdays = {0, 1, 2, 3, 4}
    holidays = {date(2026, 1, 7)}
    # add_working_days(start, duration) returns the inclusive finish date.
    assert ge.add_working_days(date(2026, 1, 5), 1, workdays, holidays) == date(2026, 1, 5)
    assert ge.add_working_days(date(2026, 1, 5), 2, workdays, holidays) == date(2026, 1, 6)
    # 3 working days from Mon 5 Jan skips Wed 7 (holiday) -> Thu 8 Jan
    assert ge.add_working_days(date(2026, 1, 5), 3, workdays, holidays) == date(2026, 1, 8)
    # Fri 9 Jan + 2 working days skips weekend -> Mon 12 Jan
    assert ge.add_working_days(date(2026, 1, 9), 2, workdays, holidays) == date(2026, 1, 12)
    assert ge.next_working_day(date(2026, 1, 10), workdays, holidays) == date(2026, 1, 12)
    assert ge.prev_working_day(date(2026, 1, 12), workdays, holidays) == date(2026, 1, 12)
    assert ge.prev_working_day(date(2026, 1, 11), workdays, holidays) == date(2026, 1, 9)
    # 6 working days from Mon 5 Jan: 5,6,8,9,12,13 -> finishes 13 Jan
    assert ge.add_working_days(date(2026, 1, 5), 6, workdays, holidays) == date(2026, 1, 13)


def test_dependency_types_lag_holidays_and_costs():
    computed = ge.compute_project(synthetic_project())
    tasks = {t["id"]: t for t in computed["tasks"]}
    assert tasks["t1"]["start"] == "2026-01-05" and tasks["t1"]["finish"] == "2026-01-05"
    # FS: t2 starts next working day after t1 (Tue 6 Jan)
    assert tasks["t2"]["start"] == "2026-01-06"
    # SS + 1 working day lag: t1 starts Mon 5 -> Tue 6
    assert tasks["t3"]["start"] == "2026-01-06"
    # FF: t4 has 2 days duration (16h) and must finish with t2 (Tue 6) -> starts Mon 5
    assert tasks["t4"]["finish"] == tasks["t2"]["finish"] == "2026-01-06"
    assert tasks["t4"]["start"] == "2026-01-05"
    # SF: t5 finishes relative to t3 start (Tue 6) -> starts Tue 6 (1 day)
    assert tasks["t5"]["finish"] == tasks["t3"]["start"] == "2026-01-06"
    # Milestone sits after latest predecessor finish
    assert tasks["t6"]["start"] == "2026-01-08" and tasks["t6"]["duration_days"] == 0
    # Costs: labour 8*50 + 8*50 + 8*30 + 16*30 + 8*30 = 1760; equipment 1000; total 2760.
    s = computed["summary"]
    assert s["labour_cost"] == 1760.0
    assert s["equipment_cost"] == 1000.0
    assert s["total_cost"] == 2760.0
    assert s["variance"] == 5000 - 2760
    assert s["over_budget"] is False
    # Blake is triple-booked on 6 Jan (SS task, FF task and SF task overlap); Alex's tasks are sequential.
    assert s["overloaded_resources"] == ["r2"]
    # Critical path includes the linked chain to the milestone.
    assert "t1" in computed["critical_path"] and "t6" in computed["critical_path"]


def test_manual_task_keeps_start_and_cycle_is_rejected():
    proj = synthetic_project()
    proj["tasks"][1]["manual"] = True
    proj["tasks"][1]["start"] = "2026-01-13"
    computed = ge.compute_project(proj)
    t2 = next(t for t in computed["tasks"] if t["id"] == "t2")
    assert t2["manual"] is True and t2["start"] == "2026-01-13"
    moved = ge.move_task(proj, "t1", "2026-01-08")
    assert next(t for t in ge.compute_project(moved)["tasks"] if t["id"] == "t1")["start"] == "2026-01-08"

    cyclic = synthetic_project()
    cyclic["tasks"][0]["predecessors"] = [{"id": "t2", "type": "FS", "lag": 0}]
    with pytest.raises(ValueError):
        ge.compute_project(cyclic)


def test_summary_task_rolls_up_children_and_budget_alternative_lowers_cost():
    proj = synthetic_project()
    proj["tasks"].insert(0, {"id": "sum", "name": "Phase 1", "summary": True, "work_hours": 0, "predecessors": []})
    for t in proj["tasks"]:
        if t["id"] != "sum":
            t["parent_id"] = "sum"
    computed = ge.compute_project(proj)
    summary = next(t for t in computed["tasks"] if t["id"] == "sum")
    assert summary["summary"] is True
    assert summary["work_hours"] == 48.0  # 8+8+8+16+8+0
    assert summary["start"] == "2026-01-05"
    assert summary["finish"] == max(t["finish"] for t in computed["tasks"] if t["id"] != "sum")

    # Move t2 (8h) from Alex at £50 to Blake at £30 -> labour falls by £160.
    before = computed["summary"]["total_cost"]
    alt = ge.apply_budget_alternative(proj, "t2", "r2")
    after = ge.compute_project(alt)["summary"]["total_cost"]
    assert round(before - after, 2) == 160.0


def test_u3_baseline_engine_reconciliation_and_budget_alternative():
    lesson = hm_lessons.build_u3_lesson(None)
    gantt = next(a for a in lesson["activities"] if a["id"] == "u3-a2-planning")
    project = gantt["worked"]["project"]
    computed = ge.compute_project(project)
    s = computed["summary"]
    assert s["total_cost"] == 101227.43 and s["budget"] == 90000.0 and s["over_budget"] is True
    assert s["finish_date"] == "2023-05-10" and s["late_working_days"] == 32
    assert s["overloaded_resources"] == ["r-ssw"]
    t3 = next(t for t in computed["tasks"] if t["id"] == "t3")
    assert t3["work_hours"] == 80 and t3["duration_days"] == 10 and t3["cost"] == 2800.0
    # Reassigning t9 (back-end) from Kia Hails to Emily Newell removes the overload and lowers cost.
    alt = ge.apply_budget_alternative(project, "t9", "r-app")
    alt_c = ge.compute_project(alt)
    assert alt_c["summary"]["total_cost"] < s["total_cost"]
    assert "r-ssw" not in alt_c["summary"]["overloaded_resources"]


def test_gantt_api_compute_pdf_and_xml_roundtrip(client):
    lesson = client.get("/api/holdmyhand/lessons/u3-jan2023-smart-town").json()
    project = next(a for a in lesson["activities"] if a["id"] == "u3-a2-planning")["worked"]["project"]
    comp = client.post("/api/holdmyhand/gantt/compute", json={"project": project})
    assert comp.status_code == 200
    body = comp.json()
    assert body["summary"]["total_cost"] == 101227.43
    assert len(body["tasks"]) == 17

    for kind, needle in (("gantt", b"%PDF-"), ("resources", b"%PDF-"), ("cost", b"%PDF-")):
        r = client.post(f"/api/holdmyhand/gantt/export?kind={kind}", json={"project": project})
        assert r.status_code == 200 and r.content[:5] == needle
    assert client.post("/api/holdmyhand/gantt/export?kind=invalid", json={"project": project}).status_code == 400

    xml = client.post("/api/holdmyhand/gantt/export-xml", json={"project": project})
    assert xml.status_code == 200
    text = xml.text
    assert "<Project" in text and "Install and configure server" in text and "<PredecessorLink" in text
    imp = gantt_io.import_project_xml(xml.content)
    assert len(imp["tasks"]) == 17
    assert len(imp["resources"]) == 8
    assert any("Server" in str(c.get("name")) for c in imp.get("cost_items") or [])
    # Imported model still schedules to the same finish and total cost.
    recomputed = ge.compute_project(imp)
    assert recomputed["summary"]["finish_date"] == "2023-05-10"
    assert round(recomputed["summary"]["total_cost"], 2) == 101227.43


def test_genuine_mpp_import_when_runtime_available():
    repo = Path(__file__).resolve().parents[2]
    mpp = repo / "data" / "library" / "f_3c444337c8b64ddc.mpp"
    if not mpp.exists():
        pytest.skip("Sample MPP not present in this workspace")
    try:
        import mpxj  # noqa: F401
        import jpype  # noqa: F401
    except Exception:
        pytest.skip("Optional MPXJ/JPype runtime not installed")
    try:
        project = gantt_io.import_mpp(mpp.read_bytes(), mpp.name)
    except Exception as exc:
        if "MPXJ" in str(exc) or "JVM" in str(exc) or "Java" in str(exc):
            pytest.skip(f"Java runtime unavailable: {exc}")
        raise
    assert "MPP" in str((project.get("imported") or {}).get("format"))
    assert len(project["tasks"]) >= 8
    assert any(t.get("predecessors") for t in project["tasks"])
    computed = ge.compute_project(project)
    assert computed["summary"]["task_count"] >= 6
    assert len(computed["tasks"]) == len(project["tasks"]) == 8
