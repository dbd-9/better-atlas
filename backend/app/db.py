from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from .config import DB_PATH, ensure_dirs

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS exam_sessions (
    id TEXT PRIMARY KEY,
    unit_id TEXT NOT NULL,
    label TEXT NOT NULL,
    part TEXT NOT NULL,
    date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    room TEXT NOT NULL DEFAULT '',
    sort INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS unit_marks (
    unit_id TEXT NOT NULL,
    key TEXT NOT NULL,
    value REAL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (unit_id, key)
);

CREATE TABLE IF NOT EXISTS content_items (
    kind TEXT NOT NULL,
    id TEXT NOT NULL,
    sort INTEGER NOT NULL DEFAULT 0,
    data TEXT NOT NULL,
    PRIMARY KEY (kind, id)
);

CREATE TABLE IF NOT EXISTS lesson_progress (
    lesson_id TEXT PRIMARY KEY,
    cards_done INTEGER NOT NULL DEFAULT 0,
    completed INTEGER NOT NULL DEFAULT 0,
    quiz_correct INTEGER NOT NULL DEFAULT 0,
    quiz_total INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS source_packs (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'upload',
    original_filename TEXT,
    created_at TEXT NOT NULL,
    file_count INTEGER NOT NULL DEFAULT 0,
    duplicate_count INTEGER NOT NULL DEFAULT 0,
    skipped_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'ready',
    note TEXT
);

CREATE TABLE IF NOT EXISTS files (
    id TEXT PRIMARY KEY,
    pack_id TEXT,
    name TEXT NOT NULL,
    rel_path TEXT NOT NULL DEFAULT '',
    ext TEXT NOT NULL DEFAULT '',
    size INTEGER NOT NULL DEFAULT 0,
    sha256 TEXT NOT NULL DEFAULT '',
    stored_path TEXT NOT NULL DEFAULT '',
    text_content TEXT NOT NULL DEFAULT '',
    preview_type TEXT NOT NULL DEFAULT 'none',
    status TEXT NOT NULL DEFAULT 'ready',
    unit_id TEXT NOT NULL DEFAULT 'inbox',
    assignment TEXT NOT NULL DEFAULT '',
    topic TEXT NOT NULL DEFAULT '',
    doc_type TEXT NOT NULL DEFAULT '',
    confidence REAL NOT NULL DEFAULT 0,
    sort_reason TEXT NOT NULL DEFAULT '',
    sort_status TEXT NOT NULL DEFAULT 'pending',
    source_kind TEXT NOT NULL DEFAULT 'upload',
    meta TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_files_unit ON files(unit_id);
CREATE INDEX IF NOT EXISTS idx_files_sort ON files(sort_status);
CREATE INDEX IF NOT EXISTS idx_files_sha ON files(sha256);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id TEXT NOT NULL,
    unit_id TEXT NOT NULL DEFAULT 'inbox',
    heading TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL,
    FOREIGN KEY(file_id) REFERENCES files(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_chunks_file ON chunks(file_id);

CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tool TEXT NOT NULL,
    scenario_id TEXT NOT NULL,
    score REAL NOT NULL DEFAULT 0,
    payload TEXT NOT NULL DEFAULT '{}',
    feedback TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attempts_tool ON attempts(tool, scenario_id);

CREATE TABLE IF NOT EXISTS plan_completions (
    date TEXT NOT NULL,
    task_key TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    PRIMARY KEY (date, task_key)
);

CREATE TABLE IF NOT EXISTS activity_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    unit_id TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS coin_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    amount INTEGER NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS focus_blocks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mode TEXT NOT NULL,
    minutes INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    stopped_at TEXT
);

CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    sources TEXT NOT NULL DEFAULT '[]',
    reasoning TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS flashcard_reviews (
    card_id TEXT PRIMARY KEY,
    ease REAL NOT NULL DEFAULT 2.5,
    interval REAL NOT NULL DEFAULT 0,
    due TEXT NOT NULL,
    reviews INTEGER NOT NULL DEFAULT 0,
    lapses INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trap_answers (
    trap_id TEXT PRIMARY KEY,
    correct INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS exam_reviews (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    unit_id TEXT NOT NULL DEFAULT 'unit4',
    kind TEXT NOT NULL DEFAULT 'seeded',
    file_id TEXT,
    summary TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS review_mistakes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    review_id TEXT NOT NULL,
    topic TEXT NOT NULL,
    question TEXT NOT NULL,
    what_happened TEXT NOT NULL,
    why_lost TEXT NOT NULL DEFAULT '',
    fix TEXT NOT NULL,
    marks_lost REAL NOT NULL DEFAULT 0,
    severity TEXT NOT NULL DEFAULT 'medium',
    status TEXT NOT NULL DEFAULT 'open',
    practice_route TEXT NOT NULL DEFAULT '',
    practice_label TEXT NOT NULL DEFAULT '',
    lesson_id TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(review_id) REFERENCES exam_reviews(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_mistakes_review ON review_mistakes(review_id);
CREATE TABLE IF NOT EXISTS mocks (
    id TEXT PRIMARY KEY,
    unit_id TEXT NOT NULL,
    paper_id TEXT NOT NULL,
    template TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    short INTEGER NOT NULL DEFAULT 0,
    paper TEXT NOT NULL,
    sittings TEXT NOT NULL,
    answers TEXT NOT NULL DEFAULT '{}',
    results TEXT NOT NULL DEFAULT '{}',
    attempt_id INTEGER,
    created_at TEXT NOT NULL
);

-- HoldMyHand sessions, annotations, progress, sync and offline lesson records.
CREATE TABLE IF NOT EXISTS hm_sessions (
    id TEXT PRIMARY KEY,
    lesson_id TEXT NOT NULL,
    paper_id TEXT NOT NULL DEFAULT '',
    unit_id TEXT NOT NULL DEFAULT 'unit4',
    mode TEXT NOT NULL DEFAULT 'watch',
    scope TEXT NOT NULL DEFAULT 'full',
    activity_id TEXT NOT NULL DEFAULT '',
    scenario_id TEXT NOT NULL DEFAULT '',
    paper_version TEXT NOT NULL DEFAULT '',
    device_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'in_progress',
    version INTEGER NOT NULL DEFAULT 1,
    timer TEXT NOT NULL DEFAULT '{}',
    state TEXT NOT NULL DEFAULT '{}',
    result TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    submitted_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_hm_sessions_lesson ON hm_sessions(lesson_id);
CREATE INDEX IF NOT EXISTS idx_hm_sessions_status ON hm_sessions(status);

CREATE TABLE IF NOT EXISTS hm_annotations (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    paper_id TEXT NOT NULL DEFAULT '',
    page INTEGER NOT NULL DEFAULT 1,
    kind TEXT NOT NULL DEFAULT 'highlight',
    rect TEXT NOT NULL DEFAULT '{}',
    text TEXT NOT NULL DEFAULT '',
    colour TEXT NOT NULL DEFAULT '',
    layer TEXT NOT NULL DEFAULT 'learner',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(session_id) REFERENCES hm_sessions(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_hm_annotations_session ON hm_annotations(session_id);

CREATE TABLE IF NOT EXISTS hm_progress (
    id TEXT PRIMARY KEY,
    lesson_id TEXT NOT NULL,
    activity_id TEXT NOT NULL DEFAULT '',
    viewed INTEGER NOT NULL DEFAULT 0,
    attempted INTEGER NOT NULL DEFAULT 0,
    solved_with_help INTEGER NOT NULL DEFAULT 0,
    independently_demonstrated INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
    best_estimate REAL,
    updated_at TEXT NOT NULL,
    UNIQUE(lesson_id, activity_id)
);

CREATE TABLE IF NOT EXISTS hm_sync_ops (
    op_id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL DEFAULT '',
    entity TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    payload TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS hm_conflicts (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    device_id TEXT NOT NULL DEFAULT '',
    base_version INTEGER NOT NULL DEFAULT 0,
    local_payload TEXT NOT NULL DEFAULT '{}',
    server_payload TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    resolved INTEGER NOT NULL DEFAULT 0,
    resolution TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS hm_downloads (
    lesson_id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL DEFAULT '',
    version TEXT NOT NULL DEFAULT '',
    size_bytes INTEGER NOT NULL DEFAULT 0,
    manifest TEXT NOT NULL DEFAULT '{}',
    downloaded_at TEXT NOT NULL
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def today_local() -> str:
    return datetime.now().strftime("%Y-%m-%d")


@contextmanager
def get_db() -> Iterator[sqlite3.Connection]:
    ensure_dirs()
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA synchronous=FULL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_schema() -> None:
    with get_db() as conn:
        conn.executescript(SCHEMA)
        # Lightweight migrations for existing local databases.
        msg_cols = {r[1] for r in conn.execute("PRAGMA table_info(messages)").fetchall()}
        if "reasoning" not in msg_cols:
            conn.execute("ALTER TABLE messages ADD COLUMN reasoning TEXT NOT NULL DEFAULT ''")


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {k: row[k] for k in row.keys()}


def json_load(value: str | None, default: Any = None) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except Exception:
        return default


def get_setting(conn: sqlite3.Connection, key: str, default: Any = None) -> Any:
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    if row is None:
        return default
    try:
        return json.loads(row["value"])
    except Exception:
        return row["value"]


def set_setting(conn: sqlite3.Connection, key: str, value: Any) -> None:
    conn.execute(
        "INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, json.dumps(value)),
    )


def get_content(conn: sqlite3.Connection, kind: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, data FROM content_items WHERE kind=? ORDER BY sort ASC, id ASC", (kind,)
    ).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        item = json_load(row["data"], {})
        item.setdefault("id", row["id"])
        out.append(item)
    return out


def log_activity(conn: sqlite3.Connection, kind: str, detail: str = "", unit_id: str = "") -> None:
    conn.execute(
        "INSERT INTO activity_log(kind, detail, unit_id, created_at) VALUES(?,?,?,?)",
        (kind, detail, unit_id, now_iso()),
    )
