"""Library routes: packs, uploads, files, sorting and the inbox scanner."""

from __future__ import annotations

import shutil
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from .. import ai
from ..config import (
    DATA_DIR,
    MATERIALS_DIR,
    ensure_dirs,
)
from ..db import (
    get_db,
    json_load,
)
from ..ingestion import (
    StorageLimitError,
    create_pack,
    heuristic_classify,
    ingest_uploaded_file,
    list_archive_contents,
    refresh_pack,
    reindex_file,
    scan_inbox,
    stored_file_path,
)
from ..setup_imports import sort_starters
from .common import _storage_info

router = APIRouter()


# ---------------------------------------------------------------------------
# Library
# ---------------------------------------------------------------------------

def _pack_dict(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["note"] = d.get("note") or ""
    return d


@router.get("/api/library/overview")
def library_overview() -> dict[str, Any]:
    with get_db() as conn:
        packs = [_pack_dict(r) for r in conn.execute("SELECT * FROM source_packs ORDER BY created_at DESC, rowid DESC").fetchall()]
        unit_counts = {r["unit_id"]: {"count": r["n"], "pending": r["p"]} for r in conn.execute(
            "SELECT unit_id, COUNT(*) AS n, SUM(CASE WHEN sort_status='pending' THEN 1 ELSE 0 END) AS p FROM files GROUP BY unit_id"
        ).fetchall()}
        total_files = sum(v["count"] for v in unit_counts.values())
        pending_total = sum(v["pending"] for v in unit_counts.values())
        return {
            "packs": packs,
            "unit_counts": unit_counts,
            "total_files": total_files,
            "pending_total": pending_total,
            "storage": _storage_info(conn),
            "ai": ai.ai_info(),
            "inbox_path": str(MATERIALS_DIR),
        }


@router.post("/api/library/check-hashes")
def check_library_hashes(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    items = body.get("files")
    if not isinstance(items, list):
        raise HTTPException(400, "files list required")
    candidates: list[tuple[str, str]] = []
    for item in items[:500]:
        if not isinstance(item, dict):
            continue
        digest = str(item.get("sha256") or "").strip().lower()
        name = str(item.get("name") or "").strip()[:300]
        if len(digest) == 64 and all(ch in "0123456789abcdef" for ch in digest):
            candidates.append((name, digest))
    if not candidates:
        return {"duplicates": []}
    unique_hashes = list({d for _, d in candidates})
    placeholders = ",".join("?" for _ in unique_hashes)
    with get_db() as conn:
        rows = conn.execute(
            f"SELECT id, pack_id, name, ext, size, unit_id, assignment, sort_status, sha256, stored_path FROM files WHERE sha256 IN ({placeholders})",
            unique_hashes,
        ).fetchall()
    by_hash: dict[str, dict[str, Any]] = {}
    for r in rows:
        if r["stored_path"] and stored_file_path(r["stored_path"]).exists():
            by_hash[r["sha256"]] = {
                "id": r["id"],
                "pack_id": r["pack_id"],
                "name": r["name"],
                "ext": r["ext"],
                "size": r["size"],
                "unit_id": r["unit_id"],
                "assignment": r["assignment"],
                "sort_status": r["sort_status"],
            }
    dups = [
        {"name": name, "sha256": digest, "existing": by_hash[digest]}
        for name, digest in candidates
        if digest in by_hash
    ]
    return {"duplicates": dups}


@router.get("/api/library/packs")
def list_packs() -> dict[str, Any]:
    return library_overview()


@router.post("/api/library/packs")
def new_pack(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    name = str(body.get("name") or "Upload").strip()[:180] or "Upload"
    kind = str(body.get("kind") or "upload")
    if kind not in ("upload", "folder", "zip", "seed", "setup"):
        kind = "upload"
    with get_db() as conn:
        pack_id = create_pack(conn, name, kind=kind, source_kind="upload", original_filename=body.get("original_filename"))
        row = conn.execute("SELECT * FROM source_packs WHERE id=?", (pack_id,)).fetchone()
        return {"pack": _pack_dict(row)}


@router.post("/api/library/packs/{pack_id}/files")
async def upload_pack_file(pack_id: str, file: UploadFile = File(...), rel_path: str = Form("")) -> dict[str, Any]:
    ensure_dirs()
    with get_db() as conn:
        pack = conn.execute("SELECT * FROM source_packs WHERE id=?", (pack_id,)).fetchone()
        if not pack:
            raise HTTPException(404, "Pack not found")
    filename = Path(file.filename or "upload.bin").name
    if not filename:
        filename = "upload.bin"
    tmp_dir = Path(tempfile.mkdtemp(prefix="atlas_up_", dir=str(DATA_DIR)))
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
                    raise HTTPException(413, "File exceeds the 1 GB single-file upload limit. Use the materials/ inbox folder for huge files.")
                out.write(chunk)
        with get_db() as conn:
            try:
                outcome = ingest_uploaded_file(conn, pack_id, tmp_path, filename, rel_path=rel_path or filename)
            except StorageLimitError as exc:
                raise HTTPException(413, str(exc))
            if pack["kind"] == "setup":
                conn.execute("UPDATE files SET sort_status='pending' WHERE pack_id=?", (pack_id,))
            conn.execute(
                "UPDATE source_packs SET duplicate_count = COALESCE(duplicate_count, 0) + ?, skipped_count = COALESCE(skipped_count, 0) + ? WHERE id=?",
                (outcome.duplicates, outcome.skipped, pack_id),
            )
            files = []
            if outcome.added:
                placeholders = ",".join("?" for _ in outcome.added)
                files = [dict(r) for r in conn.execute(f"SELECT id, name, rel_path, ext, size, unit_id, assignment, topic, doc_type, confidence, sort_status, sort_reason, preview_type FROM files WHERE id IN ({placeholders})", outcome.added).fetchall()]
            return {"outcome": outcome.as_dict(), "files": files}
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@router.post("/api/library/packs/{pack_id}/finalize")
def finalize_pack(pack_id: str, target: str = "auto", use_ai: bool = False) -> dict[str, Any]:
    with get_db() as conn:
        pack = conn.execute("SELECT * FROM source_packs WHERE id=?", (pack_id,)).fetchone()
        if not pack:
            raise HTTPException(404, "Pack not found")
        # Archive containers without their own signal inherit the dominant unit of the files extracted from them.
        unit_rows = conn.execute(
            "SELECT unit_id, COUNT(*) AS n FROM files WHERE pack_id=? AND ext != 'zip' AND unit_id IN ('unit3','unit4') GROUP BY unit_id ORDER BY n DESC",
            (pack_id,),
        ).fetchall()
        if unit_rows:
            dominant = unit_rows[0]["unit_id"]
            # only inherit when one unit clearly dominates (or only one is present)
            if len(unit_rows) == 1 or unit_rows[0]["n"] >= unit_rows[1]["n"] * 2:
                orphans = conn.execute("SELECT id, name FROM files WHERE pack_id=? AND ext='zip' AND unit_id='inbox'", (pack_id,)).fetchall()
                for o in orphans:
                    conn.execute(
                        "UPDATE files SET unit_id=?, assignment='Source pack', topic='Archive pack', doc_type='Archive', confidence=0.8, sort_reason=?, sort_status='pending' WHERE id=?",
                        (dominant, f"Inherited {('Unit 3' if dominant == 'unit3' else 'Unit 4')} from the extracted files inside this archive.", o["id"]),
                    )
                    conn.execute("UPDATE chunks SET unit_id=? WHERE file_id=?", (dominant, o["id"]))
        pending_ids = [
            r["id"]
            for r in conn.execute(
                "SELECT id FROM files WHERE pack_id=? AND (sort_status='pending' OR (sort_status='inbox' AND COALESCE(confidence, 0) < 0.8)) ORDER BY created_at ASC, rowid ASC",
                (pack_id,),
            ).fetchall()
        ]
        ai_updated = 0
        if pack["kind"] == "setup":
            if target not in ("auto", "unit3", "unit4"):
                raise HTTPException(400, "Choose automatic sorting, Unit 3 or Unit 4.")
            ai_updated = sort_starters(conn, pack_id, target, use_ai)
        elif pending_ids:
            ai_updated = ai.classify_files_ai(conn, pending_ids, max_files=40)
        refresh_pack(conn, pack_id, status="ready")
        row = conn.execute("SELECT * FROM source_packs WHERE id=?", (pack_id,)).fetchone()
        # Drop empty duplicate-only/skipped packs so re-uploading doesn't leave 0-file clutter behind.
        if pack["kind"] != "setup" and int(row["file_count"] or 0) == 0:
            dup_count = int(row["duplicate_count"] or 0)
            skip_count = int(row["skipped_count"] or 0)
            conn.execute("DELETE FROM source_packs WHERE id=?", (pack_id,))
            return {"pack": None, "removed_empty_pack": True, "duplicates": dup_count, "skipped": skip_count, "ai_updated": 0}
        conn.execute("UPDATE source_packs SET note=? WHERE id=?", (f"Atlas AI refined {ai_updated} suggestion(s)." if ai_updated else ("Sorted with smart rules — confirm or edit each suggestion." if pending_ids else None), pack_id))
        row = conn.execute("SELECT * FROM source_packs WHERE id=?", (pack_id,)).fetchone()
        return {"pack": _pack_dict(row), "removed_empty_pack": False, "ai_updated": ai_updated}


@router.get("/api/library/files")
def list_files(
    unit: str | None = None,
    status: str | None = None,
    q: str | None = None,
    pack_id: str | None = None,
    limit: int = Query(300, ge=1, le=1000),
) -> dict[str, Any]:
    with get_db() as conn:
        sql = "SELECT id, pack_id, name, rel_path, ext, size, preview_type, status, unit_id, assignment, topic, doc_type, confidence, sort_reason, sort_status, source_kind, meta, created_at FROM files WHERE 1=1"
        params: list[Any] = []
        if unit:
            sql += " AND unit_id=?"
            params.append(unit)
        if status:
            sql += " AND sort_status=?"
            params.append(status)
        if pack_id:
            sql += " AND pack_id=?"
            params.append(pack_id)
        if q:
            sql += " AND (LOWER(name) LIKE ? OR LOWER(rel_path) LIKE ? OR LOWER(assignment) LIKE ? OR LOWER(topic) LIKE ? OR LOWER(text_content) LIKE ?)"
            like = f"%{q.lower()}%"
            params.extend([like] * 5)
        sql += " ORDER BY CASE sort_status WHEN 'pending' THEN 0 WHEN 'inbox' THEN 1 ELSE 2 END, created_at DESC, rowid DESC LIMIT ?"
        params.append(limit)
        rows = conn.execute(sql, params).fetchall()
        files = []
        for r in rows:
            d = dict(r)
            d["meta"] = json_load(d.get("meta"), {})
            files.append(d)
        return {"files": files, "count": len(files)}


@router.get("/api/library/files/{file_id}")
def get_file(file_id: str) -> dict[str, Any]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        if not row:
            raise HTTPException(404, "File not found")
        d = dict(row)
        text = d.pop("text_content", "") or ""
        d["meta"] = json_load(d.get("meta"), {})
        d["preview_text"] = text[:7000]
        d["text_length"] = len(text)
        d["truncated_preview"] = len(text) > 7000
        d["chunk_count"] = conn.execute("SELECT COUNT(*) AS n FROM chunks WHERE file_id=?", (file_id,)).fetchone()["n"]
        pack = conn.execute("SELECT * FROM source_packs WHERE id=?", (d.get("pack_id"),)).fetchone()
        d["pack"] = _pack_dict(pack) if pack else None
        if (d.get("ext") or "").lower() == "zip" or d.get("preview_type") == "archive":
            entries, summary = list_archive_contents(conn, row)
            d["archive_files"] = entries
            d["archive_summary"] = summary
        else:
            from_id = d["meta"].get("from_archive_id")
            from_name = d["meta"].get("from_archive_name")
            if from_id:
                parent = conn.execute("SELECT id, name FROM files WHERE id=?", (from_id,)).fetchone()
                if parent:
                    d["parent_archive"] = {"id": parent["id"], "name": parent["name"]}
                elif from_name:
                    d["parent_archive"] = {"id": None, "name": from_name}
            elif d.get("pack_id"):
                parent = conn.execute(
                    "SELECT id, name FROM files WHERE pack_id=? AND ext='zip' ORDER BY created_at ASC LIMIT 1",
                    (d["pack_id"],),
                ).fetchone()
                if parent:
                    d["parent_archive"] = {"id": parent["id"], "name": parent["name"]}
        return {"file": d}


@router.post("/api/library/files/{file_id}/reindex")
def reindex_library_file(file_id: str) -> dict[str, Any]:
    with get_db() as conn:
        try:
            res = reindex_file(conn, file_id)
        except FileNotFoundError as exc:
            raise HTTPException(404, str(exc))
        return res


@router.get("/api/library/files/{file_id}/download")
def download_file(file_id: str):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        if not row or not row["stored_path"]:
            raise HTTPException(404, "File not found")
        path = stored_file_path(row["stored_path"])
        if not path.exists():
            raise HTTPException(404, "Stored file is missing")
        return FileResponse(path, filename=row["name"], media_type="application/octet-stream")


@router.get("/api/library/files/{file_id}/raw")
def raw_file(file_id: str):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        if not row or not row["stored_path"]:
            raise HTTPException(404, "File not found")
        path = stored_file_path(row["stored_path"])
        if not path.exists():
            raise HTTPException(404, "Stored file is missing")
        return FileResponse(path, filename=row["name"])


@router.patch("/api/library/files/{file_id}")
def update_file(file_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        if not row:
            raise HTTPException(404, "File not found")
        unit_id = body.get("unit_id", row["unit_id"])
        if unit_id not in ("unit3", "unit4", "inbox", "exams"):
            raise HTTPException(400, "unit_id must be unit3, unit4, inbox or exams")
        changed = unit_id != row["unit_id"]
        fallback = (
            "Past exam papers" if unit_id == "exams"
            else f"Unit {unit_id[-1]} materials" if unit_id != "inbox"
            else "General IT & reference"
        )
        assignment = str(body.get("assignment", fallback if changed else row["assignment"]) or "")[:140]
        topic = str(body.get("topic", ("General IT" if unit_id == "inbox" else "") if changed else row["topic"]) or "")[:140]
        doc_type = str(body.get("doc_type", row["doc_type"]) or "")[:80]
        sort_status = body.get("sort_status", row["sort_status"])
        if sort_status not in ("pending", "confirmed", "inbox"):
            sort_status = row["sort_status"]
        if body.get("confirm"):
            sort_status = "confirmed" if unit_id in ("unit3", "unit4", "exams") else "inbox"
        elif unit_id == "exams":
            sort_status = "confirmed"
        elif unit_id == "inbox" and row["sort_status"] == "confirmed":
            sort_status = "inbox"
        conn.execute(
            "UPDATE files SET unit_id=?, assignment=?, topic=?, doc_type=?, sort_status=? WHERE id=?",
            (unit_id, assignment, topic, doc_type, sort_status, file_id),
        )
        conn.execute("UPDATE chunks SET unit_id=? WHERE file_id=?", (unit_id, file_id))
        updated = conn.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        d = dict(updated)
        text = d.pop("text_content", "") or ""
        d["preview_text"] = text[:7000]
        d["meta"] = json_load(d.get("meta"), {})
        return {"file": d}


@router.delete("/api/library/files/{file_id}")
def delete_file(file_id: str) -> dict[str, Any]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        if not row:
            raise HTTPException(404, "File not found")
        conn.execute("DELETE FROM files WHERE id=?", (file_id,))
        if row["stored_path"]:
            try:
                stored_file_path(row["stored_path"]).unlink(missing_ok=True)
            except Exception:
                pass
        if row["pack_id"]:
            refresh_pack(conn, row["pack_id"])
        return {"deleted": file_id}


@router.post("/api/library/confirm")
def confirm_files(body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    ids = body.get("file_ids")
    with get_db() as conn:
        if ids:
            if not isinstance(ids, list):
                raise HTTPException(400, "file_ids must be a list")
            placeholders = ",".join("?" for _ in ids)
            cur = conn.execute(f"UPDATE files SET sort_status='confirmed' WHERE id IN ({placeholders}) AND unit_id IN ('unit3','unit4','exams')", ids)
        else:
            cur = conn.execute("UPDATE files SET sort_status='confirmed' WHERE sort_status='pending' AND unit_id IN ('unit3','unit4','exams')")
        return {"confirmed": cur.rowcount, "storage": _storage_info(conn)}


@router.post("/api/library/reclassify")
def reclassify_files(body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    ids = body.get("file_ids")
    with get_db() as conn:
        if ids:
            rows = conn.execute(f"SELECT * FROM files WHERE id IN ({','.join('?' for _ in ids)})", ids).fetchall()
        else:
            rows = conn.execute("SELECT * FROM files WHERE sort_status IN ('pending','inbox')").fetchall()
        changed = 0
        pending_for_ai: list[str] = []
        for r in rows:
            cls = heuristic_classify(r["name"], r["rel_path"], r["ext"], r["text_content"] or "")
            status = (
                "pending" if cls["unit_id"] in ("unit3", "unit4")
                else "confirmed" if cls["unit_id"] == "exams"
                else "inbox"
            )
            conn.execute(
                "UPDATE files SET unit_id=?, assignment=?, topic=?, doc_type=?, confidence=?, sort_reason=?, sort_status=? WHERE id=?",
                (cls["unit_id"], cls["assignment"], cls["topic"], cls["doc_type"], cls["confidence"], cls["sort_reason"], status, r["id"]),
            )
            conn.execute("UPDATE chunks SET unit_id=? WHERE file_id=?", (cls["unit_id"], r["id"]))
            changed += 1
            if status == "pending":
                pending_for_ai.append(r["id"])
        ai_updated = ai.classify_files_ai(conn, pending_for_ai, max_files=40) if pending_for_ai else 0
        return {"reclassified": changed, "ai_updated": ai_updated}


@router.post("/api/library/scan-inbox")
def scan_library_inbox() -> dict[str, Any]:
    with get_db() as conn:
        result = scan_inbox(conn)
        if result.get("files") and ai.ai_configured():
            pending = [r["id"] for r in conn.execute("SELECT id FROM files WHERE sort_status IN ('pending','inbox') ORDER BY created_at DESC LIMIT 40").fetchall()]
            result["ai_updated"] = ai.classify_files_ai(conn, pending, max_files=40) if pending else 0
        return {**result, "storage": _storage_info(conn)}
