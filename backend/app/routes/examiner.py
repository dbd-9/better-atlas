"""Beat the examiner: guess the band a real student answer was given."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, HTTPException

from ..db import get_db
from ..examiner import examples
from ..game import latest_reward
from ..marking import ACTIVITIES, public_rubric
from .common import _save_attempt

router = APIRouter()
HIDDEN = ("mark", "band", "commentary")


def _rounds(conn: Any) -> list[dict[str, Any]]:
    """Only work marked on one grid has a single band to guess."""
    return [e for e in examples(conn) if len(ACTIVITIES[e["activity_id"]]["criteria"]) == 1]


def _guesses(conn: Any) -> dict[str, float]:
    return {r["scenario_id"]: r["score"] for r in conn.execute("SELECT scenario_id, score FROM attempts WHERE tool='examiner' ORDER BY id DESC")}


@router.get("/api/practice/examiner")
def list_examples() -> dict[str, Any]:
    with get_db() as conn:
        found, guesses = _rounds(conn), _guesses(conn)
    items = [{**{k: v for k, v in e.items() if k not in (*HIDDEN, "marks")}, "rubric": public_rubric(e["activity_id"])["criteria"][0]} for e in found]
    items.sort(key=lambda e: (e["id"] in guesses, e["id"]))
    right = sum(1 for e in found if guesses.get(e["id"]) == 10)
    return {"examples": items, "seen": sum(1 for e in found if e["id"] in guesses), "right": right}


@router.post("/api/practice/examiner/guess")
def guess(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    band = body.get("band")
    with get_db() as conn:
        example = next((e for e in _rounds(conn) if e["id"] == str(body.get("id", ""))), None)
        if not example:
            raise HTTPException(404, "That answer isn’t in your Library any more")
        if isinstance(band, bool) or not isinstance(band, int) or not 1 <= band <= example["bands"]:
            raise HTTPException(400, f"band must be 1 to {example['bands']}")
        off = abs(band - max(1, example["band"]))
        result = {"right": off == 0, "off": off, **{k: example[k] for k in HIDDEN}, "max": example["max"], "source": example["source"]}
        if example["id"] not in _guesses(conn):  # only a first guess counts
            _save_attempt(conn, "examiner", example["id"], {0: 10, 1: 5}.get(off, 0), {"band": band}, {"band": example["band"], "mark": example["mark"]}, "unit4")
            result["reward"] = latest_reward(conn)
        return result
