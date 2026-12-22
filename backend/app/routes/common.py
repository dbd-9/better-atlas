"""Helpers shared by the route modules."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from ..config import (
    MATERIALS_DIR,
    MAX_MATERIALS_BYTES,
)
from ..db import (
    json_load,
    log_activity,
    now_iso,
)
from ..ingestion import (
    library_bytes,
    uploaded_original_bytes,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _content_item(conn: sqlite3.Connection, kind: str, item_id: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT data FROM content_items WHERE kind=? AND id=?", (kind, item_id)).fetchone()
    return json_load(row["data"]) if row else None


def _attempt_payload(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["payload"] = json_load(d.get("payload"), {})
    d["feedback"] = json_load(d.get("feedback"), {})
    return d


def _save_attempt(conn: sqlite3.Connection, tool: str, scenario_id: str, score: float, payload: Any, feedback: Any, unit_id: str = "") -> dict[str, Any]:
    created = now_iso()
    cur = conn.execute(
        "INSERT INTO attempts(tool, scenario_id, score, payload, feedback, created_at) VALUES(?,?,?,?,?,?)",
        (tool, scenario_id, float(score), json.dumps(payload, ensure_ascii=False), json.dumps(feedback, ensure_ascii=False), created),
    )
    log_activity(conn, f"attempt:{tool}", f"{scenario_id} · {score:g}/10", unit_id)
    return {"id": cur.lastrowid, "created_at": created}


def _storage_info(conn: sqlite3.Connection) -> dict[str, Any]:
    used = library_bytes(conn)
    uploads = uploaded_original_bytes(conn)
    row = conn.execute("SELECT COUNT(*) AS n FROM files").fetchone()
    pending = conn.execute("SELECT COUNT(*) AS n FROM files WHERE sort_status='pending'").fetchone()["n"]
    return {
        "library_bytes": used,
        "uploaded_bytes": uploads,
        "limit_bytes": MAX_MATERIALS_BYTES,
        "file_count": int(row["n"]),
        "pending_sort": int(pending),
        "inbox_path": str(MATERIALS_DIR),
    }
