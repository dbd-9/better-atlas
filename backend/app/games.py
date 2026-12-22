"""The rules and odds of every chance game. Pure functions: coins and rounds live in routes/gambling.py.

Every game returns about ``fair_share(luck)`` of what is staked: 75% cold and up to 98% at full
luck. That is never better than even, so all in is safe for the economy and studying first is
always the better play. Results come from the system's random source and are never nudged towards
a near miss, and the interface shows the payouts each function here produces.
"""
from __future__ import annotations

import math
import secrets
from typing import Any

from .game import whole

DICE = secrets.SystemRandom()


def fair_share(luck: int) -> float:
    """Average return for a given luck."""
    return 0.75 + 0.23 * luck / 100


# -- reels: chances shrink with cold luck, prizes stay the same ------------------------

# (symbol, chance, pays) at even odds; average return 100%.
REELS = (("summit", 0.0012, 100), ("gem", 0.0064, 25), ("flame", 0.0275, 8), ("book", 0.09, 3), ("pair", 0.23, 1))
SYMBOLS = ("summit", "gem", "flame", "book", "boot")


def draw_reels(share: float) -> tuple[list[str], int]:
    """The result is drawn first and the faces follow it, picked evenly from every matching line."""
    roll = DICE.random()
    for symbol, chance, pays in REELS:
        if roll < chance * share:
            if symbol != "pair":
                return [symbol] * 3, pays
            same, odd = DICE.sample(SYMBOLS, 2)
            faces = [same, same, odd]
            DICE.shuffle(faces)
            return faces, pays
        roll -= chance * share
    return DICE.sample(SYMBOLS, 3), 0


# -- the Climb ----------------------------------------------------------------------------

CLIMB_STEPS = 10
CLIMB_CHANCE = 0.70


def climb_payout(stake: int, step: int, share: float) -> int:
    return whole(stake * share / CLIMB_CHANCE**step)


# -- roulette: one zero, one bet per spin ----------------------------------------------------

_RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
ROULETTE: dict[str, set[int]] = {
    "red": _RED, "black": set(range(1, 37)) - _RED,
    "odd": set(range(1, 37, 2)), "even": set(range(2, 37, 2)),
    "first": set(range(1, 13)), "second": set(range(13, 25)), "third": set(range(25, 37)),
    **{str(n): {n} for n in range(37)},
}


def roulette_payout(stake: int, bet: str, number: int, share: float) -> int:
    covered = ROULETTE[bet]
    return whole(stake * share * 36 / len(covered)) if number in covered else 0


# -- Plinko: ten fair bounces, so the edges are rare and pay the most ---------------------------

PLINKO = (76, 10, 3, 0.9, 0.3, 0.2, 0.3, 0.9, 3, 10, 76)


def plinko_payout(stake: int, slot: int, share: float) -> int:
    return whole(stake * share * PLINKO[slot])


# -- mines: 25 tiles, each safe one raises the payout -------------------------------------------

TILES = 25
MINES = (3, 5, 10)


def mines_payout(stake: int, mines: int, picks: int, share: float) -> int:
    return whole(stake * share * math.comb(TILES, picks) / math.comb(TILES - mines, picks))


# -- crash: the multiplier doubles about every six seconds until it doesn't ------------------------

CRASH_GROWTH = 0.12
CRASH_MAX = 100.0


def crash_point(share: float) -> float:
    """Reaching any multiplier m has a chance of share / m, so no cash-out point beats another."""
    return min(CRASH_MAX, max(1.0, share / (1 - DICE.random())))


def crash_multiplier(seconds: float) -> float:
    return math.floor(math.exp(CRASH_GROWTH * max(0.0, seconds)) * 100) / 100


# -- blackjack: one fresh deck a hand, dealer stands on 17 --------------------------------------------

def new_deck() -> list[str]:
    deck = [rank + suit for suit in "SHDC" for rank in ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")]
    DICE.shuffle(deck)
    return deck


def hand_total(cards: list[str]) -> int:
    values = [11 if c[:-1] == "A" else 10 if c[:-1] in "JQK" else int(c[:-1]) for c in cards]
    total, aces = sum(values), values.count(11)
    while total > 21 and aces:
        total, aces = total - 10, aces - 1
    return total


def deal() -> dict[str, Any]:
    deck = new_deck()
    return {"player": [deck.pop(), deck.pop()], "dealer": [deck.pop(), deck.pop()], "deck": deck}


def dealer_plays(hand: dict[str, Any]) -> None:
    while hand_total(hand["dealer"]) < 17:
        hand["dealer"].append(hand["deck"].pop())


def blackjack_payout(stake: int, hand: dict[str, Any], share: float) -> tuple[str, int]:
    """(result, coins back) for a finished hand. A win pays back the stake plus ``share`` of it again."""
    player, dealer = hand_total(hand["player"]), hand_total(hand["dealer"])
    natural = player == 21 and len(hand["player"]) == 2
    dealer_natural = dealer == 21 and len(hand["dealer"]) == 2
    if player > 21:
        return "bust", 0
    if natural and not dealer_natural:
        return "blackjack", whole(stake * (1 + 1.5 * share))
    if dealer_natural and not natural:
        return "lose", 0
    if dealer > 21 or player > dealer:
        return "win", whole(stake * (1 + share))
    return ("push", stake) if player == dealer else ("lose", 0)
