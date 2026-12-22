from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

from fastapi import APIRouter, Body, HTTPException

from .. import mocks
from ..db import get_db
from ..game import latest_reward

router = APIRouter()


@contextmanager
def _db() -> Iterator[Any]:
    try:
        with get_db() as conn:
            yield conn
    except mocks.MockError as exc:
        raise HTTPException(exc.status, str(exc))


@router.get("/api/mocks")
def list_mocks() -> dict[str, Any]:
    with _db() as conn:
        return {"mocks": mocks.listing(conn)}


@router.get("/api/mocks/papers")
def list_papers(unit: str = "unit4") -> dict[str, Any]:
    with _db() as conn:
        return {"papers": mocks.papers(conn, unit)}


@router.post("/api/mocks")
def create_mock(body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    with _db() as conn:
        mock_id = mocks.create(conn, str(body.get("unit") or ""), str(body.get("paper_id") or ""), bool(body.get("short")))
        return mocks.view(conn, mock_id)


@router.get("/api/mocks/{mock_id}")
def get_mock(mock_id: str) -> dict[str, Any]:
    with _db() as conn:
        return mocks.view(conn, mock_id)


@router.post("/api/mocks/{mock_id}/start")
def start_sitting(mock_id: str) -> dict[str, Any]:
    with _db() as conn:
        mocks.start(conn, mock_id)
        return mocks.view(conn, mock_id)


@router.post("/api/mocks/{mock_id}/finish")
def finish_sitting(mock_id: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    with _db() as conn:
        mocks.finish(conn, mock_id, body.get("sitting"))
        return mocks.view(conn, mock_id)


@router.put("/api/mocks/{mock_id}/answers")
def save_answer(mock_id: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    with _db() as conn:
        return mocks.save_answer(conn, mock_id, str(body.get("activity") or ""), body.get("text"), body.get("rev"), body.get("done"))


@router.post("/api/mocks/{mock_id}/mark")
def mark_activity(mock_id: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    activity = str(body.get("activity") or "")
    with _db() as conn:
        job = mocks.prepare_mark(conn, mock_id, activity)
    result = job["result"]
    saved = False
    if not result or result["status"] != "marked":
        try:
            result = mocks.run_mark(activity, job, body.get("marks"))
        except mocks.MockError as exc:
            raise HTTPException(exc.status, str(exc))
        with _db() as conn:
            result, saved = mocks.store_mark(conn, mock_id, activity, result)
            if saved:
                return {"result": result, "mock": mocks.view(conn, mock_id), "reward": latest_reward(conn)}
    with _db() as conn:
        return {"result": result, "mock": mocks.view(conn, mock_id)}
