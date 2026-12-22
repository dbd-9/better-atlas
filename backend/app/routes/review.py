"""Post-exam review routes."""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
import tempfile
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, File, Form, HTTPException, UploadFile

from ..config import (
    DATA_DIR,
    ensure_dirs,
)
from ..db import (
    get_db,
    log_activity,
    now_iso,
)
from ..game import latest_reward
from ..ingestion import (
    StorageLimitError,
    create_pack,
    ingest_uploaded_file,
    refresh_pack,
)
from ..review import analyse_with_ai, flowchart_editor_draft, review_payload

router = APIRouter()


# ---------------------------------------------------------------------------
# Post-exam review
# ---------------------------------------------------------------------------

@router.get("/api/review")
def get_review() -> dict[str, Any]:
    with get_db() as conn:
        return review_payload(conn)


@router.get("/api/review/{review_id}/editor")
def review_flowchart_editor(review_id: str, focus: str = "") -> dict[str, Any]:
    draft = flowchart_editor_draft(review_id, focus=focus)
    if not draft:
        raise HTTPException(404, "This review does not have an editable flowchart draft")
    return draft


def _ensure_review_file_ready(conn: sqlite3.Connection, file_id: str, unit_id: str, kind: str) -> None:
    doc_type = "Past exam paper" if kind == "past_paper" else "Marked script"
    topic = "Past exam papers" if kind == "past_paper" else "My marked scripts"
    conn.execute(
        "UPDATE files SET unit_id=?, assignment='Post-exam review', topic=?, doc_type=?, sort_status='confirmed', confidence=1.0, sort_reason='Uploaded to Post-exam review for analysis.' WHERE id=?",
        (unit_id, topic, doc_type, file_id),
    )
    conn.execute("UPDATE chunks SET unit_id=? WHERE file_id=?", (unit_id, file_id))


@router.post("/api/review/upload")
async def upload_review_file(
    file: UploadFile = File(...),
    title: str = Form(""),
    unit_id: str = Form("unit4"),
    kind: str = Form("past_paper"),
    review_title: str = Form(""),
) -> dict[str, Any]:
    ensure_dirs()
    if unit_id not in ("unit3", "unit4"):
        unit_id = "unit4"
    if kind not in ("past_paper", "script"):
        kind = "past_paper"
    filename = Path(file.filename or "upload.pdf").name or "upload.pdf"
    tmp_dir = Path(tempfile.mkdtemp(prefix="atlas_rev_", dir=str(DATA_DIR)))
    tmp_path = tmp_dir / filename
    size = 0
    try:
        with tmp_path.open("wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > 1024 * 1024 * 1024:
                    raise HTTPException(413, "File exceeds the 1 GB upload limit. Put large files in the materials/ inbox and add them from Library.")
                out.write(chunk)
        sha = hashlib.sha256(tmp_path.read_bytes()).hexdigest() if size <= 40 * 1024 * 1024 else ""
        with get_db() as conn:
            file_id: str | None = None
            if sha:
                existing = conn.execute("SELECT id FROM files WHERE sha256=? LIMIT 1", (sha,)).fetchone()
                if existing:
                    file_id = existing["id"]
                    _ensure_review_file_ready(conn, file_id, unit_id, kind)
            if not file_id:
                pack_name = f"Post-exam review · {' / '.join(Path(filename).parts[-2:])}"[:160]
                pack_id = create_pack(conn, pack_name, kind="upload", source_kind="upload", original_filename=filename)
                try:
                    outcome = ingest_uploaded_file(conn, pack_id, tmp_path, filename, rel_path=filename)
                except StorageLimitError as exc:
                    raise HTTPException(413, str(exc))
                refresh_pack(conn, pack_id, status="ready")
                if outcome.added:
                    file_id = outcome.added[0]
                else:
                    row = conn.execute("SELECT id FROM files WHERE sha256=?", (hashlib.sha256(tmp_path.read_bytes()).hexdigest(),)).fetchone()
                    file_id = row["id"] if row else None
                if file_id:
                    _ensure_review_file_ready(conn, file_id, unit_id, kind)
            if not file_id:
                raise HTTPException(400, "Could not store that file")
            display_title = (review_title or title or filename.rsplit(".", 1)[0]).strip()[:120] or filename
            review_id = "rev-" + uuid.uuid4().hex[:10]
            default_summary = (
                "Uploaded past paper. Read it in the Your paper tab, then add the mistakes you made manually or run AI analysis once Online mode and your API key are set."
                if kind == "past_paper" else
                "Uploaded marked script. Read the examiner's marks in the Your paper tab, then add each mistake you made manually or run AI analysis once Online mode and your API key are set."
            )
            conn.execute(
                "INSERT INTO exam_reviews(id, title, unit_id, kind, file_id, summary, created_at) VALUES(?,?,?,?,?,?,?)",
                (review_id, display_title, unit_id, "upload", file_id, default_summary, now_iso()),
            )
            payload = review_payload(conn)
            return {"review_id": review_id, "file_id": file_id, "payload": payload}
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@router.post("/api/review/link")
def link_review_file(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    file_id = str(body.get("file_id") or "")
    if not file_id:
        raise HTTPException(400, "file_id required")
    with get_db() as conn:
        f = conn.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        if not f:
            raise HTTPException(404, "File not found")
        unit_id = body.get("unit_id") if body.get("unit_id") in ("unit3", "unit4") else (f["unit_id"] if f["unit_id"] in ("unit3", "unit4") else "unit4")
        kind = body.get("kind") if body.get("kind") in ("past_paper", "script") else ("script" if "activity" in f["name"].lower() else "past_paper")
        _ensure_review_file_ready(conn, file_id, unit_id, kind)
        title = str(body.get("title") or f["name"].rsplit(".", 1)[0])[:120]
        existing = conn.execute("SELECT id FROM exam_reviews WHERE file_id=?", (file_id,)).fetchone()
        review_id = existing["id"] if existing else "rev-" + uuid.uuid4().hex[:10]
        if not existing:
            conn.execute(
                "INSERT INTO exam_reviews(id, title, unit_id, kind, file_id, summary, created_at) VALUES(?,?,?,?,?,?,?)",
                (review_id, title, unit_id, "upload", file_id, "Added from your Library. Inspect it in the viewer and record the mistakes to fix.", now_iso()),
            )
        return {"review_id": review_id, "payload": review_payload(conn)}


@router.post("/api/review/{review_id}/analyse")
def analyse_review(review_id: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    notes = str(body.get("notes") or "")[:6000]
    with get_db() as conn:
        try:
            result = analyse_with_ai(conn, review_id, notes=notes)
        except ValueError:
            raise HTTPException(404, "Review not found")
        if result.get("analysed"):
            conn.execute("UPDATE exam_reviews SET summary=? WHERE id=?", ("AI analysis added new mistakes — review each card, practise the fix and mark it fixed when you can do it unaided.", review_id))
        return {**result, "payload": review_payload(conn)}


@router.post("/api/review/{review_id}/mistakes")
def add_review_mistake(review_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    with get_db() as conn:
        review = conn.execute("SELECT * FROM exam_reviews WHERE id=?", (review_id,)).fetchone()
        if not review:
            raise HTTPException(404, "Review not found")
        topic = str(body.get("topic") or "General").strip()[:80] or "General"
        question = str(body.get("question") or "").strip()[:140]
        what = str(body.get("what_happened") or "").strip()[:1500]
        fix = str(body.get("fix") or "").strip()[:1500]
        if not question or not fix:
            raise HTTPException(400, "question and fix are required")
        why = str(body.get("why_lost") or "").strip()[:1500]
        try:
            marks = max(0.0, min(30.0, float(body.get("marks_lost") or 0)))
        except Exception:
            marks = 0.0
        severity = body.get("severity") if body.get("severity") in ("high", "medium", "low") else "medium"
        route = str(body.get("practice_route") or "")[:200]
        lesson_id = str(body.get("lesson_id") or "")[:80]
        label = str(body.get("practice_label") or ("Practise this fix" if route else ""))[:80]
        now = now_iso()
        cur = conn.execute(
            """INSERT INTO review_mistakes(review_id, topic, question, what_happened, why_lost, fix, marks_lost, severity, status,
               practice_route, practice_label, lesson_id, source, created_at, updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (review_id, topic, question, what, why, fix, marks, severity, "open", route, label, lesson_id, "Manual entry", now, now),
        )
        row = conn.execute("SELECT * FROM review_mistakes WHERE id=?", (cur.lastrowid,)).fetchone()
        return {"mistake": dict(row), "payload": review_payload(conn)}


@router.patch("/api/review/mistakes/{mistake_id}")
def update_review_mistake(mistake_id: int, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM review_mistakes WHERE id=?", (mistake_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Mistake not found")
        fields = dict(row)
        for key in ("topic", "question", "what_happened", "why_lost", "fix", "practice_route", "practice_label", "lesson_id"):
            if key in body and body[key] is not None:
                fields[key] = str(body[key])[:1500]
        if "marks_lost" in body:
            try:
                fields["marks_lost"] = max(0.0, min(30.0, float(body["marks_lost"] or 0)))
            except Exception:
                pass
        if body.get("severity") in ("high", "medium", "low"):
            fields["severity"] = body["severity"]
        if body.get("status") in ("open", "practising", "fixed"):
            fields["status"] = body["status"]
        conn.execute(
            """UPDATE review_mistakes SET topic=?, question=?, what_happened=?, why_lost=?, fix=?, marks_lost=?, severity=?, status=?,
               practice_route=?, practice_label=?, lesson_id=?, updated_at=? WHERE id=?""",
            (fields["topic"], fields["question"], fields["what_happened"], fields["why_lost"], fields["fix"], fields["marks_lost"], fields["severity"], fields["status"],
             fields["practice_route"], fields["practice_label"], fields["lesson_id"], now_iso(), mistake_id),
        )
        if fields["status"] != row["status"]:
            unit_id = conn.execute("SELECT unit_id FROM exam_reviews WHERE id=?", (row["review_id"],)).fetchone()
            log_activity(conn, "review_mistake", f"{fields['question'][:60]} → {fields['status']}", unit_id["unit_id"] if unit_id else "")
        updated = conn.execute("SELECT * FROM review_mistakes WHERE id=?", (mistake_id,)).fetchone()
        reward = latest_reward(conn) if fields["status"] != row["status"] else None
        return {"mistake": dict(updated), "payload": review_payload(conn), "reward": reward}


@router.delete("/api/review/mistakes/{mistake_id}")
def delete_review_mistake(mistake_id: int) -> dict[str, Any]:
    with get_db() as conn:
        row = conn.execute("SELECT id FROM review_mistakes WHERE id=?", (mistake_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Mistake not found")
        conn.execute("DELETE FROM review_mistakes WHERE id=?", (mistake_id,))
        return {"deleted": mistake_id, "payload": review_payload(conn)}


@router.delete("/api/review/{review_id}")
def delete_review(review_id: str) -> dict[str, Any]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM exam_reviews WHERE id=?", (review_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Review not found")
        if row["kind"] == "seeded":
            raise HTTPException(400, "Seeded reviews cannot be deleted")
        conn.execute("DELETE FROM exam_reviews WHERE id=?", (review_id,))
        return {"deleted": review_id, "payload": review_payload(conn)}
