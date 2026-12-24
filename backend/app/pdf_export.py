"""Small dependency-free PDF writer for Atlas exports and Gantt print outputs.

Produces genuine PDF 1.4 documents with vector shapes and built-in Helvetica/Courier
fonts (no external packages). Text is encoded as WinAnsi so £, – and curly quotes render.
"""
from __future__ import annotations

import zlib
from datetime import date
from typing import Any, Iterable

A4 = (595.28, 841.89)
LETTER = (612.0, 792.0)


def _pdf_escape(text: str) -> bytes:
    text = str(text or "")
    out = []
    for ch in text:
        try:
            b = ch.encode("cp1252")
        except UnicodeEncodeError:
            b = b"?"
        out.append(b)
    raw = b"".join(out)
    return raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


class PDFDoc:
    def __init__(self, title: str = "Atlas export", author: str = "Atlas"):
        self.title = title
        self.author = author
        self.pages: list[dict[str, Any]] = []
        self._current: dict[str, Any] | None = None
        self._new_page()

    @property
    def page(self) -> dict[str, Any]:
        return self._current if self._current is not None else self.pages[-1]

    def _new_page(self, size: tuple[float, float] = A4, orientation: str = "portrait") -> None:
        w, h = size
        if orientation == "landscape":
            w, h = max(w, h), min(w, h)
        else:
            w, h = min(w, h), max(w, h)
        pg = {"w": w, "h": h, "ops": []}
        self.pages.append(pg)
        self._current = pg

    def add_page(self, size: tuple[float, float] = A4, orientation: str = "portrait") -> None:
        self._new_page(size, orientation)

    def _op(self, op: str) -> None:
        self.page["ops"].append(op)

    def set_fill(self, colour: tuple[float, float, float]) -> None:
        self._op(f"{colour[0]:.3f} {colour[1]:.3f} {colour[2]:.3f} rg")

    def set_stroke(self, colour: tuple[float, float, float]) -> None:
        self._op(f"{colour[0]:.3f} {colour[1]:.3f} {colour[2]:.3f} RG")

    def rect(self, x: float, y: float, w: float, h: float, fill: tuple[float, float, float] | None = None,
             stroke: tuple[float, float, float] | None = None, line_width: float = 0.6) -> None:
        # y is top-based in points
        ph = self.page["h"]
        yy = ph - y - h
        self._op("q")
        if fill is not None:
            self.set_fill(fill)
        if stroke is not None:
            self.set_stroke(stroke)
            self._op(f"{line_width:.2f} w")
        self._op(f"{x:.2f} {yy:.2f} {w:.2f} {h:.2f} re")
        if fill is not None and stroke is not None:
            self._op("B")
        elif fill is not None:
            self._op("f")
        else:
            self._op("S")
        self._op("Q")

    def line(self, x1: float, y1: float, x2: float, y2: float, colour: tuple[float, float, float] = (0.2, 0.2, 0.2),
             width: float = 0.6) -> None:
        ph = self.page["h"]
        self._op("q")
        self.set_stroke(colour)
        self._op(f"{width:.2f} w")
        self._op(f"{x1:.2f} {ph - y1:.2f} m {x2:.2f} {ph - y2:.2f} l S")
        self._op("Q")

    def text(self, x: float, y: float, text: str, size: float = 10, bold: bool = False,
             colour: tuple[float, float, float] = (0.1, 0.1, 0.1), mono: bool = False, align: str = "left") -> None:
        ph = self.page["h"]
        font = "F3" if mono else ("F2" if bold else "F1")
        if align != "left":
            est = len(str(text)) * size * (0.5 if not mono else 0.6)
            if align == "center":
                x -= est / 2
            elif align == "right":
                x -= est
        raw = _pdf_escape(text)
        self._op("q")
        self.set_fill(colour)
        self._op(f"BT /{font} {size:.2f} Tf 1 0 0 1 {x:.2f} {ph - y:.2f} Tm ({raw.decode('latin-1')}) Tj ET")
        self._op("Q")

    def wrapped_text(self, x: float, y: float, text: str, width: float, size: float = 10,
                     leading: float | None = None, bold: bool = False, mono: bool = False,
                     colour: tuple[float, float, float] = (0.1, 0.1, 0.1), max_lines: int | None = None) -> float:
        leading = leading or size * 1.35
        max_chars = max(8, int(width / (size * (0.48 if not mono else 0.6))))
        lines: list[str] = []
        for para in str(text or "").split("\n"):
            if not para:
                lines.append("")
                continue
            words = para.split(" ")
            cur = ""
            for word in words:
                candidate = (cur + " " + word).strip()
                if len(candidate) <= max_chars:
                    cur = candidate
                else:
                    if cur:
                        lines.append(cur)
                    while len(word) > max_chars:
                        lines.append(word[:max_chars])
                        word = word[max_chars:]
                    cur = word
            if cur:
                lines.append(cur)
        if max_lines is not None:
            lines = lines[:max_lines]
        cy = y
        for ln in lines:
            if cy > self.page["h"] - 30:
                self.add_page((self.page["w"], self.page["h"]))
                cy = 50
            if ln:
                self.text(x, cy, ln, size=size, bold=bold, mono=mono, colour=colour)
            cy += leading
        return cy

    def heading(self, text: str, subtitle: str = "", y: float = 42) -> float:
        self.text(42, y, "Atlas", size=9, bold=True, colour=(0.15, 0.35, 0.75))
        self.text(42, y + 22, text, size=17, bold=True)
        if subtitle:
            self.text(42, y + 39, subtitle, size=9, colour=(0.35, 0.37, 0.42))
            return y + 58
        return y + 42

    def footer(self) -> None:
        last = self._current
        for i, pg in enumerate(self.pages, 1):
            self._current = pg
            ph = pg["h"]
            self.text(42, ph - 24, "Generated by Atlas · personal revision export", size=8, colour=(0.45, 0.47, 0.52))
            self.text(pg["w"] - 42, ph - 24, f"Page {i} of {len(self.pages)}", size=8, colour=(0.45, 0.47, 0.52), align="right")
        self._current = last

    def to_bytes(self) -> bytes:
        # Recompute footers after all pages exist.
        self.footer()
        objects: list[bytes] = []

        def add(obj: bytes) -> int:
            objects.append(obj)
            return len(objects)

        font_regular = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        font_bold = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
        font_mono = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>")
        font_dict = f"<< /F1 {font_regular} 0 R /F2 {font_bold} 0 R /F3 {font_mono} 0 R >>".encode()
        pages_id_placeholder = len(objects) + 1 + len(self.pages) * 2 + 1  # not used; computed below
        page_ids: list[int] = []
        # Reserve pages tree id after fonts.
        pages_tree_id = len(objects) + 1 + len(self.pages) * 2
        for pg in self.pages:
            content = "\n".join(pg["ops"]).encode("latin-1", errors="replace")
            compressed = zlib.compress(content)
            stream_id = add(b"<< /Length " + str(len(compressed)).encode() + b" /Filter /FlateDecode >>\nstream\n" + compressed + b"\nendstream")
            page_obj = (
                f"<< /Type /Page /Parent {pages_tree_id} 0 R /MediaBox [0 0 {pg['w']:.2f} {pg['h']:.2f}] "
                f"/Resources << /Font {font_dict.decode()} >> /Contents {stream_id} 0 R >>"
            ).encode()
            page_id = add(page_obj)
            page_ids.append(page_id)
        kids = " ".join(f"{pid} 0 R" for pid in page_ids)
        add(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode())
        assert len(objects) == pages_tree_id
        catalog_id = add(f"<< /Type /Catalog /Pages {pages_tree_id} 0 R >>".encode())
        info_id = add(
            f"<< /Title ({_pdf_escape(self.title).decode('latin-1')}) /Author ({_pdf_escape(self.author).decode('latin-1')}) /Producer (Atlas PDF writer) >>".encode()
        )
        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for idx, obj in enumerate(objects, 1):
            offsets.append(len(out))
            out.extend(f"{idx} 0 obj\n".encode())
            out.extend(obj)
            out.extend(b"\nendobj\n")
        xref = len(out)
        out.extend(f"xref\n0 {len(objects) + 1}\n".encode())
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode())
        out.extend(
            f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R /Info {info_id} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
        )
        return bytes(out)


# ---------------------------------------------------------------------------
# HoldMyHand revision / clean exports
# ---------------------------------------------------------------------------

def _fmt_value(value: Any, depth: int = 0) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (int, float)):
        return f"{value:g}" if isinstance(value, float) and value.is_integer() else str(value)
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        if not value:
            return ""
        if all(isinstance(x, dict) for x in value):
            chunks = []
            for i, item in enumerate(value, 1):
                parts = [f"{k.replace('_', ' ').title()}: {_fmt_value(v, depth + 1)}" for k, v in item.items() if v not in (None, "", [], {})]
                if parts:
                    chunks.append(f"{i}. " + "; ".join(parts))
            return "\n".join(chunks)
        return ", ".join(_fmt_value(x, depth + 1) for x in value)
    if isinstance(value, dict):
        return "; ".join(f"{k.replace('_', ' ').title()}: {_fmt_value(v, depth + 1)}" for k, v in value.items() if v not in (None, "", [], {}))
    return str(value)


def _draw_flowchart(doc: PDFDoc, flow: dict[str, Any], x0: float, y0: float, width: float, height: float) -> None:
    nodes = flow.get("nodes") or []
    edges = flow.get("edges") or []
    vb = flow.get("viewBox") or {"w": 1120, "h": 1700}
    scale = min(width / float(vb.get("w") or 1120), height / float(vb.get("h") or 1700))
    pos = {n["id"]: n for n in nodes}

    def pt(nx: float, ny: float) -> tuple[float, float]:
        return x0 + nx * scale, y0 + ny * scale

    for e in edges:
        a, b = pos.get(e.get("from")), pos.get(e.get("to"))
        if not a or not b:
            continue
        ax, ay = pt(a["x"] + a["w"] / 2, a["y"] + a["h"] / 2)
        bx, by = pt(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
        doc.line(ax, ay, bx, by, colour=(0.35, 0.38, 0.45), width=0.5)
    for n in nodes:
        nx, ny = pt(n["x"], n["y"])
        nw, nh = n["w"] * scale, n["h"] * scale
        typ = n.get("type")
        fill = (0.92, 0.95, 1.0) if typ == "decision" else (0.94, 0.97, 0.94) if typ in ("start", "end") else (0.97, 0.97, 0.98)
        if typ == "decision":
            cx, cy = nx + nw / 2, ny + nh / 2
            doc.line(cx, ny, nx + nw, cy, colour=(0.25, 0.3, 0.4))
            doc.line(nx + nw, cy, cx, ny + nh, colour=(0.25, 0.3, 0.4))
            doc.line(cx, ny + nh, nx, cy, colour=(0.25, 0.3, 0.4))
            doc.line(nx, cy, cx, ny, colour=(0.25, 0.3, 0.4))
        else:
            doc.rect(nx, ny, nw, nh, fill=fill, stroke=(0.25, 0.3, 0.4), line_width=0.6)
        label = str(n.get("label") or "")
        lines = [label[i:i + max(12, int(nw / 4.2))] for i in range(0, len(label), max(12, int(nw / 4.2)))] if label else []
        ty = ny + nh / 2 - (len(lines) - 1) * 4.2 + 2.5
        for ln in lines[:4]:
            doc.text(nx + nw / 2, ty, ln, size=max(5.5, min(7.5, nw / 28)), align="center")
            ty += 8.4


def _draw_gantt(doc: PDFDoc, computed: dict[str, Any], x0: float, y0: float, width: float, height: float) -> None:
    tasks = [t for t in computed.get("tasks") or [] if not t.get("summary")]
    if not tasks:
        doc.text(x0, y0 + 14, "No tasks", size=9)
        return
    start = date.fromisoformat(computed["start_date"])
    finish = date.fromisoformat(computed["summary"]["finish_date"])
    deadline_s = computed.get("deadline") or ""
    end = finish
    if deadline_s:
        end = max(end, date.fromisoformat(deadline_s))
    total_days = max(1, (end - start).days + 1)
    label_w = min(150, width * 0.32)
    chart_w = width - label_w
    row_h = min(15.0, max(7.0, (height - 20) / max(1, len(tasks))))
    doc.text(x0, y0 + 8, "Task", size=7, bold=True)
    doc.text(x0 + label_w, y0 + 8, "Timeline", size=7, bold=True)
    # grid / working shading
    for d in range(total_days + 1):
        x = x0 + label_w + chart_w * d / total_days
        day = date.fromordinal(start.toordinal() + d)
        if d < total_days and day.weekday() >= 5:
            doc.rect(x, y0 + 12, chart_w / total_days, row_h * len(tasks), fill=(0.94, 0.94, 0.96))
    if deadline_s:
        dd = (date.fromisoformat(deadline_s) - start).days
        dx = x0 + label_w + chart_w * dd / total_days
        doc.line(dx, y0 + 12, dx, y0 + 12 + row_h * len(tasks), colour=(0.8, 0.2, 0.2), width=1.0)
    for i, t in enumerate(tasks):
        ry = y0 + 14 + i * row_h
        name = t["name"]
        doc.text(x0, ry + row_h * 0.7, name[:34] + ("…" if len(name) > 34 else ""), size=max(5.8, row_h * 0.58))
        s = date.fromisoformat(t["start"])
        f = date.fromisoformat(t["finish"])
        sx = x0 + label_w + chart_w * (s - start).days / total_days
        ex = x0 + label_w + chart_w * ((f - start).days + 1) / total_days
        colour = (0.20, 0.47, 0.87)
        if t["id"] in (computed.get("critical_path") or []):
            colour = (0.78, 0.22, 0.28)
        doc.rect(sx, ry + row_h * 0.18, max(2.0, ex - sx), row_h * 0.62, fill=colour)
        doc.text(max(sx + 2, ex + 2), ry + row_h * 0.68, t.get("resource_names") or ", ".join(a["resource_id"] for a in t.get("assignments") or []), size=5.2, colour=(0.35, 0.37, 0.42))


def export_holdmyhand_pdf(lesson: dict[str, Any], session: dict[str, Any], export_type: str = "revision") -> bytes:
    clean = export_type == "clean"
    state = session.get("state") or {}
    result = session.get("result") or {}
    title = f"{lesson['title']} — {'clean learner export' if clean else 'revision export'}"
    doc = PDFDoc(title=title)
    y = doc.heading(
        lesson["title"],
        f"{'Clean export — learner work only' if clean else 'Revision export — annotated lesson, worked solutions, examiner feedback and personal mistakes'} · {session.get('mode', 'watch').title()} mode · {session.get('scope', 'full')}",
    )
    y = doc.wrapped_text(42, y, f"Source: {lesson.get('source_status', {}).get('note', '')} · Lesson version {lesson.get('lesson_version', '')} · Session {session.get('id', '')} · Status {session.get('status', '')}", 510, size=8, colour=(0.38, 0.4, 0.45)) + 8

    # Learner answers (always included).
    doc.text(42, y, "Learner work", size=12, bold=True)
    y += 16
    answers = state.get("answers") or {}
    if not answers:
        y = doc.wrapped_text(42, y, "No learner answers were saved in this session.", 510, size=9, colour=(0.45, 0.45, 0.5)) + 8
    for aid, ans in answers.items():
        if y > doc.page["h"] - 130:
            doc.add_page()
            y = 48
        activity = next((a for a in lesson.get("activities", []) if a["id"] == aid), None)
        doc.text(42, y, f"{activity['title'] if activity else aid}", size=10, bold=True)
        y += 13
        if isinstance(ans, dict) and ans.get("flowchart"):
            _draw_flowchart(doc, ans["flowchart"], 42, y, 510, 310)
            y += 318
        elif isinstance(ans, dict) and ans.get("project"):
            _draw_gantt(doc, ans.get("computed") or {}, 42, y, 510, 250)
            y += 258
        text = _fmt_value(ans)
        if text:
            y = doc.wrapped_text(42, y, text, 510, size=8.5) + 8
        else:
            y += 4

    if not clean:
        # Annotations and teacher notes.
        doc.add_page()
        y = doc.heading("Annotated paper & teaching highlights", "Original paper remains unchanged. Annotations are stored separately with page and page-relative coordinates.")
        annotations = lesson.get("annotations") or []
        learner_notes = state.get("annotations") or []
        if not annotations and not learner_notes:
            y = doc.wrapped_text(42, y, "This generated practice booklet uses requirement ids rather than PDF page annotations. See the worked solutions and checks in this export.", 510, size=9, colour=(0.4, 0.42, 0.47)) + 10
        for ann in annotations:
            if y > doc.page["h"] - 90:
                doc.add_page()
                y = 48
            doc.rect(42, y - 8, 4, 26, fill=(0.95, 0.78, 0.2))
            doc.text(52, y, f"Page {ann['page']} · {ann['label']} · {ann['activity_id']}", size=9, bold=True)
            y = doc.wrapped_text(52, y + 12, f"“{ann['quote']}”", 500, size=8.2, colour=(0.3, 0.32, 0.38)) + 1
            y = doc.wrapped_text(52, y, ann["explanation"], 500, size=8.2) + 8
        for note in learner_notes:
            if y > doc.page["h"] - 80:
                doc.add_page()
                y = 48
            doc.text(42, y, f"Learner annotation · Page {note.get('page', '?')} · {note.get('kind', 'note')}", size=9, bold=True, colour=(0.2, 0.35, 0.7))
            y = doc.wrapped_text(42, y + 12, f"{note.get('text', '')} {note.get('quote', '')}".strip(), 510, size=8.5) + 8

        # Worked solutions and examiner feedback.
        doc.add_page()
        y = doc.heading("Worked solutions & examiner feedback", "Reviewed HoldMyHand material. Official marked examples are labelled separately from Atlas illustrations.")
        for activity in lesson.get("activities", []):
            if y > doc.page["h"] - 120:
                doc.add_page()
                y = 48
            doc.text(42, y, activity["title"], size=11, bold=True)
            y += 14
            if activity.get("mark_bands"):
                bands = "; ".join(f"{b['band']} ({b['marks']}): {b['descriptor'][:170]}" for b in activity["mark_bands"][:2])
                y = doc.wrapped_text(42, y, f"Published bands: {bands}", 510, size=7.6, colour=(0.35, 0.37, 0.42)) + 4
            else:
                y = doc.wrapped_text(42, y, activity.get("assessment_note") or "No matched mark scheme verified; feedback is unassessed against official bands.", 510, size=7.6, colour=(0.5, 0.35, 0.2)) + 4
            for ex in activity.get("examiner_evidence", []):
                y = doc.wrapped_text(42, y, f"{ex.get('label', '')} — {ex.get('source', '')}: {ex.get('finding', '')} {ex.get('lesson', '')}", 510, size=7.8) + 3
            worked = activity.get("worked") or {}
            if worked.get("flowchart"):
                _draw_flowchart(doc, worked["flowchart"], 42, y, 510, 300)
                y += 306
            elif worked.get("pseudocode"):
                for row in worked["pseudocode"][:26]:
                    if y > doc.page["h"] - 60:
                        doc.add_page()
                        y = 48
                    doc.text(48 + row["indent"] * 12, y, row["text"], size=7.2, mono=True)
                    y += 9.2
                y += 6
            elif worked.get("python"):
                if y > doc.page["h"] - 120:
                    doc.add_page()
                    y = 48
                for ln in worked["python"]["code"].splitlines()[:70]:
                    if y > doc.page["h"] - 40:
                        doc.add_page()
                        y = 48
                    doc.text(48, y, ln, size=6.8, mono=True)
                    y += 8.2
                y += 8
            elif worked.get("text"):
                y = doc.wrapped_text(42, y, worked["text"], 510, size=8.2, max_lines=28) + 8
            elif worked.get("rows"):
                y = doc.wrapped_text(42, y, _fmt_value(worked["rows"]), 510, size=7.8, max_lines=22) + 8
            elif worked.get("sections"):
                y = doc.wrapped_text(42, y, worked.get("text", ""), 510, size=7.8, max_lines=30) + 8
            elif worked.get("project"):
                _draw_gantt(doc, worked.get("computed") or {}, 42, y, 510, 230)
                y += 236
                y = doc.wrapped_text(42, y, "\n".join(worked.get("reconciliation") or []), 510, size=8) + 8
            else:
                y = doc.wrapped_text(42, y, _fmt_value(worked), 510, size=8, max_lines=18) + 8

        # Result feedback / personal mistakes.
        if result:
            doc.add_page()
            y = doc.heading("Submission feedback & personal next steps", "Atlas estimates are practice feedback, never recorded grades or official marks.")
            y = doc.wrapped_text(42, y, _fmt_value(result), 510, size=8.2) + 10
    else:
        # Clean export may include the learner's own annotations but no teacher notes/worked answers.
        learner_notes = state.get("annotations") or []
        if learner_notes:
            doc.add_page()
            y = doc.heading("My annotations", "Only the learner's own annotations are included in a clean export.")
            for note in learner_notes:
                if y > doc.page["h"] - 70:
                    doc.add_page()
                    y = 48
                doc.text(42, y, f"Page {note.get('page', '?')} · {note.get('kind', 'note')}", size=9, bold=True)
                y = doc.wrapped_text(42, y + 12, f"{note.get('text', '')} {note.get('quote', '')}".strip(), 510, size=8.5) + 8

    return doc.to_bytes()


# ---------------------------------------------------------------------------
# Gantt chart, resource list and cost plan PDFs
# ---------------------------------------------------------------------------

def _money(v: float) -> str:
    return f"£{float(v or 0):,.2f}"


def export_gantt_pdf(computed: dict[str, Any], kind: str = "gantt") -> bytes:
    kind = kind if kind in ("gantt", "resources", "cost") else "gantt"
    summary = computed.get("summary") or {}
    titles = {
        "gantt": ("Gantt chart", "Tasks, working calendar, dependencies, resources and milestones"),
        "resources": ("Resource list", "Named resources, roles, hourly rates, assignments, hours and overloads"),
        "cost": ("Cost plan", "Labour, equipment, forecast, budget and variance"),
    }
    title, subtitle = titles[kind]
    doc = PDFDoc(title=f"{computed.get('name', 'Project')} — {title}")
    landscape = kind == "gantt"
    if landscape:
        doc.pages[0]["w"], doc.pages[0]["h"] = max(A4), min(A4)
    y = doc.heading(title, f"{computed.get('name', '')} · {subtitle}", y=38)
    page_w = doc.page["w"]
    content_w = page_w - 84
    meta = (
        f"Start {computed.get('start_date', '')} · Deadline {computed.get('deadline') or '—'} · Finish {summary.get('finish_date', '')} · "
        f"Budget {_money(summary.get('budget', 0))} · Forecast {_money(summary.get('total_cost', 0))} · "
        f"Variance {_money(summary.get('variance', 0))} · Calendar {computed.get('calendar', {}).get('hours_per_day', 8):g} h/day"
    )
    y = doc.wrapped_text(42, y, meta, content_w, size=8, colour=(0.32, 0.34, 0.4)) + 8

    if kind == "gantt":
        chart_h = min(470, max(260, len([t for t in computed.get("tasks", []) if not t.get("summary")]) * 17 + 30))
        _draw_gantt(doc, computed, 42, y, content_w, chart_h)
        y += chart_h + 14
        doc.text(42, y, "Task details", size=11, bold=True)
        y += 14
        headers = ["ID", "Task", "Days", "Start", "Finish", "Predecessors", "Resources", "Cost"]
        widths = [28, 190, 34, 64, 64, 80, 150, 72]
        for i, h in enumerate(headers):
            x = 42 + sum(widths[:i])
            doc.text(x, y, h, size=7.2, bold=True)
        y += 4
        doc.line(42, y, page_w - 42, y, colour=(0.6, 0.62, 0.68))
        y += 10
        for t in computed.get("tasks", []):
            if y > doc.page["h"] - 50:
                doc.add_page((page_w, doc.page["h"]))
                y = 48
            preds = ", ".join(f"{p['id']} {p['type']}{'+' if int(p.get('lag') or 0) >= 0 else ''}{p.get('lag', 0)}" for p in t.get("predecessors") or [])
            res_names = ", ".join(a["resource_id"] for a in t.get("assignments") or [])
            cells = [t["id"], ("↳ " if t.get("summary") else "") + t["name"], str(t.get("duration_days", 0)), t.get("start", ""), t.get("finish", ""), preds, res_names, _money(t.get("cost", 0))]
            for i, cell in enumerate(cells):
                x = 42 + sum(widths[:i])
                doc.text(x, y, str(cell)[:48], size=6.8, bold=bool(t.get("summary")))
            y += 10.2
        y += 6
        doc.wrapped_text(42, y, "Critical tasks: " + (", ".join(computed.get("critical_path") or []) or "none calculated") + ". Red deadline marker shows " + str(computed.get("deadline") or "no deadline") + ". Weekend columns are shaded and add no labour hours.", content_w, size=7.5, colour=(0.4, 0.42, 0.47))
    elif kind == "resources":
        headers = ["Resource", "Role", "Rate/h", "Assigned tasks", "Hours", "Cost", "Overload days"]
        widths = [110, 125, 52, 105, 48, 68, 70]
        for i, h in enumerate(headers):
            x = 42 + sum(widths[:i])
            doc.text(x, y, h, size=7.4, bold=True)
        y += 5
        doc.line(42, y, page_w - 42, y, colour=(0.6, 0.62, 0.68))
        y += 12
        for r in computed.get("resources", []):
            if y > doc.page["h"] - 60:
                doc.add_page()
                y = 48
            cells = [r["name"], r.get("role", ""), _money(r.get("rate_per_hour", 0)), ", ".join(r.get("assigned_task_ids") or []) or "Available", f"{r.get('assigned_hours', 0):g}", _money(r.get("cost", 0)), str(len(r.get("overload_dates") or []))]
            for i, cell in enumerate(cells):
                x = 42 + sum(widths[:i])
                doc.text(x, y, str(cell)[:46], size=7.2)
            y += 12
        y += 8
        doc.wrapped_text(42, y, f"Total labour: {_money(summary.get('labour_cost', 0))} across {summary.get('resource_count', 0)} resources. Overloads are detected when daily assigned hours exceed available capacity.", content_w, size=8, colour=(0.35, 0.37, 0.42))
    else:
        headers = ["Cost line", "Basis", "Amount"]
        widths = [240, 180, 90]
        for i, h in enumerate(headers):
            x = 42 + sum(widths[:i])
            doc.text(x, y, h, size=8, bold=True)
        y += 5
        doc.line(42, y, page_w - 42, y, colour=(0.6, 0.62, 0.68))
        y += 13
        doc.text(42, y, "Labour", size=10, bold=True)
        y += 12
        for r in computed.get("resources", []):
            if r.get("assigned_hours", 0) <= 0:
                continue
            if y > doc.page["h"] - 60:
                doc.add_page()
                y = 48
            doc.text(42, y, f"{r['name']} — {r.get('role', '')}"[:52], size=7.6)
            doc.text(282, y, f"{r.get('assigned_hours', 0):g} h × {_money(r.get('rate_per_hour', 0))}/h", size=7.6)
            doc.text(462, y, _money(r.get("cost", 0)), size=7.6, align="right")
            y += 11
        y += 4
        doc.text(42, y, "Equipment and other cost items", size=10, bold=True)
        y += 12
        for c in computed.get("cost_items", []):
            if y > doc.page["h"] - 70:
                doc.add_page()
                y = 48
            doc.text(42, y, str(c.get("name", ""))[:52], size=7.6)
            doc.text(282, y, f"Equipment line · task {c.get('task_id') or '—'}", size=7.6)
            doc.text(462, y, _money(c.get("amount", 0)), size=7.6, align="right")
            y += 11
        y += 8
        doc.line(42, y, page_w - 42, y, colour=(0.45, 0.47, 0.52))
        y += 14
        rows = [
            ("Labour subtotal", _money(summary.get("labour_cost", 0))),
            ("Equipment subtotal", _money(summary.get("equipment_cost", 0))),
            ("Forecast total", _money(summary.get("total_cost", 0))),
            ("Allocated budget", _money(summary.get("budget", 0))),
            ("Variance (budget − forecast)", _money(summary.get("variance", 0))),
            ("Deadline / forecast finish", f"{computed.get('deadline') or '—'} / {summary.get('finish_date', '')}"),
        ]
        for label, val in rows:
            doc.text(42, y, label, size=8.4, bold=label in ("Forecast total", "Variance (budget − forecast)"))
            doc.text(462, y, val, size=8.4, bold=label in ("Forecast total", "Variance (budget − forecast)"), align="right")
            y += 13
        if summary.get("over_budget"):
            y += 4
            doc.wrapped_text(42, y, "The forecast is over the allocated budget. This overrun is shown explicitly and must be resolved or approved; it is not hidden or removed.", content_w, size=8.4, colour=(0.65, 0.15, 0.15))
    return doc.to_bytes()
