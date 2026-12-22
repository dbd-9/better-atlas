"""Marked writing practice for the Unit 4 pseudocode, testing evidence and evaluation activities."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, HTTPException

from ..db import get_db
from ..game import latest_reward
from ..marking import MAX_ANSWER, mark, public_rubric
from ..past_papers import TEMPLATE_FACTORIES, build_template
from .common import _save_attempt

router = APIRouter()

# Keeps the pasted program plus the brief inside what the marker reads.
MAX_CODE = 9_000

TASKS: list[dict[str, Any]] = [
    {
        "id": "pseudocode", "title": "Pseudocode", "marks": 10, "time": "About 70 minutes",
        "instruction": "Write pseudocode for this program. Show every input, check, calculation and output.",
        "starter": "BEGIN\n    INPUT ...\n    WHILE ... is not valid\n        OUTPUT error message\n        INPUT ... again\n    ENDWHILE\n    CALCULATE ...\n    OUTPUT ...\nEND",
        "fields": [],
    },
    {
        "id": "testing", "title": "Testing evidence", "marks": 6, "time": "Part of the 140 minutes for the program",
        "instruction": "Log each test you ran, what went wrong, and what you changed and why.",
        "starter": "",
        "fields": [
            {"id": "what", "label": "What you tested and the data", "hint": "Feature, type of test and exact values"},
            {"id": "expected", "label": "Expected result", "hint": "The exact output you should get"},
            {"id": "actual", "label": "Actual result", "hint": "What really happened"},
            {"id": "wrong", "label": "What was wrong", "hint": "The error and its cause"},
            {"id": "change", "label": "What you changed and why", "hint": "The fix and the reason for it"},
        ],
    },
    {
        "id": "evaluation", "title": "Evaluation", "marks": 12, "time": "About 45 minutes",
        "instruction": "Judge your finished program. Back each point with evidence from the code and the brief.",
        "starter": "",
        "fields": [
            {"id": "requirements", "label": "How well it meets the requirements", "hint": "Which parts of the brief work, which don’t, and how you know"},
            {"id": "quality", "label": "Quality and performance", "hint": "Robustness, efficiency and ease of use, with examples"},
            {"id": "conventions", "label": "Coding conventions", "hint": "Names, comments, layout and structure, and why they help"},
            {"id": "changes", "label": "Changes made", "hint": "What you changed while building it, and why"},
        ],
    },
]
TASK_IDS = [t["id"] for t in TASKS]


def _scenarios() -> list[dict[str, Any]]:
    out = []
    for key in TEMPLATE_FACTORIES:
        tpl = build_template(key)
        if tpl and all(tpl.get(f) for f in ("topic", "series", "context", "key_facts")):
            facts = [f for f in tpl["key_facts"] if "Generated variant" not in f]
            out.append({"id": key, "topic": tpl["topic"], "series": tpl["series"], "context": tpl["context"], "key_facts": facts})
    # The solar paper is already everywhere else in the app, so it comes last here.
    return sorted(out, key=lambda s: s["id"].startswith("solar"))


@router.get("/api/practice/writing")
def writing_tasks() -> dict[str, Any]:
    latest = {}
    with get_db() as conn:
        for task in TASK_IDS:
            row = conn.execute("SELECT scenario_id, score, created_at FROM attempts WHERE tool=? ORDER BY id DESC LIMIT 1", (task,)).fetchone()
            if row:
                latest[task] = dict(row)
    return {
        "tasks": TASKS,
        "scenarios": _scenarios(),
        "rubrics": {task: public_rubric(f"u4-{task}") for task in TASK_IDS},
        "latest": latest,
    }


@router.post("/api/practice/writing/mark")
def mark_writing(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    task, scenario_id = body.get("task"), body.get("scenario_id")
    answer, code = body.get("answer"), body.get("code") or ""
    if task not in TASK_IDS:
        raise HTTPException(400, "Unknown task")
    if not isinstance(answer, str) or not isinstance(code, str):
        raise HTTPException(400, "Answer and program must be text")
    if len(answer) > MAX_ANSWER:
        raise HTTPException(400, f"Shorten your answer to {MAX_ANSWER:,} characters or fewer")
    scenario = next((s for s in _scenarios() if s["id"] == scenario_id), None)
    if not scenario:
        raise HTTPException(404, "Scenario not found")
    code = "" if task == "pseudocode" else code.strip()
    if len(code) > MAX_CODE:
        raise HTTPException(400, f"Shorten the pasted program to {MAX_CODE:,} characters or fewer")

    text = scenario["context"] + "\n\nKey facts:\n" + "\n".join(f"- {f}" for f in scenario["key_facts"])
    if code:
        text += "\n\nThe student's program (context only, do not mark it):\n" + code
    result = mark(f"u4-{task}", answer, text)  # slow AI call: no database connection open
    if result["status"] != "marked":
        return result
    with get_db() as conn:
        _save_attempt(conn, task, scenario_id, result["score"], {"answer": answer, "code": code}, result, "unit4")
        return {**result, "reward": latest_reward(conn)}
