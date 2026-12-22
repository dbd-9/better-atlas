"""Practice-lab routes (flowchart, test plan, Python, Unit 3, traps, flashcards) and exam papers."""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Query

from .. import config, marking
from ..db import (
    get_content,
    get_db,
    log_activity,
    now_iso,
)
from ..exam_papers import attach_paper_documents
from ..flashcards import MAX_ANSWER, blend, mark_answer
from ..game import latest_reward
from ..generators import generate_bundle, generate_unit3_scenario
from ..graders import grade_flowchart, grade_testplan, grade_u3_task
from ..past_papers import check_papers, public_past_papers
from ..progress import (
    complete_for_check,
    complete_for_flashcards,
    complete_for_traps,
    flashcard_stats,
)
from ..python_runner import grade_python, run_code
from .common import _attempt_payload, _content_item, _save_attempt

router = APIRouter()
STRUCTURE_ONLY_MAX = 5


# ---------------------------------------------------------------------------
# Practice: Flowchart, Test Plan, Python, Unit 3, traps, flashcards
# ---------------------------------------------------------------------------

@router.get("/api/practice/flowchart/scenarios")
def flow_scenarios() -> dict[str, Any]:
    with get_db() as conn:
        items = get_content(conn, "flow_scenarios")
        attempts = {}
        for r in conn.execute("SELECT scenario_id, MAX(id) AS id, score, created_at FROM attempts WHERE tool='flowchart' GROUP BY scenario_id").fetchall():
            attempts[r["scenario_id"]] = {"score": r["score"], "created_at": r["created_at"], "attempt_id": r["id"]}
        return {"scenarios": items, "latest": attempts}


@router.post("/api/practice/flowchart/check")
def check_flowchart(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    scenario_id = str(body.get("scenario_id", ""))
    nodes = body.get("nodes") or []
    edges = body.get("edges") or []
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise HTTPException(400, "nodes and edges must be lists")
    if len(nodes) > 250 or len(edges) > 400:
        raise HTTPException(400, "Too many nodes or edges")
    with get_db() as conn:
        scenario = _content_item(conn, "flow_scenarios", scenario_id)
        if not scenario:
            raise HTTPException(404, "Scenario not found")
        feedback = grade_flowchart(scenario, nodes, edges)
        info = _save_attempt(conn, "flowchart", scenario_id, feedback["score"], {"nodes": nodes, "edges": edges}, feedback, scenario.get("unit_id", "unit4"))
        plan_completed = complete_for_check(conn, "flowchart", scenario_id, feedback["score"])
        return {**feedback, "attempt": info, "scenario_id": scenario_id, "plan_completed": plan_completed, "reward": latest_reward(conn)}


@router.get("/api/practice/testplan/scenarios")
def testplan_scenarios() -> dict[str, Any]:
    with get_db() as conn:
        items = get_content(conn, "testplan_scenarios")
        attempts = {}
        for r in conn.execute("SELECT scenario_id, MAX(id) AS id, score, created_at FROM attempts WHERE tool='testplan' GROUP BY scenario_id").fetchall():
            attempts[r["scenario_id"]] = {"score": r["score"], "created_at": r["created_at"], "attempt_id": r["id"]}
        return {"scenarios": items, "latest": attempts}


@router.post("/api/practice/testplan/check")
def check_testplan(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    scenario_id = str(body.get("scenario_id", ""))
    rows = body.get("rows") or []
    if not isinstance(rows, list) or len(rows) > 80:
        raise HTTPException(400, "rows must be a list of at most 80 rows")
    with get_db() as conn:
        scenario = _content_item(conn, "testplan_scenarios", scenario_id)
        if not scenario:
            raise HTTPException(404, "Scenario not found")
        feedback = grade_testplan(scenario, rows)
        info = _save_attempt(conn, "testplan", scenario_id, feedback["score"], {"rows": rows}, feedback, scenario.get("unit_id", "unit4"))
        plan_completed = complete_for_check(conn, "testplan", scenario_id, feedback["score"])
        return {**feedback, "attempt": info, "scenario_id": scenario_id, "plan_completed": plan_completed, "reward": latest_reward(conn)}


@router.get("/api/practice/python/scenarios")
def python_scenarios() -> dict[str, Any]:
    with get_db() as conn:
        items = get_content(conn, "python_scenarios")
        latest = {}
        for r in conn.execute("SELECT scenario_id, MAX(id) AS id, score, created_at FROM attempts WHERE tool='python' GROUP BY scenario_id").fetchall():
            latest[r["scenario_id"]] = {"score": r["score"], "created_at": r["created_at"], "attempt_id": r["id"]}
        return {"scenarios": items, "latest": latest, "code_run_enabled": config.CODE_RUN_ENABLED}


CODE_RUN_DISABLED = (
    "Running Python is switched off because Atlas is reachable from other devices. "
    "Set ATLAS_ALLOW_CODE_RUN=1 if every device on this network is yours."
)


def _require_code_run() -> None:
    if not config.CODE_RUN_ENABLED:
        raise HTTPException(403, CODE_RUN_DISABLED)


@router.post("/api/practice/python/run")
def python_run(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    _require_code_run()
    code = str(body.get("code", ""))
    stdin_text = str(body.get("stdin", "") or "")
    return run_code(code, stdin_text)


@router.post("/api/practice/python/check")
def python_check(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    _require_code_run()
    scenario_id = str(body.get("scenario_id", ""))
    code = str(body.get("code", ""))
    with get_db() as conn:
        scenario = _content_item(conn, "python_scenarios", scenario_id)
        if not scenario:
            raise HTTPException(404, "Scenario not found")
        feedback = grade_python(scenario, code)
        info = _save_attempt(conn, "python", scenario_id, feedback["score"], {"code": code}, feedback, scenario.get("unit_id", "unit4"))
        plan_completed = complete_for_check(conn, "python", scenario_id, feedback["score"])
        return {**feedback, "attempt": info, "scenario_id": scenario_id, "plan_completed": plan_completed, "reward": latest_reward(conn)}


@router.get("/api/practice/u3/tasks")
def u3_tasks() -> dict[str, Any]:
    with get_db() as conn:
        items = get_content(conn, "u3_tasks")
        latest = {}
        for r in conn.execute("SELECT scenario_id, MAX(id) AS id, score, created_at FROM attempts WHERE tool='u3' GROUP BY scenario_id").fetchall():
            latest[r["scenario_id"]] = {"score": r["score"], "created_at": r["created_at"], "attempt_id": r["id"]}
        return {"tasks": items, "latest": latest}


@router.post("/api/practice/u3/check")
def u3_check(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    task_id = str(body.get("task_id", ""))
    fields = body.get("fields") or {}
    if not isinstance(fields, dict):
        raise HTTPException(400, "fields must be an object")
    brief = str(body.get("brief") or "").strip()
    if len(brief) > marking.MAX_SCENARIO:
        raise HTTPException(400, "That project brief is too long")
    fields = {str(k)[:40]: str(v or "") for k, v in fields.items()}
    if sum(len(v) for v in fields.values()) > marking.MAX_ANSWER:
        raise HTTPException(400, "That answer is too long to mark in one go")
    with get_db() as conn:
        task = _content_item(conn, "u3_tasks", task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    structure = grade_u3_task(task_id, fields)
    labels = {f["id"]: f["label"] for f in task["fields"]}
    answer = "\n\n".join(f"{labels.get(k, k)}:\n{v.strip()}" for k, v in fields.items() if v.strip())
    marked = marking.mark(task_id, answer, brief)
    if marked["status"] == "marked":
        feedback = {**structure, "score": marked["score"], "band": f"About {marked['low']}–{marked['high']} of {marked['max']} marks", "summary": marked["next_fix"], "marked": marked}
    else:
        # Word counts and key terms can't tell a good answer from nonsense, so this never reads as a pass.
        feedback = {**structure, "score": min(structure["score"], STRUCTURE_ONLY_MAX), "band": "Structure check only", "marked": marked,
                    "summary": f"{marked['message']} The list below only checks that the right parts are there, not whether they’re good."}
    with get_db() as conn:
        info = _save_attempt(conn, "u3", task_id, feedback["score"], {"fields": fields, "brief": brief}, feedback, "unit3")
        plan_completed = complete_for_check(conn, "u3", task_id, feedback["score"])
        return {**feedback, "attempt": info, "task_id": task_id, "plan_completed": plan_completed, "reward": latest_reward(conn)}


@router.get("/api/practice/u3/brief")
def u3_brief() -> dict[str, Any]:
    """An invented project to write about."""
    made = generate_unit3_scenario(random.Random())
    return {"brief": "\n".join([made["context"], *(f"- {fact.replace('**', '')}" for fact in made["key_facts"])])}


@router.get("/api/practice/traps")
def list_traps(unit: str | None = None) -> dict[str, Any]:
    with get_db() as conn:
        traps = [t for t in get_content(conn, "traps") if not unit or t["unit_id"] == unit]
        progress = {r["trap_id"]: dict(r) for r in conn.execute("SELECT * FROM trap_answers").fetchall()}
        return {"traps": traps, "progress": progress}


@router.post("/api/practice/traps/answer")
def answer_trap(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    trap_id = str(body.get("trap_id", ""))
    answer = body.get("answer")
    with get_db() as conn:
        trap = _content_item(conn, "traps", trap_id)
        if not trap:
            raise HTTPException(404, "Trap not found")
        try:
            answer_idx = int(answer)
        except Exception:
            raise HTTPException(400, "answer index required")
        correct = answer_idx == int(trap["answer"])
        row = conn.execute("SELECT * FROM trap_answers WHERE trap_id=?", (trap_id,)).fetchone()
        prev_attempts = int(row["attempts"]) if row else 0
        conn.execute(
            """INSERT INTO trap_answers(trap_id, correct, attempts, updated_at) VALUES(?,?,?,?)
               ON CONFLICT(trap_id) DO UPDATE SET correct=MAX(correct, excluded.correct), attempts=excluded.attempts, updated_at=excluded.updated_at""",
            (trap_id, int(correct), prev_attempts + 1, now_iso()),
        )
        log_activity(conn, "trap", f"{trap_id} · {'correct' if correct else 'retry'}", trap["unit_id"])
        plan_completed = complete_for_traps(conn)
        return {"correct": correct, "correct_index": trap["answer"], "explain": trap["explain"], "source": trap.get("source", ""), "attempts": prev_attempts + 1, "plan_completed": plan_completed, "reward": latest_reward(conn)}


def _sm2(ease: float, interval: float, rating: str) -> tuple[float, float, int]:
    # rating: again | hard | good | easy
    if rating == "again":
        return max(1.3, ease - 0.2), 0.0, 0
    if rating == "hard":
        return max(1.3, ease - 0.15), 1.0 if interval <= 1 else interval * 1.2, 60 * 60 * 8
    if rating == "easy":
        return min(3.2, ease + 0.15), 4.0 if interval <= 1 else interval * ease * 1.3, 60 * 60 * 24 * 4
    # good
    if interval <= 0:
        return ease, 1.0, 60 * 60 * 24
    if interval <= 1:
        return ease, 3.0, 60 * 60 * 24 * 3
    return ease, interval * ease, 60 * 60 * 24 * 6


@router.get("/api/practice/flashcards")
def get_flashcards(unit: str | None = None, limit: int = Query(20, ge=1, le=60)) -> dict[str, Any]:
    with get_db() as conn:
        cards = [c for c in get_content(conn, "flashcards") if not unit or c["unit_id"] == unit]
        reviews = {r["card_id"]: dict(r) for r in conn.execute("SELECT * FROM flashcard_reviews").fetchall()}
        now = now_iso()
        due, fresh, later = [], [], []
        for c in cards:
            r = reviews.get(c["id"])
            item = {**c, "review": r}
            if not r:
                fresh.append(item)
            elif r["due"] <= now:
                due.append(item)
            else:
                later.append(item)
        deck = (due + fresh + later)[:limit]
        fc_stats = flashcard_stats(conn)
        return {
            "cards": deck, "due_count": len(due), "fresh_count": len(fresh), "later_count": len(later),
            "total": len(cards), "reviews": reviews,
            "reviewed_today": fc_stats["reviewed_today"], "reviewed_total": fc_stats["reviewed_total"],
        }


@router.post("/api/practice/flashcards/mark")
def mark_flashcard(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    answer = str(body.get("answer") or "").strip()
    if not answer or len(answer) > MAX_ANSWER:
        raise HTTPException(400, f"Write an answer of up to {MAX_ANSWER} characters")
    with get_db() as conn:
        card = _content_item(conn, "flashcards", str(body.get("card_id", "")))
    if not card:
        raise HTTPException(404, "Card not found")
    return mark_answer(card, answer)


@router.post("/api/practice/flashcards/review")
def review_flashcard(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    card_id = str(body.get("card_id", ""))
    rating = str(body.get("rating", "good")).lower()
    ai_score = body.get("ai_score")
    if rating not in ("again", "hard", "good", "easy"):
        raise HTTPException(400, "rating must be again, hard, good or easy")
    if ai_score is not None and (isinstance(ai_score, bool) or not isinstance(ai_score, int) or not 0 <= ai_score <= 10):
        raise HTTPException(400, "ai_score must be a whole number from 0 to 10")
    rating = blend(rating, ai_score)
    with get_db() as conn:
        card = _content_item(conn, "flashcards", card_id)
        if not card:
            raise HTTPException(404, "Card not found")
        existing = conn.execute("SELECT * FROM flashcard_reviews WHERE card_id=?", (card_id,)).fetchone()
        ease = float(existing["ease"]) if existing else 2.5
        interval = float(existing["interval"]) if existing else 0.0
        new_ease, new_interval, delay = _sm2(ease, interval, rating)
        due = (datetime.now(timezone.utc) + timedelta(seconds=delay if delay else 60)).isoformat(timespec="seconds")
        reviews = (int(existing["reviews"]) + 1) if existing else 1
        previous_lapses = int(existing["lapses"]) if existing else 0
        lapses = previous_lapses + (1 if rating == "again" else 0)
        conn.execute(
            """INSERT INTO flashcard_reviews(card_id, ease, interval, due, reviews, lapses, updated_at) VALUES(?,?,?,?,?,?,?)
               ON CONFLICT(card_id) DO UPDATE SET ease=excluded.ease, interval=excluded.interval, due=excluded.due,
                 reviews=excluded.reviews, lapses=excluded.lapses, updated_at=excluded.updated_at""",
            (card_id, new_ease, new_interval, due, reviews, lapses, now_iso()),
        )
        log_activity(conn, "flashcard", f"{(card.get('front') or card_id)[:70]} · {rating}" + ("" if ai_score is None else f" · AI {ai_score}/10"), card["unit_id"])
        plan_completed = complete_for_flashcards(conn)
        fc_stats = flashcard_stats(conn)
        return {
            "card_id": card_id, "rating": rating, "ease": round(new_ease, 2), "interval_days": round(new_interval, 2), "due": due,
            "reviews": reviews, "lapses": lapses, "plan_completed": plan_completed,
            "reviewed_today": fc_stats["reviewed_today"], "reviewed_total": fc_stats["reviewed_total"],
            "reward": latest_reward(conn),
        }


@router.get("/api/attempts")
def list_attempts(tool: str | None = None, scenario_id: str | None = None, limit: int = Query(20, ge=1, le=100)) -> dict[str, Any]:
    with get_db() as conn:
        sql = "SELECT * FROM attempts WHERE 1=1"
        params: list[Any] = []
        if tool:
            sql += " AND tool=?"
            params.append(tool)
        if scenario_id:
            sql += " AND scenario_id=?"
            params.append(scenario_id)
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        rows = conn.execute(sql, params).fetchall()
        return {"attempts": [_attempt_payload(r) for r in rows]}


# ---------------------------------------------------------------------------
# Infinite exam scenarios & clean exam questions
# ---------------------------------------------------------------------------

@router.get("/api/practice/exam")
def exam_questions() -> dict[str, Any]:
    with get_db() as conn:
        questions = get_content(conn, "exam_questions")
        bundles = [attach_paper_documents(b) for b in reversed(get_content(conn, "exam_bundles"))]
        # Checks the Library + materials inbox every time so a newly uploaded past-paper
        # ZIP/PDF is picked up immediately by the scenario generator.
        past_papers = check_papers(conn)
        return {"questions": questions, "bundles": bundles, "past_papers": public_past_papers(past_papers)}


@router.post("/api/practice/generate")
def generate_scenario(body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    tool = str(body.get("tool") or "exam")
    if tool not in ("flowchart", "testplan", "python", "exam"):
        raise HTTPException(400, "tool must be flowchart, testplan, python or exam")
    seed_val = body.get("seed")
    seed_int: int | None = None
    if seed_val is not None:
        try:
            seed_int = int(seed_val)
        except Exception:
            raise HTTPException(400, "seed must be an integer")
    template = body.get("template")
    if template is not None:
        template = str(template).strip()[:80] or None
    with get_db() as conn:
        papers_info = check_papers(conn)
        try:
            result = generate_bundle(conn, seed=seed_int, template=template, tool=tool, papers=papers_info["papers"])
        except ValueError as exc:
            raise HTTPException(400, str(exc))
    scenario = result["bundle"] if tool == "exam" else result[{"flowchart": "flow", "testplan": "testplan", "python": "python"}[tool]]
    return {"tool": tool, "scenario": scenario, "bundle": result["bundle"], "past_papers": public_past_papers(papers_info)}
