"""Focus blocks, the reels, the Climb, bets on your own work, and the coin shop."""

from __future__ import annotations

import re
import secrets
import sqlite3
from typing import Any

from fastapi import APIRouter, Body, HTTPException

from ..db import get_db, get_setting, now_iso, set_setting
from ..game import BETS, BURST_MINUTES, DEEP_BLOCKS, MAX_FREEZES, block_reward, game_state, replay, whole

router = APIRouter()

MIN_STAKE = 10
# Chance games return 75% cold and 98% at full luck: never better than even, so all in is safe for
# the economy and studying first is always the better play. Bets on your own
# work favour you, so those are capped or they would double the balance every day.
MAX_BET = 250
CLIMB_STEPS = 10
CLIMB_CHANCE = 0.70
# (symbol, chance, pays) at even odds; average return 100%. fair_share() scales the chances down.
REELS = (("summit", 0.0012, 100), ("gem", 0.0064, 25), ("flame", 0.0275, 8), ("book", 0.09, 3), ("pair", 0.23, 1))
SYMBOLS = ("summit", "gem", "flame", "book", "boot")
SHOP = {
    "freeze": 120, "boost": 40,
    "fx-embers": 250, "fx-snow": 400, "fx-gold": 700,
    "snd-arcade": 250, "snd-bells": 400,
}
CONSUMABLES = {"freeze", "boost"}
DEFAULT_TREATS = [
    {"id": "episode", "name": "One episode of something", "price": 150},
    {"id": "gaming", "name": "45 minutes of gaming", "price": 200},
    {"id": "takeaway", "name": "A takeaway", "price": 900},
]


def fair_share(luck: int) -> float:
    """Average return for a given luck. The interface shows the odds this produces."""
    return 0.75 + 0.23 * luck / 100


def climb_payout(stake: int, step: int, share: float) -> int:
    return whole(stake * share / CLIMB_CHANCE**step)


def _log(conn: sqlite3.Connection, kind: str, amount: int, detail: str = "") -> None:
    conn.execute("INSERT INTO coin_log(kind, amount, detail, created_at) VALUES(?,?,?,?)", (kind, amount, detail, now_iso()))


def _stake(body: dict[str, Any], most: int | None = None) -> int:
    stake = body.get("stake")
    if isinstance(stake, bool) or not isinstance(stake, int) or stake < MIN_STAKE or (most and stake > most):
        raise HTTPException(400, f"Stake at least {MIN_STAKE} coins" + (f" and at most {most}" if most else ""))
    return stake


def draw_reels(share: float) -> tuple[list[str], int]:
    """The result is drawn first and the faces follow it. Losing faces are picked evenly from every
    losing line, never nudged towards a near miss."""
    dice = secrets.SystemRandom()
    roll = dice.random()
    for symbol, chance, pays in REELS:
        if roll < chance * share:
            if symbol != "pair":
                return [symbol] * 3, pays
            same, odd = dice.sample(SYMBOLS, 2)
            faces = [same, same, odd]
            dice.shuffle(faces)
            return faces, pays
        roll -= chance * share
    return dice.sample(SYMBOLS, 3), 0


def _open_table(conn: sqlite3.Connection, spend: int = 0) -> dict[str, Any]:
    """Lock the database, then check the arcade is open and the coins are there."""
    wallet = _afford(conn, spend)
    if wallet["closed"] == "focus":
        raise HTTPException(409, "The arcade opens when this block ends.")
    if wallet["closed"] == "night":
        raise HTTPException(409, "The arcade is closed until 6am. Sleep will do more for your marks.")
    return wallet


def _afford(conn: sqlite3.Connection, spend: int) -> dict[str, Any]:
    conn.execute("BEGIN IMMEDIATE")
    wallet = game_state(conn)["wallet"]
    if wallet["coins"] < spend:
        raise HTTPException(409, f"You need {spend - wallet['coins']} more coins.")
    return wallet


# -- focus blocks ---------------------------------------------------------------

@router.post("/api/session/start")
def start_block(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    mode, minutes = body.get("mode"), body.get("minutes")
    if (mode, minutes) not in [("burst", m) for m in BURST_MINUTES] + [("deep", m) for m in DEEP_BLOCKS]:
        raise HTTPException(400, "Choose a 15 or 20 minute burst, or a 25 or 50 minute block")
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if replay(conn).block:
            raise HTTPException(409, "A block is already running")
        conn.execute("INSERT INTO focus_blocks(mode, minutes, started_at) VALUES(?,?,?)", (mode, minutes, now_iso()))
        return {"game": game_state(conn)}


@router.post("/api/session/stop")
def stop_block() -> dict[str, Any]:
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        block = replay(conn).block
        if block:
            conn.execute("UPDATE focus_blocks SET stopped_at=? WHERE id=?", (now_iso(), block["id"]))
        return {"game": game_state(conn)}


@router.get("/api/session/result")
def block_result() -> dict[str, Any]:
    """The timer reached zero: announce what the block earned."""
    with get_db() as conn:
        return {"reward": block_reward(conn)}


# -- chance games ------------------------------------------------------------------

@router.get("/api/arcade")
def arcade() -> dict[str, Any]:
    with get_db() as conn:
        return {
            "min_stake": MIN_STAKE, "max_bet": MAX_BET, "shop": SHOP, "treats": get_setting(conn, "arcade_treats", DEFAULT_TREATS),
            "climb": {"chance": CLIMB_CHANCE, "steps": CLIMB_STEPS},
            "reels": [{"symbol": s, "chance": c, "pays": p} for s, c, p in REELS],
            "bets": [{"type": k, **v} for k, v in BETS.items()],
            "game": game_state(conn),
        }


def _use_play(wallet: dict[str, Any]) -> None:
    if not wallet["plays"]:
        raise HTTPException(409, f"No plays left. {wallet['next_play_xp']} XP of study earns the next one.")


@router.post("/api/arcade/spin")
def spin(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    stake = _stake(body)
    with get_db() as conn:
        wallet = _open_table(conn, stake)
        _use_play(wallet)
        faces, pays = draw_reels(fair_share(wallet["luck"]))
        _log(conn, "spin", -stake, " ".join(faces))
        if pays:
            _log(conn, "spin_win", stake * pays)
        return {"faces": faces, "pays": pays, "won": stake * pays, "game": game_state(conn)}


@router.post("/api/arcade/climb/start")
def climb_start(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    stake = _stake(body)
    with get_db() as conn:
        wallet = _open_table(conn, stake)
        if wallet["climb"]:
            raise HTTPException(409, "You’re already on the mountain")
        _use_play(wallet)
        _log(conn, "climb", -stake)
        set_setting(conn, "arcade_climb", {"stake": stake, "step": 0, "share": fair_share(wallet["luck"])})
        return {"game": game_state(conn)}


@router.post("/api/arcade/climb/step")
def climb_step() -> dict[str, Any]:
    with get_db() as conn:
        climb = _open_table(conn)["climb"]
        if not climb:
            raise HTTPException(409, "Start a climb first")
        safe = secrets.randbelow(10_000) < CLIMB_CHANCE * 10_000
        step, won = climb["step"] + 1, 0
        if not safe:
            set_setting(conn, "arcade_climb", None)
        elif step == CLIMB_STEPS:
            won = climb_payout(climb["stake"], step, climb["share"])
            _log(conn, "climb_win", won)
            set_setting(conn, "arcade_climb", None)
        else:
            set_setting(conn, "arcade_climb", {**climb, "step": step})
        return {"safe": safe, "step": step, "won": won, "game": game_state(conn)}


@router.post("/api/arcade/climb/cash")
def climb_cash() -> dict[str, Any]:
    """Always allowed, even once the arcade has closed: winnings are never trapped."""
    with get_db() as conn:
        climb = _afford(conn, 0)["climb"]
        if not climb or not climb["step"]:
            raise HTTPException(409, "Nothing to bank yet")
        won = climb_payout(climb["stake"], climb["step"], climb["share"])
        _log(conn, "climb_win", won)
        set_setting(conn, "arcade_climb", None)
        return {"won": won, "game": game_state(conn)}


# -- bets on your own work --------------------------------------------------------

@router.post("/api/arcade/bet")
def place_bet(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    kind, stake = body.get("type"), _stake(body, MAX_BET)
    if kind not in BETS:
        raise HTTPException(400, "Unknown bet")
    with get_db() as conn:
        wallet = _open_table(conn, stake)
        if wallet["bet"]:
            raise HTTPException(409, "Settle your current bet first")
        if kind in wallet["bets_used"]:
            raise HTTPException(409, "You’ve made this bet today. It’s back tomorrow.")
        _log(conn, "bet", -stake, kind)
        return {"game": game_state(conn)}


# -- shop, treats and preferences ---------------------------------------------------

@router.post("/api/arcade/buy")
def buy(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    item = body.get("item")
    if item not in SHOP:
        raise HTTPException(400, "Unknown item")
    with get_db() as conn:
        wallet = _afford(conn, SHOP[item])
        if item in wallet["owned"]:
            raise HTTPException(409, "You already own this")
        if item == "boost" and wallet["boost_until"]:
            raise HTTPException(409, "Double coins is already running")
        if item == "freeze" and replay(conn).freezes >= MAX_FREEZES:
            raise HTTPException(409, f"You can hold {MAX_FREEZES} freezes at most")
        _log(conn, "buy", -SHOP[item], item)
        if item not in CONSUMABLES:
            _equip(conn, item)
        return {"game": game_state(conn)}


def _equip(conn: sqlite3.Connection, item: str) -> None:
    equipped = get_setting(conn, "arcade_equipped", {}) or {}
    set_setting(conn, "arcade_equipped", {**equipped, item.partition("-")[0]: item})


@router.post("/api/arcade/equip")
def equip(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    item = str(body.get("item"))
    with get_db() as conn:
        if item not in ("fx-confetti", "snd-soft") and item not in game_state(conn)["wallet"]["owned"]:
            raise HTTPException(409, "You don’t own this yet")
        _equip(conn, item)
        return {"game": game_state(conn)}


@router.put("/api/arcade/treats")
def save_treats(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    clean = []
    for t in body.get("treats") if isinstance(body.get("treats"), list) else []:
        name = str(t.get("name", "")).strip()[:60] if isinstance(t, dict) else ""
        price = t.get("price") if name else None
        if not name or isinstance(price, bool) or not isinstance(price, int) or not 20 <= price <= 10_000:
            raise HTTPException(400, "Each treat needs a name and a price from 20 to 10000 coins")
        clean.append({"id": str(t.get("id") or secrets.token_hex(4))[:20], "name": name, "price": price})
    if len(clean) > 12:
        raise HTTPException(400, "Keep it to 12 treats")
    with get_db() as conn:
        set_setting(conn, "arcade_treats", clean)
        return {"treats": clean}


@router.post("/api/arcade/treats/{treat_id}/redeem")
def redeem(treat_id: str) -> dict[str, Any]:
    with get_db() as conn:
        treat = next((t for t in get_setting(conn, "arcade_treats", DEFAULT_TREATS) if t["id"] == treat_id), None)
        if not treat:
            raise HTTPException(404, "Treat not found")
        _afford(conn, treat["price"])
        _log(conn, "treat", -treat["price"], treat["name"])
        return {"treat": treat, "game": game_state(conn)}


@router.patch("/api/arcade/prefs")
def prefs(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    bedtime = body.get("bedtime")
    if not isinstance(bedtime, str) or (bedtime and not re.fullmatch(r"(1[89]|2[0-3]):[0-5]\d", bedtime)):
        raise HTTPException(400, "Bedtime must be between 18:00 and 23:59, or blank")
    with get_db() as conn:
        set_setting(conn, "arcade_bedtime", bedtime)
        return {"game": game_state(conn)}
