from __future__ import annotations

import pytest

from app import ai, flashcards
from app.db import get_db

ORDER = ["again", "hard", "good", "easy"]
CARD = {"front": "Solar quote formula?", "back": "£195 × panels + £1,200 inverter + installation fee."}


def test_the_ai_outweighs_how_it_felt():
    assert flashcards.blend("easy", 2) == "again" and flashcards.blend("again", 10) == "good"
    assert flashcards.blend("good", None) == "good"
    for score in range(11):
        verdicts = [ORDER.index(flashcards.blend(feel, score)) for feel in ORDER]
        assert verdicts == sorted(verdicts) and verdicts[-1] - verdicts[0] <= 1
    for feel in ORDER:
        verdicts = [ORDER.index(flashcards.blend(feel, score)) for score in range(11)]
        assert verdicts == sorted(verdicts) and verdicts[-1] - verdicts[0] >= 2


@pytest.mark.parametrize("raw,score", [
    ('{"score": 7, "feedback": "Missing the inverter."}', 7),
    ('Sure!\n```json\n{"score": 6.6, "feedback": "x"}\n```', 7),
    ('{"score": 45, "feedback": "x"}', 10), ('{"score": -3}', 0),
    ("no idea", None), ('{"score": "9"}', None), ('{"score": true}', None), ("{broken}", None),
])
def test_replies_are_read_safely(monkeypatch, raw, score):
    monkeypatch.setattr(ai, "ai_configured", lambda: True)
    monkeypatch.setattr(ai, "chat_completion", lambda *a, **k: raw)
    assert flashcards.mark_answer(CARD, "195 a panel plus 1200 and fitting")["score"] == score


def test_marking_fails_softly(monkeypatch):
    assert flashcards.mark_answer(CARD, "x")["reason"] == "off"
    monkeypatch.setattr(ai, "ai_configured", lambda: True)

    def down(*a, **k):
        raise ai.AIError("Timed out")
    monkeypatch.setattr(ai, "chat_completion", down)
    assert flashcards.mark_answer(CARD, "x") == {"score": None, "feedback": "", "reason": "error", "message": "Timed out"}


@pytest.fixture()
def clean_log(client):
    """Other tests count today's ratings in this shared database, so leave none behind."""
    with get_db() as conn:
        last = conn.execute("SELECT COALESCE(MAX(id), 0) FROM activity_log").fetchone()[0]
        cards = {r[0] for r in conn.execute("SELECT card_id FROM flashcard_reviews")}
    yield
    with get_db() as conn:
        conn.execute("DELETE FROM activity_log WHERE id>?", (last,))
        for (card,) in conn.execute("SELECT card_id FROM flashcard_reviews").fetchall():
            if card not in cards:
                conn.execute("DELETE FROM flashcard_reviews WHERE card_id=?", (card,))


def test_mark_and_review_endpoints(client, clean_log):
    card = client.get("/api/practice/flashcards?unit=unit3").json()["cards"][-1]
    mark = lambda answer, card_id=card["id"]: client.post("/api/practice/flashcards/mark", json={"card_id": card_id, "answer": answer})  # noqa: E731
    assert mark("  ").status_code == 400 and mark("x" * 601).status_code == 400 and mark("x", "nope").status_code == 404
    assert mark("an answer").json()["score"] is None
    review = lambda score: client.post("/api/practice/flashcards/review", json={"card_id": card["id"], "rating": "easy", "ai_score": score})  # noqa: E731
    for bad in (11, -1, "9", True, 7.5):
        assert review(bad).status_code == 400
    assert review(3).json()["rating"] == "hard"
    latest = client.get("/api/progress").json()["recent_activity"][0]
    assert latest["detail"].endswith(" · hard · AI 3/10")
