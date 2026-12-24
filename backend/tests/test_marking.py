from __future__ import annotations

import json

import pytest

from app import ai, marking
from app.examiner import parse_report

ANSWER = "Final cost was £31,200 against a £32,000 budget, so we finished £800 under because testing overlapped with training."


def _reply(activity_id, share=1.0, quote="finished £800 under"):
    return json.dumps({"criteria": [
        {"id": c["id"], "mark": int(c["max"] * share), "points": [{"good": False, "quote": quote, "why": "Clear.", "fix": "Say who decided it."}]}
        for c in marking.ACTIVITIES[activity_id]["criteria"]], "next_fix": "Cover every stage."})


@pytest.fixture
def online(monkeypatch):
    monkeypatch.setattr(ai, "ai_configured", lambda: True)
    return lambda reply: monkeypatch.setattr(ai, "chat_completion", lambda *a, **k: reply)


def test_bands_cover_every_mark_and_the_paper_totals():
    totals = {"unit3": 0, "unit4": 0}
    for a in marking.ACTIVITIES.values():
        totals[a["unit_id"]] += a["max"]
        for c in a["criteria"]:
            assert [m for b in c["bands"] for m in range(b["low"], b["high"] + 1)] == list(range(1, c["max"] + 1))
    assert totals == {"unit3": 66, "unit4": 68}


def test_marked_result_has_a_range_and_only_real_quotes(online):
    online(_reply("u3-email"))
    r = marking.mark("u3-email", ANSWER, "brief")
    assert (r["status"], r["mark"], r["max"], r["score"]) == ("marked", 22, 22, 10)
    assert (r["low"], r["high"]) == (17, 22) and r["criteria"][0]["points"][0]["quote"] == "finished £800 under"
    online(_reply("u3-email", quote="words the student never wrote"))
    assert marking.mark("u3-email", ANSWER)["criteria"][0]["points"][0]["quote"] == ""


def test_bad_replies_and_failures_never_become_marks(online, monkeypatch):
    for reply in ("no json", "{}", '{"criteria":[]}', '{"criteria":[{"id":"pseudocode","mark":"9"}]}'):
        online(reply)
        assert marking.mark("u4-pseudocode", ANSWER)["reason"] == "error"
    online('{"criteria":[{"id":"pseudocode","mark":99}]}')
    assert marking.mark("u4-pseudocode", ANSWER)["mark"] == 10
    assert marking.mark("u4-pseudocode", "too short")["reason"] == "short"
    monkeypatch.setattr(ai, "ai_configured", lambda: False)
    assert marking.mark("u4-pseudocode", ANSWER)["reason"] == "off"


def test_every_activity_has_a_range_that_stays_on_the_paper(online):
    for aid, activity in marking.ACTIVITIES.items():
        for share in (0, 0.5, 1):
            online(_reply(aid, share))
            r = marking.mark(aid, ANSWER, examples=[])
            assert 0 <= r["low"] <= r["mark"] <= r["high"] <= activity["max"]
            assert (r["high"] == 0) == (share == 0)


def test_self_mark_checks_the_range():
    r = marking.self_mark("u4-flowchart", {"flowchart": 7})
    assert (r["low"], r["high"]) == (7, 7)
    for bad in ({}, {"flowchart": 11}, {"flowchart": True}):
        with pytest.raises(ValueError):
            marking.self_mark("u4-flowchart", bad)


def test_nonsense_is_not_a_pass_without_ai(client, monkeypatch):
    monkeypatch.setattr(ai, "ai_configured", lambda: False)
    nonsense = {
        "subject": "Purple banana project update", "greeting": "Dear Banana,",
        "progress": "The banana objective was complete and the milestone met because 5 bananas danced on 3 Jan with the moon and then the requirement progress was very lovely for everyone.",
        "success": "Banana criterion 1 was met with 40% cheese and the test week was purple.\nBanana criterion 2 was partly met with 12 defects because the moon ate the feedback survey on day 4.\nThe rest was exceeded by 9 weeks of soup.",
        "performance": "The time was late however the budget cost £5 of cheese because quality defect test bananas were asleep and the team staff absence was therefore a success as a result of soup.",
        "lessons": "Next time I recommend that future projects should ensure more bananas during design and testing and build because the moon would introduce cheese in 3 weeks.",
        "closing": "Please decide about the banana soup now.\nKind regards,\nPurple Banana",
    }
    r = client.post("/api/practice/u3/check", json={"task_id": "u3-email", "fields": nonsense}).json()
    assert r["score"] <= 5 and r["band"] == "Structure check only"


def test_u3_check_uses_the_band_mark(client, online):
    online(_reply("u3-email", share=0.5))
    r = client.post("/api/practice/u3/check", json={"task_id": "u3-email", "fields": {"success": ANSWER}, "brief": "b"}).json()
    assert r["marked"]["mark"] == 10 and r["score"] == r["marked"]["score"]
    assert client.get("/api/practice/u3/brief").json()["brief"]


def test_examiner_reports_become_guessing_rounds(client):
    report = f"""June 2030
Activity 5
Good response
{'The loop rejects bad input because the scenario limits it, which I tested. ' * 8}
Principal examiner commentary
Supported judgements throughout.
Mark band 4 (11 marks).
Poor response
{'First I opened the program and then I typed my code and then I saved it. ' * 8}
Principal examiner commentary
A diary of actions.
Mark band 1 (2 marks).
"""
    good, poor = parse_report(report, "June 2030 examiner report")
    assert (good["mark"], good["band"], poor["mark"], poor["band"]) == (11, 4, 2, 1)
    assert "First I opened" not in good["answer"] and "commentary" not in poor["answer"].lower()

    from app.db import get_db, now_iso
    with get_db() as conn:
        conn.execute("INSERT INTO files(id,name,text_content,unit_id,doc_type,created_at) VALUES('f_ex','r.pdf',?,'unit4','Examiner report',?)", (report, now_iso()))
    try:
        shown = next(e for e in client.get("/api/practice/examiner").json()["examples"] if e["id"] == good["id"])
        assert "mark" not in shown and "commentary" not in shown
        first = client.post("/api/practice/examiner/guess", json={"id": good["id"], "band": 4}).json()
        assert first["right"] and first["reward"]["xp"] > 0
        assert "reward" not in client.post("/api/practice/examiner/guess", json={"id": good["id"], "band": 4}).json()
        assert client.post("/api/practice/examiner/guess", json={"id": good["id"], "band": 5}).status_code == 400
    finally:
        with get_db() as conn:
            conn.execute("DELETE FROM files WHERE id='f_ex'")
            conn.execute("DELETE FROM attempts WHERE tool='examiner'")


def test_marked_examples_set_the_standard(monkeypatch):
    seen = {}

    def reply(messages, **_):
        seen["prompt"] = messages[-1]["content"]
        return '{"criteria":[{"id":"evaluation","mark":11,"points":[]}],"next_fix":""}'

    monkeypatch.setattr(marking.ai, "ai_configured", lambda: True)
    monkeypatch.setattr(marking.ai, "chat_completion", reply)
    example = {"mark": 12, "band": 4, "commentary": "Clear and justified", "answer": "A strong example answer"}
    result = marking.mark("u4-evaluation", "I used a loop so the user can try again after a mistake", examples=[example])
    assert result["mark"] == 11 and "A strong example answer" in seen["prompt"]


def test_anchors_never_include_the_answer_being_marked(monkeypatch):
    from app import examiner

    rows = [{"activity_id": "u4-evaluation", "mark": m, "marks": {"evaluation": m}, "max": 12, "band": b, "commentary": "", "answer": f"answer number {m}"} for m, b in ((3, 1), (5, 2), (12, 4))]
    monkeypatch.setattr(examiner, "examples", lambda _conn: rows)
    picked = examiner.anchors(None, "u4-evaluation", "Answer  number 5")
    assert [e["mark"] for e in picked] == [3, 12]


def test_anchors_cover_every_band_and_skip_huge_answers(monkeypatch):
    from app import examiner

    rows = [{"activity_id": "u4-code", "mark": m, "marks": {"code": m}, "max": 24, "band": b, "commentary": "", "answer": f"program {i} for {m}"} for i, (m, b) in enumerate([(24, 4)] * 9 + [(14, 3), (8, 2), (3, 1)])]
    rows.insert(0, {"activity_id": "u4-code", "mark": 10, "marks": {"code": 10}, "max": 24, "band": 2, "commentary": "", "answer": "x" * (examiner.MAX_ANCHOR + 1)})
    monkeypatch.setattr(examiner, "examples", lambda _conn: rows)
    assert [e["mark"] for e in examiner.anchors(None, "u4-code", "mine")] == [3, 8, 14, 24, 24, 24]


def test_transcribed_answers_replace_the_pdf_text(client, monkeypatch, tmp_path):
    from app import config, examiner
    from app.db import get_db

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    assert examiner.transcribed() == []
    path = tmp_path / "marked_examples.json"
    path.write_text("not json")
    assert examiner.transcribed() == []
    email = {"success": 3, "review": 8, "lessons": 5, "communication": 4}
    path.write_text(json.dumps([
        {"activity_id": "u4-testplan", "marks": {"testplan": 6}, "commentary": "Thorough", "answer": "1 | Too low | 0 | Rejected", "source": "June 2030 examiner report"},
        {"activity_id": "u3-email", "marks": email, "answer": "Dear sponsor, the project closed on time.", "source": "Marked work"},
        {"activity_id": "u3-email", "marks": {"success": 3}, "answer": "Every criterion was met on time.", "shown": "Excerpt", "guess_only": True},
        {"activity_id": "u3-email", "marks": {"success": 4}, "answer": "Too many marks"},
        {"activity_id": "u3-email", "marks": {"risk": 2}, "answer": "Wrong part"},
        {"activity_id": "u4-testplan", "marks": {"testplan": 7}, "answer": "Too many marks"},
        {"activity_id": "nope", "marks": {}, "answer": "x"}, "junk",
    ]))
    assert [(e["mark"], e["band"]) for e in examiner.transcribed()] == [(6, 3), (20, 0), (3, 3)]

    shown = client.get("/api/practice/examiner").json()["examples"]
    plan = next(e for e in shown if e["activity_id"] == "u4-testplan")
    assert plan["answer"].startswith("1 | Too low") and "marks" not in plan
    emails = [e for e in shown if e["activity_id"] == "u3-email"]
    assert len(emails) == 5  # one round for each part of the whole email, and one for the section on its own
    review = next(e for e in emails if e["rubric"]["id"] == "review")
    assert review["max"] == 9 and review["label"].endswith("Review of project management") and "mark" not in review
    assert {e["unit_id"] for e in client.get("/api/practice/examiner?unit_id=unit3").json()["examples"]} == {"unit3"}

    try:
        verdict = client.post("/api/practice/examiner/guess", json={"id": review["id"], "band": 4}).json()
        assert verdict["right"] and (verdict["mark"], verdict["max"]) == (8, 9) and verdict["reward"]["xp"] > 0
        with get_db() as conn:
            assert conn.execute("SELECT unit_id FROM activity_log WHERE kind='attempt:examiner' ORDER BY id DESC").fetchone()[0] == "unit3"
            assert [e["marks"] for e in examiner.anchors(conn, "u3-email", "mine")] == [email]  # the section is for guessing only
    finally:
        with get_db() as conn:
            conn.execute("DELETE FROM attempts WHERE tool='examiner'")


def test_an_unreadable_reply_is_asked_for_once_more(monkeypatch):
    replies = ["Sorry, here is the mark: 11", '{"criteria":[{"id":"evaluation","mark":11,"points":[]}],"next_fix":""}', "no", "no", "never reached"]
    monkeypatch.setattr(marking.ai, "ai_configured", lambda: True)
    monkeypatch.setattr(marking.ai, "chat_completion", lambda *_a, **_k: replies.pop(0))
    answer = "I used a loop so the user can try again after a mistake"
    assert marking.mark("u4-evaluation", answer, examples=[])["mark"] == 11
    assert marking.mark("u4-evaluation", answer, examples=[])["reason"] == "error"
    assert replies == ["never reached"]
