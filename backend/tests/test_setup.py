from __future__ import annotations

import io
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app import ai, config, db, ingestion, main
from app.routes import common as routes_common
from app.routes import core as routes_core
from app.routes import library as routes_library
from app.routes import review as routes_review
from app.seed import init_db
from app.setup_imports import detect_marks


@pytest.fixture
def fresh(tmp_path, monkeypatch):
    """Exercise the real startup path with a private, initially empty data directory."""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "atlas.db")
    paths = {"DATA_DIR": tmp_path, "LIBRARY_DIR": tmp_path / "library", "MATERIALS_DIR": tmp_path / "materials"}
    for module in (config, routes_common, routes_core, routes_library, routes_review):
        for name, value in paths.items():
            if hasattr(module, name):
                monkeypatch.setattr(module, name, value)
    monkeypatch.setattr(ingestion, "LIBRARY_DIR", tmp_path / "library")
    monkeypatch.setattr(ai, "_RUNTIME", {})
    with TestClient(main.app) as api:
        yield api


def test_new_user_and_existing_installation(fresh):
    settings = fresh.get("/api/settings").json()
    assert not settings["setup_complete"] and not settings["user_name"]
    assert settings["ai"]["mode"] == "offline" and not settings["ai"]["configured"]
    assert [s["date"] for s in settings["sessions"]] == [f"2027-01-{d}" for d in ("05", "06", "07", "12", "14")]
    assert not fresh.get("/api/review").json()["reviews"]
    dashboard = fresh.get("/api/dashboard").json()
    assert dashboard["storage"]["file_count"] == 0 and len(dashboard["sessions"]) == 5
    assert dashboard["plan"]["tasks"]
    assert all(u["total"] is None and u["grade"] is None for u in dashboard["units"])
    assert all(c["mark"] is None for c in dashboard["units"][0]["components"])
    assert dashboard["stats"]["lessons_total"] == 13

    fresh.patch("/api/settings", json={"theme": "dark", "user_name": "  Lee  "})
    init_db()
    assert not fresh.get("/api/settings").json()["setup_complete"]
    # Invalid second unit rolls back both the first unit and the completion flag.
    bad = fresh.post("/api/setup/finish", json={"marks": {"unit4": {"total": 52}, "unit3": {"part_a": 37}}})
    assert bad.status_code == 400
    assert fresh.get("/api/grades").json()["units"][0]["total"] is None
    assert not fresh.get("/api/settings").json()["setup_complete"]

    r = fresh.post("/api/setup/finish", json={"marks": {"unit3": {"total": 0}, "unit4": {"total": 55}}})
    assert r.json()["setup_complete"]
    init_db()
    saved = fresh.get("/api/settings").json()
    assert saved["user_name"] == "Lee" and saved["theme"] == "dark" and saved["setup_complete"]
    u4, u3 = fresh.get("/api/grades").json()["units"]
    assert u4["total"] == 55 and u4["grade"] == "D"
    assert u3["total"] == 0 and u3["grade"] == "U"
    assert all(c["mark"] is None for c in u4["components"])
    first = fresh.put("/api/grades/unit4", json={"components": {"flowchart": 8}}).json()["units"][0]
    assert first["total_override"] is None and first["total"] == 8 and first["grade"] is None
    assert first["components"][0]["lost"] == 2 and first["components"][1]["lost"] is None
    fresh.post("/api/setup/finish", json={"marks": {}})
    assert fresh.get("/api/dashboard").json()["units"][0]["total"] == 8


def test_legacy_data_without_flag_is_not_overwritten(fresh):
    with db.get_db() as conn:
        conn.execute("DELETE FROM settings WHERE key IN ('setup_complete', 'ai_mode')")
        db.set_setting(conn, "user_name", "Returning learner")
        db.set_setting(conn, "ai_api_key", "old-key-test-data")
        conn.execute("INSERT INTO unit_marks VALUES ('unit4', 'testing', 0, '2026-01-01')")
    init_db()
    with db.get_db() as conn:
        ai.reload_runtime(conn)
    state = fresh.get("/api/settings").json()
    assert state["setup_complete"] and state["user_name"] == "Returning learner"
    assert state["ai"]["configured"] and state["ai"]["provider"] == "opencode"
    assert fresh.get("/api/dashboard").json()["units"][0]["components"][4]["mark"] == 0


def test_manual_assignment_zip_partial_review_and_search_index(fresh):
    def add(name, data, target):
        pack = fresh.post("/api/library/packs", json={"kind": "setup", "name": "Starter files"}).json()["pack"]
        url = "/api/library/packs/" + pack["id"]
        upload = fresh.post(url + "/files", files={"file": (name, data)})
        assert upload.status_code == 200, upload.text
        assert fresh.post(url + "/finalize?target=" + target).status_code == 200
        return upload.json()["outcome"]

    mixed = io.BytesIO()
    with zipfile.ZipFile(mixed, "w") as pack:
        pack.writestr("Unit3/notes.txt", "A project initiation document")
        pack.writestr("Unit4/marks.txt", "Activity 3 test plan. Total 44/68")
        pack.writestr("unknown.txt", "Which unit?")
    assert add("pack.zip", mixed.getvalue(), "auto")["added"] == 4
    assert add("handout.txt", b"Explicit Unit 4 choice", "unit3")["added"] == 1
    assert add("handout.txt", b"Explicit Unit 4 choice", "unit4")["duplicates"] == 1
    data = fresh.get("/api/setup/imports").json()
    files = {f["name"]: f for f in data["files"]}
    assert files["notes.txt"]["unit_id"] == "unit3" and files["notes.txt"]["sort_status"] == "confirmed"
    assert files["marks.txt"]["unit_id"] == "unit4" and files["marks.txt"]["sort_status"] == "confirmed"
    assert files["handout.txt"]["unit_id"] == "unit3" and files["handout.txt"]["confidence"] == 1
    assert files["unknown.txt"]["sort_status"] == "pending"
    assert data["candidates"][0]["total"] == 44
    assert fresh.post("/api/setup/finish", json={}).status_code == 409
    for file in files.values():
        if file["sort_status"] == "pending":
            unit = "unit4" if file["name"] == "unknown.txt" else "inbox"
            assert fresh.patch("/api/library/files/" + file["id"], json={"unit_id": unit, "confirm": True}).is_success
    assert fresh.post("/api/setup/finish", json={}).is_success
    assert not fresh.get("/api/setup/imports").json()["files"]
    assert fresh.get("/api/library/files").json()["count"] == 5
    with db.get_db() as conn:
        assert not conn.execute("SELECT 1 FROM chunks c JOIN files f ON c.file_id=f.id WHERE c.unit_id!=f.unit_id").fetchone()


def test_marks_suggestions_are_conservative():
    assert not detect_marks("notes.txt", "Target 55/68. Exam on 24/06/2027.", "unit4")
    assert not detect_marks("Marks.pdf", "Unit 4. Total 69/68", "unit4")
    both = detect_marks("Grades.txt", "Unit 3 42/66. Unit 4 48/68.", "unit4")
    assert {c["total"] for c in both} == {42, 48} and all(c["confidence"] < .9 for c in both)
    mixed = detect_marks("Marks.pdf", "Total 22/66. Total 24/66.", "unit3")
    assert len(mixed) == 2 and all(c["confidence"] < .9 for c in mixed)
    parts = detect_marks("mock.txt", "Part A: 0/36. Part B: 23 out of 30.", "unit3")
    assert parts[0]["breakdown"] == {"part_a": 0, "part_b": 23} and parts[0]["total"] == 23
    assert ingestion.heuristic_classify("Marks.pdf", "Marks.pdf", "pdf", "")["unit_id"] == "inbox"
    assert ingestion.heuristic_classify("Marks.pdf", "Marks.pdf", "pdf", "Unit 3. 22/66")["unit_id"] == "unit3"


def test_duplicate_only_and_unreadable_imports_stay_graceful(fresh):
    def upload(name, data, target="auto"):
        pack_id = fresh.post("/api/library/packs", json={"kind": "setup", "name": "Starter files"}).json()["pack"]["id"]
        res = fresh.post(f"/api/library/packs/{pack_id}/files", files={"file": (name, data)})
        assert res.status_code == 200, res.text
        fin = fresh.post(f"/api/library/packs/{pack_id}/finalize?target={target}")
        assert fin.status_code == 200, fin.text
        return res.json()["outcome"]

    first = upload("notes.txt", b"Unit 4 flowchart notes")
    assert first["added"] == 1
    duplicate = upload("notes.txt", b"Unit 4 flowchart notes")
    assert duplicate["added"] == 0 and duplicate["duplicates"] == 1
    assert not fresh.get("/api/setup/imports").json()["files"][0]["sort_status"] == "pending"
    assert fresh.post("/api/setup/finish", json={}).is_success
    # Reopening setup can import unreadable reports without crashing or inventing marks.
    corrupt_pdf = upload("Marks.pdf", b"%PDF-1.4 this is not a real pdf")
    assert corrupt_pdf["added"] == 1
    corrupt_zip = upload("broken.zip", b"PK\x03\x04not a zip")
    assert corrupt_zip["added"] == 1 and corrupt_zip["skipped"] == 1
    data = fresh.get("/api/setup/imports").json()
    by_name = {f["name"]: f for f in data["files"]}
    assert by_name["Marks.pdf"]["sort_status"] == "pending" and by_name["Marks.pdf"]["unit_id"] == "inbox"
    assert not data["candidates"]
    assert fresh.post("/api/setup/finish", json={}).status_code == 409
    for file in data["files"]:
        if file["sort_status"] == "pending":
            assert fresh.patch("/api/library/files/" + file["id"], json={"unit_id": "inbox", "confirm": True}).is_success
    assert fresh.post("/api/setup/finish", json={}).is_success
    assert fresh.get("/api/library/files").json()["count"] == 3
    assert fresh.post("/api/setup/finish", json={"marks": {"unit3": {"total": "lots"}}}).status_code == 400
    assert fresh.post("/api/setup/finish", json={"marks": {"unit4": {"flowchart": 8, "total": 20}}}).status_code == 400


def test_reported_total_and_breakdown_precedence(fresh):
    fresh.post("/api/setup/finish", json={})
    u4 = fresh.put("/api/grades/unit4", json={"total": 55}).json()["units"][0]
    assert u4["total"] == 55 and u4["total_override"] == 55 and u4["grade"] == "D"
    # Saving part of a breakdown replaces the reported total with a partial score.
    u4 = fresh.put("/api/grades/unit4", json={"components": {"flowchart": 8, "program": 20}}).json()["units"][0]
    assert u4["total_override"] is None and u4["total"] == 28 and u4["grade"] is None and not u4["complete"]
    # A newly reported total wins over the old breakdown while keeping both rows stored.
    u4 = fresh.put("/api/grades/unit4", json={"total": 60}).json()["units"][0]
    assert u4["total"] == 60 and u4["total_override"] == 60 and u4["grade"] == "D"
    marks = {c["key"]: c["mark"] for c in u4["components"]}
    assert marks["flowchart"] == 8 and marks["program"] == 20
    assert fresh.put("/api/grades/unit4", json={"components": {"flowchart": 8}, "total": 20}).status_code == 400


def test_setup_sorting_uses_ai_only_when_opted_in(fresh, monkeypatch):
    picks = []
    def classify(conn, ids, max_files):
        picks.extend(ids)
        return 0

    monkeypatch.setattr(ai, "classify_files_ai", classify)
    for i in range(2):
        pack_id = fresh.post("/api/library/packs", json={"kind": "setup"}).json()["pack"]["id"]
        path = "/api/library/packs/" + pack_id
        for name in ("Unit_3.txt", "unknown.txt"):
            fresh.post(path + "/files", files={"file": (name, f"{i} {name}")})
        fresh.post(path + ("/finalize" if not i else "/finalize?use_ai=true"))
        assert len(picks) == i
    assert fresh.get("/api/library/files/" + picks[0]).json()["file"]["name"] == "unknown.txt"


def test_grade_boundaries_thresholds_and_targets_never_become_learner_marks():
    assert detect_marks("Unit 4 Grade Boundaries.txt", "Unit 4. Distinction: 55/68.", "unit4") == []
    assert detect_marks(
        "Unit_4_Grade_Boundaries.txt",
        "Unit 4. Distinction: 55/68. Merit: 41/68. Pass: 27/68.",
        "unit4",
    ) == []
    for text in (
        "Grade boundaries: Distinction 55/68, Merit 41/68, Pass 27/68.",
        "Grade boundaries: 55/68, 41/68, 27/68",
        "Distinction: 55/68",
        "Distinction 55/68",
        "D = 55/68",
        "Merit (41/68)",
        "Grade boundary: 55/68",
        "The pass mark for Unit 4 is 27/68.",
        "You need 55/68 for a Distinction.",
        "To get a distinction you need 55/68.",
    ):
        assert detect_marks("notes.txt", text, "unit4") == [], text
    for text in (
        "Target 55/68. Exam on 24/06/2027.",
        "My target is 55/68.",
        "Aiming for 55/68 in the mock.",
        "Aspirational target: 55/68",
        "55/68 is my target.",
        "My predicted grade is 55/68.",
        "I want 55/68.",
    ):
        assert detect_marks("notes.txt", text, "unit4") == [], text
    # A reference phrase only excludes the score it governs, not a later genuine result.
    later = detect_marks("notes.txt", "My target is 55/68 and I achieved 48/68.", "unit4")
    assert later == [{"unit_id": "unit4", "total": 48.0, "confidence": 0.97, "breakdown": {}, "source": "notes.txt"}]
    pass_then_result = detect_marks("notes.txt", "The pass mark is 27/68 and I scored 48/68.", "unit4")
    assert pass_then_result == [{"unit_id": "unit4", "total": 48.0, "confidence": 0.97, "breakdown": {}, "source": "notes.txt"}]
    genuine = detect_marks("notes.txt", "I achieved a distinction with 55/68.", "unit4")
    assert genuine == [{"unit_id": "unit4", "total": 55.0, "confidence": 0.93, "breakdown": {}, "source": "notes.txt"}]


def test_worked_examples_mark_schemes_and_hypotheticals_are_ignored():
    assert detect_marks("Unit4_Mark_Scheme.txt", "Total 48/68", "unit4") == []
    assert detect_marks("Unit_4_Worked_Example.txt", "Total 39/66", "unit3") == []
    for text, unit in (
        ("Worked example: Part A 20/36. Part B 19/30. Total 39/66.", "unit3"),
        ("Mark scheme: Activity 1 7/10. Activity 2 3/10.", "unit4"),
        ("Example: Total 55/68.", "unit4"),
        ("E.g. Part A 20/36.", "unit3"),
        ("Evaluation is worth 4/12.", "unit4"),
        ("Max 10/10.", "unit4"),
        ("4/12 marks available.", "unit4"),
        ("If I scored 55/68 I would get a Distinction.", "unit4"),
        ("55/68 would be a Distinction.", "unit4"),
        ("A student scoring 55/68 would achieve a Merit.", "unit4"),
        ("Suppose the result is 55/68.", "unit4"),
    ):
        assert detect_marks("notes.txt", text, unit) == [], text
    # A later explicit learner result in the same document is still recognised.
    after_example = detect_marks(
        "notes.txt", "Worked example: Part A 20/36. My result: Part A 24/36 and Part B 19/30.", "unit3"
    )
    assert after_example == [{
        "unit_id": "unit3", "total": 43.0, "confidence": 0.97,
        "breakdown": {"part_a": 24.0, "part_b": 19.0}, "source": "notes.txt",
    }]
    hypothetical_then_real = detect_marks(
        "notes.txt", "If I scored 55/68 I would get a Distinction. I actually scored 48/68.", "unit4"
    )
    assert hypothetical_then_real == [{
        "unit_id": "unit4", "total": 48.0, "confidence": 0.97, "breakdown": {}, "source": "notes.txt",
    }]


def test_conflicting_component_scores_are_excluded_not_guessed():
    assert detect_marks("Unit 3 marks.txt", "Part A 14/36. Part A 24/36.", "unit3") == []
    partial = detect_marks("Unit 3 marks.txt", "Part A 14/36. Part A 24/36. Part B 19/30.", "unit3")
    assert partial == [{
        "unit_id": "unit3", "total": None, "confidence": 0.6,
        "breakdown": {"part_b": 19.0}, "source": "Unit 3 marks.txt",
    }]
    assert all(c["total"] is not None or c["breakdown"] for c in partial)
    # Repeating the same value is agreement, not a conflict.
    same = detect_marks("Unit 3 marks.txt", "Part A 20/36. Part A 20/36. Part B 19/30.", "unit3")
    assert same == [{
        "unit_id": "unit3", "total": 39.0, "confidence": 0.97,
        "breakdown": {"part_a": 20.0, "part_b": 19.0}, "source": "Unit 3 marks.txt",
    }]
    # A conflict elsewhere in the report keeps any surviving total below automatic application.
    with_total = detect_marks("Unit 3 marks.txt", "Part A 14/36. Part A 24/36. Total 47/66.", "unit3")
    assert with_total == [{
        "unit_id": "unit3", "total": 47.0, "confidence": 0.6, "breakdown": {}, "source": "Unit 3 marks.txt",
    }]


def test_reported_totals_must_agree_with_component_scores():
    consistent = detect_marks("Unit 3 marks.txt", "Part A 20/36. Part B 19/30. Total 39/66.", "unit3")
    assert consistent == [{
        "unit_id": "unit3", "total": 39.0, "confidence": 0.97,
        "breakdown": {"part_a": 20.0, "part_b": 19.0}, "source": "Unit 3 marks.txt",
    }]
    mismatch = detect_marks("Unit 3 marks.txt", "Part A 20/36. Part B 19/30. Total 40/66.", "unit3")
    assert mismatch == [{
        "unit_id": "unit3", "total": 40.0, "confidence": 0.6, "breakdown": {}, "source": "Unit 3 marks.txt",
    }]
    # Incomplete breakdowns are validated too: known components cannot exceed the total.
    overflow = detect_marks("Unit 3 marks.txt", "Part A 30/36. Total 24/66.", "unit3")
    assert overflow == [{
        "unit_id": "unit3", "total": 24.0, "confidence": 0.6, "breakdown": {}, "source": "Unit 3 marks.txt",
    }]
    # A partial breakdown within the total stays consistent and does not fabricate missing rows.
    within = detect_marks("Unit 3 marks.txt", "Part A 20/36. Total 24/66.", "unit3")
    assert within == [{
        "unit_id": "unit3", "total": 24.0, "confidence": 0.97, "breakdown": {}, "source": "Unit 3 marks.txt",
    }]
    unit4_mismatch = detect_marks(
        "Unit 4 marks.txt",
        "Activity 1 Flowchart: 7/10. Activity 2 Pseudocode: 3/10. Activity 3 Test plan: 4/6. "
        "Activity 4 Program: 8/24. Activity 4 Testing evidence: 2/6. Activity 5 Evaluation: 4/12. Total: 30/68.",
        "unit4",
    )
    assert len(unit4_mismatch) == 1 and unit4_mismatch[0]["total"] == 30.0
    assert unit4_mismatch[0]["confidence"] < 0.9 and unit4_mismatch[0]["breakdown"] == {}
    # Different totals for the same unit are ambiguous; both remain review-only.
    ambiguous = detect_marks("Marks.pdf", "Total 22/66. Total 24/66.", "unit3")
    assert sorted(c["total"] for c in ambiguous) == [22.0, 24.0]
    assert all(c["confidence"] < 0.9 and c["breakdown"] == {} for c in ambiguous)
    repeated = detect_marks("Marks.pdf", "Total 24/68. Total 24/68.", "unit4")
    assert repeated == [{
        "unit_id": "unit4", "total": 24.0, "confidence": 0.97, "breakdown": {}, "source": "Marks.pdf",
    }]


def test_reference_filenames_keep_apparent_results_below_auto_threshold():
    for name in ("Unit 4 Target Marks.txt", "Unit4_Goals.pdf", "Unit-4-Predicted-Scores.txt", "Example results.txt"):
        candidates = detect_marks(name, "Unit 4: 55/68", "unit4")
        assert all(c["confidence"] < 0.9 for c in candidates), name


@pytest.mark.parametrize(("unit", "part", "possible", "impossible"), [
    ("unit3", "Part A 1/36.", "31/66", "60/66"),
    ("unit4", "Activity 4 Program 0/24.", "44/68", "45/68"),
])
def test_partial_totals_cannot_exceed_remaining_marks(unit, part, possible, impossible):
    allowed = detect_marks("Results.txt", f"{part} Total {possible}.", unit)
    assert len(allowed) == 1 and allowed[0]["confidence"] >= 0.9
    rejected = detect_marks("Results.txt", f"{part} Total {impossible}.", unit)
    assert all(c["confidence"] < 0.9 for c in rejected)


def test_partial_breakdowns_only_include_detected_components():
    partial = detect_marks("Unit 3 report.txt", "Unit 3 results. Part A: 9/36.", "unit3")
    assert partial == [{
        "unit_id": "unit3", "total": None, "confidence": 0.8,
        "breakdown": {"part_a": 9.0}, "source": "Unit 3 report.txt",
    }]
    unit4 = detect_marks("Unit 4 feedback.txt", "Unit 4 feedback. Flowchart 7/10. Program 8/24.", "unit4")
    assert unit4 == [{
        "unit_id": "unit4", "total": None, "confidence": 0.8,
        "breakdown": {"flowchart": 7.0, "program": 8.0}, "source": "Unit 4 feedback.txt",
    }]
    assert "pseudocode" not in unit4[0]["breakdown"] and "testing" not in unit4[0]["breakdown"]
    grouped = detect_marks("notes.txt", "Part A 20/36. Total 24/66.", "unit3")
    assert grouped[0]["breakdown"] == {}  # never mixes an incomplete breakdown into a reported total
    for candidates in (partial, unit4, grouped):
        assert all(c["total"] is not None or c["breakdown"] for c in candidates)


def test_genuine_unit3_and_unit4_reports_and_valid_zero_marks():
    unit3 = detect_marks("Unit 3 marks.txt", "Unit 3. Part A: 20/36. Part B: 19/30. Total: 39/66.", "unit3")
    assert unit3 == [{
        "unit_id": "unit3", "total": 39.0, "confidence": 0.97,
        "breakdown": {"part_a": 20.0, "part_b": 19.0}, "source": "Unit 3 marks.txt",
    }]
    zero = detect_marks("Unit 3 results.txt", "Unit 3 results. Part A: 0/36. Part B: 19/30. Total: 19/66.", "unit3")
    assert zero == [{
        "unit_id": "unit3", "total": 19.0, "confidence": 0.97,
        "breakdown": {"part_a": 0.0, "part_b": 19.0}, "source": "Unit 3 results.txt",
    }]
    zero_total = detect_marks("Unit 3 results.txt", "Unit 3 total: 0/66", "unit3")
    assert zero_total == [{
        "unit_id": "unit3", "total": 0.0, "confidence": 0.97, "breakdown": {}, "source": "Unit 3 results.txt",
    }]
    unit4 = detect_marks(
        "Unit 4 marks.txt",
        "Unit 4 report. Activity 1 Flowchart: 7/10. Activity 2 Pseudocode: 3/10. Activity 3 Test plan: 4/6. "
        "Activity 4 Program: 8/24. Activity 4 Testing evidence: 2/6. Activity 5 Evaluation: 4/12. Total: 28/68.",
        "unit4",
    )
    assert unit4 == [{
        "unit_id": "unit4", "total": 28.0, "confidence": 0.97,
        "breakdown": {
            "flowchart": 7.0, "pseudocode": 3.0, "test_plan": 4.0,
            "program": 8.0, "testing": 2.0, "evaluation": 4.0,
        },
        "source": "Unit 4 marks.txt",
    }]
    unit4_zero = detect_marks(
        "notes.txt",
        "Activity 1 Flowchart 0/10. Activity 2 Pseudocode 3/10. Activity 3 Test plan 4/6. "
        "Activity 4 Program 8/24. Activity 4 Testing evidence 2/6. Activity 5 Evaluation 4/12.",
        "unit4",
    )
    assert unit4_zero[0]["breakdown"]["flowchart"] == 0.0
    assert unit4_zero[0]["total"] == 21.0 and unit4_zero[0]["confidence"] == 0.97
    # A complete breakdown with no reported total derives its sum.
    derived = detect_marks("notes.txt", "Part A 20/36. Part B 19/30.", "unit3")
    assert derived == [{
        "unit_id": "unit3", "total": 39.0, "confidence": 0.97,
        "breakdown": {"part_a": 20.0, "part_b": 19.0}, "source": "notes.txt",
    }]
    # Labels immediately after scores are accepted without bleeding into the next component.
    suffixed = detect_marks("notes.txt", "I got 7/10 for the flowchart and 3/10 in pseudocode.", "unit4")
    assert suffixed == [{
        "unit_id": "unit4", "total": None, "confidence": 0.8,
        "breakdown": {"flowchart": 7.0, "pseudocode": 3.0}, "source": "notes.txt",
    }]
    first_person = detect_marks("notes.txt", "I scored 24/68 in the mock.", "unit4")
    assert first_person == [{
        "unit_id": "unit4", "total": 24.0, "confidence": 0.97, "breakdown": {}, "source": "notes.txt",
    }]


def test_mixed_unit_reports_stay_below_auto_threshold():
    both = detect_marks("Grades.txt", "Unit 3 42/66. Unit 4 48/68.", "unit4")
    assert {c["unit_id"]: c["total"] for c in both} == {"unit3": 42.0, "unit4": 48.0}
    assert all(c["confidence"] < 0.9 and c["breakdown"] == {} for c in both)
    # An incomplete cross-unit breakdown is a mixed-unit signal even when only one total is present.
    mixed = detect_marks("mixed.txt", "Unit 3 Part A 20/36. Part B 19/30. Unit 4 Total 48/68.", "unit4")
    assert mixed == [{
        "unit_id": "unit4", "total": 48.0, "confidence": 0.6, "breakdown": {}, "source": "mixed.txt",
    }]
    single = detect_marks("Unit 4 results.txt", "Unit 4: 48/68", "unit4")
    assert single == [{
        "unit_id": "unit4", "total": 48.0, "confidence": 0.97, "breakdown": {}, "source": "Unit 4 results.txt",
    }]


def test_bundled_marks_pdf_fixture_still_detects_24_of_68():
    pdf = Path(__file__).resolve().parents[2] / "seed_assets" / "Marks.pdf"
    text, preview_type, _ = ingestion.parse_file(pdf, "pdf", data=pdf.read_bytes())
    assert preview_type == "text" and "24/68" in text.lower()
    candidates = detect_marks("Marks.pdf", text, "unit4")
    assert candidates == [{
        "unit_id": "unit4", "total": 24.0, "confidence": 0.93, "breakdown": {}, "source": "Marks.pdf",
    }]
    # Mark-scheme band tables and boundaries in the PDF never turn into fabricated components.
    assert all(c["confidence"] >= 0.9 for c in candidates)
    assert detect_marks("Marks.pdf", text, "unit3") == [{
        "unit_id": "unit4", "total": 24.0, "confidence": 0.6, "breakdown": {}, "source": "Marks.pdf",
    }]


def test_setup_imports_endpoint_returns_safe_mark_suggestions(fresh):
    def add_report(name: str, text: str, target: str) -> None:
        pack_id = fresh.post("/api/library/packs", json={"kind": "setup", "name": "Starter files"}).json()["pack"]["id"]
        url = "/api/library/packs/" + pack_id
        assert fresh.post(url + "/files", files={"file": (name, text.encode())}).status_code == 200
        assert fresh.post(url + "/finalize?target=" + target).status_code == 200

    add_report("Unit 4 Grade Boundaries.txt", "Unit 4. Distinction: 55/68.", "unit4")
    add_report("Unit 3 marks.txt", "Part A 14/36. Part A 24/36.", "unit3")
    add_report("Unit 3 results.txt", "Unit 3 results. Part A: 9/36.", "unit3")
    data = fresh.get("/api/setup/imports").json()
    assert all(not (c["total"] is None and not c["breakdown"]) for c in data["candidates"])
    assert [c for c in data["candidates"] if c["source"] == "Unit 4 Grade Boundaries.txt"] == []
    assert [c for c in data["candidates"] if c["source"] == "Unit 3 marks.txt"] == []
    assert [c for c in data["candidates"] if c["source"] == "Unit 3 results.txt"] == [{
        "unit_id": "unit3", "total": None, "confidence": 0.8,
        "breakdown": {"part_a": 9.0}, "source": "Unit 3 results.txt",
    }]


def test_setup_zip_needs_no_confirmation_of_its_own(fresh):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("notes/Unit 4 flowchart.txt", "Unit 4 software design flowchart and test plan")
    pack = fresh.post("/api/library/packs", json={"name": "Starter files", "kind": "setup"}).json()["pack"]
    fresh.post(f"/api/library/packs/{pack['id']}/files", files={"file": ("stuff.zip", buf.getvalue())})
    fresh.post(f"/api/library/packs/{pack['id']}/finalize?target=auto")
    files = fresh.get("/api/setup/imports").json()["files"]
    assert len(files) == 2
    assert next(f for f in files if f["ext"] == "zip")["sort_status"] != "pending"
