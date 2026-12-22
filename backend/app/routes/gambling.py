"""Focus blocks, the chance games, bets on your own work, and the coin shop."""

from __future__ import annotations

import re
import secrets
import sqlite3
import time
from typing import Any

from fastapi import APIRouter, Body, HTTPException

from .. import games
from ..db import get_db, get_setting, now_iso, set_setting
from ..game import BETS, BURST_MINUTES, DEEP_BLOCKS, MAX_FREEZES, block_reward, game_state, replay

router = APIRouter()

MIN_STAKE = 10
# Bets on your own work favour you, so they are capped or they would double the balance every day.
MAX_BET = 250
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


def _log(conn: sqlite3.Connection, kind: str, amount: int, detail: str = "") -> None:
    conn.execute("INSERT INTO coin_log(kind, amount, detail, created_at) VALUES(?,?,?,?)", (kind, amount, detail, now_iso()))


def _stake(body: dict[str, Any], most: int | None = None) -> int:
    stake = body.get("stake")
    if isinstance(stake, bool) or not isinstance(stake, int) or stake < MIN_STAKE or (most and stake > most):
        raise HTTPException(400, f"Stake at least {MIN_STAKE} coins" + (f" and at most {most}" if most else ""))
    return stake


def _open_table(conn: sqlite3.Connection, spend: int = 0) -> dict[str, Any]:
    """Lock the database, then check the games are open and the coins are there."""
    wallet = _afford(conn, spend)
    if wallet["closed"] == "focus":
        raise HTTPException(409, "The games open when this block ends.")
    if wallet["closed"] == "night":
        raise HTTPException(409, "The games are closed until 6am. Sleep will do more for your marks.")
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


# -- the reels and the Climb ------------------------------------------------------------------

@router.get("/api/gambling")
def tables() -> dict[str, Any]:
    with get_db() as conn:
        return {
            "min_stake": MIN_STAKE, "max_bet": MAX_BET, "shop": SHOP, "treats": get_setting(conn, "arcade_treats", DEFAULT_TREATS),
            "climb": {"chance": games.CLIMB_CHANCE, "steps": games.CLIMB_STEPS},
            "reels": [{"symbol": s, "chance": c, "pays": p} for s, c, p in games.REELS],
            "plinko": games.PLINKO, "mines": games.MINES, "crash_growth": games.CRASH_GROWTH,
            "rounds": {
                "blackjack": _hand_view(_round(conn, "blackjack")), "mines": _mines_view(_round(conn, "mines")),
                "crash": _crash_view(_round(conn, "crash")),
            },
            "bets": [{"type": k, **v} for k, v in BETS.items()],
            "game": game_state(conn),
        }


def _use_play(wallet: dict[str, Any]) -> None:
    if not wallet["plays"]:
        raise HTTPException(409, f"No plays left. {wallet['next_play_xp']} XP of study earns the next one.")


@router.post("/api/gambling/spin")
def spin(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    stake = _stake(body)
    with get_db() as conn:
        wallet = _open_table(conn, stake)
        _use_play(wallet)
        faces, pays = games.draw_reels(games.fair_share(wallet["luck"]))
        _log(conn, "spin", -stake, " ".join(faces))
        if pays:
            _log(conn, "spin_win", stake * pays)
        return {"faces": faces, "pays": pays, "won": stake * pays, "game": game_state(conn)}


@router.post("/api/gambling/climb/start")
def climb_start(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    stake = _stake(body)
    with get_db() as conn:
        wallet = _open_table(conn, stake)
        if wallet["climb"]:
            raise HTTPException(409, "You’re already on the mountain")
        _use_play(wallet)
        _log(conn, "climb", -stake)
        set_setting(conn, "arcade_climb", {"stake": stake, "step": 0, "share": games.fair_share(wallet["luck"])})
        return {"game": game_state(conn)}


@router.post("/api/gambling/climb/step")
def climb_step() -> dict[str, Any]:
    with get_db() as conn:
        climb = _open_table(conn)["climb"]
        if not climb:
            raise HTTPException(409, "Start a climb first")
        safe = secrets.randbelow(10_000) < games.CLIMB_CHANCE * 10_000
        step, won = climb["step"] + 1, 0
        if not safe:
            set_setting(conn, "arcade_climb", None)
        elif step == games.CLIMB_STEPS:
            won = games.climb_payout(climb["stake"], step, climb["share"])
            _log(conn, "climb_win", won)
            set_setting(conn, "arcade_climb", None)
        else:
            set_setting(conn, "arcade_climb", {**climb, "step": step})
        return {"safe": safe, "step": step, "won": won, "game": game_state(conn)}


@router.post("/api/gambling/climb/cash")
def climb_cash() -> dict[str, Any]:
    """Always allowed, even once the games have closed: winnings are never trapped."""
    with get_db() as conn:
        climb = _afford(conn, 0)["climb"]
        if not climb or not climb["step"]:
            raise HTTPException(409, "Nothing to bank yet")
        won = games.climb_payout(climb["stake"], climb["step"], climb["share"])
        _log(conn, "climb_win", won)
        set_setting(conn, "arcade_climb", None)
        return {"won": won, "game": game_state(conn)}


# -- one-shot games ----------------------------------------------------------------

@router.post("/api/gambling/roulette")
def roulette(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    stake, bet = _stake(body), body.get("bet")
    if not isinstance(bet, str) or bet not in games.ROULETTE:
        raise HTTPException(400, "Choose something to bet on")
    with get_db() as conn:
        share = _start(conn, "roulette", stake, bet)
        number = games.DICE.randrange(37)
        won = _pay(conn, "roulette", games.roulette_payout(stake, bet, number, share))
        return {"number": number, "won": won, "game": game_state(conn)}


@router.post("/api/gambling/plinko")
def plinko(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    stake = _stake(body)
    with get_db() as conn:
        share = _start(conn, "plinko", stake)
        path = [games.DICE.randrange(2) for _ in range(len(games.PLINKO) - 1)]
        won = _pay(conn, "plinko", games.plinko_payout(stake, sum(path), share))
        return {"path": path, "won": won, "game": game_state(conn)}


# -- games with rounds ---------------------------------------------------------------
# An open round is one setting. What the player mustn't see (the deck, the mines, the crash point)
# stays in it, and only the *_view functions are ever sent out.

def _round(conn: sqlite3.Connection, name: str) -> dict[str, Any] | None:
    return get_setting(conn, f"gambling_{name}", None)


def _save_round(conn: sqlite3.Connection, name: str, state: dict[str, Any] | None) -> None:
    set_setting(conn, f"gambling_{name}", state)


def _start(conn: sqlite3.Connection, name: str, stake: int, detail: str = "") -> float:
    """Take the stake and a play. Returns the share of stakes this round pays back on average."""
    wallet = _open_table(conn, stake)
    if _round(conn, name):
        raise HTTPException(409, "Finish the round you’re in first")
    _use_play(wallet)
    _log(conn, name, -stake, detail)
    return games.fair_share(wallet["luck"])


def _pay(conn: sqlite3.Connection, name: str, coins: int) -> int:
    if coins:
        _log(conn, f"{name}_win", coins)
    return coins


def _playing(conn: sqlite3.Connection, name: str) -> dict[str, Any]:
    conn.execute("BEGIN IMMEDIATE")
    state = _round(conn, name)
    if not state:
        raise HTTPException(409, "Start a round first")
    return state


def _hand_view(hand: dict[str, Any] | None, result: str = "", won: int = 0) -> dict[str, Any] | None:
    if not hand:
        return None
    dealer = hand["dealer"] if result else hand["dealer"][:1]
    return {
        "stake": hand["stake"], "share": hand["share"], "player": hand["player"], "dealer": dealer,
        "total": games.hand_total(hand["player"]), "dealer_total": games.hand_total(dealer),
        "can_double": len(hand["player"]) == 2, "result": result, "won": won,
    }


def _finish_hand(conn: sqlite3.Connection, hand: dict[str, Any]) -> dict[str, Any]:
    result, won = games.blackjack_payout(hand["stake"], hand, hand["share"])
    _pay(conn, "blackjack", won)
    _save_round(conn, "blackjack", None)
    return {"round": _hand_view(hand, result, won), "game": game_state(conn)}


@router.post("/api/gambling/blackjack/deal")
def blackjack_deal(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    stake = _stake(body)
    with get_db() as conn:
        share = _start(conn, "blackjack", stake)
        hand = {**games.deal(), "stake": stake, "share": share}
        # A natural on either side ends the hand, so nobody doubles into a dealer blackjack.
        if 21 in (games.hand_total(hand["player"]), games.hand_total(hand["dealer"])):
            return _finish_hand(conn, hand)
        _save_round(conn, "blackjack", hand)
        return {"round": _hand_view(hand), "game": game_state(conn)}


@router.post("/api/gambling/blackjack/{move}")
def blackjack_move(move: str) -> dict[str, Any]:
    """Allowed even once the games have closed, so a hand can always be finished."""
    if move not in ("hit", "stand", "double"):
        raise HTTPException(404, "Unknown move")
    with get_db() as conn:
        hand = _playing(conn, "blackjack")
        if move == "double":
            if len(hand["player"]) != 2:
                raise HTTPException(409, "You can only double on your first two cards")
            short = hand["stake"] - game_state(conn)["wallet"]["coins"]
            if short > 0:
                raise HTTPException(409, f"You need {short} more coins to double.")
            _log(conn, "blackjack_double", -hand["stake"])
            hand["stake"] *= 2
        if move != "stand":
            hand["player"].append(hand["deck"].pop())
        total = games.hand_total(hand["player"])
        if move == "hit" and total < 21:
            _save_round(conn, "blackjack", hand)
            return {"round": _hand_view(hand), "game": game_state(conn)}
        if total <= 21:
            games.dealer_plays(hand)
        return _finish_hand(conn, hand)


def _mines_view(r: dict[str, Any] | None, result: str = "", won: int = 0) -> dict[str, Any] | None:
    if not r:
        return None
    picks = len(r["picked"])
    left = games.TILES - r["mines"] - picks
    return {
        "stake": r["stake"], "share": r["share"], "mines": r["mines"], "picked": r["picked"],
        "pays": games.mines_payout(r["stake"], r["mines"], picks, r["share"]) if picks else 0,
        "next": games.mines_payout(r["stake"], r["mines"], picks + 1, r["share"]) if left else 0,
        "bombs": r["bombs"] if result else [], "result": result, "won": won,
    }


@router.post("/api/gambling/mines/start")
def mines_start(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    stake, mines = _stake(body), body.get("mines")
    if not isinstance(mines, int) or mines not in games.MINES:
        raise HTTPException(400, "Choose 3, 5 or 10 mines")
    with get_db() as conn:
        share = _start(conn, "mines", stake)
        state = {"stake": stake, "share": share, "mines": mines, "picked": [], "bombs": games.DICE.sample(range(games.TILES), mines)}
        _save_round(conn, "mines", state)
        return {"round": _mines_view(state), "game": game_state(conn)}


@router.post("/api/gambling/mines/pick")
def mines_pick(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    tile = body.get("tile")
    if isinstance(tile, bool) or not isinstance(tile, int) or not 0 <= tile < games.TILES:
        raise HTTPException(400, "Choose a tile")
    with get_db() as conn:
        _open_table(conn)
        state = _round(conn, "mines")
        if not state:
            raise HTTPException(409, "Start a round first")
        if tile in state["picked"]:
            raise HTTPException(409, "You’ve already opened that tile")
        state["picked"].append(tile)
        if tile in state["bombs"]:
            _save_round(conn, "mines", None)
            return {"round": _mines_view(state, "lose"), "game": game_state(conn)}
        if len(state["picked"]) == games.TILES - state["mines"]:
            return _cash_mines(conn, state)
        _save_round(conn, "mines", state)
        return {"round": _mines_view(state), "game": game_state(conn)}


def _cash_mines(conn: sqlite3.Connection, state: dict[str, Any]) -> dict[str, Any]:
    won = _pay(conn, "mines", games.mines_payout(state["stake"], state["mines"], len(state["picked"]), state["share"]))
    _save_round(conn, "mines", None)
    return {"round": _mines_view(state, "win", won), "game": game_state(conn)}


@router.post("/api/gambling/mines/cash")
def mines_cash() -> dict[str, Any]:
    with get_db() as conn:
        state = _playing(conn, "mines")
        if not state["picked"]:
            raise HTTPException(409, "Nothing to bank yet")
        return _cash_mines(conn, state)


def _crash_view(r: dict[str, Any] | None) -> dict[str, Any] | None:
    if not r:
        return None
    elapsed = max(0.0, time.time() - r["started"])
    over = games.crash_multiplier(elapsed) >= r["point"]
    return {"stake": r["stake"], "share": r["share"], "elapsed": elapsed, "crashed": r["point"] if over else None}


@router.post("/api/gambling/crash/start")
def crash_start(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    stake = _stake(body)
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        # A round nobody watched to the end has already lost its stake.
        if (view := _crash_view(_round(conn, "crash"))) and view["crashed"]:
            _save_round(conn, "crash", None)
        conn.commit()
        share = _start(conn, "crash", stake)
        state = {"stake": stake, "share": share, "point": games.crash_point(share), "started": time.time()}
        _save_round(conn, "crash", state)
        return {"round": _crash_view(state), "game": game_state(conn)}


@router.get("/api/gambling/crash")
def crash_watch() -> dict[str, Any]:
    """Polled a few times a second, so it reads one setting and leaves the replay alone."""
    with get_db() as conn:
        view = _crash_view(_round(conn, "crash"))
        if view and view["crashed"]:
            _save_round(conn, "crash", None)
        return {"round": view}


@router.post("/api/gambling/crash/cash")
def crash_cash() -> dict[str, Any]:
    with get_db() as conn:
        state = _playing(conn, "crash")
        at, won = games.crash_multiplier(time.time() - state["started"]), 0
        if at < state["point"]:
            won = _pay(conn, "crash", int(state["stake"] * at))
        _save_round(conn, "crash", None)
        return {"won": won, "at": min(at, state["point"]), "crashed": None if won else state["point"], "game": game_state(conn)}


# -- bets on your own work --------------------------------------------------------

@router.post("/api/gambling/bet")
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

@router.post("/api/gambling/buy")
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


@router.post("/api/gambling/equip")
def equip(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    item = str(body.get("item"))
    with get_db() as conn:
        if item not in ("fx-confetti", "snd-soft") and item not in game_state(conn)["wallet"]["owned"]:
            raise HTTPException(409, "You don’t own this yet")
        _equip(conn, item)
        return {"game": game_state(conn)}


@router.put("/api/gambling/treats")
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


@router.post("/api/gambling/treats/{treat_id}/redeem")
def redeem(treat_id: str) -> dict[str, Any]:
    with get_db() as conn:
        treat = next((t for t in get_setting(conn, "arcade_treats", DEFAULT_TREATS) if t["id"] == treat_id), None)
        if not treat:
            raise HTTPException(404, "Treat not found")
        _afford(conn, treat["price"])
        _log(conn, "treat", -treat["price"], treat["name"])
        return {"treat": treat, "game": game_state(conn)}


@router.patch("/api/gambling/prefs")
def prefs(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    bedtime = body.get("bedtime")
    if not isinstance(bedtime, str) or (bedtime and not re.fullmatch(r"(1[89]|2[0-3]):[0-5]\d", bedtime)):
        raise HTTPException(400, "Bedtime must be between 18:00 and 23:59, or blank")
    with get_db() as conn:
        set_setting(conn, "arcade_bedtime", bedtime)
        return {"game": game_state(conn)}
