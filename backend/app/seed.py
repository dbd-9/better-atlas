from __future__ import annotations

import copy
import json
import random
import sqlite3
from typing import Any

from . import seed_content as sc
from .config import ensure_dirs
from .db import get_db, get_setting, init_schema, now_iso, set_setting
from .generators import DEFAULT_SOLAR_PARAMS, _flow_exam, make_python_scenario
from .exam_papers import reclassify_exam_papers
from .ingestion import seed_library
from .past_papers import _make_generic_scenarios, build_template
from .review_content import REVIEW_SEEDS

SEED_VERSION = 5

AGE_EXAM = {
    "title": "Warm-up — validated age check",
    "context": "A simple validation flow: ask for an age, reject anything that is not a whole number from 11 to 18 inclusive, and let the user try again.",
    "key_facts": [
        "**Input:** age.",
        "**Valid range:** 11–18 inclusive — re-ask after any invalid entry.",
        "**Invalid entry:** output `Invalid age`, then loop back to the input.",
        "**Valid entry:** output `Eligible`, then reach END.",
    ],
    "bands": [],
    "tasks": [{"label": "Flowchart", "marks": 4, "prompt": "Use accurate BCS symbols, label both decision exits and connect every path to END."}],
    "mark_scheme": [
        "**Decision:** age ≥ 11 AND age ≤ 18? with Yes and No exits.",
        "**Retry loop:** the No branch outputs an error and returns to INPUT age.",
        "**End:** both the valid and corrected paths reach END.",
    ],
}

PY_EXAMS = {
    "py-hello": {
        "title": "Starter — greeting the customer",
        "context": "Warm up with input, variables and f-strings: read the customer's name and address, then print a clean two-line confirmation.",
        "key_facts": [
            "**Read in order:** name, then address.",
            "**Output line 1:** `Hello <name>`",
            "**Output line 2:** `Address: <address>`",
        ],
        "bands": [],
        "tasks": [{"label": "Starter program", "marks": 4, "prompt": "Use two input() calls and print the two required lines."}],
        "mark_scheme": ["Reads both inputs in order.", "Prints the exact two lines with the entered values."],
    },
    "py-length": {
        "title": "Core — validating roof length",
        "context": "Build a validation loop for a Unit 4 program. Keep asking until the user enters a number from 5 to 15 inclusive.",
        "key_facts": [
            "**Valid range:** 5–15 inclusive — decimals allowed; 5 and 15 are valid.",
            "**Not a number:** print `Please enter a number.` and re-ask.",
            "**Out of range:** print `Length must be between 5 and 15.` and re-ask.",
            "**Valid:** print `Valid length: <value>` and stop.",
        ],
        "bands": [],
        "tasks": [{"label": "Validation program", "marks": 6, "prompt": "Use a while loop with try/except ValueError and range checks; keep the prompt inside the loop."}],
        "mark_scheme": ["Catches ValueError and continues the loop.", "Accepts 5, 15 and decimals; rejects out-of-range values.", "Prints the exact feedback messages."],
    },
    "py-full": {
        "title": "Exam challenge — complete solar quote",
        "context": "Recreate the full Unit 4 program: collect customer details, validate both dimensions with retry loops, choose one band, print an itemised quote and save it.",
        "key_facts": [
            "**Validate:** length 5–15 m; width 3–5 m. Handle `ValueError` and re-prompt inside the loop.",
            "**Bands:** 15–21 → 8 panels / 3 kW / £2,300 · 22–29 → 12 / 4.5 kW / £2,300 · 30–39 → 16 / 6.4 kW / £4,200 · 40+ → 20 / 8 kW / £4,200.",
            "**Price:** £195 × panels + £1,200 inverter + installation fee.",
            "**Save:** append the same quote text to `quotation.txt` — a second run must keep both quotes.",
        ],
        "bands": [
            {"label": "15–21 m²", "panels": 8, "power": 3, "install": 2300, "total": 5060, "example": "5 m × 4 m = 20 m²"},
            {"label": "22–29 m²", "panels": 12, "power": 4.5, "install": 2300, "total": 5840, "example": "5 m × 5 m = 25 m²"},
            {"label": "30–39 m²", "panels": 16, "power": 6.4, "install": 4200, "total": 8520, "example": "8 m × 4 m = 32 m²"},
            {"label": "40+ m²", "panels": 20, "power": 8, "install": 4200, "total": 9300, "example": "10 m × 4 m = 40 m²"},
        ],
        "tasks": [{"label": "Full program", "marks": 24, "prompt": "Clear names and comments, robust validation loops, one band, accurate totals and appended quotation.txt."}],
        "mark_scheme": [
            "**Top band:** accurate conventions, informative comments, precise logic, robust error handling, informative output.",
            "**Duplicated quote risk:** use one `if/elif/else` chain; separate `if`s can fire together.",
            "**Append mode:** `open(\"quotation.txt\", \"a\")` keeps previous quotes.",
        ],
    },
    "py-debug": {
        "title": "Stretch — debug the broken quote",
        "context": "A deliberately buggy solar-quote program needs three logic fixes before it can validate width and print one correct quote.",
        "key_facts": [
            "**Bug 1:** the width prompt sits outside the loop, so the loop can never ask again.",
            "**Bug 2:** there is no `try/except ValueError`, so typing `abc` crashes the program.",
            "**Bug 3:** separate `if` statements let more than one band print, causing duplicate quotes.",
            "**Keep:** for a 5×5 roof output 12 panels, 4.5 kW and £5,840 — one quote line only.",
        ],
        "bands": [],
        "tasks": [{"label": "Debugging", "marks": 8, "prompt": "Fix the loop, add error handling and replace the band ifs with if/elif/else."}],
        "mark_scheme": ["Prompt and `float(input())` inside the validation loop.", "`except ValueError` re-prompts instead of crashing.", "One `if/elif` chain prints exactly one quote."],
    },
}


def _seed_flow_scenarios() -> list[dict[str, Any]]:
    items = []
    for raw in sc.FLOW_SCENARIOS:
        item = copy.deepcopy(raw)
        if item["id"] == "solar-quote":
            item["params"] = copy.deepcopy(DEFAULT_SOLAR_PARAMS)
            item["exam"] = _flow_exam(DEFAULT_SOLAR_PARAMS, testplan=False)
        elif item["id"] == "validated-age":
            item["exam"] = AGE_EXAM
        items.append(item)
    return items


def _seed_testplan_scenarios() -> list[dict[str, Any]]:
    items = []
    for raw in sc.TESTPLAN_SCENARIOS:
        item = copy.deepcopy(raw)
        item["params"] = copy.deepcopy(DEFAULT_SOLAR_PARAMS)
        item["exam"] = _flow_exam(DEFAULT_SOLAR_PARAMS, testplan=True)
        items.append(item)
    return items


def _seed_python_scenarios() -> list[dict[str, Any]]:
    items = []
    for raw in sc.PYTHON_SCENARIOS:
        item = copy.deepcopy(raw)
        if item["id"] == "py-bands":
            item["params"] = copy.deepcopy(DEFAULT_SOLAR_PARAMS)
            item["exam"] = make_python_scenario(DEFAULT_SOLAR_PARAMS, "py-bands")["exam"]
        elif item["id"] in PY_EXAMS:
            item["exam"] = PY_EXAMS[item["id"]]
        items.append(item)
    return items


def _seed_past_scenarios() -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {"flow": [], "testplan": [], "python": []}
    for short, key in sc.PAST_TOPICS.items():
        built = _make_generic_scenarios(build_template(key), f"past-{short}", random.Random(0))
        for kind, item in built.items():
            item["generated"] = False
            if kind == "python":
                item["title"] = item["title"].removesuffix(" (generated)")
                item["level"] = "Past paper · Core"
            out[kind].append(item)
    return out


def seed_content_items(conn: sqlite3.Connection) -> None:
    past = _seed_past_scenarios()
    kinds: list[tuple[str, list[dict[str, Any]]]] = [
        ("units", sc.UNITS),
        ("lessons", sc.LESSONS),
        ("insights", sc.EXAMINER_INSIGHTS),
        ("flow_scenarios", _seed_flow_scenarios() + past["flow"]),
        ("testplan_scenarios", _seed_testplan_scenarios() + past["testplan"]),
        ("python_scenarios", _seed_python_scenarios() + past["python"]),
        ("u3_tasks", sc.U3_TASKS),
        ("traps", sc.TRAPS),
        ("flashcards", sc.FLASHCARDS),
        ("exam_questions", sc.EXAM_QUESTIONS),
        ("tutor_suggestions", [{"id": "suggestions", **sc.TUTOR_SUGGESTIONS}]),
    ]
    for kind, items in kinds:
        # Keep infinite generated scenarios/bundles across restarts; refresh only seed content.
        conn.execute("DELETE FROM content_items WHERE kind=? AND id NOT LIKE 'gen-%'", (kind,))
        for idx, item in enumerate(items):
            conn.execute(
                "INSERT INTO content_items(kind, id, sort, data) VALUES(?,?,?,?)",
                (kind, item["id"], idx, json.dumps(item, ensure_ascii=False)),
            )


def seed_exam_sessions(conn: sqlite3.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) AS n FROM exam_sessions").fetchone()["n"]
    if count:
        # One-time fill for installations created with blank dates; entered dates are kept.
        if not get_setting(conn, "exam_dates_2027", False):
            for s in sc.EXAM_SESSIONS:
                conn.execute(
                    "UPDATE exam_sessions SET date=?, start_time=?, end_time=?, room=? WHERE id=? AND date=''",
                    (s["date"], s["start_time"], s["end_time"], s["room"], s["id"]),
                )
            set_setting(conn, "exam_dates_2027", True)
        return
    set_setting(conn, "exam_dates_2027", True)
    for s in sc.EXAM_SESSIONS:
        conn.execute(
            "INSERT INTO exam_sessions(id, unit_id, label, part, date, start_time, end_time, room, sort) VALUES(?,?,?,?,?,?,?,?,?)",
            (s["id"], s["unit_id"], s["label"], s["part"], s["date"], s["start_time"], s["end_time"], s["room"], s["sort"]),
        )


def seed_marks(conn: sqlite3.Connection) -> None:
    existing_u4 = conn.execute("SELECT COUNT(*) AS n FROM unit_marks WHERE unit_id='unit4'").fetchone()["n"]
    if not existing_u4:
        for comp in sc.U4_COMPONENTS:
            conn.execute(
                "INSERT INTO unit_marks(unit_id, key, value, updated_at) VALUES('unit4',?,?,?)",
                (comp["key"], float(comp["mark"]), now_iso()),
            )
    existing_u3 = conn.execute("SELECT COUNT(*) AS n FROM unit_marks WHERE unit_id='unit3'").fetchone()["n"]
    if not existing_u3:
        for key in ("part_a", "part_b"):
            conn.execute(
                "INSERT INTO unit_marks(unit_id, key, value, updated_at) VALUES('unit3',?,NULL,?)",
                (key, now_iso()),
            )


def seed_settings(conn: sqlite3.Connection, demo: bool, existing: bool) -> None:
    defaults = dict(sc.DEFAULT_SETTINGS)
    if existing or demo:
        # Older installations defaulted to online and did not have a setup wizard.
        defaults.update(setup_complete=True, ai_mode="online")
    if demo:
        defaults["user_name"] = "Alex"
    for key, value in defaults.items():
        row = conn.execute("SELECT key FROM settings WHERE key=?", (key,)).fetchone()
        if row is None:
            set_setting(conn, key, value)


def seed_reviews(conn: sqlite3.Connection, refresh: bool = False) -> int:
    existing = conn.execute("SELECT COUNT(*) AS n FROM exam_reviews WHERE kind='seeded'").fetchone()["n"]
    if existing and not refresh:
        return 0
    created = 0
    for seed in REVIEW_SEEDS:
        file_row = conn.execute("SELECT id FROM files WHERE name=? ORDER BY created_at ASC LIMIT 1", (seed.get("file_name"),)).fetchone()
        file_id = file_row["id"] if file_row else None
        prior_status: dict[str, str] = {}
        if refresh:
            # Remove only the seeded cards; keep any manual/AI cards and preserve status by topic.
            prior_status = {
                r["topic"]: r["status"]
                for r in conn.execute("SELECT topic, status FROM review_mistakes WHERE review_id=?", (seed["id"],)).fetchall()
            }
            conn.execute(
                "DELETE FROM review_mistakes WHERE review_id=? AND source NOT IN ('Manual entry','AI analysis')",
                (seed["id"],),
            )
        conn.execute(
            """INSERT INTO exam_reviews(id, title, unit_id, kind, file_id, summary, created_at) VALUES(?,?,?,?,?,?,?)
               ON CONFLICT(id) DO UPDATE SET title=excluded.title, unit_id=excluded.unit_id, file_id=excluded.file_id, summary=excluded.summary""",
            (seed["id"], seed["title"], seed["unit_id"], "seeded", file_id, seed["summary"], now_iso()),
        )
        for m in seed["mistakes"]:
            conn.execute(
                """INSERT INTO review_mistakes(review_id, topic, question, what_happened, why_lost, fix, marks_lost, severity, status,
                   practice_route, practice_label, lesson_id, source, created_at, updated_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    seed["id"], m["topic"], m["question"], m["what_happened"], m["why_lost"], m["fix"],
                    float(m.get("marks_lost", 0)), m.get("severity", "medium"), prior_status.get(m["topic"], m.get("status", "open")),
                    m.get("practice_route", ""), m.get("practice_label", ""), m.get("lesson_id", ""), m.get("source", ""),
                    now_iso(), now_iso(),
                ),
            )
            created += 1
    return created


def init_db(run_library_seed: bool = False) -> dict[str, Any]:
    ensure_dirs()
    init_schema()
    result: dict[str, Any] = {}
    with get_db() as conn:
        prev_version = int(get_setting(conn, "last_seed_version", 0) or 0)
        seed_content_items(conn)
        # Sample submissions, scores and reviews belong only to the opt-in demo fixture.
        demo = run_library_seed and not prev_version
        seed_exam_sessions(conn)
        seed_settings(conn, demo, existing=bool(prev_version))
        if demo:
            seed_marks(conn)
            result["library"] = seed_library(conn)
        # One-time migration: move genuine past-paper PDFs into the Exam papers section.
        if not get_setting(conn, "exam_papers_section_v1", False):
            moved = reclassify_exam_papers(conn)
            set_setting(conn, "exam_papers_section_v1", True)
            if moved:
                result["exam_papers_moved"] = moved
        if demo or (prev_version < SEED_VERSION and conn.execute(
            "SELECT 1 FROM exam_reviews WHERE kind='seeded' LIMIT 1"
        ).fetchone()):
            result["reviews_seeded"] = seed_reviews(conn, refresh=True)
        set_setting(conn, "last_seed_version", SEED_VERSION)
    return result
