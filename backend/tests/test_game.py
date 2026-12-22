from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta

import pytest

from app import game
from app.db import SCHEMA, set_setting
from app.routes import arcade

# Monday. Its quests are 5 traps / a lab / beat a score on odd ordinals, else flashcards / lab / run.
DAY = date(2026, 11, 2)


@pytest.fixture()
def conn(monkeypatch):
    monkeypatch.setattr(game.config, "CODE_RUN_ENABLED", True)
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    yield c
    c.close()


def log(conn, day: date, kind: str, *details: str) -> None:
    at = datetime(day.year, day.month, day.day, 12).astimezone().isoformat()
    conn.executemany("INSERT INTO activity_log(kind, detail, created_at) VALUES(?,?,?)", [(kind, d, at) for d in details])


def study(conn, day: date) -> None:
    """Exactly enough to keep the streak: four cards, 20 XP."""
    log(conn, day, "flashcard", *(f"card {i} · good" for i in range(4)))


def test_empty_log_is_a_calm_starting_point(conn):
    s = game.game_state(conn, DAY)
    assert (s["xp"], s["streak"]["days"], s["level"]["number"]) == (0, 0, 1)
    assert len(s["quests"]) == 3 and not any(q["done"] for q in s["quests"])
    assert [d["status"] for d in s["week"]] == ["none"] * 6 + ["today"]


def test_ratings_pay_the_same_and_repeats_pay_nothing(conn):
    log(conn, DAY, "flashcard", "a · again", "b · easy")
    assert game.game_state(conn, DAY)["xp"] == 10
    log(conn, DAY, "flashcard", "a · good")
    assert game.latest_reward(conn, DAY)["xp"] == 0
    log(conn, DAY + timedelta(days=1), "flashcard", "a · good")
    assert game.latest_reward(conn, DAY + timedelta(days=1))["xp"] == 5


def test_ticks_and_tutor_questions_earn_nothing(conn):
    log(conn, DAY, "plan_task", "Learn", "Practice", "Recall")
    log(conn, DAY, "tutor", "write it for me")
    s = game.game_state(conn, DAY)
    assert s["xp"] == 0 and not s["streak"]["safe_today"]


def test_checks_pay_for_improvement_only(conn):
    log(conn, DAY, "attempt:flowchart", "solar · 4/10")
    assert game.latest_reward(conn, DAY)["game"]["xp"] == 10 + 16
    log(conn, DAY, "attempt:flowchart", "solar · 4/10")
    assert game.latest_reward(conn, DAY)["xp"] == 0
    log(conn, DAY, "attempt:flowchart", "solar · 7.5/10")
    events = game.latest_reward(conn, DAY)["events"]
    assert next(e for e in events if e["kind"] == "best") == {"kind": "best", "label": "New best, up 3.5", "xp": 14, "coins": 6}


def test_blank_check_earns_no_practice_xp(conn):
    log(conn, DAY, "attempt:u3", "u3-pid · 0/10")
    assert game.game_state(conn, DAY)["xp"] == 0


def test_run_bonus_resets_on_a_wrong_answer(conn):
    log(conn, DAY, "trap", *(f"t{i} · correct" for i in range(4)), "t9 · retry", *(f"t{i} · correct" for i in range(4, 8)))
    assert game.game_state(conn, DAY)["run"] == 4
    log(conn, DAY, "trap", "t8 · correct")
    r = game.latest_reward(conn, DAY)
    assert r["game"]["run"] == 5 and any(e["kind"] == "run" and e["xp"] == 10 for e in r["events"])
    # Re-answering a trap already paid today can't inflate the run.
    log(conn, DAY, "trap", "t8 · correct")
    assert game.game_state(conn, DAY)["run"] == 5


def test_streak_needs_twenty_xp_and_today_is_never_counted_as_missed(conn):
    study(conn, DAY)
    log(conn, DAY + timedelta(days=1), "flashcard", "a · good")
    s = game.game_state(conn, DAY + timedelta(days=1))
    assert s["streak"]["days"] == 1 and not s["streak"]["safe_today"]
    s = game.game_state(conn, DAY + timedelta(days=2))
    assert s["streak"]["days"] == 0 and s["streak"]["best"] == 1


def test_freeze_is_earned_then_covers_one_missed_day(conn):
    for i in range(5):
        study(conn, DAY + timedelta(days=i))
    assert game.game_state(conn, DAY + timedelta(days=4))["streak"]["freezes"] == 1
    s = game.game_state(conn, DAY + timedelta(days=6))
    assert s["streak"]["days"] == 5 and s["streak"]["freezes"] == 0
    assert s["week"][-2]["status"] == "frozen"
    assert game.game_state(conn, DAY + timedelta(days=7))["streak"]["days"] == 0


def test_paused_and_exam_days_hold_the_streak(conn):
    study(conn, DAY)
    set_setting(conn, "paused_dates", [(DAY + timedelta(days=1)).isoformat()])
    conn.execute(
        "INSERT INTO exam_sessions(id, unit_id, label, part, date, start_time, end_time) VALUES('x','unit4','U4','A',?,'09:00','12:00')",
        ((DAY + timedelta(days=2)).isoformat(),),
    )
    s = game.game_state(conn, DAY + timedelta(days=3))
    assert s["streak"]["days"] == 1
    assert [d["status"] for d in s["week"]][-4:] == ["done", "paused", "exam", "today"]


def test_coming_back_after_a_lost_streak_is_rewarded(conn):
    study(conn, DAY)
    study(conn, DAY + timedelta(days=4))
    r = game.latest_reward(conn, DAY + timedelta(days=4))
    assert any(e["label"] == "Welcome back" and e["xp"] == 15 for e in r["events"])
    assert r["game"]["streak"]["days"] == 1


def test_all_quests_open_one_chest(conn):
    day = DAY if DAY.toordinal() % 2 == 0 else DAY + timedelta(days=1)
    quests = {q["id"]: q for q in game.game_state(conn, day)["quests"]}
    tool = {"flowchart": "flowchart", "testplan": "testplan", "python": "python", "unit3": "u3"}[quests["lab"]["route"].split("tab=")[1]]
    log(conn, day, "flashcard", *(f"card {i} · good" for i in range(8)))
    log(conn, day, "trap", *(f"t{i} · correct" for i in range(4)))
    assert not game.game_state(conn, day)["chest"]["opened"]
    log(conn, day, f"attempt:{tool}", "x · 6/10")
    r = game.latest_reward(conn, day)
    assert [e["kind"] for e in r["events"]].count("chest") == 1
    assert r["game"]["chest"]["xp"] in game.CHEST_AMOUNTS
    log(conn, day, f"attempt:{tool}", "x · 8/10")
    assert "chest" not in [e["kind"] for e in game.latest_reward(conn, day)["events"]]


def test_lab_quest_follows_the_exam_calendar_and_code_run_switch(conn, monkeypatch):
    conn.execute(
        "INSERT INTO exam_sessions(id, unit_id, label, part, date, start_time, end_time) VALUES('x','unit4','U4','A',?,'09:00','12:00')",
        ((DAY - timedelta(days=1)).isoformat(),),
    )
    for i in range(4):
        assert game.game_state(conn, DAY + timedelta(days=i))["quests"][1]["route"].endswith("tab=unit3")
    conn.execute("DELETE FROM exam_sessions")
    monkeypatch.setattr(game.config, "CODE_RUN_ENABLED", False)
    for i in range(4):
        assert "python" not in game.game_state(conn, DAY + timedelta(days=i))["quests"][1]["route"]


def test_levels_and_badges_are_announced_once(conn):
    log(conn, DAY, "attempt:flowchart", "solar · 10/10")
    kinds = [(e["kind"], e["label"]) for e in game.latest_reward(conn, DAY)["events"]]
    assert ("badge", "Badge: Full marks") in kinds
    log(conn, DAY, "lesson_completed", "Module")
    r = game.latest_reward(conn, DAY)
    assert "badge" not in [e["kind"] for e in r["events"]]
    assert ("level", "Level 2 · Foothills") in [(e["kind"], e["label"]) for e in r["events"]]
    assert r["xp"] == sum(e["xp"] for e in r["events"])


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute).astimezone()


def block(conn, start: datetime, mode: str, minutes: int, *, xp: bool = True, stopped: datetime | None = None) -> None:
    conn.execute("INSERT INTO focus_blocks(mode, minutes, started_at, stopped_at) VALUES(?,?,?,?)",
                 (mode, minutes, start.isoformat(), stopped and stopped.isoformat()))
    if xp:
        for i in range(2):
            conn.execute("INSERT INTO activity_log(kind, detail, created_at) VALUES('flashcard',?,?)",
                         (f"{start.isoformat()} {i} · good", (start + timedelta(minutes=1)).isoformat()))


def test_spaced_bursts_climb_the_ladder_and_rushed_ones_do_not(conn):
    paid = []
    for start in (at(DAY, 9), at(DAY, 11), at(DAY, 11, 20), at(DAY, 14)):
        block(conn, start, "burst", 15)
        paid.append(next(e["coins"] for e in game.block_reward(conn, start + timedelta(minutes=16))["events"] if e["kind"] == "block"))
    assert paid == [15, 20, game.BURST_TOO_SOON, 40]


def test_deep_blocks_chain_only_when_the_break_is_taken(conn):
    block(conn, at(DAY, 9), "deep", 25)
    s = game.game_state(conn, at(DAY, 9, 27))["session"]
    assert s["break"]["minutes"] == 5 and s["break"]["multiplier"] == 1.25
    assert s["offers"]["deep-25"] == 25  # skipping the break starts the chain again
    assert game.game_state(conn, at(DAY, 9, 31))["session"]["offers"]["deep-25"] == 31
    assert game.game_state(conn, at(DAY, 9, 50))["session"]["offers"]["deep-25"] == 25  # stayed away too long


def test_empty_or_abandoned_blocks_pay_nothing(conn):
    block(conn, at(DAY, 9), "burst", 15, xp=False)
    assert game.block_reward(conn, at(DAY, 9, 20))["coins"] == 0
    block(conn, at(DAY, 11), "burst", 15, stopped=at(DAY, 11, 10))
    r = game.block_reward(conn, at(DAY, 11, 30))
    assert r["coins"] == 0 and not r["game"]["session"]["last"]["done"]


def test_a_running_block_reports_progress_and_shuts_the_arcade(conn):
    block(conn, at(DAY, 9), "deep", 50)
    s = game.game_state(conn, at(DAY, 9, 10))
    assert s["session"]["block"]["xp"] == 10 and s["wallet"]["closed"] == "focus"


def test_bets_settle_on_study_and_refund_at_midnight(conn):
    def bet(kind, when):
        conn.execute("INSERT INTO coin_log(kind, amount, detail, created_at) VALUES('bet',-50,?,?)", (kind, when.isoformat()))

    bet("traps", at(DAY, 9))
    assert game.game_state(conn, at(DAY, 9, 1))["wallet"]["coins"] == 0
    log(conn, DAY, "trap", "a · correct", "b · correct")
    assert game.game_state(conn, DAY)["wallet"]["bet"]["progress"] == 2
    log(conn, DAY, "trap", "c · correct")
    assert next(e for e in game.latest_reward(conn, DAY)["events"] if e["kind"] == "bet_won")["coins"] == 100

    tomorrow = DAY + timedelta(days=1)
    before = game.game_state(conn, at(tomorrow, 8))["wallet"]["coins"]
    bet("check", at(tomorrow, 9))
    assert game.game_state(conn, at(tomorrow, 10))["wallet"]["coins"] == before - 50
    s = game.game_state(conn, tomorrow + timedelta(days=1))["wallet"]
    assert s["coins"] == before and s["bet"] is None


def test_boost_doubles_coins_but_never_xp(conn):
    log(conn, DAY, "attempt:u3", "x · 5/10")
    plain = game.latest_reward(conn, DAY)
    conn.execute("INSERT INTO coin_log(kind, amount, detail, created_at) VALUES('buy',-40,'boost',?)", (at(DAY, 11, 50).isoformat(),))
    boosted = game.latest_reward(conn, DAY)
    assert boosted["xp"] == plain["xp"]
    assert boosted["events"][0]["coins"] == plain["events"][0]["coins"] * 2


def test_lucky_drops_are_random_looking_but_replay_the_same():
    since = longest = hits = 0
    for i in range(20_000):
        drop = game.drop_for(i, "card · good", since)
        assert drop == game.drop_for(i, "card · good", since)
        since, hits = (0, hits + 1) if drop else (since + 1, hits)
        longest = max(longest, since)
    assert longest < game.DROP_PITY and 0.12 < hits / 20_000 < 0.18


def test_house_edge_shrinks_with_luck_but_never_favours_the_player():
    assert arcade.fair_share(0) == 0.75 and 0.97 < arcade.fair_share(100) < 1
    assert 0.99 < sum(c * p for _, c, p in arcade.REELS) <= 1
    for luck in (0, 50, 100):
        share = arcade.fair_share(luck)
        for stake in range(arcade.MIN_STAKE, 400):
            for step in range(1, arcade.CLIMB_STEPS + 1):
                assert arcade.climb_payout(stake, step, share) * arcade.CLIMB_CHANCE**step / stake < 1.02
    for _ in range(2000):
        faces, pays = arcade.draw_reels(1)
        assert pays == {3: 0, 2: 1, 1: pays}[len(set(faces))] and (len(set(faces)) > 1 or pays > 1)


def test_study_heats_the_machines_and_playing_cools_them(conn):
    log(conn, DAY, "attempt:u3", "x · 5/10")
    hot = game.game_state(conn, DAY)["wallet"]["luck"]
    assert hot > game.START_LUCK
    conn.execute("INSERT INTO coin_log(kind, amount, detail, created_at) VALUES('spin',-10,'',?)", (at(DAY, 13).isoformat(),))
    w = game.game_state(conn, DAY)["wallet"]
    assert w["luck"] == hot - game.LUCK_PER_PLAY and w["arcade_net"] == -10


def test_bedtime():
    night = lambda h, m=0, bed="23:00": game.night_closed(bed, at(DAY, h, m))  # noqa: E731
    assert night(23, 30) and night(2) and not night(6) and not night(22, 59) and not night(2, bed="")


def test_arcade_gambles_only_what_you_have(client):
    client.patch("/api/arcade/prefs", json={"bedtime": ""})
    w = client.get("/api/game").json()["wallet"]
    assert client.post("/api/arcade/spin", json={"stake": w["coins"] + 1}).status_code == 409
    for bad in (0, -50, 5, True, "50", 12.5):
        assert client.post("/api/arcade/spin", json={"stake": bad}).status_code == 400
    r = client.post("/api/arcade/spin", json={"stake": 10}).json()
    assert r["game"]["wallet"]["coins"] == w["coins"] - 10 + r["won"] and r["game"]["wallet"]["plays"] == w["plays"] - 1
    assert client.post("/api/arcade/climb/cash").status_code == 409
    assert client.post("/api/arcade/climb/start", json={"stake": 10}).json()["game"]["wallet"]["climb"]["step"] == 0
    step = client.post("/api/arcade/climb/step").json()
    assert bool(step["game"]["wallet"]["climb"]) == step["safe"]
    assert client.post("/api/arcade/bet", json={"type": "check", "stake": 251}).status_code == 400
    # A focus block closes the arcade until it ends.
    assert client.post("/api/session/start", json={"mode": "burst", "minutes": 15}).status_code == 200
    assert client.post("/api/session/start", json={"mode": "burst", "minutes": 15}).status_code == 409
    assert client.post("/api/arcade/spin", json={"stake": 10}).status_code == 409
    assert client.post("/api/session/stop").json()["game"]["session"]["block"] is None


def test_actions_return_their_reward(client):
    before = client.get("/api/game").json()["xp"]
    r = client.post("/api/practice/u3/check", json={"task_id": "u3-email", "fields": {}}).json()["reward"]
    assert r["game"]["xp"] == before + r["xp"]
    assert client.get("/api/dashboard").json()["game"]["xp"] == r["game"]["xp"]
    # Saving part of a module isn't a finished module, so it announces nothing.
    r = client.post("/api/lessons/u4-python/progress", json={"cards_done": 1}).json()
    assert r["reward"] is None
