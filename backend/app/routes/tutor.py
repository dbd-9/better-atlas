"""Tutor routes: suggestions, conversations and chat."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Body, HTTPException

from .. import ai, study_policy
from ..db import (
    get_db,
    json_load,
    log_activity,
    now_iso,
)
from ..mocks import active_sitting
from .common import _content_item

router = APIRouter()


# ---------------------------------------------------------------------------
# Tutor
# ---------------------------------------------------------------------------

@router.get("/api/tutor/suggestions")
def tutor_suggestions() -> dict[str, Any]:
    with get_db() as conn:
        item = _content_item(conn, "tutor_suggestions", "suggestions") or {}
        return {"suggestions": item, "ai": ai.ai_info()}


@router.get("/api/tutor/conversations")
def list_conversations() -> dict[str, Any]:
    with get_db() as conn:
        rows = conn.execute("SELECT id, title, created_at, updated_at FROM conversations ORDER BY updated_at DESC, id DESC LIMIT 40").fetchall()
        return {"conversations": [dict(r) for r in rows]}


@router.get("/api/tutor/conversations/{conversation_id}")
def get_conversation(conversation_id: int) -> dict[str, Any]:
    with get_db() as conn:
        conv = conn.execute("SELECT * FROM conversations WHERE id=?", (conversation_id,)).fetchone()
        if not conv:
            raise HTTPException(404, "Conversation not found")
        msgs = []
        for r in conn.execute("SELECT id, conversation_id, role, content, sources, created_at FROM messages WHERE conversation_id=? ORDER BY id ASC", (conversation_id,)).fetchall():
            d = dict(r)
            d["sources"] = json_load(d.get("sources"), [])
            d["refused"] = d["role"] == "assistant" and d["content"] == study_policy.REFUSAL
            msgs.append(d)
        return {"conversation": dict(conv), "messages": msgs}


@router.delete("/api/tutor/conversations/{conversation_id}")
def delete_conversation(conversation_id: int) -> dict[str, Any]:
    with get_db() as conn:
        conn.execute("DELETE FROM conversations WHERE id=?", (conversation_id,))
        return {"deleted": conversation_id}


@router.post("/api/tutor/chat")
def tutor_chat(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    message = str(body.get("message") or "").strip()
    if not message:
        raise HTTPException(400, "Message required")
    if len(message) > 4000:
        raise HTTPException(400, "Message too long (max 4000 chars)")
    use_web = bool(body.get("use_web", True))
    unit_filter = str(body.get("unit_filter") or "all")
    if unit_filter not in ("all", "unit3", "unit4"):
        unit_filter = "all"
    conversation_id = body.get("conversation_id")
    with get_db() as conn:
        if active_sitting(conn):
            raise HTTPException(409, "Tutor is locked while your mock is running. Finish the sitting first.")
        if conversation_id is not None:
            conv = conn.execute("SELECT * FROM conversations WHERE id=?", (conversation_id,)).fetchone()
            if not conv:
                raise HTTPException(404, "Conversation not found")
        else:
            title = message.strip().replace("\n", " ")[:60] or "New chat"
            cur = conn.execute("INSERT INTO conversations(title, created_at, updated_at) VALUES(?,?,?)", (title, now_iso(), now_iso()))
            conversation_id = cur.lastrowid
        history_rows = conn.execute("SELECT role, content, reasoning FROM messages WHERE conversation_id=? ORDER BY id ASC", (conversation_id,)).fetchall()
        history = [{"role": r["role"], "content": r["content"], "reasoning": r["reasoning"] or ""} for r in history_rows]
        conn.execute("INSERT INTO messages(conversation_id, role, content, sources, created_at) VALUES(?,?,?,?,?)", (conversation_id, "user", message, "[]", now_iso()))
        conn.execute("UPDATE conversations SET updated_at=? WHERE id=?", (now_iso(), conversation_id))
    # Use a fresh connection for the AI call to avoid holding a transaction during network I/O
    with get_db() as conn2:
        result = ai.tutor_reply(conn2, message, history, use_web=use_web, unit_filter=unit_filter)
        cur = conn2.execute(
            "INSERT INTO messages(conversation_id, role, content, sources, reasoning, created_at) VALUES(?,?,?,?,?,?)",
            (conversation_id, "assistant", result["answer"], json.dumps(result["sources"], ensure_ascii=False), result.get("reasoning") or "", now_iso()),
        )
        conn2.execute("UPDATE conversations SET updated_at=? WHERE id=?", (now_iso(), conversation_id))
        log_activity(conn2, "tutor", message[:80], unit_filter if unit_filter != "all" else "")
        msg_row = conn2.execute("SELECT id, conversation_id, role, content, sources, created_at FROM messages WHERE id=?", (cur.lastrowid,)).fetchone()
        assistant = dict(msg_row)
        assistant["sources"] = json_load(assistant["sources"], [])
        assistant["refused"] = result["refused"]
    return {"conversation_id": conversation_id, "message": assistant, "answer": result["answer"], **{k: result[k] for k in ("used_ai", "web_used", "online", "mode", "ai_configured", "ai_error")}}
