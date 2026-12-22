from __future__ import annotations

import random
import re
from typing import Any

from fastapi import APIRouter, Body, HTTPException

from .. import costing
from ..db import get_db
from ..game import latest_reward
from .common import _save_attempt

router = APIRouter()
MAX_SEED = 999_999_999


def _drill(drill_id: Any) -> dict[str, Any]:
    match = re.fullmatch(r"c1-(\d{1,9})", drill_id) if isinstance(drill_id, str) else None
    if not match:
        raise HTTPException(400, "Unknown project. Start a new one.")
    return costing.build(int(match[1]))


def _answers(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict) or len(raw) > 30:
        raise HTTPException(400, "answers must be a small object")
    for key, value in raw.items():
        if key == "order" and isinstance(value, list):
            if len(value) > 30 or any(not isinstance(v, str) or len(v) > 40 for v in value):
                raise HTTPException(400, "order must be a short list of task ids")
        elif value is not None and (not isinstance(value, (str, int, float)) or len(str(value)) > 40):
            raise HTTPException(400, f"Answer too long or wrong type: {str(key)[:40]}")
    return raw


@router.post("/api/practice/costing/new")
def costing_new(body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    seed = body.get("seed")
    if seed is None:
        seed = random.randrange(MAX_SEED + 1)
    if type(seed) is not int or not 0 <= seed <= MAX_SEED:
        raise HTTPException(400, "seed must be a whole number from 0 to 999999999")
    return costing.brief(costing.build(seed))


@router.post("/api/practice/costing/check")
def costing_check(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    drill = _drill(body.get("drill_id"))
    step = body.get("step")
    if not isinstance(step, str) or step not in costing.STEPS:
        raise HTTPException(400, "Unknown step")
    lines = costing.mark(drill, step, _answers(body.get("answers")))
    out: dict[str, Any] = {"step": step, "lines": lines, "right": sum(line["correct"] for line in lines), "total": len(lines)}
    if step == "dates":  # Part B is revealed once the plan is done
        out["delays"] = [d["text"] for d in drill["delays"]]
    if step == "partb":
        out["justification"] = costing.justification(drill)
    return out


@router.post("/api/practice/costing/finish")
def costing_finish(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    drill = _drill(body.get("drill_id"))
    answers = body.get("answers")
    if not isinstance(answers, dict) or not set(answers) <= set(costing.STEPS):
        raise HTTPException(400, "answers must be keyed by step")
    reason = body.get("justification") or ""
    if not isinstance(reason, str) or len(reason) > 3000:
        raise HTTPException(400, "justification must be text of up to 3000 characters")
    steps = []
    for step, label in costing.STEPS.items():
        lines = costing.mark(drill, step, _answers(answers.get(step, {})))
        steps.append({"id": step, "label": label, "right": sum(line["correct"] for line in lines), "total": len(lines)})
    right, total = sum(s["right"] for s in steps), sum(s["total"] for s in steps)
    score = round(10 * right / total, 1)
    feedback = {"right": right, "total": total, "steps": steps}
    with get_db() as conn:
        info = _save_attempt(conn, "costing", drill["drill_id"], score, {"answers": answers, "justification": reason}, feedback, "unit3")
        return {
            **feedback, "score": score, "attempt": info,
            "plan": costing.cost_plan(drill), "equipment_choice": drill["choice"],
            "equipment_cost": min(drill["buy"], drill["lease"]), "staff_total": drill["staff_total"],
            "project_total": drill["total"], "budget": drill["budget"],
            "reward": latest_reward(conn),
        }
