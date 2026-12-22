"""XP, coins, streaks, daily quests, focus blocks and badges.

No score is stored. Every number is a replay of three logs in time order: study (``activity_log``),
coins spent or gambled (``coin_log``) and timed blocks (``focus_blocks``). Points can't drift from
the work behind them, earlier study counts, and rules can change in one place.

XP measures study and nothing else can change it. Coins are the playful layer: chance, bets and
the shop only ever touch coins.

The rules reward what moves marks, and close the obvious shortcuts:

* Flashcards pay the same for every rating, so there is never a reason to rate dishonestly. Only the
  AI's mark on a typed answer can add a bonus.
* Each card, trap and scenario pays once a day; repeating one straight away earns nothing.
* Checks pay for beating your own best score, not for pressing the button.
* Ticking a plan task or chatting to the Tutor pays nothing. The study itself already does.
* Paused days and exam days never break a streak.
* A timed block pays only if real work was saved during it.
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
import zlib
from collections import Counter
from datetime import date, datetime, time, timedelta
from typing import Any

from . import config
from .db import get_setting
from .planner import exam_sessions

STREAK_XP = 20
GOAL_XP = 60
MAX_FREEZES = 2
FREEZE_EVERY = 5
RUN_BONUS_EVERY = 5
PASS_SCORE = 6.0
CHEST_AMOUNTS = (20, 25, 25, 30, 30, 40, 50, 100)

START_COINS = 50
# Coins for each kind of event. Study itself pays by XP; see _award.
COINS = {"run": 6, "quest": 10, "chest": 25, "goal": 15, "level": 40, "badge": 40}
STUDY_KINDS = {"base", "bonus", "best", "run"}
# Lucky drops: about one paid action in seven, never more than twelve apart. New cards, first-time
# traps and lab checks drop twice as often, so chance pulls towards the content that needs work.
DROP_CHANCE = 0.12
HARD_DROP_CHANCE = 0.24
DROP_PITY = 12
DROPS = (("legendary", 0.02, 120), ("epic", 0.11, 40), ("rare", 0.27, 15), ("common", 0.60, 5))

# coin_log kinds that start a chance game. "<kind>_win" and "<kind>_double" belong to the same round.
CHANCE_GAMES = ("spin", "climb", "roulette", "blackjack", "plinko", "mines", "crash")
# Plays gate those games, so gambling runs out and only study refills it.
START_PLAYS = 5
MAX_PLAYS = 10
XP_PER_PLAY = 10
PLAYS_PER_BLOCK = 3
# Luck (0-100) sets how well chance games pay. Study heats it up; playing cools it down.
START_LUCK = 40
MAX_LUCK = 100
LUCK_PER_PLAY = 12

BLOCK_MIN_XP = 10
BURST_MINUTES = (15, 20)
BURST_GAP = timedelta(minutes=45)
BURST_LADDER = (15, 20, 30, 40)  # coins per 15 minutes, rising with each spaced burst in a day
BURST_TOO_SOON = 8
DEEP_BLOCKS = {25: (25, 5), 50: (50, 10)}  # minutes: (coins, break minutes)
DEEP_CHAIN = (1, 1.25, 1.5, 2)
LONG_BREAK = 20
RESUME_WINDOW = timedelta(minutes=15)
MAX_FOCUS_MINUTES = 300

# Bets are on your own work. Each kind once a day; unsettled ones are refunded at midnight.
BETS = {
    "traps": {"title": "Get your next 3 traps right", "pays": 2.0, "target": 3, "route": "/practice?tab=traps"},
    "check": {"title": "Score 8+ on a check you haven’t passed 8 on", "pays": 2.5, "target": 1, "route": "/practice"},
    "block": {"title": "Earn 30 XP in your next focus block", "pays": 1.5, "target": 30, "route": "/"},
}
BOOST_TIME = timedelta(minutes=20)

LEVEL_TITLES = (
    "Trailhead", "Foothills", "Treeline", "Ridge", "Base Camp",
    "Glacier", "High Camp", "North Face", "Final Ridge", "Summit",
)
TOOLS = {
    "flowchart": ("unit4", "a flowchart", "/practice?tab=flowchart"),
    "testplan": ("unit4", "a test plan", "/practice?tab=testplan"),
    "python": ("unit4", "a Python challenge", "/practice?tab=python"),
    "u3": ("unit3", "a Unit 3 task", "/practice?tab=unit3"),
    "pseudocode": ("unit4", "a pseudocode answer", "/practice?tab=writing&task=pseudocode"),
    "testing": ("unit4", "a testing log", "/practice?tab=writing&task=testing"),
    "evaluation": ("unit4", "an evaluation", "/practice?tab=writing&task=evaluation"),
    "costing": ("unit3", "a costing drill", "/practice?tab=costing"),
}
EARNING_KINDS = ("flashcard", "trap", "lesson_completed", "review_mistake")
STRONG_ANSWER = 8
_CARD = re.compile(r"^(.*) · (?:again|hard|good|easy)(?: · AI (\d+)/10)?$")
_SCORE = re.compile(r"^(.*) · (\d+(?:\.\d+)?)/10$")


def whole(coins: float) -> int:
    """Halves round up, matching Math.round in the interface (Python rounds them to even)."""
    return int(coins + 0.5)


def level_floor(level: int) -> int:
    """Total XP at which a level starts: 0, 100, 300, 600, 1000…"""
    return 50 * level * (level - 1)


def level_for(xp: int) -> int:
    level = 1
    while xp >= level_floor(level + 1):
        level += 1
    return level


def level_title(level: int) -> str:
    return LEVEL_TITLES[min(level, len(LEVEL_TITLES)) - 1]


def drop_for(row_id: int, detail: str, since_last: int, chance_of: float = DROP_CHANCE) -> tuple[str, int] | None:
    """Unpredictable to the player, yet fixed by the log row so a replay always agrees."""
    digest = hashlib.sha256(f"atlas:{row_id}:{detail}".encode()).digest()
    chance, pick = (int.from_bytes(digest[i:i + 4], "big") / 2**32 for i in (0, 4))
    if chance >= chance_of and since_last + 1 < DROP_PITY:
        return None
    for rarity, share, coins in DROPS:
        if pick < share:
            return rarity, coins
        pick -= share
    return DROPS[-1][0], DROPS[-1][2]


def chest_amount(day: date) -> int:
    """A surprise that is still the same however often the log is replayed."""
    return CHEST_AMOUNTS[zlib.crc32(day.isoformat().encode()) % len(CHEST_AMOUNTS)]


class _Replay:
    def __init__(self, first: date, paused: set[str], exam_days: dict[str, list[str]], tools: list[str]):
        self.paused, self.exam_days, self.tools = paused, exam_days, tools
        self.exam_dates = {d for days in exam_days.values() for d in days}
        self.xp = 0
        self.streak = self.best_streak = self.freezes = self.chests = 0
        self.lapsed = False
        self.history: dict[str, str] = {}
        self.totals: Counter[str] = Counter()
        self.passes: Counter[str] = Counter()
        self.first_score: dict[str, float] = {}
        self.best_score: dict[str, float] = {}
        self.mastered: set[str] = set()
        self.fixed: set[str] = set()
        self.earned_badges: set[str] = set()
        self.events: list[dict[str, Any]] = []
        self.at: datetime | None = None
        self.coins, self.plays, self.play_xp = START_COINS, START_PLAYS, 0
        self.luck = START_LUCK
        self.seen_cards: set[str] = set()
        self.since_drop = self.gambling_net = 0
        self.boost_until: datetime | None = None
        self.owned: set[str] = set()
        self.bet: dict[str, Any] | None = None
        self.study_events: list[dict[str, Any]] = []
        self.block_events: list[dict[str, Any]] = []
        self.block: dict[str, Any] | None = None
        self.last_block: dict[str, Any] | None = None
        self._open(first)

    # -- days ---------------------------------------------------------------

    def _open(self, day: date) -> None:
        self.day = day
        self.day_xp = 0
        self.safe = self.goal = self.chest = False
        self.paid: set[str] = set()
        self.run = 0
        self.counts: Counter[str] = Counter()
        self.quests = self._pick_quests(day)
        self.quests_done: set[str] = set()
        self.bursts = self.blocks = self.focus_minutes = 0
        self.bets_used: set[str] = set()
        if self.bet:
            self.coins += self.bet["stake"]
            self.bet = None

    def rest_kind(self, day: date) -> str | None:
        iso = day.isoformat()
        return "exam" if iso in self.exam_dates else "paused" if iso in self.paused else None

    def _close(self) -> None:
        iso = self.day.isoformat()
        if self.safe:
            self.history[iso] = "done"
        elif rest := self.rest_kind(self.day):
            self.history[iso] = rest
        elif self.streak and self.freezes:
            self.freezes -= 1
            self.history[iso] = "frozen"
        else:
            self.history[iso] = "missed"
            self.lapsed = self.lapsed or self.streak > 0
            self.streak = 0

    def advance(self, day: date) -> None:
        while self.day < day:
            self._close()
            self._open(self.day + timedelta(days=1))

    def _pick_quests(self, day: date) -> list[dict[str, Any]]:
        turn = day.toordinal()
        # Once a unit's last exam has passed, stop asking for its labs (unless both are over).
        iso = day.isoformat()
        over = {u for u, days in self.exam_days.items() if days and max(days) < iso}
        pool = [t for t in self.tools if TOOLS[t][0] not in over] or self.tools
        # The lab you have passed least often; ties rotate daily.
        tool = min(pool, key=lambda t: (self.passes[t], (pool.index(t) + turn) % len(pool)))
        if turn % 2:
            recall = ("trap", 5, "Get 5 examiner traps right", "/practice?tab=traps")
            stretch = ("improved", 1, "Beat one of your earlier check scores", "/practice")
        else:
            recall = ("flashcard", 8, "Answer 8 flashcards", "/practice?tab=flashcards")
            stretch = ("best_run", 4, "Get 4 traps right in a row", "/practice?tab=traps")
        lab = (f"pass:{tool}", 1, f"Score 6+ on {TOOLS[tool][1]}", TOOLS[tool][2])
        return [
            {"id": slot, "metric": metric, "target": target, "title": title, "route": route}
            for slot, (metric, target, title, route) in (("recall", recall), ("lab", lab), ("stretch", stretch))
        ]

    # -- points ---------------------------------------------------------------

    def _award(self, kind: str, label: str, xp: int = 0, coins: int | None = None, **extra: Any) -> None:
        if coins is None:
            coins = COINS.get(kind) or (max(1, round(xp * 0.4)) if xp else 0)
        if kind in STUDY_KINDS and self.boosted():
            coins *= 2
        self.xp += xp
        self.day_xp += xp
        self.coins += coins
        self.play_xp += xp
        self.luck = min(MAX_LUCK, self.luck + xp)
        while self.play_xp >= XP_PER_PLAY:
            self.play_xp -= XP_PER_PLAY
            self.plays = min(MAX_PLAYS, self.plays + 1)
        self.events.append({"kind": kind, "label": label, "xp": xp, "coins": coins, **extra})

    def boosted(self) -> bool:
        return bool(self.boost_until and self.at and self.at < self.boost_until)

    def _pay_once_today(self, key: str) -> bool:
        if key in self.paid:
            return False
        self.paid.add(key)
        return True

    def record(self, kind: str, detail: str, row_id: int = 0) -> None:
        """Apply one logged action. ``events`` then holds exactly what it earned."""
        self.events = []
        level = level_for(self.xp)
        hard = kind.startswith("attempt:")
        if kind == "flashcard":
            m = _CARD.match(detail)
            card, mark = (m.group(1), int(m.group(2) or 0)) if m else (detail, 0)
            hard = card not in self.seen_cards
            self.seen_cards.add(card)
            if self._pay_once_today(f"card:{card}"):
                self.counts["flashcard"] += 1
                self.totals["flashcard"] += 1
                self._award("base", "Card recalled", 5)
                if mark >= STRONG_ANSWER:
                    self._award("bonus", "Strong answer", 3)
        elif kind == "trap":
            self._trap(*detail.rpartition(" · ")[::2])
        elif kind == "lesson_completed":
            self.totals["lesson"] += 1
            self._award("base", "Module finished", 40)
        elif kind == "review_mistake":
            mistake, _, status = detail.rpartition(" → ")
            if status == "fixed" and mistake not in self.fixed:
                self.fixed.add(mistake)
                self._award("base", "Mistake fixed", 10)
        elif kind.startswith("attempt:") and (m := _SCORE.match(detail)):
            self._check(kind.partition(":")[2], m.group(1), float(m.group(2)))
        if any(e["kind"] == "base" for e in self.events):
            hard = hard or any(e["label"] == "First time right" for e in self.events)
            if drop := drop_for(row_id, detail, self.since_drop, HARD_DROP_CHANCE if hard else DROP_CHANCE):
                self.since_drop = 0
                self._award("drop", f"{drop[0].capitalize()} find", coins=drop[1], rarity=drop[0])
            else:
                self.since_drop += 1
        self._settle()
        if level_for(self.xp) > level:
            now = level_for(self.xp)
            self._award("level", f"Level {now} · {level_title(now)}")
        self._announce_badges()

    def _trap(self, trap: str, result: str) -> None:
        if result != "correct":
            self.run = 0
            if self.bet and self.bet["type"] == "traps":
                self._settle_bet(False)
            if self._pay_once_today(f"trap-miss:{trap}"):
                self._award("base", "Trap spotted for next time", 2)
            return
        if not self._pay_once_today(f"trap:{trap}"):
            return
        self._award("base", "Trap avoided", 8)
        if trap not in self.mastered:
            self.mastered.add(trap)
            self._award("bonus", "First time right", 4)
        self.counts["trap"] += 1
        self.run += 1
        self.counts["best_run"] = max(self.counts["best_run"], self.run)
        self.totals["best_run"] = max(self.totals["best_run"], self.run)
        if self.run % RUN_BONUS_EVERY == 0:
            self._award("run", f"{self.run} in a row", 10)
        if self.bet and self.bet["type"] == "traps":
            self.bet["progress"] += 1
            if self.bet["progress"] >= BETS["traps"]["target"]:
                self._settle_bet(True)

    def _check(self, tool: str, scenario: str, score: float) -> None:
        key = f"{tool}:{scenario}"
        previous = self.best_score.get(key)
        self.first_score.setdefault(key, score)
        self.best_score[key] = max(score, previous or 0)
        # Blank or near-blank submissions aren't practice.
        if score >= 3 and self._pay_once_today(f"check:{key}"):
            self._award("base", "Work checked", 10)
        if tool == "mock" and previous is None:
            self._award("bonus", "Whole mock finished", 150)
        gain = round(score - (previous or 0), 1)
        if gain > 0:
            label = "First score" if previous is None else f"New best, up {gain:g}"
            self._award("base" if previous is None else "best", label, round(gain * 4))
            if previous is not None:
                self.counts["improved"] += 1
        if score >= PASS_SCORE:
            self.counts[f"pass:{tool}"] += 1
            self.passes[tool] += 1
        if self.bet and self.bet["type"] == "check" and score >= 3 and (previous or 0) < 8:
            self._settle_bet(score >= 8)

    # -- coins, bets and focus blocks -----------------------------------------

    def _settle_bet(self, won: bool) -> None:
        bet, self.bet = self.bet, None
        assert bet
        if won:
            self._award("bet_won", "You backed yourself and won", coins=whole(bet["stake"] * BETS[bet["type"]]["pays"]))
        else:
            self._award("bet_lost", f"Bet lost: {bet['stake']} coins", coins=0)

    def spend(self, kind: str, amount: int, detail: str) -> None:
        """Apply one coin_log row: a purchase, a stake or a payout."""
        self.coins = max(0, self.coins + amount)
        if kind.split("_")[0] in CHANCE_GAMES:
            self.gambling_net += amount
        if kind in CHANCE_GAMES:
            self.plays = max(0, self.plays - 1)
            self.luck = max(0, self.luck - LUCK_PER_PLAY)
        elif kind == "bet":
            self.bet = {"type": detail, "stake": -amount, "progress": 0}
            self.bets_used.add(detail)
        elif kind == "buy" and detail == "freeze":
            self.freezes = min(MAX_FREEZES, self.freezes + 1)
        elif kind == "buy" and detail == "boost":
            self.boost_until = self.at + BOOST_TIME if self.at else None
        elif kind == "buy":
            self.owned.add(detail)

    def break_minutes(self) -> int:
        """Break owed after the last finished deep block (longer after every fourth)."""
        b = self.last_block
        if not b or b["mode"] != "deep" or not b["done"]:
            return 0
        return LONG_BREAK if (b["chain"] + 1) % 4 == 0 else DEEP_BLOCKS[b["minutes"]][1]

    def next_chain(self, at: datetime) -> int:
        """Position in a run of deep blocks. Skipping the break, or overstaying it, starts again."""
        b, rest = self.last_block, timedelta(minutes=self.break_minutes())
        if not rest or not b or not b["paid"]:
            return 0
        gap = at - b["ended_at"]
        return b["chain"] + 1 if rest * 0.8 <= gap <= rest + RESUME_WINDOW else 0

    def block_coins(self, mode: str, minutes: int, at: datetime) -> int:
        if self.focus_minutes + minutes > MAX_FOCUS_MINUTES:
            return 0
        if mode == "deep":
            return round(DEEP_BLOCKS[minutes][0] * DEEP_CHAIN[min(self.next_chain(at), len(DEEP_CHAIN) - 1)])
        spaced = not self.last_block or at - self.last_block["ended_at"] >= BURST_GAP
        rate = BURST_LADDER[min(self.bursts, len(BURST_LADDER) - 1)] if spaced else BURST_TOO_SOON
        return round(rate * minutes / 15)

    def start_block(self, block_id: int, mode: str, minutes: int, at: datetime) -> None:
        self.block = {
            "id": block_id, "mode": mode, "minutes": minutes, "started_at": at,
            "chain": self.next_chain(at) if mode == "deep" else 0,
            "coins": self.block_coins(mode, minutes, at), "xp0": self.xp,
        }

    def end_block(self, at: datetime, done: bool) -> None:
        b, self.block, self.events = self.block, None, []
        if not b:
            return
        earned = self.xp - b["xp0"]
        paid = done and earned >= BLOCK_MIN_XP
        if paid:
            self.blocks += 1
            self.bursts += b["mode"] == "burst"
            self.focus_minutes += b["minutes"]
            self.totals["block"] += 1
            self.plays = min(MAX_PLAYS, self.plays + PLAYS_PER_BLOCK)
            self._award("block", f"{b['minutes']} minute {'burst' if b['mode'] == 'burst' else 'block'} complete", coins=b["coins"])
        if self.bet and self.bet["type"] == "block":
            self._settle_bet(done and earned >= BETS["block"]["target"])
        self.last_block = {**b, "ended_at": at, "done": done, "paid": paid, "earned": earned}
        self._announce_badges()

    def _announce_badges(self) -> None:
        for badge in self.badges():
            if badge["earned"] and badge["id"] not in self.earned_badges:
                self.earned_badges.add(badge["id"])
                self._award("badge", f"Badge: {badge['title']}")

    def _settle(self) -> None:
        for q in self.quests:
            if q["id"] not in self.quests_done and self.counts[q["metric"]] >= q["target"]:
                self.quests_done.add(q["id"])
                self._award("quest", f"Quest done: {q['title']}", 15)
        if len(self.quests_done) == len(self.quests) and not self.chest:
            self.chest = True
            self.chests += 1
            self._award("chest", "Daily chest opened", chest_amount(self.day))
        if self.day_xp >= STREAK_XP and not self.safe:
            self.safe = True
            self.streak += 1
            self.best_streak = max(self.best_streak, self.streak)
            self._award("streak", f"{self.streak} day streak", coins=5 + 3 * min(self.streak, 10))
            if self.lapsed:
                self.lapsed = False
                self._award("bonus", "Welcome back", 15)
            if self.streak % FREEZE_EVERY == 0 and self.freezes < MAX_FREEZES:
                self.freezes += 1
                self._award("freeze", "Streak freeze earned")
        if self.day_xp >= GOAL_XP and not self.goal:
            self.goal = True
            self._award("goal", "Daily goal reached", 10)

    def badges(self) -> list[dict[str, Any]]:
        climb = max((self.best_score[k] - self.first_score[k] for k in self.best_score), default=0)
        rows = (
            ("streak-3", "Warmed up", "Keep a 3 day streak", self.best_streak, 3),
            ("streak-7", "Full week", "Keep a 7 day streak", self.best_streak, 7),
            ("streak-14", "Fortnight", "Keep a 14 day streak", self.best_streak, 14),
            ("cards-25", "Good memory", "Answer 25 flashcards", self.totals["flashcard"], 25),
            ("cards-150", "Total recall", "Answer 150 flashcards", self.totals["flashcard"], 150),
            ("run-10", "Untrappable", "Get 10 traps right in a row", self.totals["best_run"], 10),
            ("traps-12", "Examiner’s friend", "Get 12 different traps right", len(self.mastered), 12),
            ("perfect", "Full marks", "Score 10/10 on any check", max(self.best_score.values(), default=0), 10),
            ("climb", "The climb", "Raise one check score by 4 marks", climb, 4),
            ("all-round", "All-rounder", "Score 6+ in every lab", sum(self.passes[t] > 0 for t in self.tools), len(self.tools)),
            ("modules-6", "Well read", "Finish 6 modules", self.totals["lesson"], 6),
            ("fixer", "Fixer", "Fix 5 past mistakes", len(self.fixed), 5),
            ("chests-5", "Treasure hunter", "Open 5 daily chests", self.chests, 5),
            ("blocks-10", "In the zone", "Finish 10 focus blocks", self.totals["block"], 10),
            ("level-10", "Summit", "Reach level 10", level_for(self.xp), 10),
        )
        return [
            {"id": i, "title": title, "how": how, "value": round(min(value, target), 1), "target": target, "earned": value >= target}
            for i, title, how, value, target in rows
        ]

    def state(self) -> dict[str, Any]:
        level = level_for(self.xp)
        week = []
        for back in range(6, -1, -1):
            d = self.day - timedelta(days=back)
            status = self.history.get(d.isoformat(), "none") if back else "done" if self.safe else self.rest_kind(d) or "today"
            week.append({"date": d.isoformat(), "status": status})
        return {
            "date": self.day.isoformat(),
            "xp": self.xp, "today_xp": self.day_xp, "goal_xp": GOAL_XP, "streak_xp": STREAK_XP,
            "goal_done": self.goal,
            "level": {"number": level, "title": level_title(level), "floor": level_floor(level), "next": level_floor(level + 1)},
            "streak": {
                "days": self.streak, "best": self.best_streak, "safe_today": self.safe,
                "freezes": self.freezes, "max_freezes": MAX_FREEZES, "rest_today": self.rest_kind(self.day),
            },
            "week": week,
            "run": self.run,
            "quests": [
                {"id": q["id"], "title": q["title"], "route": q["route"], "target": q["target"],
                 "value": min(self.counts[q["metric"]], q["target"]), "done": q["id"] in self.quests_done}
                for q in self.quests
            ],
            "chest": {"opened": self.chest, "xp": chest_amount(self.day) if self.chest else None},
            "badges": self.badges(),
        }


def _moment(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone()


def _now(when: date | None) -> datetime:
    """Accepts a moment, or a day (meaning the end of it), so tests can stand anywhere in time."""
    if when is None:
        return datetime.now().astimezone()
    return when.astimezone() if isinstance(when, datetime) else datetime.combine(when, time(23, 59, 59)).astimezone()


def replay(conn: sqlite3.Connection, when: date | None = None) -> _Replay:
    now = _now(when)
    # (moment, order within the same second, what happened)
    log: list[tuple[datetime, int, str, tuple[Any, ...]]] = []
    for r in conn.execute("SELECT id, kind, detail, created_at FROM activity_log ORDER BY id"):
        if r["kind"] in EARNING_KINDS or r["kind"].startswith("attempt:"):
            # A clock that was once set ahead can't push the game into the future.
            log.append((min(_moment(r["created_at"]), now), 1, "record", (r["kind"], r["detail"], r["id"])))
    for r in conn.execute("SELECT kind, amount, detail, created_at FROM coin_log ORDER BY id"):
        log.append((min(_moment(r["created_at"]), now), 2, "spend", (r["kind"], r["amount"], r["detail"])))
    for r in conn.execute("SELECT * FROM focus_blocks ORDER BY id"):
        start = min(_moment(r["started_at"]), now)
        end = start + timedelta(minutes=r["minutes"])
        done = not r["stopped_at"]
        if not done:
            end = min(end, _moment(r["stopped_at"]))
        log.append((start, 0, "start_block", (r["id"], r["mode"], r["minutes"], start)))
        if end <= now:
            log.append((end, 3, "end_block", (end, done)))
    log.sort(key=lambda e: e[:2])

    exam_days: dict[str, list[str]] = {"unit3": [], "unit4": []}
    for s in exam_sessions(conn):
        exam_days[s["unit_id"]].append(s["date"])
    tools = [t for t in TOOLS if t != "python" or config.CODE_RUN_ENABLED]
    first = log[0][0].date() if log else now.date()
    game = _Replay(first, set(get_setting(conn, "paused_dates", []) or []), exam_days, tools)
    for at, _, action, args in log:
        game.advance(at.date())
        game.at = at
        getattr(game, action)(*args)
        if action == "record":
            game.study_events = game.events
        elif action == "end_block":
            game.block_events = game.events
    game.advance(now.date())
    game.at = now
    return game


def night_closed(bedtime: str, now: datetime) -> bool:
    """Chance games shut from bedtime until 6am. An empty bedtime switches this off."""
    if not bedtime:
        return False
    clock = now.strftime("%H:%M")
    return clock < "06:00" or (clock >= bedtime if bedtime >= "06:00" else False)


def _session(game: _Replay) -> dict[str, Any]:
    now, last = game.at, game.last_block
    assert now
    rest = timedelta(minutes=game.break_minutes())
    block = None
    if b := game.block:
        block = {
            "id": b["id"], "mode": b["mode"], "minutes": b["minutes"], "coins": b["coins"], "chain": b["chain"],
            "started_at": b["started_at"].isoformat(), "ends_at": (b["started_at"] + timedelta(minutes=b["minutes"])).isoformat(),
            "xp": game.xp - b["xp0"], "min_xp": BLOCK_MIN_XP,
        }
    pause = None
    if not block and last and rest and now <= last["ended_at"] + rest + RESUME_WINDOW:
        back = last["ended_at"] + rest
        nxt = min(last["chain"] + 1, len(DEEP_CHAIN) - 1) if last["paid"] else 0
        pause = {
            "minutes": game.break_minutes(), "ends_at": back.isoformat(), "resume_by": (back + RESUME_WINDOW).isoformat(),
            "block_minutes": last["minutes"], "multiplier": DEEP_CHAIN[nxt],
        }
    spaced_at = last["ended_at"] + BURST_GAP if last else None
    return {
        "now": now.isoformat(), "block": block, "break": pause,
        "last": {"id": last["id"], "done": last["done"], "paid": last["paid"], "xp": last["earned"]} if last else None,
        "today": {"bursts": game.bursts, "blocks": game.blocks, "minutes": game.focus_minutes},
        "ladder": list(BURST_LADDER),
        "spaced_at": spaced_at.isoformat() if spaced_at and spaced_at > now else None,
        "offers": {
            **{f"burst-{m}": game.block_coins("burst", m, now) for m in BURST_MINUTES},
            **{f"deep-{m}": game.block_coins("deep", m, now) for m in DEEP_BLOCKS},
        },
    }


def _state(conn: sqlite3.Connection, game: _Replay) -> dict[str, Any]:
    now = game.at
    assert now
    bedtime = get_setting(conn, "arcade_bedtime", "23:00")
    bet = game.bet and {**game.bet, "title": BETS[game.bet["type"]]["title"], "target": BETS[game.bet["type"]]["target"],
                        "route": BETS[game.bet["type"]]["route"], "pays": whole(game.bet["stake"] * BETS[game.bet["type"]]["pays"])}
    if bet and bet["type"] == "block" and game.block:
        bet["progress"] = min(bet["target"], game.xp - game.block["xp0"])
    return {
        **game.state(),
        "wallet": {
            "coins": game.coins, "plays": game.plays, "max_plays": MAX_PLAYS, "luck": game.luck, "next_play_xp": XP_PER_PLAY - game.play_xp,
            "boost_until": game.boost_until.isoformat() if game.boosted() and game.boost_until else None,
            "owned": sorted(game.owned), "equipped": get_setting(conn, "arcade_equipped", {}) or {},
            "bet": bet, "bets_used": sorted(game.bets_used),
            "climb": get_setting(conn, "arcade_climb", None), "gambling_net": game.gambling_net,
            "closed": "focus" if game.block else "night" if night_closed(bedtime, now) else None,
            "bedtime": bedtime,
        },
        "session": _session(game),
    }


def game_state(conn: sqlite3.Connection, when: date | None = None) -> dict[str, Any]:
    return _state(conn, replay(conn, when))


def _reward(conn: sqlite3.Connection, game: _Replay, events: list[dict[str, Any]]) -> dict[str, Any]:
    return {"xp": sum(e["xp"] for e in events), "coins": sum(e["coins"] for e in events), "events": events, "game": _state(conn, game)}


def latest_reward(conn: sqlite3.Connection, when: date | None = None) -> dict[str, Any]:
    """What the study action just logged in this transaction earned, plus the new state."""
    game = replay(conn, when)
    return _reward(conn, game, game.study_events)


def block_reward(conn: sqlite3.Connection, when: date | None = None) -> dict[str, Any]:
    """What the most recent focus block earned."""
    game = replay(conn, when)
    return _reward(conn, game, game.block_events)
