from __future__ import annotations

import hashlib
import io
import json
import posixpath
import re
import sqlite3
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import (
    LIBRARY_DIR,
    MATERIALS_DIR,
    MAX_CHUNK_CHARS,
    MAX_EXTRACTED_BYTES,
    MAX_MATERIALS_BYTES,
    SEED_ASSETS_DIR,
    ensure_dirs,
)
from .db import get_setting, json_load, now_iso, set_setting
from .exam_papers import classify_exam_paper

MAX_SINGLE_UPLOAD = 1024 * 1024 * 1024  # 1 GB per individual upload request
MAX_TEXT_CHARS = 1_200_000
MAX_CHUNKS_PER_FILE = 750
MAX_ZIP_DEPTH = 4
MAX_ZIP_ENTRIES = 4000
MAX_ZIP_ENTRY_SIZE = 300 * 1024 * 1024


class StorageLimitError(Exception):
    pass


@dataclass
class PackOutcome:
    pack_id: str
    added: list[str] = field(default_factory=list)
    duplicates: int = 0
    skipped: int = 0
    notes: list[str] = field(default_factory=list)
    duplicate_files: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "pack_id": self.pack_id,
            "added": len(self.added),
            "file_ids": self.added,
            "duplicates": self.duplicates,
            "skipped": self.skipped,
            "notes": self.notes[:20],
            "duplicate_files": self.duplicate_files[:50],
        }


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def _clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _decode_bytes(data: bytes) -> str:
    for encoding in ("utf-8", "utf-16", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _parse_pdf(path: Path) -> tuple[str, str, dict[str, Any]]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    parts: list[str] = []
    for page in reader.pages:
        try:
            parts.append(page.extract_text() or "")
        except Exception:
            continue
    text = _clean_text("\n\n".join(parts))
    meta = {"pages": len(reader.pages), "scanned": len(text) < 40}
    return text, "text" if text else "none", meta


def _parse_docx(path: Path) -> tuple[str, str, dict[str, Any]]:
    from docx import Document

    doc = Document(str(path))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    return _clean_text("\n".join(parts)), "text", {"tables": len(doc.tables)}


def _parse_pptx(path: Path) -> tuple[str, str, dict[str, Any]]:
    from pptx import Presentation

    prs = Presentation(str(path))
    parts: list[str] = []
    for idx, slide in enumerate(prs.slides, 1):
        parts.append(f"--- Slide {idx} ---")
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text and shape.text.strip():
                parts.append(shape.text.strip())
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    parts.append(" | ".join(c.text.strip() for c in row.cells))
        try:
            if slide.has_notes_slide:
                notes = slide.notes_slide.notes_text_frame.text.strip()
                if notes:
                    parts.append(f"Speaker notes: {notes}")
        except Exception:
            pass
    return _clean_text("\n".join(parts)), "text", {"slides": len(prs.slides)}


def _parse_xlsx(path: Path) -> tuple[str, str, dict[str, Any]]:
    from openpyxl import load_workbook

    wb = load_workbook(str(path), read_only=True, data_only=True)
    parts: list[str] = []
    sheet_count = len(wb.sheetnames)
    for ws in wb.worksheets[:40]:
        parts.append(f"--- Sheet: {ws.title} ---")
        row_count = 0
        for row in ws.iter_rows(values_only=True):
            vals = [str(v).strip() for v in row if v is not None and str(v).strip() != ""]
            if vals:
                parts.append(" | ".join(vals))
                row_count += 1
            if row_count >= 400 or sum(len(x) for x in parts) > 200_000:
                break
        if sum(len(x) for x in parts) > 220_000:
            break
    try:
        wb.close()
    except Exception:
        pass
    return _clean_text("\n".join(parts)), "text", {"sheets": sheet_count}


def _parse_rtf(data: bytes) -> tuple[str, str, dict[str, Any]]:
    from striprtf.striprtf import rtf_to_text

    raw = _decode_bytes(data)
    try:
        text = rtf_to_text(raw, errors="ignore")
    except Exception:
        text = re.sub(r"\\[a-z]+-?\d* ?|[{}]", "", raw)
    return _clean_text(text), "text", {"format": "RTF"}


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _parse_project_xml(data: bytes) -> tuple[str, str, dict[str, Any]]:
    import xml.etree.ElementTree as ET

    raw = _decode_bytes(data)
    try:
        root = ET.fromstring(raw)
    except Exception:
        return _clean_text(raw[:80_000]), "text", {"format": "XML (unparsed)"}
    if _local_name(root.tag) != "Project":
        # Generic XML: readable text
        text = re.sub(r"<[^>]+>", " ", raw)
        return _clean_text(re.sub(r"\s+", " ", text))[:80_000], "text", {"format": "XML"}

    def child_text(parent: ET.Element, name: str) -> str:
        for child in parent:
            if _local_name(child.tag) == name and child.text:
                return child.text.strip()
        return ""

    tasks: list[dict[str, str]] = []
    resources: dict[str, str] = {}
    assignments: list[tuple[str, str]] = []
    for elem in root.iter():
        tag = _local_name(elem.tag)
        if tag == "Resource":
            uid = child_text(elem, "UID")
            resources[uid] = child_text(elem, "Name")
        elif tag == "Assignment":
            assignments.append((child_text(elem, "TaskUID"), child_text(elem, "ResourceUID")))
    for elem in root.iter():
        if _local_name(elem.tag) == "Task":
            name = child_text(elem, "Name")
            if not name:
                continue
            tasks.append(
                {
                    "uid": child_text(elem, "UID"),
                    "name": name,
                    "start": child_text(elem, "Start")[:10],
                    "finish": child_text(elem, "Finish")[:10],
                    "duration": child_text(elem, "Duration"),
                    "percent": child_text(elem, "PercentComplete"),
                    "milestone": child_text(elem, "Milestone"),
                    "resources": child_text(elem, "ResourceNames") or "; ".join(
                        resources.get(r, "") for t, r in assignments if t == child_text(elem, "UID")
                    ),
                    "notes": child_text(elem, "Notes"),
                }
            )
    lines = [
        f"MS Project XML plan: {child_text(root, 'Name') or child_text(root, 'Title') or 'Untitled'}",
        f"Start: {child_text(root, 'StartDate')[:10]} · Finish: {child_text(root, 'FinishDate')[:10]}",
        "",
        "Tasks:",
    ]
    for t in tasks:
        if t["uid"] == "0" and t["name"].lower() in ("project summary", "summary"):
            continue
        ms = " (milestone)" if t["milestone"] == "1" else ""
        res = f" · Resource: {t['resources']}" if t["resources"] else " · Resource: unassigned"
        pct = f" · {t['percent']}% complete" if t["percent"] else ""
        lines.append(
            f"- {t['name']}{ms} | {t['start']} → {t['finish']} | duration {t['duration'] or '?'}{pct}{res}"
            + (f" | Notes: {t['notes']}" if t["notes"] else "")
        )
    if resources:
        lines.append("\nResources:")
        for uid, name in resources.items():
            if name:
                lines.append(f"- {name}")
    meta = {"format": "MS Project XML", "tasks": len(tasks), "resources": len(resources)}
    return _clean_text("\n".join(lines)), "text", meta


def _parse_mpp(data: bytes) -> tuple[str, str, dict[str, Any]]:
    """Best-effort readable extraction from a binary .mpp file.

    MPP is an OLE compound file without a simple cross-platform reader. We pull
    printable ASCII and UTF-16LE strings (task/resource names) so the plan is still
    searchable and readable in the library. For full fidelity, XML export is ideal.
    """
    strings: list[str] = []
    # UTF-16LE runs
    for m in re.finditer(rb"(?:[\x20-\x7e]\x00){3,80}", data):
        try:
            s = m.group(0).decode("utf-16-le").strip()
        except Exception:
            continue
        strings.append(s)
    # ASCII runs
    for m in re.finditer(rb"[\x20-\x7e]{4,80}", data):
        strings.append(m.group(0).decode("ascii", errors="ignore").strip())
    stop = {
        "microsoft", "project", "root entry", "summaryinformation", "documentsummaryinformation",
        "table", "contents", "view", "compobj", "props", "name", "tasks", "resources",
    }
    seen: set[str] = set()
    useful: list[str] = []
    for s in strings:
        low = s.lower().strip()
        if not s or low in stop or len(s) < 3:
            continue
        if not re.search(r"[A-Za-z]{3}", s):
            continue
        if low in seen:
            continue
        # Filter obvious OLE noise
        if any(tok in low for tok in ("msproject", "exchange", "office", "http://", "schemas.")):
            continue
        seen.add(low)
        useful.append(s.strip())
        if len(useful) >= 180:
            break
    text = "MS Project (.mpp) — readable extract\n\n" + "\n".join(f"- {s}" for s in useful)
    meta = {"format": "MS Project MPP", "extracted_strings": len(useful), "note": "Best-effort text extract. Export as XML for full task/resource structure."}
    return _clean_text(text), "text", meta


def parse_file(path: Path, ext: str, data: bytes | None = None) -> tuple[str, str, dict[str, Any]]:
    ext = ext.lower().lstrip(".")
    try:
        if ext == "pdf":
            text, ptype, meta = _parse_pdf(path)
        elif ext == "docx":
            text, ptype, meta = _parse_docx(path)
        elif ext == "pptx":
            text, ptype, meta = _parse_pptx(path)
        elif ext in ("xlsx", "xlsm"):
            text, ptype, meta = _parse_xlsx(path)
        elif ext == "rtf":
            text, ptype, meta = _parse_rtf(data if data is not None else path.read_bytes())
        elif ext == "mpp":
            text, ptype, meta = _parse_mpp(data if data is not None else path.read_bytes())
        elif ext == "xml":
            text, ptype, meta = _parse_project_xml(data if data is not None else path.read_bytes())
        elif ext in ("png", "jpg", "jpeg", "webp", "gif", "bmp", "heic", "svg"):
            text, ptype, meta = "", "image", {"format": ext.upper()}
        elif ext == "zip":
            text, ptype, meta = "", "archive", {"format": "ZIP archive"}
        elif ext in ("txt", "md", "csv", "tsv", "json", "py", "js", "ts", "html", "css", "java", "cs", "sql", "log", "yaml", "yml", "ini"):
            raw = data if data is not None else path.read_bytes()
            text, ptype, meta = _clean_text(_decode_bytes(raw)), "text", {"format": ext.upper()}
        else:
            raw = data if data is not None else path.read_bytes()
            if b"\x00" in raw[:4000]:
                text, ptype, meta = "", "none", {"format": ext.upper() or "Binary", "note": "No preview parser for this format — stored for download."}
            else:
                text, ptype, meta = _clean_text(_decode_bytes(raw)), "text", {"format": ext.upper() or "Text"}
    except Exception as exc:  # Parsing must never break ingestion
        return "", "none", {"parse_error": f"{type(exc).__name__}: {exc}"[:300]}
    if len(text) > MAX_TEXT_CHARS:
        meta["truncated"] = True
        text = text[:MAX_TEXT_CHARS]
    return text, ptype, meta


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------

def chunk_text(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    text = _clean_text(text)
    if not text:
        return []
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        if len(para) > max_chars:
            if current:
                chunks.append(current.strip())
                current = ""
            # split long paragraph into sentences/words
            sentences = re.split(r"(?<=[.!?])\s+|\n", para)
            buf = ""
            for sent in sentences:
                sent = sent.strip()
                if not sent:
                    continue
                if len(sent) > max_chars:
                    if buf:
                        chunks.append(buf.strip())
                        buf = ""
                    for i in range(0, len(sent), max_chars):
                        chunks.append(sent[i : i + max_chars].strip())
                elif len(buf) + len(sent) + 1 <= max_chars:
                    buf = f"{buf} {sent}".strip()
                else:
                    chunks.append(buf.strip())
                    buf = sent
            if buf:
                chunks.append(buf.strip())
        elif len(current) + len(para) + 2 <= max_chars:
            current = f"{current}\n\n{para}".strip()
        else:
            if current:
                chunks.append(current.strip())
            current = para
        if len(chunks) >= MAX_CHUNKS_PER_FILE:
            break
    if current and len(chunks) < MAX_CHUNKS_PER_FILE:
        chunks.append(current.strip())
    return chunks[:MAX_CHUNKS_PER_FILE]


# ---------------------------------------------------------------------------
# Heuristic classification (fallback + starting suggestion)
# ---------------------------------------------------------------------------

U3_STRONG = [
    "unit 3", "unit3", "u3", "31770", "planning and management", "planning & management",
    "project initiation", "project_initiation", "pid", "gantt", "checkpoint", "sponsor",
    "smart objective", "smart objectives", "project checkpoint", "risk matrix", "communication plan",
    "resource list", "cost plan", "part a", "part b", "project_management", "project management",
]
U4_STRONG = [
    "unit 4", "unit4", "u4", "31771", "software design and development", "software design & development",
    "flowchart", "pseudocode", "psuedocode", "test plan", "testplan", "solar", "quotation", "roof",
    "activity 1", "activity1", "activity 2", "activity2", "activity 3", "activity3", "activity 4",
    "activity4", "activity 5", "activity5", "examiner report", "panel", "inverter",
    "bcs", "evaluation", "quotation.txt",
]

DOC_TYPE_BY_EXT = {
    "pdf": "PDF document", "docx": "Word document", "doc": "Word document (legacy)",
    "pptx": "Presentation", "ppt": "Presentation (legacy)", "xlsx": "Spreadsheet",
    "xlsm": "Spreadsheet", "xls": "Spreadsheet (legacy)", "csv": "CSV data",
    "txt": "Text notes", "md": "Markdown notes", "rtf": "Rich text template",
    "py": "Python code", "zip": "Archive", "xml": "Project XML", "mpp": "MS Project plan",
    "png": "Image", "jpg": "Image", "jpeg": "Image", "webp": "Image", "json": "JSON data",
}


def heuristic_classify(name: str, rel_path: str, ext: str, text: str) -> dict[str, Any]:
    ext = ext.lower().lstrip(".")
    name_l = name.lower()
    rel_l = rel_path.lower()
    both_l = f"{rel_l} {name_l}"
    text_l = (text or "")[:5000].lower()
    full_l = f"{both_l} {name_l} {text_l}"

    # Genuine Pearson past-paper booklets live in their own Exam papers section.
    exam = classify_exam_paper(name, rel_path, ext, text)
    if exam:
        return exam

    # Explicit single-unit pins in filename/path (e.g. "Unit 3 Revision Guide.pdf")
    name_has_u3 = bool(re.search(r"\b(?:unit\s*3|u3|31770h?)\b", both_l))
    name_has_u4 = bool(re.search(r"\b(?:unit\s*4|u4|31771h?)\b", both_l))
    single_unit_pinned = name_has_u3 ^ name_has_u4

    # Full multi-unit textbooks & general IT/CS reference books -> Inbox (General, searchable by Tutor)
    if not single_unit_pinned:
        textbook_name = re.search(
            r"\b(?:student\s*book|text\s*book|textbook|course\s*book|coursebook|complete\s+guide|handbook|all\s+units|specification|syllabus)\b",
            both_l,
        )
        toc_window = (text or "")[:60_000].lower()
        distinct_units = {int(n) for n in re.findall(r"\bunit\s+(\d{1,2})\b", toc_window) if 1 <= int(n) <= 23}
        multi_unit_text = len(distinct_units) >= 3 and any(n not in (3, 4) for n in distinct_units)
        if textbook_name or multi_unit_text:
            return {
                "unit_id": "inbox",
                "assignment": "Textbooks & general reference",
                "topic": "All units · General IT",
                "doc_type": "Textbook / Reference",
                "confidence": 0.92,
                "sort_reason": "Full multi-unit textbook or general CS reference — stored in Inbox (General) so Atlas Tutor can search it across all units.",
            }

    # Explicit other-unit coursework signals (general / other units — keep in Inbox)
    if re.search(r"\bunit\s*(1|2|5|6|7|8|9|10|11|12|13|14|15|16|17|18|19|20|21|22|23)\b", both_l) and not re.search(r"\bunit\s*[34]\b", both_l):
        return {
            "unit_id": "inbox", "assignment": "General IT & reference", "topic": "Other units · General IT",
            "doc_type": DOC_TYPE_BY_EXT.get(ext, ext.upper() or "File"), "confidence": 0.72,
            "sort_reason": "Covers another unit or general IT — stored in Inbox (General).",
        }

    def score(words: list[str]) -> tuple[float, list[str]]:
        total = 0.0
        hits: list[str] = []
        for w in words:
            in_name = w in both_l
            count_text = min(full_l.count(w), 4)
            if in_name:
                total += 4 + 0.5 * count_text
                hits.append(w)
            elif count_text:
                total += 0.7 * count_text
                hits.append(w)
        return total, hits

    s3, hits3 = score(U3_STRONG)
    s4, hits4 = score(U4_STRONG)

    # A generic "Marks.pdf" may belong to either unit. Prefer explicit unit IDs
    # and scoring scales over the weaker topic hints, including in extracted text.
    signals = re.sub(r"[_-]+", " ", f"{both_l} {text_l}")
    strong3 = re.search(r"\b(?:unit\s*3|u3|31770h?)\b|\b\d{1,2}\s*/\s*66\b", signals)
    strong4 = re.search(r"\b(?:unit\s*4|u4|31771h?)\b|\b\d{1,2}\s*/\s*68\b", signals)
    if strong3 and not strong4:
        s3 = max(s3, s4 + 10)
        hits3.append(strong3[0])
    if strong4 and not strong3:
        s4 = max(s4, s3 + 10)
        hits4.append(strong4[0])
    if ext in ("mpp", "xml") and ("gantt" in both_l or "project" in text_l[:500] or "task" in text_l[:2000]):
        s3 += 4

    if s3 == 0 and s4 == 0:
        return {
            "unit_id": "inbox", "assignment": "General IT & reference", "topic": "General IT",
            "doc_type": DOC_TYPE_BY_EXT.get(ext, (ext.upper() + " file") if ext else "File"),
            "confidence": 0.3,
            "sort_reason": "No single-unit signal — stored in Inbox (General) where you can keep or re-file it.",
        }

    unit = "unit3" if s3 > s4 else "unit4" if s4 > s3 else ("unit3" if "unit 3" in both_l or "u3" in both_l or "31770" in both_l else "unit4")
    margin = abs(s3 - s4)
    conf = 0.55 + min(0.35, margin * 0.04 + (0.08 if max(s3, s4) >= 8 else 0))
    if strong3 and strong4:
        conf = min(conf, 0.6)
    hits = hits3 if unit == "unit3" else hits4
    assignment = "Unit 3 materials"
    topic = "General"
    doc_type = DOC_TYPE_BY_EXT.get(ext, (ext.upper() + " file") if ext else "File")

    is_mock = ext == "zip" and "mock" in both_l
    is_mock = is_mock or "mock" in name_l or "past paper" in name_l or ("31770h" in name_l and "part" in name_l)
    if "examiner" in both_l or "pef" in both_l or "examiner" in text_l[:1200] or re.search(r"3177[01]h?_2\d{3}_er", both_l):
        assignment = "Examiner report"
        topic = "Examiner insights"
        doc_type = "Examiner report"
    elif is_mock:
        assignment = "Mock exam / past paper"
        topic = "Exam practice"
        doc_type = "Mock exam pack" if ext == "zip" else ("Past paper" if ext == "pdf" else doc_type)
    elif unit == "unit4":
        if "activity 1" in both_l or "activity1" in both_l or "flowchart" in both_l:
            assignment, topic = "Activity 1 · Flowchart", "Flowcharts"
        elif "activity 2" in both_l or "activity2" in both_l or "pseudocode" in both_l or "psuedocode" in both_l:
            assignment, topic = "Activity 2 · Pseudocode", "Pseudocode"
        elif "activity 3" in both_l or "activity3" in both_l or "test plan" in both_l or "testplan" in both_l:
            assignment, topic = "Activity 3 · Test plan", "Test plans"
        elif "testing" in both_l or "activity4testing" in both_l:
            assignment, topic = "Activity 4 · Testing evidence", "Testing"
        elif "activity 5" in both_l or "activity5" in both_l or "evaluation" in both_l:
            assignment, topic = "Activity 5 · Evaluation", "Evaluation"
        elif "activity 4" in both_l or "activity4" in both_l or ext == "py" or "quotation.txt" in full_l:
            assignment, topic = "Activity 4 · Program", "Python"
        elif "solar" in full_l or "roof" in full_l or "inverter" in full_l or "quotation" in full_l:
            assignment, topic = "Solar quotation scenario", "Scenario"
        else:
            assignment, topic = "Unit 4 materials", "General"
    else:
        if "project initiation" in full_l or "project_initiation" in both_l or "pid" in both_l or "projectinit" in both_l:
            assignment, topic = "Part A · PID", "PID"
            if ext == "rtf" or "template" in both_l:
                doc_type = "Template"
        elif "gantt" in full_l or "resource" in both_l or "cost" in both_l or ext in ("mpp", "xml"):
            assignment, topic = "Part A · Planning (Gantt, resources, cost)", "Gantt & cost planning"
            if ext == "mpp":
                doc_type = "MS Project plan"
            elif ext == "xml":
                doc_type = "Project XML plan"
        elif "checkpoint" in full_l:
            assignment, topic = "Part B · Checkpoint report", "Checkpoint report"
            if ext == "rtf":
                doc_type = "Template"
        elif "email" in full_l and unit == "unit3":
            assignment, topic = "Part B · Sponsor email", "Sponsor email"
            if ext == "rtf":
                doc_type = "Template"
        elif "template" in both_l:
            assignment, topic = "Templates", "Templates"
            doc_type = "Template"
        else:
            assignment, topic = "Unit 3 materials", "General"

    if re.search(r"\b(?:marks?|results?|grades?)\b", name_l.replace("_", " ")):
        assignment, topic, doc_type = "Marks & feedback", "Marks breakdown", "Marks report"
    if ext == "zip":
        doc_type = "Archive"
    hit_text = ", ".join(dict.fromkeys(hits))[:120]
    reason = f"Matched {('Unit 3' if unit == 'unit3' else 'Unit 4')} signals in name/content: {hit_text}" if hit_text else "Matched unit keywords."
    return {
        "unit_id": unit, "assignment": assignment, "topic": topic, "doc_type": doc_type,
        "confidence": round(conf, 2), "sort_reason": reason,
    }


# ---------------------------------------------------------------------------
# Storage helpers
# ---------------------------------------------------------------------------

def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stored_file_path(stored_path: str) -> Path:
    return LIBRARY_DIR / stored_path


def library_bytes(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT COALESCE(SUM(size), 0) AS n FROM files").fetchone()
    return int(row["n"] or 0)


def uploaded_original_bytes(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT COALESCE(SUM(size), 0) AS n FROM files WHERE source_kind='upload' AND json_extract(meta, '$.original_upload') = 1"
    ).fetchone()
    return int(row["n"] or 0)


def create_pack(conn: sqlite3.Connection, name: str, kind: str = "upload", source_kind: str = "upload", original_filename: str | None = None) -> str:
    pack_id = "pk_" + uuid.uuid4().hex[:12]
    conn.execute(
        "INSERT INTO source_packs(id, name, kind, original_filename, created_at, status) VALUES(?,?,?,?,?,?)",
        (pack_id, name[:200], kind, original_filename, now_iso(), "processing"),
    )
    return pack_id


def refresh_pack(conn: sqlite3.Connection, pack_id: str, status: str | None = None) -> None:
    row = conn.execute("SELECT COUNT(*) AS n FROM files WHERE pack_id=?", (pack_id,)).fetchone()
    conn.execute("UPDATE source_packs SET file_count=?, status=COALESCE(?, status) WHERE id=?", (int(row["n"]), status, pack_id))


def _find_existing_by_sha(conn: sqlite3.Connection, digest: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT id, pack_id, name, rel_path, ext, size, unit_id, assignment, sort_status, preview_type, stored_path FROM files WHERE sha256=? LIMIT 1",
        (digest,),
    ).fetchone()
    if not row:
        return None
    if not row["stored_path"] or not stored_file_path(row["stored_path"]).exists():
        return None
    return {
        "id": row["id"],
        "pack_id": row["pack_id"],
        "name": row["name"],
        "rel_path": row["rel_path"],
        "ext": row["ext"],
        "size": row["size"],
        "unit_id": row["unit_id"],
        "assignment": row["assignment"],
        "sort_status": row["sort_status"],
        "preview_type": row["preview_type"],
    }


def _insert_file(
    conn: sqlite3.Connection,
    *,
    pack_id: str,
    name: str,
    rel_path: str,
    ext: str,
    data: bytes,
    source_kind: str,
    sort_status: str,
    meta_extra: dict[str, Any] | None = None,
    existing_hashes: set[str],
) -> tuple[str | None, dict[str, Any] | None]:
    sha = _sha(data)
    if sha in existing_hashes:
        return None, _find_existing_by_sha(conn, sha)
    existing = _find_existing_by_sha(conn, sha)
    if existing:
        existing_hashes.add(sha)
        return None, existing

    file_id = "f_" + uuid.uuid4().hex[:16]
    ext_clean = ext.lower().lstrip(".")
    suffix = f".{ext_clean}" if ext_clean else ""
    stored_name = f"{file_id}{suffix}"
    ensure_dirs()
    dest = LIBRARY_DIR / stored_name
    dest.write_bytes(data)

    text, preview_type, meta = parse_file(dest, ext_clean, data=data)
    cls = heuristic_classify(name, rel_path, ext_clean, text)
    meta = {**meta, **(cls.get("meta") or {}), **(meta_extra or {})}
    if source_kind == "seed":
        sort_status_actual = "confirmed" if cls["unit_id"] in ("unit3", "unit4", "exams") else "inbox"
        cls["sort_reason"] = f"Preloaded official/mock seed — {cls['sort_reason']}"
    elif cls["unit_id"] == "exams":
        sort_status_actual = "confirmed"
    else:
        sort_status_actual = sort_status if cls["unit_id"] in ("unit3", "unit4") else "inbox"

    conn.execute(
        """
        INSERT INTO files(id, pack_id, name, rel_path, ext, size, sha256, stored_path, text_content, preview_type,
                          status, unit_id, assignment, topic, doc_type, confidence, sort_reason, sort_status, source_kind, meta, created_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            file_id, pack_id, name[:300], rel_path[:800], ext_clean, len(data), sha, stored_name, text, preview_type,
            "ready", cls["unit_id"], cls["assignment"], cls["topic"], cls["doc_type"], float(cls["confidence"]),
            cls["sort_reason"], sort_status_actual, source_kind, json.dumps(meta, ensure_ascii=False), now_iso(),
        ),
    )
    chunks = chunk_text(text)
    for idx, chunk in enumerate(chunks):
        conn.execute(
            "INSERT INTO chunks(file_id, unit_id, heading, content) VALUES(?,?,?,?)",
            (file_id, cls["unit_id"], f"{name} · part {idx + 1}" if len(chunks) > 1 else name, chunk),
        )
    existing_hashes.add(sha)
    return file_id, None


def _is_junk_filename(name: str) -> bool:
    return (
        name in (".DS_Store", "Thumbs.db", "desktop.ini")
        or name.startswith("._")
        or name.startswith("~$")
    )


def _clean_zip_member(member: str) -> str | None:
    member = member.replace("\\", "/")
    if not member or member.endswith("/"):
        return None
    parts = [p for p in member.split("/") if p not in ("", ".")]
    if not parts:
        return None
    if any(p == ".." for p in parts):
        return None
    if parts[0] == "__MACOSX" or _is_junk_filename(parts[-1]):
        return None
    if member.startswith("/") or re.match(r"^[A-Za-z]:", member):
        return None
    return "/".join(parts)


def ingest_bytes(
    conn: sqlite3.Connection,
    *,
    pack_id: str,
    name: str,
    rel_path: str,
    data: bytes,
    source_kind: str = "upload",
    sort_status: str = "pending",
    outcome: PackOutcome | None = None,
    archive_depth: int = 0,
    existing_hashes: set[str] | None = None,
    extracted_budget: dict[str, int] | None = None,
    from_archive: tuple[str, str] | None = None,
) -> PackOutcome:
    if outcome is None:
        outcome = PackOutcome(pack_id=pack_id)
    if existing_hashes is None:
        existing_hashes = set()
    if extracted_budget is None:
        extracted_budget = {"remaining": MAX_EXTRACTED_BYTES}
    ext = Path(name).suffix.lower().lstrip(".")
    archive_meta: dict[str, Any] = {}
    if from_archive:
        archive_meta["from_archive_id"] = from_archive[0]
        archive_meta["from_archive_name"] = from_archive[1]

    if ext == "zip":
        if archive_depth >= MAX_ZIP_DEPTH:
            outcome.skipped += 1
            outcome.notes.append(f"Skipped {name}: nested archives deeper than {MAX_ZIP_DEPTH} levels.")
            return outcome
        # Keep the original archive as a library record too
        archive_id, existing_archive = _insert_file(
            conn, pack_id=pack_id, name=name, rel_path=rel_path, ext="zip", data=data,
            source_kind=source_kind, sort_status=sort_status,
            meta_extra={"original_upload": archive_depth == 0, "extracted": archive_depth > 0, "archive": True, **archive_meta},
            existing_hashes=existing_hashes,
        )
        if archive_id is None:
            outcome.duplicates += 1
            if existing_archive:
                outcome.duplicate_files.append({"name": name, "existing_id": existing_archive["id"], "existing_name": existing_archive["name"], "unit_id": existing_archive["unit_id"]})
        else:
            outcome.added.append(archive_id)
        try:
            zf = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            outcome.skipped += 1
            outcome.notes.append(f"{name}: invalid ZIP archive — kept as a downloadable file.")
            return outcome
        prefix = posixpath.dirname(rel_path) if rel_path else ""
        archive_entries: list[dict[str, Any]] = []
        parent_ref = (archive_id, name) if archive_id else (existing_archive["id"], existing_archive["name"]) if existing_archive else from_archive
        with zf:
            infos = zf.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                outcome.skipped += len(infos) - MAX_ZIP_ENTRIES
                outcome.notes.append(f"{name}: more than {MAX_ZIP_ENTRIES} entries — extra entries skipped.")
                infos = infos[:MAX_ZIP_ENTRIES]
            for info in infos:
                clean = _clean_zip_member(info.filename)
                if not clean:
                    continue
                entry_name = posixpath.basename(clean)
                entry_ext = Path(entry_name).suffix.lower().lstrip(".")
                if info.flag_bits & 0x1:
                    outcome.skipped += 1
                    outcome.notes.append(f"{clean}: password-protected entry skipped.")
                    archive_entries.append({"name": entry_name, "rel_path": clean, "ext": entry_ext, "size": info.file_size, "sha256": "", "status": "skipped", "file_id": None, "note": "Password-protected"})
                    continue
                if info.file_size > MAX_ZIP_ENTRY_SIZE:
                    outcome.skipped += 1
                    outcome.notes.append(f"{clean}: larger than 300 MB entry limit — skipped.")
                    archive_entries.append({"name": entry_name, "rel_path": clean, "ext": entry_ext, "size": info.file_size, "sha256": "", "status": "skipped", "file_id": None, "note": "Exceeds 300 MB limit"})
                    continue
                if info.file_size > extracted_budget["remaining"]:
                    outcome.skipped += 1
                    outcome.notes.append(f"{clean}: extraction budget exceeded — skipped.")
                    archive_entries.append({"name": entry_name, "rel_path": clean, "ext": entry_ext, "size": info.file_size, "sha256": "", "status": "skipped", "file_id": None, "note": "Extraction budget exceeded"})
                    continue
                try:
                    entry_bytes = zf.read(info)
                except Exception as exc:
                    outcome.skipped += 1
                    outcome.notes.append(f"{clean}: could not extract ({type(exc).__name__}).")
                    archive_entries.append({"name": entry_name, "rel_path": clean, "ext": entry_ext, "size": info.file_size, "sha256": "", "status": "skipped", "file_id": None, "note": f"Extract error: {type(exc).__name__}"})
                    continue
                extracted_budget["remaining"] -= len(entry_bytes)
                entry_sha = _sha(entry_bytes)
                entry_rel = posixpath.join(prefix, clean) if prefix else clean
                before_added = len(outcome.added)
                before_dups = outcome.duplicates
                if entry_ext != "zip" and (entry_sha in existing_hashes or _find_existing_by_sha(conn, entry_sha)):
                    existing_entry = _find_existing_by_sha(conn, entry_sha)
                    existing_hashes.add(entry_sha)
                    outcome.duplicates += 1
                    if existing_entry:
                        outcome.duplicate_files.append({"name": entry_name, "existing_id": existing_entry["id"], "existing_name": existing_entry["name"], "unit_id": existing_entry["unit_id"]})
                    archive_entries.append({
                        "name": entry_name,
                        "rel_path": clean,
                        "ext": entry_ext,
                        "size": len(entry_bytes),
                        "sha256": entry_sha,
                        "status": "duplicate",
                        "file_id": existing_entry["id"] if existing_entry else None,
                        "note": f"Already in Library as {existing_entry['name']}" if existing_entry and existing_entry["name"] != entry_name else "Already in Library",
                    })
                    continue
                ingest_bytes(
                    conn, pack_id=pack_id, name=entry_name, rel_path=entry_rel, data=entry_bytes,
                    source_kind=source_kind, sort_status=sort_status, outcome=outcome,
                    archive_depth=archive_depth + 1, existing_hashes=existing_hashes,
                    extracted_budget=extracted_budget, from_archive=parent_ref,
                )
                if len(outcome.added) > before_added:
                    new_id = outcome.added[before_added]
                    archive_entries.append({
                        "name": entry_name, "rel_path": clean, "ext": entry_ext, "size": len(entry_bytes),
                        "sha256": entry_sha, "status": "added", "file_id": new_id, "note": "",
                    })
                elif outcome.duplicates > before_dups:
                    existing_entry = _find_existing_by_sha(conn, entry_sha)
                    archive_entries.append({
                        "name": entry_name, "rel_path": clean, "ext": entry_ext, "size": len(entry_bytes),
                        "sha256": entry_sha, "status": "duplicate",
                        "file_id": existing_entry["id"] if existing_entry else None,
                        "note": "Already in Library",
                    })
                else:
                    archive_entries.append({
                        "name": entry_name, "rel_path": clean, "ext": entry_ext, "size": len(entry_bytes),
                        "sha256": entry_sha, "status": "skipped", "file_id": None, "note": "Skipped",
                    })
        if archive_id:
            row = conn.execute("SELECT meta FROM files WHERE id=?", (archive_id,)).fetchone()
            merged_meta = json_load(row["meta"] if row else None, {})
            merged_meta["archive_entries"] = archive_entries
            conn.execute("UPDATE files SET meta=? WHERE id=?", (json.dumps(merged_meta, ensure_ascii=False), archive_id))
        return outcome

    file_id, existing_file = _insert_file(
        conn, pack_id=pack_id, name=name, rel_path=rel_path, ext=ext, data=data,
        source_kind=source_kind, sort_status=sort_status,
        meta_extra=({
            "original_upload": archive_depth == 0,
            "extracted": archive_depth > 0,
            **archive_meta,
        } if source_kind == "upload" else {"extracted": archive_depth > 0, **archive_meta}),
        existing_hashes=existing_hashes,
    )
    if file_id is None:
        outcome.duplicates += 1
        if existing_file:
            outcome.duplicate_files.append({"name": name, "existing_id": existing_file["id"], "existing_name": existing_file["name"], "unit_id": existing_file["unit_id"]})
    else:
        outcome.added.append(file_id)
    return outcome


def _hydrate_archive_entry(conn: sqlite3.Connection, raw: dict[str, Any]) -> dict[str, Any]:
    file_row = None
    fid = raw.get("file_id")
    if fid:
        file_row = conn.execute(
            "SELECT id, name, ext, size, unit_id, assignment, sort_status, preview_type FROM files WHERE id=?",
            (fid,),
        ).fetchone()
    if not file_row and raw.get("sha256"):
        file_row = conn.execute(
            "SELECT id, name, ext, size, unit_id, assignment, sort_status, preview_type FROM files WHERE sha256=? LIMIT 1",
            (raw["sha256"],),
        ).fetchone()
    status = raw.get("status") or "added"
    if file_row:
        if status == "added":
            display_status = "in_library"
        elif status == "duplicate":
            display_status = "duplicate"
        else:
            display_status = "in_library"
    else:
        display_status = "skipped" if status == "skipped" else "missing"
    return {
        "name": raw.get("name") or (file_row["name"] if file_row else ""),
        "rel_path": raw.get("rel_path") or raw.get("name") or "",
        "ext": raw.get("ext") or (file_row["ext"] if file_row else Path(raw.get("name") or "").suffix.lower().lstrip(".")),
        "size": int(raw.get("size") or (file_row["size"] if file_row else 0)),
        "status": display_status,
        "file_id": file_row["id"] if file_row else None,
        "unit_id": file_row["unit_id"] if file_row else None,
        "assignment": file_row["assignment"] if file_row else None,
        "sort_status": file_row["sort_status"] if file_row else None,
        "preview_type": file_row["preview_type"] if file_row else None,
        "note": raw.get("note") or ("Removed from Library" if display_status == "missing" else ""),
    }


def _inspect_zip_bytes(
    conn: sqlite3.Connection,
    data: bytes,
    pack_id: str | None,
    *,
    prefix: str = "",
    depth: int = 0,
    limit: int = 400,
) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    if depth >= 3 or len(entries) >= limit:
        return entries
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except Exception:
        return entries
    with zf:
        for info in zf.infolist():
            if len(entries) >= limit:
                break
            clean = _clean_zip_member(info.filename)
            if not clean:
                continue
            entry_name = posixpath.basename(clean)
            entry_ext = Path(entry_name).suffix.lower().lstrip(".")
            display_path = posixpath.join(prefix, clean) if prefix else clean
            if info.flag_bits & 0x1:
                entries.append({
                    "name": entry_name, "rel_path": display_path, "ext": entry_ext, "size": info.file_size,
                    "status": "skipped", "file_id": None, "unit_id": None, "assignment": None,
                    "sort_status": None, "preview_type": None, "note": "Password-protected",
                })
                continue
            if info.file_size > 120 * 1024 * 1024:
                entries.append({
                    "name": entry_name, "rel_path": display_path, "ext": entry_ext, "size": info.file_size,
                    "status": "missing", "file_id": None, "unit_id": None, "assignment": None,
                    "sort_status": None, "preview_type": None, "note": "Too large to inspect inline",
                })
                continue
            try:
                member_bytes = zf.read(info)
            except Exception:
                entries.append({
                    "name": entry_name, "rel_path": display_path, "ext": entry_ext, "size": info.file_size,
                    "status": "skipped", "file_id": None, "unit_id": None, "assignment": None,
                    "sort_status": None, "preview_type": None, "note": "Could not read entry",
                })
                continue
            digest = _sha(member_bytes)
            file_row = conn.execute(
                "SELECT id, pack_id, name, ext, size, unit_id, assignment, sort_status, preview_type FROM files WHERE sha256=? LIMIT 1",
                (digest,),
            ).fetchone()
            if not file_row and pack_id:
                file_row = conn.execute(
                    "SELECT id, pack_id, name, ext, size, unit_id, assignment, sort_status, preview_type FROM files WHERE pack_id=? AND name=? AND ext!='zip' LIMIT 1",
                    (pack_id, entry_name),
                ).fetchone()
            if file_row:
                is_dup = bool(pack_id and file_row["pack_id"] != pack_id)
                entries.append({
                    "name": entry_name, "rel_path": display_path, "ext": entry_ext or file_row["ext"],
                    "size": len(member_bytes), "status": "duplicate" if is_dup else "in_library",
                    "file_id": file_row["id"], "unit_id": file_row["unit_id"], "assignment": file_row["assignment"],
                    "sort_status": file_row["sort_status"], "preview_type": file_row["preview_type"],
                    "note": f"Already in Library ({file_row['name']})" if is_dup and file_row["name"] != entry_name else ("Already in another pack" if is_dup else ""),
                })
            else:
                entries.append({
                    "name": entry_name, "rel_path": display_path, "ext": entry_ext, "size": len(member_bytes),
                    "status": "missing", "file_id": None, "unit_id": None, "assignment": None,
                    "sort_status": None, "preview_type": None, "note": "Not currently indexed in Library",
                })
            if entry_ext == "zip" and depth < 2 and len(member_bytes) <= 20 * 1024 * 1024:
                entries.extend(_inspect_zip_bytes(conn, member_bytes, pack_id, prefix=display_path, depth=depth + 1, limit=limit - len(entries)))
    return entries


def list_archive_contents(conn: sqlite3.Connection, file_row: sqlite3.Row) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Return (entries, summary) for a ZIP archive using recorded manifest or live disk inspection."""
    meta = json_load(file_row["meta"], {})
    recorded = meta.get("archive_entries")
    if isinstance(recorded, list) and len(recorded) > 0:
        entries = [_hydrate_archive_entry(conn, e) for e in recorded if isinstance(e, dict)]
    else:
        entries = []
        stored = file_row["stored_path"]
        if stored:
            path = stored_file_path(stored)
            if path.exists():
                try:
                    entries = _inspect_zip_bytes(conn, path.read_bytes(), file_row["pack_id"])
                except Exception:
                    entries = []
    summary = {
        "total": len(entries),
        "in_library": sum(1 for e in entries if e["status"] == "in_library"),
        "duplicates": sum(1 for e in entries if e["status"] == "duplicate"),
        "skipped": sum(1 for e in entries if e["status"] in ("skipped", "missing")),
    }
    return entries, summary


def reindex_file(conn: sqlite3.Connection, file_id: str) -> dict[str, Any]:
    """Re-extract text and chunks for an existing file using current extraction limits."""
    row = conn.execute("SELECT id, name, ext, unit_id, stored_path, meta FROM files WHERE id=?", (file_id,)).fetchone()
    if not row or not row["stored_path"]:
        raise FileNotFoundError("File not found")
    path = stored_file_path(row["stored_path"])
    if not path.exists():
        raise FileNotFoundError("Stored file is missing")
    ext_clean = (row["ext"] or "").lower().lstrip(".")
    text, preview_type, parsed_meta = parse_file(path, ext_clean)
    old_meta = json_load(row["meta"], {})
    # Preserve archive/upload provenance keys while refreshing parser metadata
    for k in ("original_upload", "extracted", "archive", "archive_entries", "from_archive_id", "from_archive_name"):
        if k in old_meta:
            parsed_meta[k] = old_meta[k]
    conn.execute(
        "UPDATE files SET text_content=?, preview_type=?, meta=? WHERE id=?",
        (text, preview_type, json.dumps(parsed_meta, ensure_ascii=False), file_id),
    )
    conn.execute("DELETE FROM chunks WHERE file_id=?", (file_id,))
    chunks = chunk_text(text)
    for idx, chunk in enumerate(chunks):
        conn.execute(
            "INSERT INTO chunks(file_id, unit_id, heading, content) VALUES(?,?,?,?)",
            (file_id, row["unit_id"], f"{row['name']} · part {idx + 1}" if len(chunks) > 1 else row["name"], chunk),
        )
    return {"file_id": file_id, "text_length": len(text), "chunk_count": len(chunks), "truncated": bool(parsed_meta.get("truncated"))}


def ingest_uploaded_file(
    conn: sqlite3.Connection,
    pack_id: str,
    tmp_path: Path,
    name: str,
    rel_path: str = "",
    existing_hashes: set[str] | None = None,
    extracted_budget: dict[str, int] | None = None,
) -> PackOutcome:
    size = tmp_path.stat().st_size
    if size > MAX_SINGLE_UPLOAD:
        raise StorageLimitError(f"{name} is larger than the 1 GB per-file upload limit. Put it in the materials/ inbox folder instead.")
    if existing_hashes is None:
        existing_hashes = set()
    if extracted_budget is None:
        extracted_budget = {"remaining": MAX_EXTRACTED_BYTES}
    data = tmp_path.read_bytes()
    ext = Path(name).suffix.lower().lstrip(".")
    if ext != "zip":
        used = uploaded_original_bytes(conn)
        if used + size > MAX_MATERIALS_BYTES:
            raise StorageLimitError("Uploading this would exceed the 5 GB total materials limit. Remove some files or raise ATLAS_MAX_GB in .env.")
    outcome = ingest_bytes(
        conn, pack_id=pack_id, name=name, rel_path=rel_path, data=data,
        source_kind="upload", sort_status="pending", existing_hashes=existing_hashes,
        extracted_budget=extracted_budget,
    )
    refresh_pack(conn, pack_id)
    return outcome


def ingest_local_path(conn: sqlite3.Connection, path: Path, rel_path: str = "", source_kind: str = "upload", existing_hashes: set[str] | None = None, extracted_budget: dict[str, int] | None = None) -> PackOutcome | None:
    if existing_hashes is None:
        existing_hashes = set()
    if extracted_budget is None:
        extracted_budget = {"remaining": MAX_EXTRACTED_BYTES}
    if path.is_dir():
        outcome: PackOutcome | None = None
        for child in sorted(path.rglob("*")):
            if not child.is_file():
                continue
            if any(part in ("__MACOSX", ".git", "node_modules") for part in child.parts):
                continue
            if _is_junk_filename(child.name):
                continue
            sub_rel = str(child.relative_to(path)).replace("\\", "/")
            full_rel = posixpath.join(rel_path, sub_rel) if rel_path else sub_rel
            res = ingest_local_path(conn, child, rel_path=full_rel, source_kind=source_kind, existing_hashes=existing_hashes, extracted_budget=extracted_budget)
            if res:
                if outcome is None:
                    outcome = res
                else:
                    outcome.added.extend(res.added)
                    outcome.duplicates += res.duplicates
                    outcome.skipped += res.skipped
                    outcome.notes.extend(res.notes)
        return outcome
    if path.stat().st_size > MAX_SINGLE_UPLOAD:
        return PackOutcome(pack_id="", skipped=1, notes=[f"{path.name}: larger than 1 GB single-file limit — skipped."])
    data = path.read_bytes()
    pack_name = path.stem[:200]
    local_pack_id = create_pack(conn, pack_name, kind=source_kind, source_kind=source_kind, original_filename=path.name)
    outcome = ingest_bytes(
        conn, pack_id=local_pack_id, name=path.name, rel_path=rel_path or path.name, data=data,
        source_kind=source_kind, sort_status="pending", existing_hashes=existing_hashes,
        extracted_budget=extracted_budget,
    )
    refresh_pack(conn, local_pack_id, status="ready")
    return outcome


# ---------------------------------------------------------------------------
# Seeds & inbox scan
# ---------------------------------------------------------------------------

def seed_library(conn: sqlite3.Connection) -> dict[str, int]:
    """Ingest bundled official / student seed files once. They arrive pre-confirmed."""
    ensure_dirs()
    summary = {"packs": 0, "files": 0, "duplicates": 0, "skipped": 0}
    if not SEED_ASSETS_DIR.exists():
        return summary
    existing_hashes = {row["sha256"] for row in conn.execute("SELECT sha256 FROM files").fetchall()}
    budget = {"remaining": MAX_EXTRACTED_BYTES}
    for path in sorted(SEED_ASSETS_DIR.iterdir()):
        if not path.is_file() or path.name.startswith(".") or _is_junk_filename(path.name):
            continue
        exists = conn.execute("SELECT id FROM source_packs WHERE name=? AND kind='seed'", (path.name,)).fetchone()
        if exists:
            continue
        pack_id = create_pack(conn, path.name, kind="seed", source_kind="seed", original_filename=path.name)
        data = path.read_bytes()
        outcome = ingest_bytes(
            conn, pack_id=pack_id, name=path.name, rel_path="seed/" + path.name, data=data,
            source_kind="seed", sort_status="confirmed", existing_hashes=existing_hashes, extracted_budget=budget,
        )
        refresh_pack(conn, pack_id, status="ready")
        conn.execute(
            "UPDATE source_packs SET duplicate_count=?, skipped_count=?, note=? WHERE id=?",
            (outcome.duplicates, outcome.skipped, " · ".join(outcome.notes[:3]) or "Preloaded seed pack — sorted and confirmed.", pack_id),
        )
        summary["packs"] += 1
        summary["files"] += len(outcome.added)
        summary["duplicates"] += outcome.duplicates
        summary["skipped"] += outcome.skipped
    return summary


def scan_inbox(conn: sqlite3.Connection) -> dict[str, Any]:
    """Scan data/materials for dropped ZIPs/folders/files and ingest new items."""
    ensure_dirs()
    scanned: dict[str, Any] = get_setting(conn, "scanned_materials", {})
    existing_hashes = {row["sha256"] for row in conn.execute("SELECT sha256 FROM files").fetchall()}
    budget = {"remaining": MAX_EXTRACTED_BYTES}
    added_packs = 0
    added_files = 0
    skipped_entries = 0
    errors: list[str] = []
    candidates: list[tuple[str, Path]] = []
    for path in sorted(MATERIALS_DIR.iterdir()):
        if path.name.startswith(".") or path.name == "inbox" or _is_junk_filename(path.name):
            continue
        candidates.append((path.name, path))
    inbox_dir = MATERIALS_DIR / "inbox"
    if inbox_dir.exists():
        for path in sorted(inbox_dir.iterdir()):
            if not path.name.startswith(".") and not _is_junk_filename(path.name):
                candidates.append((f"inbox/{path.name}", path))
    for key, path in candidates:
        try:
            stat = path.stat()
        except OSError:
            continue
        sig = f"{stat.st_size}:{int(stat.st_mtime)}"
        if scanned.get(key) == sig:
            continue
        top_level = not key.startswith("inbox/")
        rel_base = "materials/" if top_level else "materials/inbox/"
        try:
            if path.is_file():
                data = path.read_bytes()
                pack_id = create_pack(conn, path.stem[:200] if path.suffix.lower() == ".zip" else path.name, kind="folder" if path.suffix.lower() == ".zip" else "upload", source_kind="upload", original_filename=path.name)
                outcome = ingest_bytes(
                    conn, pack_id=pack_id, name=path.name, rel_path=rel_base + path.name, data=data,
                    source_kind="upload", sort_status="pending", existing_hashes=existing_hashes, extracted_budget=budget,
                )
                refresh_pack(conn, pack_id, status="ready")
                conn.execute("UPDATE source_packs SET duplicate_count=?, skipped_count=?, note=? WHERE id=?", (outcome.duplicates, outcome.skipped, " · ".join(outcome.notes[:3]) or None, pack_id))
                added_packs += 1
                added_files += len(outcome.added)
            elif path.is_dir():
                pack_id = create_pack(conn, path.name, kind="folder", source_kind="upload", original_filename=path.name)
                outcome = PackOutcome(pack_id=pack_id)
                for child in sorted(path.rglob("*")):
                    if not child.is_file():
                        continue
                    if any(part in ("__MACOSX", ".git") for part in child.parts) or _is_junk_filename(child.name):
                        continue
                    data = child.read_bytes()
                    rel = str(child.relative_to(MATERIALS_DIR.parent)).replace("\\", "/") if top_level else "materials/inbox/" + str(child.relative_to(inbox_dir)).replace("\\", "/")
                    ingest_bytes(conn, pack_id=pack_id, name=child.name, rel_path=rel, data=data, source_kind="upload", sort_status="pending", outcome=outcome, existing_hashes=existing_hashes, extracted_budget=budget)
                refresh_pack(conn, pack_id, status="ready")
                conn.execute("UPDATE source_packs SET duplicate_count=?, skipped_count=?, note=? WHERE id=?", (outcome.duplicates, outcome.skipped, " · ".join(outcome.notes[:3]) or None, pack_id))
                added_packs += 1
                added_files += len(outcome.added)
            scanned[key] = sig
        except Exception as exc:
            skipped_entries += 1
            errors.append(f"{path.name}: {type(exc).__name__}: {exc}")
    set_setting(conn, "scanned_materials", scanned)
    return {"packs": added_packs, "files": added_files, "skipped": skipped_entries, "errors": errors[:10]}


def seed_assets_present() -> list[str]:
    if not SEED_ASSETS_DIR.exists():
        return []
    return sorted(p.name for p in SEED_ASSETS_DIR.iterdir() if p.is_file() and not p.name.startswith("."))
