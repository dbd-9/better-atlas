from __future__ import annotations

import io
import zipfile

from tests.test_graders import _full_testplan_rows, _valid_solar_nodes_edges, PY_REF


def test_health_dashboard_and_seed(client):
    h = client.get("/api/health").json()
    assert h["ok"] is True
    assert h["ai"]["configured"] is False
    assert h["storage"]["file_count"] >= 15

    d = client.get("/api/dashboard").json()
    assert d["user_name"] == "Alex"
    assert len(d["sessions"]) == 5
    assert d["next_session"]["id"] == "u4-s1"
    assert d["next_session"]["code"] == "31771H"
    assert d["plan"]["total_minutes"] <= 60
    assert "Unit" in d["plan"]["split_label"]
    assert d["units"][0]["total"] == 24.0
    assert d["units"][0]["grade"] == "Near Pass"
    assert d["units"][1]["total"] is None
    assert d["plan"]["task_count"] >= 2
    assert d["stats"]["lessons_total"] == 13


def test_plan_toggle_and_pause(client):
    d = client.get("/api/dashboard").json()
    task = d["plan"]["tasks"][0]
    r = client.post("/api/plan/toggle", json={"date": d["today"], "task_key": task["key"]}).json()
    assert r["completed_count"] == 1
    assert any(t["key"] == task["key"] and t["done"] for t in r["tasks"])
    r2 = client.post("/api/plan/toggle", json={"date": d["today"], "task_key": task["key"]}).json()
    assert r2["completed_count"] == 0
    paused = client.post("/api/plan/pause", json={"date": d["today"], "paused": True}).json()
    assert paused["paused"] is True and paused["tasks"] == []
    resumed = client.post("/api/plan/pause", json={"date": d["today"], "paused": False}).json()
    assert resumed["paused"] is False and len(resumed["tasks"]) >= 3
    assert client.post("/api/plan/toggle", json={"date": d["today"], "task_key": "nope"}).status_code == 404


def test_lessons_progress_and_insights(client):
    listing = client.get("/api/lessons").json()["lessons"]
    assert len(listing) == 13
    lesson = client.get("/api/lessons/u4-testplans").json()
    assert len(lesson["lesson"]["cards"]) >= 4
    total = len(lesson["lesson"]["cards"])
    r = client.post("/api/lessons/u4-testplans/progress", json={"cards_done": total - 1, "quiz_correct": 1, "quiz_total": 1}).json()
    assert r["progress"]["completed"] == 0
    r = client.post("/api/lessons/u4-testplans/progress", json={"cards_done": total, "quiz_correct": 2, "quiz_total": 3}).json()
    assert r["progress"]["completed"] == 1
    # progress never moves backwards
    r = client.post("/api/lessons/u4-testplans/progress", json={"cards_done": 1}).json()
    assert r["progress"]["cards_done"] == total
    assert client.get("/api/lessons").json()["lessons"][2]["completed"] == 1
    assert client.get("/api/lessons/nope").status_code == 404

    insights = client.get("/api/insights").json()["insights"]
    assert len(insights) >= 15
    assert all("source" in i for i in insights)
    assert {i["unit_id"] for i in insights} == {"unit3", "unit4"}


def test_grades_update_and_what_if(client):
    # Unit 4: push to full marks then back to baseline
    marks = {"flowchart": 10, "pseudocode": 10, "test_plan": 6, "program": 24, "testing": 6, "evaluation": 12}
    r = client.put("/api/grades/unit4", json={"components": marks}).json()
    u4 = r["units"][0]
    assert u4["total"] == 68 and u4["grade"] == "D" and u4["target_gap"] == 0
    # clamp above max
    r = client.put("/api/grades/unit4", json={"components": {"program": 999}}).json()
    assert r["units"][0]["components"][3]["mark"] == 24
    # back to baseline
    base = {"flowchart": 7, "pseudocode": 3, "test_plan": 0, "program": 8, "testing": 2, "evaluation": 4}
    r = client.put("/api/grades/unit4", json={"components": base}).json()
    assert r["units"][0]["total"] == 24

    # Unit 3: set, project, clamp, then unset
    r = client.put("/api/grades/unit3", json={"part_a": 30, "part_b": 22}).json()
    u3 = r["units"][1]
    assert u3["total"] == 52 and u3["grade"] == "D" and u3["target_gap"] == 0
    r = client.put("/api/grades/unit3", json={"part_a": 99, "part_b": 99}).json()
    assert r["units"][1]["total"] == 66
    r = client.put("/api/grades/unit3", json={"part_a": None, "part_b": None}).json()
    u3 = r["units"][1]
    assert u3["total"] is None and u3["grade"] is None and u3["target_gap"] == 46
    assert len(r["sessions"]) == 5


def test_flowchart_and_testplan_check_endpoints(client):
    nodes, edges = _valid_solar_nodes_edges()
    r = client.post("/api/practice/flowchart/check", json={"scenario_id": "solar-quote", "nodes": nodes, "edges": edges}).json()
    assert r["score"] == 10
    assert r["attempt"]["id"] > 0
    assert len(r["checks"]) == 10
    hist = client.get("/api/attempts?tool=flowchart&scenario_id=solar-quote").json()["attempts"]
    assert hist[0]["payload"]["nodes"][0]["id"] == "s"
    assert hist[0]["feedback"]["score"] == 10
    assert client.post("/api/practice/flowchart/check", json={"scenario_id": "nope", "nodes": [], "edges": []}).status_code == 404

    r = client.post("/api/practice/testplan/check", json={"scenario_id": "solar-quote-testplan", "rows": _full_testplan_rows()}).json()
    assert r["score"] == 10
    hist = client.get("/api/attempts?tool=testplan&scenario_id=solar-quote-testplan").json()["attempts"]
    assert len(hist[0]["payload"]["rows"]) == 11


def test_python_run_and_check_endpoints(client):
    scenarios = client.get("/api/practice/python/scenarios").json()
    assert sum(not s.get("generated") for s in scenarios["scenarios"]) == 10  # generated papers add their own
    run = client.post("/api/practice/python/run", json={"code": 'print(input("? "))', "stdin": "hello\n"}).json()
    assert run["exit_code"] == 0 and "hello" in run["stdout"]
    # infinite loop is stopped
    bad = client.post("/api/practice/python/run", json={"code": "while True:\n    pass\n"}).json()
    assert bad["timed_out"] is True

    res = client.post("/api/practice/python/check", json={"scenario_id": "py-bands", "code": PY_REF["py-bands"]}).json()
    assert res["score"] == 10
    assert len(res["test_results"]) == 6
    hist = client.get("/api/attempts?tool=python&scenario_id=py-bands").json()["attempts"]
    assert hist[0]["payload"]["code"] == PY_REF["py-bands"]
    # failing code returns actionable feedback and a low score
    res2 = client.post("/api/practice/python/check", json={"scenario_id": "py-bands", "code": "print('hi')"}).json()
    assert res2["score"] <= 3


def test_unit3_check_endpoint(client):
    from tests.test_graders import _u3_samples
    sample = _u3_samples()["u3-pid"]
    r = client.post("/api/practice/u3/check", json={"task_id": "u3-pid", "fields": sample}).json()
    # With AI off only the structure is checked, so the score is capped.
    assert r["score"] == 5 and r["band"] == "Structure check only"
    hist = client.get("/api/attempts?tool=u3&scenario_id=u3-pid").json()["attempts"]
    assert hist[0]["feedback"]["score"] == 5
    assert client.post("/api/practice/u3/check", json={"task_id": "nope", "fields": {}}).status_code == 404


def test_traps_and_flashcards(client):
    traps = client.get("/api/practice/traps?unit=unit4").json()["traps"]
    assert len(traps) == 6
    t = traps[0]
    correct = client.post("/api/practice/traps/answer", json={"trap_id": t["id"], "answer": t["answer"]}).json()
    assert correct["correct"] is True
    wrong = client.post("/api/practice/traps/answer", json={"trap_id": t["id"], "answer": (t["answer"] + 1) % 4}).json()
    assert wrong["correct"] is False and wrong["correct_index"] == t["answer"]

    deck = client.get("/api/practice/flashcards?unit=unit4").json()
    assert deck["total"] == 14 and len(deck["cards"]) > 0
    card = deck["cards"][0]
    rv = client.post("/api/practice/flashcards/review", json={"card_id": card["id"], "rating": "good"}).json()
    assert rv["interval_days"] >= 1 and rv["reviews"] == 1
    rv2 = client.post("/api/practice/flashcards/review", json={"card_id": card["id"], "rating": "again"}).json()
    assert rv2["lapses"] == 1 and rv2["reviews"] == 2
    # card is no longer due immediately after "again" review
    deck2 = client.get("/api/practice/flashcards?unit=unit4").json()
    assert all(c["id"] != card["id"] or c.get("review", {}).get("due") is not None for c in deck2["cards"])


def _make_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("Unit 4/lesson notes/flowchart_basics.txt", "Flowcharts use BCS symbols: terminator, input/output parallelogram, process rectangle, decision diamond. Every decision has Yes and No exits. Use a loop to re-ask on invalid input. " * 4)
        inner = io.BytesIO()
        with zipfile.ZipFile(inner, "w") as z2:
            z2.writestr("testplan_notes.md", "Test plans include normal, abnormal and extreme data. Expected results must be specific and accurate. Solar totals are 5060, 5840, 8520 and 9300. " * 4)
        z.writestr("Unit 4/nested/extra.zip", inner.getvalue())
        z.writestr("__MACOSX/._junk", "junk")
        z.writestr("../evil.txt", "should be skipped")
    return buf.getvalue()


def test_library_upload_zip_sort_confirm_preview_delete(client):
    before = client.get("/api/library/overview").json()
    pack = client.post("/api/library/packs", json={"name": "Week 1 lessons", "kind": "zip"}).json()["pack"]
    data = _make_zip()
    r = client.post(f"/api/library/packs/{pack['id']}/files", files={"file": ("week1.zip", data, "application/zip")}, data={"rel_path": "week1.zip"})
    assert r.status_code == 200, r.text
    out = r.json()["outcome"]
    # archive + Unit 4 text + nested zip + testplan notes = 4 files; junk & evil path skipped/not stored
    assert out["added"] == 4, out
    fin = client.post(f"/api/library/packs/{pack['id']}/finalize").json()
    assert fin["pack"]["file_count"] == 4
    files = client.get(f"/api/library/files?pack_id={pack['id']}").json()["files"]
    names = {f["name"] for f in files}
    assert "flowchart_basics.txt" in names and "testplan_notes.md" in names and "extra.zip" in names
    assert not any("evil" in f["rel_path"] or "junk" in f["rel_path"] for f in files)
    pending = [f for f in files if f["sort_status"] == "pending"]
    assert len(pending) == 4
    notes = next(f for f in files if f["name"] == "testplan_notes.md")
    assert notes["unit_id"] == "unit4"
    assert notes["assignment"] == "Activity 3 · Test plan"
    assert notes["confidence"] >= 0.55
    detail = client.get(f"/api/library/files/{notes['id']}").json()["file"]
    assert "normal, abnormal and extreme" in detail["preview_text"]
    assert detail["chunk_count"] >= 1

    # Edit suggestion + confirm
    r = client.patch(f"/api/library/files/{notes['id']}", json={"unit_id": "unit4", "assignment": "Activity 3 · Test plan", "topic": "Test plans", "doc_type": "Revision notes", "confirm": True}).json()
    assert r["file"]["sort_status"] == "confirmed" and r["file"]["doc_type"] == "Revision notes"
    # Confirm all remaining pending
    c = client.post("/api/library/confirm", json={}).json()
    assert c["confirmed"] >= 3
    after = client.get("/api/library/overview").json()
    assert after["storage"]["pending_sort"] == 0
    assert after["storage"]["file_count"] == before["storage"]["file_count"] + 4

    # re-uploading identical archive dedupes everything
    pack2 = client.post("/api/library/packs", json={"name": "Duplicate upload", "kind": "zip"}).json()["pack"]
    r2 = client.post(f"/api/library/packs/{pack2['id']}/files", files={"file": ("week1.zip", data, "application/zip")}, data={"rel_path": "week1.zip"}).json()
    assert r2["outcome"]["added"] == 0 and r2["outcome"]["duplicates"] == 4

    # download + delete
    dl = client.get(f"/api/library/files/{notes['id']}/download")
    assert dl.status_code == 200 and b"normal, abnormal" in dl.content
    assert client.delete(f"/api/library/files/{notes['id']}").json()["deleted"] == notes["id"]
    assert client.get(f"/api/library/files/{notes['id']}").status_code == 404


def test_library_scan_inbox_and_outside_unit_goes_to_inbox(client, tmp_path):
    # an unrecognisable file goes to inbox, not silently confirmed
    pack = client.post("/api/library/packs", json={"name": "Mystery", "kind": "upload"}).json()["pack"]
    body = b"zxqv random unrelated content with no course signals at all"
    r = client.post(f"/api/library/packs/{pack['id']}/files", files={"file": ("zxqv.bin", body, "application/octet-stream")}, data={"rel_path": "zxqv.bin"}).json()
    fid = r["files"][0]["id"]
    f = client.get(f"/api/library/files/{fid}").json()["file"]
    assert f["unit_id"] == "inbox" and f["sort_status"] == "inbox"
    # confirming an inbox file is refused by the bulk-confirm path
    client.post("/api/library/confirm", json={"file_ids": [fid]})
    assert client.get(f"/api/library/files/{fid}").json()["file"]["sort_status"] == "inbox"
    client.delete(f"/api/library/files/{fid}")

    # scan inbox endpoint runs (empty in tests) and returns counts
    r = client.post("/api/library/scan-inbox").json()
    assert "files" in r and "storage" in r


def test_tutor_offline_rag_conversation_and_delete(client):
    r = client.post("/api/tutor/chat", json={"message": "What do examiners say about test plans?", "use_web": False}).json()
    assert r["used_ai"] is False and r["web_used"] is False
    assert "No API key yet" in r["answer"] and "Settings → AI" in r["answer"]
    assert any(s["kind"] == "insight" for s in r["message"]["sources"])
    cid = r["conversation_id"]
    convs = client.get("/api/tutor/conversations").json()["conversations"]
    assert any(c["id"] == cid and "test plans" in c["title"] for c in convs)
    r2 = client.post("/api/tutor/chat", json={"message": "And what about flowcharts?", "conversation_id": cid, "use_web": False}).json()
    assert r2["conversation_id"] == cid
    msgs = client.get(f"/api/tutor/conversations/{cid}").json()["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]
    # unit filter excludes the other unit
    r3 = client.post("/api/tutor/chat", json={"message": "Explain Gantt charts", "unit_filter": "unit3", "use_web": False}).json()
    assert all(s.get("unit_id") in (None, "unit3") for s in r3["message"]["sources"])
    assert client.delete(f"/api/tutor/conversations/{cid}").json()["deleted"] == cid
    assert client.get(f"/api/tutor/conversations/{cid}").status_code == 404


def test_settings_validation_without_60_minute_cap(client):
    s = client.get("/api/settings").json()
    assert s["daily_minutes"] == 60 and len(s["sessions"]) == 5
    # The old 60-minute ceiling was removed; custom daily targets up to 600 are valid.
    r = client.patch("/api/settings", json={"daily_minutes": 200, "user_name": "  danisyntax  "}).json()
    assert r["daily_minutes"] == 200 and r["user_name"] == "danisyntax"
    assert r["preferences"]["study_schedule"]["default_minutes"] == 200
    r = client.patch("/api/settings", json={"daily_minutes": 30}).json()
    assert r["daily_minutes"] == 30
    # plan respects the chosen target
    d = client.get("/api/dashboard").json()
    assert d["plan"]["total_minutes"] <= 30
    client.patch("/api/settings", json={"daily_minutes": 60})
    # invalid session time rejected
    bad = client.patch("/api/settings", json={"sessions": [{"id": "u4-s1", "date": "2027-01-05", "start_time": "99:99", "end_time": "15:15", "room": "P314"}]})
    assert bad.status_code == 400
    # valid session room edit then restore
    orig = next(x for x in s["sessions"] if x["id"] == "u4-s1")
    ok = client.patch("/api/settings", json={"sessions": [{"id": "u4-s1", "date": orig["date"], "start_time": orig["start_time"], "end_time": orig["end_time"], "room": "P314B"}]}).json()
    assert next(x for x in ok["sessions"] if x["id"] == "u4-s1")["room"] == "P314B"
    client.patch("/api/settings", json={"sessions": [{"id": "u4-s1", "date": orig["date"], "start_time": orig["start_time"], "end_time": orig["end_time"], "room": orig["room"]}]})
