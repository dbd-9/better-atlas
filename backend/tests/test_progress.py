from __future__ import annotations

from app import progress
from app.db import get_db, today_local
from app.seed import init_db
from tests.test_graders import PY_REF, _valid_solar_nodes_edges


def _fake_plan(*_args, **_kwargs):
    return {
        "date": today_local(),
        "tasks": [
            {"key": "fake-learn", "title": "Learn: Flowcharts: BCS symbols & structure", "unit_id": "unit4", "route": "/learn/u4-flowchart-symbols", "kind": "learn", "minutes": 8},
            {"key": "fake-flow", "title": "Practice: Flowchart lab: solar quotation", "unit_id": "unit4", "route": "/practice?tab=flowchart&scenario=solar-quote", "kind": "practice", "minutes": 20},
            {"key": "fake-recall", "title": "Recall: 3 Unit 4 flashcards", "unit_id": "unit4", "route": "/practice?tab=flashcards&unit=unit4", "kind": "recall", "minutes": 5},
            {"key": "fake-py", "title": "Python lab: full solar quote", "unit_id": "unit4", "route": "/practice?tab=python&scenario=py-full", "kind": "practice", "minutes": 20},
            {"key": "fake-traps", "title": "Unit 3 traps: PID & planning", "unit_id": "unit3", "route": "/practice?tab=traps&unit=unit3", "kind": "practice", "minutes": 10},
        ],
    }


def _plan_done(key: str) -> bool:
    with get_db() as conn:
        return bool(conn.execute("SELECT 1 FROM plan_completions WHERE date=? AND task_key=?", (today_local(), key)).fetchone())


def test_lesson_progress_persists_and_ticks_plan(client, monkeypatch):
    monkeypatch.setattr(progress, "build_plan", _fake_plan)
    lesson = client.get("/api/lessons/u4-flowchart-symbols").json()["lesson"]
    total = len(lesson["cards"])
    assert total >= 4

    # Partial progress is saved immediately and is not marked complete.
    r = client.post("/api/lessons/u4-flowchart-symbols/progress", json={"cards_done": 2, "quiz_correct": 1, "quiz_total": 2}).json()
    assert r["progress"]["cards_done"] == 2 and r["progress"]["completed"] == 0
    assert r["progress"]["quiz_correct"] == 1 and r["progress"]["quiz_total"] == 2
    assert r["plan_completed"] == []
    again = client.get("/api/lessons/u4-flowchart-symbols").json()["progress"]
    assert again["cards_done"] == 2 and again["completed"] == 0

    # Finishing saves completion and auto-ticks today's matching plan task.
    r = client.post("/api/lessons/u4-flowchart-symbols/progress", json={"cards_done": total, "completed": True, "quiz_correct": 4, "quiz_total": 5}).json()
    assert r["progress"]["cards_done"] == total and r["progress"]["completed"] == 1
    assert [t["key"] for t in r["plan_completed"]] == ["fake-learn"]
    assert _plan_done("fake-learn")
    # Saving the same completion again never creates a duplicate tick.
    r2 = client.post("/api/lessons/u4-flowchart-symbols/progress", json={"cards_done": total, "completed": True, "quiz_correct": 4, "quiz_total": 5}).json()
    assert r2["plan_completed"] == []

    # Progress never moves backwards on a revisit.
    old = client.post("/api/lessons/u4-flowchart-symbols/progress", json={"cards_done": 1, "completed": False}).json()["progress"]
    assert old["cards_done"] == total and old["completed"] == 1

    # A re-seed/restart must not erase learner progress or plan ticks.
    init_db(run_library_seed=False)
    after = client.get("/api/lessons/u4-flowchart-symbols").json()["progress"]
    assert after["cards_done"] == total and after["completed"] == 1 and after["quiz_correct"] == 4 and after["quiz_total"] == 5
    assert _plan_done("fake-learn")

    summary = client.get("/api/progress").json()
    assert summary["lessons_completed"] >= 1 and summary["lessons_total"] == 13
    entry = next(p for p in summary["lesson_progress"] if p["lesson_id"] == "u4-flowchart-symbols")
    assert entry["completed"] is True and entry["cards_done"] == total
    kinds = [a["kind"] for a in summary["recent_activity"]]
    assert "lesson_completed" in kinds and "plan_task" in kinds


def test_flashcard_reviews_persist_and_auto_tick_recall_task(client, monkeypatch):
    monkeypatch.setattr(progress, "build_plan", _fake_plan)
    deck = client.get("/api/practice/flashcards?unit=unit4&limit=30").json()
    fresh = [c for c in deck["cards"] if not c.get("review")]
    assert len(fresh) >= 3
    picks = fresh[:3]
    seen_today = deck["reviewed_today"]
    seen_total = deck["reviewed_total"]

    # Today's plan target is "3 cards from now" (other tests may already have rated cards today).
    def plan_with_target(*_a, **_k):
        p = _fake_plan()
        for t in p["tasks"]:
            if t["key"] == "fake-recall":
                t["title"] = f"Recall: {seen_today + 3} Unit 4 flashcards"
        return p
    monkeypatch.setattr(progress, "build_plan", plan_with_target)
    for i, card in enumerate(picks):
        res = client.post("/api/practice/flashcards/review", json={"card_id": card["id"], "rating": "good"}).json()
        assert res["reviews"] == 1
        assert res["reviewed_today"] == seen_today + i + 1
        assert res["reviewed_total"] == seen_total + i + 1
        if i < 2:
            assert res["plan_completed"] == []
        else:
            # Third rated card reaches the "3 Unit 4 flashcards" target.
            assert [t["key"] for t in res["plan_completed"]] == ["fake-recall"]
    assert _plan_done("fake-recall")

    # Reloading the deck keeps the reviews — rated cards are no longer "fresh".
    deck2 = client.get("/api/practice/flashcards?unit=unit4&limit=30").json()
    assert deck2["reviewed_total"] == seen_total + 3
    assert deck2["reviewed_today"] == seen_today + 3
    reviews = deck2["reviews"]
    for card in picks:
        assert card["id"] in reviews and reviews[card["id"]]["reviews"] == 1
        assert reviews[card["id"]]["interval"] >= 1 and reviews[card["id"]]["due"]
    with get_db() as conn:
        n = conn.execute("SELECT COUNT(*) AS n FROM flashcard_reviews").fetchone()["n"]
        assert n >= 3
        acts = conn.execute("SELECT detail, unit_id FROM activity_log WHERE kind='flashcard' ORDER BY id DESC LIMIT 3").fetchall()
        assert all(a["unit_id"] == "unit4" and " · good" in a["detail"] for a in acts)
        assert picks[0]["front"][:20] in acts[-1]["detail"]

    summary = client.get("/api/progress").json()
    assert summary["flashcards_reviewed"] == seen_total + 3
    assert summary["flashcards_today"] == seen_today + 3
    latest_fc = next(a for a in summary["recent_activity"] if a["kind"] == "flashcard")
    assert "good" in latest_fc["detail"] and picks[2]["front"][:20] in latest_fc["detail"]


def test_checks_save_attempts_and_auto_tick_matching_plan(client, monkeypatch):
    monkeypatch.setattr(progress, "build_plan", _fake_plan)
    nodes, edges = _valid_solar_nodes_edges()
    # A weak attempt is still saved in the log, but does not tick the plan task.
    weak = client.post("/api/practice/flowchart/check", json={"scenario_id": "solar-quote", "nodes": [{"id": "s", "type": "start", "label": "START", "x": 10, "y": 10}], "edges": []}).json()
    assert weak["score"] <= 2 and weak["plan_completed"] == [] and not _plan_done("fake-flow")
    attempts_after_weak = client.get("/api/progress").json()["attempts"]
    assert attempts_after_weak >= 1

    # A strong check ticks the matching task.
    good = client.post("/api/practice/flowchart/check", json={"scenario_id": "solar-quote", "nodes": nodes, "edges": edges}).json()
    assert good["score"] == 10
    assert [t["key"] for t in good["plan_completed"]] == ["fake-flow"]
    assert _plan_done("fake-flow")

    py = client.post("/api/practice/python/check", json={"scenario_id": "py-full", "code": PY_REF["py-full"]}).json()
    assert py["score"] == 10 and [t["key"] for t in py["plan_completed"]] == ["fake-py"]
    assert _plan_done("fake-py")

    summary = client.get("/api/progress").json()
    assert summary["attempts"] >= attempts_after_weak + 2
    assert summary["attempts_today"] >= 2
    assert summary["avg_score"] > 0
    kinds = [a["kind"] for a in summary["recent_activity"]]
    assert "attempt:python" in kinds and "attempt:flowchart" in kinds and "plan_task" in kinds


def test_traps_and_dashboard_expose_persistent_log(client, monkeypatch):
    monkeypatch.setattr(progress, "build_plan", _fake_plan)
    traps = client.get("/api/practice/traps?unit=unit3").json()["traps"]
    assert len(traps) >= 3
    for i, trap in enumerate(traps[:3]):
        res = client.post("/api/practice/traps/answer", json={"trap_id": trap["id"], "answer": trap["answer"]}).json()
        assert res["correct"] is True
        if i == 2:
            assert [t["key"] for t in res["plan_completed"]] == ["fake-traps"]
    assert _plan_done("fake-traps")

    d = client.get("/api/dashboard").json()
    assert d["stats"]["traps_mastered"] >= 3
    assert "flashcards_today" in d["stats"] and "lessons_today" in d["stats"]
    assert isinstance(d["recent_activity"], list) and len(d["recent_activity"]) >= 3
    assert {"kind", "detail", "unit_id", "created_at"} <= set(d["recent_activity"][0].keys())
    assert d["progress"]["traps_mastered"] >= 3


def test_traps_recall_kind_and_incorrect_guard(client, monkeypatch):
    def _recall_plan(*_a, **_k):
        return {
            "date": today_local(),
            "tasks": [
                {"key": "u4-traps-recall", "title": "Examiner traps: Unit 4", "unit_id": "unit4", "route": "/practice?tab=traps&unit=unit4", "kind": "recall", "minutes": 5},
            ],
        }
    monkeypatch.setattr(progress, "build_plan", _recall_plan)
    with get_db() as conn:
        # Insert 3 trap rows ending in "incorrect" / "retry" — must NOT tick the plan.
        for i in range(3):
            conn.execute(
                "INSERT INTO activity_log(kind, detail, unit_id, created_at) VALUES(?,?,?,?)",
                ("trap", f"fake-{i} · incorrect", "unit4", progress.now_iso()),
            )
            conn.execute(
                "INSERT INTO activity_log(kind, detail, unit_id, created_at) VALUES(?,?,?,?)",
                ("trap", f"fake-{i} · retry", "unit4", progress.now_iso()),
            )
        assert progress.complete_for_traps(conn) == []
        # 3 real " · correct" entries should tick even though task kind == "recall".
        for i in range(3):
            conn.execute(
                "INSERT INTO activity_log(kind, detail, unit_id, created_at) VALUES(?,?,?,?)",
                ("trap", f"real-{i} · correct", "unit4", progress.now_iso()),
            )
        done = progress.complete_for_traps(conn)
        assert [t["key"] for t in done] == ["u4-traps-recall"]
        # Calling again never double-ticks.
        assert progress.complete_for_traps(conn) == []


def test_local_date_and_paused_plan_and_over_120_today(client, monkeypatch):
    from datetime import datetime, timezone

    assert progress.local_date(None) == ""
    assert progress.local_date("") == ""
    assert progress.local_date("2026-12-19") == "2026-12-19"
    # Z suffix converts into local date identically to +00:00
    utc_dt = datetime(2026, 12, 19, 23, 30, tzinfo=timezone.utc)
    expected = utc_dt.astimezone().date().isoformat()
    assert progress.local_date("2026-12-19T23:30:00Z") == expected
    assert progress.local_date("2026-12-19T23:30:00+00:00") == expected

    # Paused / empty plan never crashes or ticks anything.
    paused = lambda *_a, **_k: {"date": today_local(), "tasks": [], "paused": True}
    monkeypatch.setattr(progress, "build_plan", paused)
    with get_db() as conn:
        assert progress.complete_for_lesson(conn, "u4-flowchart-symbols") == []
        assert progress.complete_for_flashcards(conn) == []
        assert progress.complete_for_check(conn, "flowchart", "solar-quote", 10.0) == []
        assert progress.complete_for_traps(conn) == []

    # More than 120 activity rows today must still count exact today totals.
    with get_db() as conn:
        before = progress.progress_summary(conn)
        now = progress.now_iso()
        conn.executemany(
            "INSERT INTO activity_log(kind, detail, unit_id, created_at) VALUES(?,?,?,?)",
            [("attempt:flowchart", f"burst-{i}", "unit4", now) for i in range(130)],
        )
        after = progress.progress_summary(conn)
        assert after["attempts_today"] == before["attempts_today"] + 130
        assert len(after["recent_activity"]) == 15

    # Clean up burst rows so later assertions stay tidy.
    with get_db() as conn:
        conn.execute("DELETE FROM activity_log WHERE detail LIKE 'burst-%'")


def test_lesson_malformed_quiz_and_dashboard_cards_done_match(client):
    # Malformed quiz fields must not 500; completed=True forces cards_done >= cards_total.
    lesson = client.get("/api/lessons/u3-mission").json()["lesson"]
    total = len(lesson["cards"])
    r = client.post("/api/lessons/u3-mission/progress", json={
        "cards_done": 1, "completed": True, "quiz_correct": "oops", "quiz_total": None,
    })
    assert r.status_code == 200
    prog = r.json()["progress"]
    assert prog["completed"] == 1 and prog["cards_done"] == total
    assert prog["quiz_correct"] == 0 and prog["quiz_total"] == 0

    # Dashboard stats.cards_done always matches progress.cards_done even if DB has an oversized value.
    with get_db() as conn:
        conn.execute(
            "INSERT INTO lesson_progress(lesson_id, cards_done, completed, quiz_correct, quiz_total, updated_at) "
            "VALUES('u3-mission', 999, 1, 0, 0, ?) "
            "ON CONFLICT(lesson_id) DO UPDATE SET cards_done=999",
            (progress.now_iso(),),
        )
    d = client.get("/api/dashboard").json()
    assert d["stats"]["cards_done"] == d["progress"]["cards_done"]
    # Restore clean cards_done on u3-mission
    with get_db() as conn:
        conn.execute("UPDATE lesson_progress SET cards_done=? WHERE lesson_id='u3-mission'", (total,))

