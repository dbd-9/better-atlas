"""Reviewed HoldMyHand lesson library.

Original pilot lessons are tied to real Library documents by file id and version.
Generated variants are clearly labelled Atlas practice booklets: they never inherit an
official examiner judgement or a matched mark scheme from the original paper.
"""
from __future__ import annotations

import copy
import math
from datetime import date
from typing import Any

from .gantt_engine import compute_project
from . import hm_teaching as ht
from . import hm_practice as hp


def _long_date(iso: str) -> str:
    """Format an ISO date as e.g. '27 March 2023' for worked narrative; fall back to the input."""
    try:
        d = date.fromisoformat(str(iso))
        return f"{d.day} {d.strftime('%B %Y')}"
    except Exception:
        return str(iso)

U4_PAPER_ID = "f_ad327cdff3ad40b6"
U4_SCHEME_ID = "f_0b757c018465404b"
U4_REPORT_ID = "f_23504d0582864de1"
U3_PAPER_ID = "f_358e26ebd8e74486"
U3_REPORT_JAN22_ID = "f_6d01351136c9402a"
U3_REPORT_JUN22_ID = "f_316f07e4fe5a4b48"
U3_SAMPLE_ID = "f_33fd075756c84b9d"

LESSON_VERSION = "2026-12-22.2"
PACK_VERSION = "hm-pack-2"


def _depth(concise: str, standard: str, detailed: str, extremely_detailed: str) -> dict[str, str]:
    return {
        "concise": concise,
        "standard": standard,
        "detailed": detailed,
        "extremely_detailed": extremely_detailed,
    }


def _decision(
    did: str,
    title: str,
    goal: str,
    page: int,
    quote: str,
    evidence: str,
    starting: str,
    demo: str,
    prediction_prompt: str,
    prediction_answer: str,
    prediction_explanation: str,
    result_before: str,
    result_after: str,
    check: str,
    why: str,
    depth: dict[str, str],
    hints: list[str],
    errors: list[dict[str, str]],
    assessment: str,
    transfer: str,
) -> dict[str, Any]:
    return {
        "id": did,
        "title": title,
        "goal": goal,
        "evidence": {"page": page, "quote": quote, "explanation": evidence},
        "starting_point": starting,
        "demonstration": {"summary": demo},
        "prediction": {
            "prompt": prediction_prompt,
            "answer": prediction_answer,
            "explanation": prediction_explanation,
        },
        "result": {"before": result_before, "after": result_after, "check": check},
        "why": why,
        "depth": depth,
        "hints": hints,
        "error_recovery": errors,
        "assessment_link": assessment,
        "transfer": transfer,
    }


def _ann(
    aid: str, page: int, y_top: float, y_bottom: float, quote: str, label: str,
    explanation: str, activity_id: str, x: float = 0.07, w: float = 0.86,
) -> dict[str, Any]:
    return {
        "id": aid,
        "page": page,
        "rect": {"x": x, "y": round(y_top, 4), "w": w, "h": round(max(0.018, y_bottom - y_top), 4)},
        "quote": quote,
        "label": label,
        "explanation": explanation,
        "activity_id": activity_id,
        "layer": "teacher",
        "kind": "highlight",
    }


# ---------------------------------------------------------------------------
# Unit 4 — January 2026 · 31771H · W84476A · Typing speed and accuracy
# ---------------------------------------------------------------------------

def _u4_flowchart(min_chars: int, max_chars: int) -> dict[str, Any]:
    nodes = [
        {"id": "start", "type": "start", "label": "START", "x": 330, "y": 16, "w": 150, "h": 54},
        {"id": "first", "type": "input", "label": "INPUT firstName", "x": 300, "y": 96, "w": 240, "h": 58},
        {"id": "last", "type": "input", "label": "INPUT lastName", "x": 300, "y": 180, "w": 240, "h": 58},
        {"id": "count", "type": "input", "label": "INPUT numChars", "x": 300, "y": 264, "w": 240, "h": 58},
        {"id": "num_dec", "type": "decision", "label": "Is numChars a whole number?", "x": 260, "y": 354, "w": 320, "h": 92},
        {"id": "num_err", "type": "output", "label": 'OUTPUT "Enter a whole number"', "x": 760, "y": 364, "w": 270, "h": 72},
        {"id": "range_dec", "type": "decision", "label": f"Is {min_chars} <= numChars <= {max_chars}?", "x": 250, "y": 482, "w": 340, "h": 96},
        {"id": "range_err", "type": "output", "label": f'OUTPUT "Enter {min_chars} to {max_chars}"', "x": 760, "y": 492, "w": 270, "h": 72},
        {"id": "generate", "type": "process", "label": "target = generate numChars random characters", "x": 220, "y": 614, "w": 400, "h": 70},
        {"id": "show", "type": "output", "label": "OUTPUT target", "x": 300, "y": 714, "w": 240, "h": 58},
        {"id": "start_timer", "type": "process", "label": "startTime = current time", "x": 250, "y": 804, "w": 340, "h": 62},
        {"id": "attempt", "type": "input", "label": "INPUT attempt", "x": 300, "y": 898, "w": 240, "h": 58},
        {"id": "stop_timer", "type": "process", "label": "stopTime = current time; elapsed = stopTime - startTime", "x": 200, "y": 988, "w": 440, "h": 72},
        {"id": "init", "type": "process", "label": "correct = 0; position = 1", "x": 230, "y": 1094, "w": 380, "h": 62},
        {"id": "loop_dec", "type": "decision", "label": "position <= numChars?", "x": 240, "y": 1190, "w": 360, "h": 92},
        {"id": "match_dec", "type": "decision", "label": "attempt[position] = target[position]?", "x": 710, "y": 1188, "w": 360, "h": 98},
        {"id": "inc_correct", "type": "process", "label": "correct = correct + 1", "x": 750, "y": 1320, "w": 280, "h": 60},
        {"id": "inc_pos", "type": "process", "label": "position = position + 1", "x": 750, "y": 1420, "w": 280, "h": 60},
        {"id": "out", "type": "output", "label": "OUTPUT fullName, elapsed seconds, correct", "x": 170, "y": 1510, "w": 500, "h": 76},
        {"id": "end", "type": "end", "label": "END", "x": 330, "y": 1620, "w": 150, "h": 54},
    ]
    edges = [
        {"id": "e1", "from": "start", "to": "first"},
        {"id": "e2", "from": "first", "to": "last"},
        {"id": "e3", "from": "last", "to": "count"},
        {"id": "e4", "from": "count", "to": "num_dec"},
        {"id": "e5", "from": "num_dec", "to": "range_dec", "label": "Yes"},
        {"id": "e6", "from": "num_dec", "to": "num_err", "label": "No", "toSide": "left", "fromSide": "right"},
        {"id": "e7", "from": "num_err", "to": "count", "label": "retry", "fromSide": "top", "toSide": "right"},
        {"id": "e8", "from": "range_dec", "to": "generate", "label": "Yes"},
        {"id": "e9", "from": "range_dec", "to": "range_err", "label": "No", "fromSide": "right", "toSide": "left"},
        {"id": "e10", "from": "range_err", "to": "count", "label": "retry", "fromSide": "top", "toSide": "right"},
        {"id": "e11", "from": "generate", "to": "show"},
        {"id": "e12", "from": "show", "to": "start_timer"},
        {"id": "e13", "from": "start_timer", "to": "attempt"},
        {"id": "e14", "from": "attempt", "to": "stop_timer"},
        {"id": "e15", "from": "stop_timer", "to": "init"},
        {"id": "e16", "from": "init", "to": "loop_dec"},
        {"id": "e17", "from": "loop_dec", "to": "match_dec", "label": "Yes", "fromSide": "right", "toSide": "left"},
        {"id": "e18", "from": "loop_dec", "to": "out", "label": "No"},
        {"id": "e19", "from": "match_dec", "to": "inc_correct", "label": "Yes"},
        {"id": "e20", "from": "match_dec", "to": "inc_pos", "label": "No", "fromSide": "right", "toSide": "right"},
        {"id": "e21", "from": "inc_correct", "to": "inc_pos"},
        {"id": "e22", "from": "inc_pos", "to": "loop_dec", "label": "loop", "fromSide": "left", "toSide": "bottom"},
        {"id": "e23", "from": "out", "to": "end"},
    ]
    return ht.respace_flow({"nodes": nodes, "edges": edges, "viewBox": {"w": 1200, "h": 1700}})


def _u4_pseudocode(min_chars: int, max_chars: int) -> list[dict[str, Any]]:
    rows = [
        ("p_start", 0, "START", "start"),
        ("p_first", 0, "INPUT firstName", "first"),
        ("p_last", 0, "INPUT lastName", "last"),
        ("p_input_count", 0, "REPEAT", "count"),
        ("p_input_count_2", 1, "INPUT numChars", "count"),
        ("p_check_number", 1, "IF NOT isWholeNumber(numChars) THEN", "num_dec"),
        ("p_error_number", 2, 'OUTPUT "Enter a whole number"', "num_err"),
        ("p_check_range", 1, f"ELSE IF numChars < {min_chars} OR numChars > {max_chars} THEN", "range_dec"),
        ("p_error_range", 2, f'OUTPUT "Enter a number from {min_chars} to {max_chars}"', "range_err"),
        ("p_check_end", 1, "ENDIF", "range_dec"),
        ("p_until", 0, f"UNTIL isWholeNumber(numChars) AND numChars >= {min_chars} AND numChars <= {max_chars}", "range_dec"),
        ("p_generate", 0, "SET target = GENERATE_RANDOM_CHARACTERS(numChars)", "generate"),
        ("p_show_target", 0, "OUTPUT target", "show"),
        ("p_start_timer", 0, "SET startTime = CURRENT_TIME()", "start_timer"),
        ("p_input_attempt", 0, "INPUT attempt", "attempt"),
        ("p_stop_timer", 0, "SET stopTime = CURRENT_TIME()", "stop_timer"),
        ("p_elapsed", 0, "SET elapsed = stopTime - startTime", "stop_timer"),
        ("p_init", 0, "SET correct = 0", "init"),
        ("p_init_pos", 0, "SET position = 1", "init"),
        ("p_loop", 0, "WHILE position <= numChars DO", "loop_dec"),
        ("p_compare", 1, "IF attempt[position] = target[position] THEN", "match_dec"),
        ("p_inc_correct", 2, "SET correct = correct + 1", "inc_correct"),
        ("p_compare_end", 1, "ENDIF", "match_dec"),
        ("p_inc_pos", 1, "SET position = position + 1", "inc_pos"),
        ("p_loop_end", 0, "ENDWHILE", "loop_dec"),
        ("p_output_name", 0, "OUTPUT firstName, \" \", lastName", "out"),
        ("p_output_time", 0, "OUTPUT elapsed, \" seconds\"", "out"),
        ("p_output_correct", 0, "OUTPUT correct, \" of \", numChars", "out"),
        ("p_end", 0, "END", "end"),
    ]
    return [{"id": rid, "indent": indent, "text": text, "node": node} for rid, indent, text, node in rows]


def _u4_trace_cases(min_chars: int, max_chars: int) -> list[dict[str, Any]]:
    bad_low = min_chars - 1
    bad_high = max_chars + 1
    mid = min_chars + 2
    target = "".join(chr(65 + i) for i in range(mid))
    attempt = list(target)
    if mid >= 4:
        attempt[2] = "X"
        attempt[4] = "Y"
    attempt_s = "".join(attempt)
    matches = sum(1 for a, b in zip(target, attempt_s) if a == b)
    return [
        {
            "id": "invalid-then-valid",
            "title": f"Count {bad_low}, then {min_chars}",
            "inputs": [f"First name: Ada", "Last name: Lovelace", f"Count: {bad_low}, then {min_chars}", "Attempt: ABXDY"],
            "target": "ABCDE",
            "events": [
                {"line": "p_first", "vars": {"firstName": "Ada"}, "note": "Collect the first name once, before the validation loop."},
                {"line": "p_last", "vars": {"firstName": "Ada", "lastName": "Lovelace"}, "note": "Collect the last name once. The retry loop should not ask for names again."},
                {"line": "p_input_count_2", "vars": {"raw": str(bad_low)}, "note": f"First attempt: raw text {bad_low}."},
                {"line": "p_check_number", "vars": {"raw": str(bad_low), "isWholeNumber": True}, "note": "It is a whole number, so the numeric check passes."},
                {"line": "p_check_range", "vars": {"numChars": bad_low, "validRange": False}, "note": f"{bad_low} is below the inclusive minimum of {min_chars}. The range check is No."},
                {"line": "p_error_range", "vars": {"numChars": bad_low}, "note": f"Output a helpful message naming {min_chars}–{max_chars}."},
                {"line": "p_input_count_2", "vars": {"raw": str(min_chars)}, "note": "The loop repeats and asks only for the count again."},
                {"line": "p_check_range", "vars": {"numChars": min_chars, "validRange": True}, "note": f"{min_chars} is allowed: the lower endpoint is inclusive."},
                {"line": "p_generate", "vars": {"numChars": min_chars, "target": "ABCDE"}, "note": "Generate exactly numChars characters."},
                {"line": "p_show_target", "vars": {"target": "ABCDE"}, "note": "Display the target before timing starts."},
                {"line": "p_start_timer", "vars": {"startTime": 12.0}, "note": "Illustrative clock reading: 12.0 seconds."},
                {"line": "p_stop_timer", "vars": {"startTime": 12.0, "stopTime": 19.5}, "note": "Illustrative clock reading after typing: 19.5 seconds."},
                {"line": "p_elapsed", "vars": {"elapsed": 7.5}, "note": "19.5 − 12.0 = 7.5 seconds. Timing wraps only the typing entry."},
                {"line": "p_output_name", "vars": {"firstName": "Ada", "lastName": "Lovelace"}, "note": "Full name output: Ada Lovelace."},
                {"line": "p_output_time", "vars": {"elapsed": 7.5}, "note": "Time taken output with units."},
                {"line": "p_output_correct", "vars": {"correct": 3, "numChars": 5}, "note": "Illustrative target ABCDE vs ABXDY gives 3 matching positions."},
            ],
        },
        {
            "id": "non-number",
            "title": f"Non-number then {max_chars} (upper endpoint)",
            "inputs": ["Count: abc, then 15", "Attempt: 15 characters"],
            "target": "ABCDEFGHIJKLMNO"[:max_chars],
            "events": [
                {"line": "p_input_count_2", "vars": {"raw": "abc"}, "note": "Text cannot be compared as a number safely."},
                {"line": "p_check_number", "vars": {"isWholeNumber": False}, "note": "The whole-number check fails before any range comparison."},
                {"line": "p_error_number", "vars": {"raw": "abc"}, "note": "Show a clear recovery message; do not crash."},
                {"line": "p_input_count_2", "vars": {"raw": str(max_chars)}, "note": "Retry accepts a valid whole number."},
                {"line": "p_check_range", "vars": {"numChars": max_chars, "validRange": True}, "note": f"{max_chars} is allowed: the upper endpoint is inclusive."},
                {"line": "p_generate", "vars": {"numChars": max_chars}, "note": f"Generate {max_chars} characters."},
            ],
        },
        {
            "id": "upper-invalid",
            "title": f"Count {bad_high} (just above maximum)",
            "inputs": [f"Count: {bad_high}"],
            "target": "",
            "events": [
                {"line": "p_check_number", "vars": {"numChars": bad_high, "isWholeNumber": True}, "note": "Whole number check passes."},
                {"line": "p_check_range", "vars": {"numChars": bad_high, "validRange": False}, "note": f"{bad_high} is greater than {max_chars}; reject and loop back."},
                {"line": "p_error_range", "vars": {"numChars": bad_high}, "note": "Prompt again for the count."},
            ],
        },
        {
            "id": "positional-comparison",
            "title": "Position-by-position comparison (ABCDE vs ABXDY)",
            "inputs": ["target = ABCDE", "attempt = ABXDY"],
            "target": "ABCDE",
            "events": [
                {"line": "p_init", "vars": {"correct": 0, "position": 1}, "note": "Human position numbers start at 1; the total starts at 0."},
                {"line": "p_compare", "vars": {"position": 1, "target": "A", "attempt": "A", "correct": 1}, "note": "Position 1 matches."},
                {"line": "p_inc_correct", "vars": {"correct": 1}, "note": "Count this position."},
                {"line": "p_compare", "vars": {"position": 2, "target": "B", "attempt": "B", "correct": 2}, "note": "Position 2 matches."},
                {"line": "p_inc_correct", "vars": {"correct": 2}, "note": "Count this position."},
                {"line": "p_compare", "vars": {"position": 3, "target": "C", "attempt": "X", "correct": 2}, "note": "Position 3 differs: do not add, but keep going."},
                {"line": "p_compare", "vars": {"position": 4, "target": "D", "attempt": "D", "correct": 3}, "note": "Position 4 matches; counting resumes after the mismatch."},
                {"line": "p_inc_correct", "vars": {"correct": 3}, "note": "Count this position."},
                {"line": "p_compare", "vars": {"position": 5, "target": "E", "attempt": "Y", "correct": 3}, "note": "Position 5 differs; total stays 3."},
                {"line": "p_output_correct", "vars": {"correct": 3, "numChars": 5}, "note": "Final correct count is 3 of 5."},
            ],
        },
    ]


def _u4_testplan(min_chars: int, max_chars: int) -> list[dict[str, Any]]:
    bad_low = min_chars - 1
    bad_high = max_chars + 1
    mid = min_chars + 2
    target = "".join(chr(65 + i) for i in range(mid))
    attempt_list = list(target)
    if mid >= 4:
        attempt_list[2] = "X"
        attempt_list[4] = "Y"
    attempt = "".join(attempt_list)
    matches = sum(1 for a, b in zip(target, attempt) if a == b)
    return [
        {"number": 1, "type": "normal", "purpose": "Normal: all characters typed correctly", "data": f"Ada Lovelace; count {mid}; target {target}; attempt {target}", "expected": f"Name: Ada Lovelace; correct characters: {mid} of {mid}; elapsed time shown in seconds", "actual": "", "comments": ""},
        {"number": 2, "type": "normal", "purpose": "Normal: some characters incorrect", "data": f"Ada Lovelace; count {mid}; target {target}; attempt {attempt}", "expected": f"Name: Ada Lovelace; correct characters: {matches} of {mid}; elapsed time shown in seconds", "actual": "", "comments": ""},
        {"number": 3, "type": "normal", "purpose": "Normal: extra characters typed after the target", "data": f"Count {min_chars}; target ABCDE; attempt ABCDEFGH", "expected": "Only positions 1–5 are compared; correct characters: 5 of 5; extra characters do not increase the count", "actual": "", "comments": ""},
        {"number": 4, "type": "extreme", "purpose": "Boundary: minimum valid count accepted", "data": f"Count {min_chars}; target of {min_chars} characters; all typed correctly", "expected": f"Accepted; exactly {min_chars} characters generated and displayed; {min_chars} of {min_chars} correct", "actual": "", "comments": ""},
        {"number": 5, "type": "extreme", "purpose": "Boundary: one below minimum rejected, then valid count accepted", "data": f"Count {bad_low}, then {min_chars}; valid target typed", "expected": f"First entry rejected with a prompt naming {min_chars}–{max_chars}; second entry accepted; {min_chars} characters generated", "actual": "", "comments": ""},
        {"number": 6, "type": "extreme", "purpose": "Boundary: maximum valid count accepted", "data": f"Count {max_chars}; target of {max_chars} characters; all typed correctly", "expected": f"Accepted; exactly {max_chars} characters generated and displayed; {max_chars} of {max_chars} correct", "actual": "", "comments": ""},
        {"number": 7, "type": "extreme", "purpose": "Boundary: one above maximum rejected", "data": f"Count {bad_high}", "expected": f"Rejected with a prompt naming {min_chars}–{max_chars}; no characters generated", "actual": "", "comments": ""},
        {"number": 8, "type": "abnormal", "purpose": "Abnormal: non-numeric count rejected without crashing", "data": "Count abc, then 5", "expected": "Clear error message; prompt repeats; no crash; valid entry then accepted", "actual": "", "comments": ""},
        {"number": 9, "type": "abnormal", "purpose": "Abnormal: decimal count rejected as not a whole number", "data": "Count 5.5, then 5", "expected": "Rejected as not a whole number; prompt repeats; no crash", "actual": "", "comments": ""},
        {"number": 10, "type": "abnormal", "purpose": "Abnormal: blank first name rejected", "data": "First name: blank; then Ada", "expected": "Clear error message; first name requested again; valid name accepted", "actual": "", "comments": ""},
        {"number": 11, "type": "abnormal", "purpose": "Abnormal: digits in last name rejected", "data": "Last name: 123; then Lovelace", "expected": "Clear error message; last name requested again; valid name accepted", "actual": "", "comments": ""},
        {"number": 12, "type": "abnormal", "purpose": "Abnormal: shorter attempt counted position by position", "data": f"Count {min_chars}; target ABCDE; attempt AB", "expected": "Missing positions count as incorrect; correct characters: 2 of 5; program ends normally", "actual": "", "comments": ""},
    ]


def _u4_python(min_chars: int, max_chars: int) -> dict[str, Any]:
    code = f'''import random
import string
import time

MIN_CHARS = {min_chars}
MAX_CHARS = {max_chars}
LETTERS = string.ascii_uppercase


def validate_name(label):
    """Require a non-empty name made of letters, spaces, hyphens or apostrophes."""
    while True:
        value = input(f"Enter {{label}}: ").strip()
        if value and all(ch.isalpha() or ch in " -'" for ch in value):
            return value.title()
        print(f"Invalid {{label}}. Use letters, spaces, hyphens or apostrophes only.")


def read_character_count():
    """Return a whole number from MIN_CHARS to MAX_CHARS (both inclusive)."""
    while True:
        raw = input(f"Enter number of characters ({{MIN_CHARS}}-{{MAX_CHARS}}): ").strip()
        try:
            count = int(raw)
        except ValueError:
            print(f"Invalid response. Enter a whole number from {{MIN_CHARS}} to {{MAX_CHARS}}.")
            continue
        if MIN_CHARS <= count <= MAX_CHARS:
            return count
        print(f"Invalid response. Enter a whole number from {{MIN_CHARS}} to {{MAX_CHARS}}.")


def generate_target(count):
    """Create a random target of exactly count uppercase letters."""
    return "".join(random.choice(LETTERS) for _ in range(count))


def count_correct(target, attempt):
    """Count matching characters in corresponding positions (case-sensitive)."""
    correct = 0
    for position in range(len(target)):
        if position < len(attempt) and attempt[position] == target[position]:
            correct += 1
    return correct


def main():
    first_name = validate_name("first name")
    last_name = validate_name("last name")
    count = read_character_count()

    target = generate_target(count)
    print(f"\\nType these {{count}} characters exactly (case-sensitive):")
    print(target)

    start_time = time.perf_counter()
    attempt = input("Start typing: ")
    stop_time = time.perf_counter()
    elapsed = stop_time - start_time
    correct = count_correct(target, attempt)

    print("\\n--- Typing test result ---")
    print(f"Name: {{first_name}} {{last_name}}")
    print(f"Time taken: {{elapsed:.2f}} seconds")
    print(f"Correct characters: {{correct}} of {{count}}")


if __name__ == "__main__":
    main()
'''
    mid = min_chars + 2
    target = "".join(chr(65 + i) for i in range(mid))
    attempt_list = list(target)
    if mid >= 4:
        attempt_list[2] = "X"
        attempt_list[4] = "Y"
    attempt = "".join(attempt_list)
    matches = sum(1 for a, b in zip(target, attempt) if a == b)
    bad_low = min_chars - 1
    bad_high = max_chars + 1
    prelude_seq = (
        "import random, time\n"
        "_letters = iter('ABCDEFGHIJKLMNO')\n"
        "random.choice = lambda _seq: next(_letters)\n"
        "_clock = [10.0]\n"
        "def _tick():\n"
        "    _clock[0] += 2.5\n"
        "    return _clock[0]\n"
        "time.perf_counter = _tick\n"
        "time.time = _tick\n"
    )
    prelude_same = prelude_seq.replace("random.choice = lambda _seq: next(_letters)", "random.choice = lambda _seq: 'A'")
    tests = [
        {
            "name": "Normal: partly incorrect attempt, deterministic target",
            "prelude": prelude_seq,
            "runs": [{
                "stdin": f"Ada\nLovelace\n{mid}\n{attempt}\n",
                "stdout_contains": ["Name: Ada Lovelace", "Time taken: 2.50 seconds", f"Correct characters: {matches} of {mid}"],
            }],
        },
        {
            "name": "Boundary: one below minimum rejected, minimum accepted",
            "prelude": prelude_same,
            "runs": [{
                "stdin": f"Ada\nLovelace\n{bad_low}\n{min_chars}\n{'A' * min_chars}\n",
                "stdout_contains": [f"from {min_chars} to {max_chars}", f"Correct characters: {min_chars} of {min_chars}"],
            }],
        },
        {
            "name": "Boundary: maximum accepted, one above rejected first",
            "prelude": prelude_same,
            "runs": [{
                "stdin": f"Ada\nLovelace\n{bad_high}\n{max_chars}\n{'A' * max_chars}\n",
                "stdout_contains": [f"from {min_chars} to {max_chars}", f"Correct characters: {max_chars} of {max_chars}"],
            }],
        },
        {
            "name": "Abnormal: non-numeric count rejected without crashing",
            "prelude": prelude_same,
            "runs": [{
                "stdin": f"Ada\nLovelace\nabc\n{min_chars}\n{'A' * min_chars}\n",
                "stdout_contains": [f"from {min_chars} to {max_chars}", f"Correct characters: {min_chars} of {min_chars}"],
            }],
        },
        {
            "name": "Abnormal: invalid names rejected",
            "prelude": prelude_same,
            "runs": [{
                "stdin": f"123\nAda\n456\nLovelace\n{min_chars}\n{'A' * min_chars}\n",
                "stdout_contains": ["Invalid first name", "Invalid last name", "Name: Ada Lovelace"],
            }],
        },
    ]
    static_checks = [
        {"id": "bounds", "label": f"Uses inclusive {min_chars}–{max_chars} validation", "pattern": rf"MIN_CHARS\s*=\s*{min_chars}|{min_chars}\s*<=\s*\w+.*{max_chars}|{min_chars}\s*<=.*<=\s*{max_chars}", "hint": f"Check the lower and upper bounds are both inclusive: {min_chars} and {max_chars}."},
        {"id": "loop", "label": "Repeats invalid count entry with a loop", "pattern": r"while\s+True|while\s+not|for\s+.*range", "hint": "Use a loop so invalid input asks again."},
        {"id": "timer", "label": "Measures elapsed time around the typing attempt", "pattern": r"perf_counter|time\.time", "hint": "Read a clock before and after the typing input, then subtract."},
        {"id": "compare", "label": "Compares corresponding character positions", "pattern": r"range\s*\(\s*len\s*\(\s*target|zip\s*\(\s*target|position|index", "hint": "Loop over positions and compare attempt[position] with target[position]."},
        {"id": "outputs", "label": "Outputs full name, elapsed time and correct count", "pattern": r"first_name.*last_name|Name:|Time taken|Correct characters", "hint": "Print all three required outputs with clear labels and units."},
    ]
    return {
        "title": "Typing speed and accuracy program",
        "language": "Python 3",
        "min_chars": min_chars,
        "max_chars": max_chars,
        "code": code,
        "starter": 'import random\nimport string\nimport time\n\n# TODO: validate names and a whole-number count\n# TODO: generate and display the target, time the attempt and count matching positions\n',
        "tests": tests,
        "static_checks": static_checks,
        "concepts": ["input validation", "try/except ValueError", "inclusive range check", "random.choice", "perf_counter", "position-by-position comparison", "f-strings"],
        "assumptions": [
            "Matching is case-sensitive and compares the same position in target and attempt.",
            "Extra characters after the target are ignored; missing characters count as incorrect.",
            "Name validation rejects blank values and digits/spaces only inside names; this is robustness beyond the explicit brief.",
        ],
        "illustrative_run": {
            "note": "Illustrative trace only — not evidence that the learner ran a test.",
            "target": target,
            "attempt": attempt,
            "correct": matches,
            "elapsed": 7.5,
        },
    }


def _u4_activities(min_chars: int, max_chars: int, generated: bool) -> list[dict[str, Any]]:
    bad_low, bad_high = min_chars - 1, max_chars + 1
    flow = _u4_flowchart(min_chars, max_chars)
    pseudo = _u4_pseudocode(min_chars, max_chars)
    trace_cases = _u4_trace_cases(min_chars, max_chars)
    testplan = _u4_testplan(min_chars, max_chars)
    py = _u4_python(min_chars, max_chars)
    depth = {
        "concise": "Make the range inclusive and return invalid counts to the same input.",
        "standard": f"Highlight the limits {min_chars} and {max_chars}. A count of {bad_low} fails the range check; {min_chars} passes. The No path must return to the count input, not START.",
        "detailed": f"Predict {bad_low} then {min_chars}: {bad_low} is a whole number but fails the range test, shows a useful message and asks only for the count again; {min_chars} passes and generates {min_chars} characters. Keeping the names avoids asking for data the program already has.",
        "extremely_detailed": f"Step through symbol choice, whole-number handling, inclusive comparison ({min_chars} <= numChars <= {max_chars}), Yes/No labels and the retry loop back to INPUT numChars. Compare a dead-end error output with the repaired loop, translate it into REPEAT … UNTIL in pseudocode, then add rows for {bad_low}, {min_chars}, {max_chars} and {bad_high} to the test plan.",
    }
    flow_decisions = [
        _decision(
            "u4-flow-1", "Start with the inputs and the count retry loop",
            f"Build the entry sequence: START → INPUT firstName → INPUT lastName → INPUT numChars → validate the count → retry to the count input.",
            6, "The user should enter this information: • first name • last name • the number of characters the program should generate.",
            "The brief names three inputs. The Information page gives the only numeric limits. Validation must not accept arbitrary positive numbers.",
            "The canvas starts empty. Add START, the two name inputs and the count input first.",
            "Place START, two INPUT parallelograms for names and one INPUT for numChars. Add a decision for whole number and a decision for range; send both No paths to error OUTPUT shapes that loop back to INPUT numChars.",
            f"Should a count of {bad_low} be accepted? Where should the No path go?",
            f"No. {bad_low} is a whole number but is below {min_chars}; the error path must return to the count input.",
            "Returning to START would unnecessarily ask for first and last name again. Returning to the count input preserves already-entered data.",
            "An error output with no outgoing arrow (dead end).",
            f"The error output loops back to INPUT numChars; {bad_low} then {min_chars} works in one session.",
            "Trace both a rejected and an accepted value through the same entry point.",
            "BCS completeness and robust procedures for unexpected events are explicit mark-band descriptors.",
            depth,
            [f"Look at the Information page: what are the two inclusive limits?", "Where should an invalid count go back to?", "Should a whole-number check happen before a numeric comparison?"],
            [
                {"pattern": "accepts any positive number", "response": f"{bad_low} got through. Find the smallest count the brief allows and check which exit {bad_low} should take.", "repair": "Add the lower bound and an upper bound check."},
                {"pattern": "strict comparisons", "response": f"{min_chars} or {max_chars} is rejected. Use >= and <= so both endpoints are included.", "repair": f"Change the condition to {min_chars} <= numChars <= {max_chars}."},
                {"pattern": "dead end", "response": "There is no second prompt after an invalid count. Highlight the terminal shape and reconnect the retry path.", "repair": "Connect the error OUTPUT back to INPUT numChars."},
                {"pattern": "labels reversed", "response": "Read the diamond aloud as a yes/no question; trace each labelled exit.", "repair": "Swap the labels or invert the question and labels together."},
            ],
            "Activity 1 is marked out of 10 using the published Band 1–3 descriptors (0, 1–3, 4–7, 8–10). A robust retry path supports the top band; it does not earn a fixed number of marks by itself.",
            f"Change the limits to {min_chars + 1}–{max_chars - 1}. Which four boundary values would you test now?",
        ),
        _decision(
            "u4-flow-2", "Generate, display and time the attempt",
            "Place generation and display before the timing starts, then input the attempt and calculate elapsed time.",
            6, "• generate a random group of characters • display the characters the user must enter • allow the user to enter the characters • calculate the time taken by the user to enter the group of characters",
            "Timing must wrap the typing entry only. Starting the clock before the user has seen the target would include reading time.",
            "The count has passed validation. The next shape must generate exactly numChars characters.",
            "Add process 'target = generate numChars random characters', output target, process 'startTime = current time', input attempt, process 'stopTime = current time; elapsed = stopTime − startTime'.",
            "If startTime is 12.0 s and stopTime is 19.5 s, what elapsed time should be displayed?",
            "7.5 seconds. Subtract start from stop.",
            "Those clock readings are illustrative; the worked trace labels them as such and never presents them as a real learner run.",
            "No timer shapes yet.",
            "The attempt is bracketed by start and stop clock readings and the process subtracts them.",
            "Check that generation and display happen before startTime.",
            "Activity 4 requires a working program that measures time accurately; Activity 1 must plan that timing.",
            depth,
            ["Which two actions must happen before timing starts?", "Which clock reading is subtracted from which?", "Does the time output need units?"],
            [
                {"pattern": "timer starts too early", "response": "The clock starts before the target is displayed. Move startTime after OUTPUT target.", "repair": "Place startTime immediately before INPUT attempt."},
                {"pattern": "subtraction reversed", "response": "stopTime − startTime gives elapsed time; startTime − stopTime would be negative.", "repair": "Swap the subtraction order."},
                {"pattern": "missing time output", "response": "The brief requires time taken in the final display.", "repair": "Add an OUTPUT with elapsed seconds."},
            ],
            "The flowchart must show full coverage of outputs and processes with complete, efficient links.",
            "Remove the display of target from a copy of the chart. Which requirement fails, and what would a user see?",
        ),
        _decision(
            "u4-flow-3", "Count matching positions with a loop",
            "Use a counter initialised to 0, compare each corresponding position, increment only on a match, and advance the position until the loop ends.",
            6, "• calculate the number of characters entered correctly.",
            "Accuracy is position-by-position: every character in the target has a corresponding position. Counting whether a letter appears anywhere would be wrong.",
            "The attempt has been entered. The chart needs a loop with a counter and a position index.",
            "Add process 'correct = 0; position = 1'; decision 'position <= numChars?'; Yes branch to decision 'attempt[position] = target[position]?'; Yes increments correct; both paths increment position and loop back; No exits to outputs.",
            "Target ABCDE, attempt ABXDY. How many positions match?",
            "Three: positions 1 (A), 2 (B) and 4 (D). Position 3 (C vs X) and 5 (E vs Y) do not match.",
            "A mismatch must not stop the loop or reset the counter.",
            "No loop or counter.",
            "A bounded loop compares every position exactly once and preserves earlier matches after a mismatch.",
            "Trace ABCDE vs BACDE: every letter is in the target, but only positions 3–5 match (3 correct).",
            "Full coverage of processes and accurate, robust links support the top band.",
            depth,
            ["Where should the counter start?", "What happens to the counter when a position differs?", "What ends the loop?"],
            [
                {"pattern": "counter reset on mismatch", "response": "A mismatch should skip the increment, not reset the total.", "repair": "Send the No path to position = position + 1."},
                {"pattern": "loop never ends", "response": "Check that position increases on every pass and the condition stops at numChars.", "repair": "Increment position on both branches and loop while position <= numChars."},
                {"pattern": "membership check", "response": "ABCDE vs BACDE exposes checking whether a letter appears anywhere. Compare the same index in both strings.", "repair": "Use attempt[position] = target[position]."},
            ],
            "A complete, efficient algorithm with precise logical operations is needed in pseudocode and the program.",
            "What assumption does the worked chart make about uppercase/lowercase letters? How would you state it?",
        ),
        _decision(
            "u4-flow-4", "Finish with all three required outputs",
            "Connect the loop exit to OUTPUTs for full name, elapsed time and correct count, then END.",
            6, "• Display: – the user's full name – the time taken to enter the group of characters – the number of characters entered correctly.",
            "The final output must identify the person, show time with units and show the correct count. 'Done' is not meaningful.",
            "The loop has ended; no outputs exist yet.",
            "Add OUTPUT for firstName + lastName, elapsed seconds and correct of numChars, then END. Ensure no branch is a dead end.",
            "Which three values must appear in the final output?",
            "Full name, time taken (with units) and number of characters entered correctly.",
            "The examiner report's poor response lost marks for missing final outputs and dead ends.",
            "No final outputs; loop path could end without display.",
            "Every valid path reaches one END after displaying all required outputs.",
            "Read the chart as the computer; every arrow should have a destination and every requirement should appear.",
            "Outputs meaningful and complete; BCS symbols accurate throughout.",
            depth,
            ["Read the Display bullet on page 6 again.", "Are there any arrows with nowhere to go?", "Does the output identify units for time?"],
            [
                {"pattern": "missing outputs", "response": "The chart computes values but never displays them. Add OUTPUT shapes for all three required values.", "repair": "Add full name, elapsed time and correct count outputs before END."},
                {"pattern": "dead end", "response": "A path stops at a shape with no outgoing arrow. Connect it to the next step or END.", "repair": "Give every non-END shape an outgoing flow arrow."},
            ],
            "Complete links and full coverage of outputs are explicit Band 3 descriptors.",
            "Change the output requirement to include a percentage accuracy. Where would that process and output go?",
        ),
    ]

    pseudo_decisions = [
        _decision(
            "u4-pseudo-1", "Translate each shape into one precise instruction",
            "Keep the flowchart and pseudocode side by side. Each shape maps to an instruction or a block; selecting one highlights the other.",
            8, "Produce pseudocode that a software developer could use to create the program.",
            "Pseudocode must show sequence, selection, iteration and naming clearly. It is not Python and should not depend on language-specific syntax.",
            "The flowchart is complete. The pseudocode editor begins empty.",
            "Reveal the worked pseudocode line by line. Each line carries the node id of its corresponding shape so both views highlight together.",
            "Which pseudocode line corresponds to the range decision?",
            f"ELSE IF numChars < {min_chars} OR numChars > {max_chars} THEN — it maps to the range diamond.",
            "A developer reading only the pseudocode must be able to see both limits and the retry loop.",
            "Pseudocode has no structure.",
            "A REPEAT … UNTIL loop encloses the count input and validation; indentation shows which lines repeat.",
            "Select the range decision in the chart: its matching pseudocode line and node light up.",
            "Structure, hierarchy, indentation and precise logical operations are the Activity 2 band descriptors.",
            depth,
            ["Which shape does INPUT numChars map to?", "Which lines repeat when the count is invalid?", "Are both limits visible in the condition?"],
            [
                {"pattern": "loop reads nothing new", "response": "If the loop repeats without asking for numChars again it can never recover. Step backwards to the missing INPUT.", "repair": "Place INPUT numChars inside the validation loop."},
                {"pattern": "missing indentation", "response": "Indentation shows what repeats and what belongs to the IF branches.", "repair": "Indent the input, checks and error outputs inside REPEAT … UNTIL."},
                {"pattern": "vague calculation", "response": "'Calculate accuracy' hides the logic. Show the position-by-position comparison and counter.", "repair": "Write the loop, comparison and increment explicitly."},
            ],
            "A logically equivalent loop structure or clear variable names are acceptable; precision and consistency matter.",
            "Rewrite the loop as a WHILE loop. Which extra step is needed before it, and why?",
        ),
        _decision(
            "u4-pseudo-2", "Make the loop stop and track variables",
            "Initialise correct and position before the loop; increment position on every pass; stop when position > numChars.",
            8, "Produce pseudocode that a software developer could use to create the program.",
            "A loop needs a clearly controlled termination condition. The counter must only increase on a match.",
            "The validation loop is written. The comparison loop is next.",
            "Reveal SET correct = 0, SET position = 1, WHILE position <= numChars DO, the IF, the two increments and ENDWHILE.",
            "What happens to correct and position on a mismatch?",
            "position increases by 1; correct stays the same.",
            "Each iteration must advance position so the loop terminates after numChars comparisons.",
            "No initialisation or increment shown.",
            "Every pass compares one position, updates correct conditionally and advances position.",
            "Run the trace with ABCDE vs ABXDY: correct changes 0→1→2→2→3→3 and position advances 1→2→3→4→5→6.",
            "Precise logical operations leading to a complete and accurate solution are required for Band 3.",
            depth,
            ["What value stops the loop?", "Which variable changes on every pass?", "Which variable changes only on a match?"],
            [
                {"pattern": "infinite loop", "response": "If position never increases, the loop never reaches numChars + 1.", "repair": "Add SET position = position + 1 outside the IF but inside the loop."},
                {"pattern": "increment both branches", "response": "Incrementing position is required on every pass, not only matches; incrementing correct only on matches.", "repair": "Put position increment after ENDIF; keep correct increment inside the match branch."},
            ],
            "Hierarchy and indentation must be consistent and readable.",
            "What would change if the loop started at position = 0? Which comparison and output numbers would change?",
        ),
        _decision(
            "u4-pseudo-3", "Include every required output",
            "Output the full name, elapsed time with units and correct count after the loop.",
            8, "• Display: – the user's full name – the time taken to enter the group of characters – the number of characters entered correctly.",
            "Pseudocode must describe all outputs, not just the calculation.",
            "The loop ends. No outputs are shown yet.",
            "Add OUTPUT lines for firstName + lastName, elapsed seconds and correct of numChars, then END.",
            "Why is the output of elapsed time placed after the loop?",
            "The time was measured around the attempt, before comparison; displaying it after comparison does not change the measured value.",
            "The elapsed value must already exist before it is output; the comparison loop is not inside the timed section.",
            "No final outputs.",
            "All three required outputs are present and unambiguous.",
            "Compare the pseudocode outputs with page 6 bullet list; tick each one.",
            "The mark scheme checks that the sequence produces the correct outcomes.",
            depth,
            ["Check the three Display bullets.", "Are the outputs after the loop?", "Does each value have a clear label?"],
            [
                {"pattern": "outputs inside loop", "response": "Outputs inside the comparison loop would repeat for every character. Move them after ENDWHILE.", "repair": "Place the three OUTPUT lines after the loop."},
            ],
            "Complete and efficient sequence with consistent naming.",
            "Add an accuracy percentage output. Write the process line and state whether it changes the marks or just adds detail.",
        ),
    ]

    test_decisions = [
        _decision(
            "u4-test-1", "Choose normal, abnormal and extreme data",
            "Plan tests that cover all-correct and partly-incorrect entries, invalid types and both boundaries.",
            8, "Use the document testplan.rtf to plan the testing of your complete program.",
            "The mark scheme awards the top band only for a thorough plan with a range of normal, abnormal and extreme data and specific expected results.",
            "The test plan has one empty row.",
            "Reveal the worked rows: normal all-correct and partly incorrect, extra characters, boundary values around both limits, non-numeric and decimal counts, invalid names, shorter attempt.",
            f"Which values sit exactly on the boundaries for {min_chars}–{max_chars}?",
            f"{min_chars} and {max_chars} are valid; {bad_low} and {bad_high} are just outside.",
            "Testing one valid interior value cannot catch an off-by-one error at either endpoint.",
            "One empty row with no purpose or data.",
            "A structured table with specific data and expected outputs for each row.",
            "Expected results state exact outputs (name, count, time shown), not 'works'.",
            "Expected results are specific and accurate based on identified test data (Band 3 descriptor).",
            depth,
            ["What is the smallest valid count?", "What is the largest valid count?", "What input is not a number at all?", "What happens if the attempt is shorter than the target?"],
            [
                {"pattern": "generic expected result", "response": "'Works' cannot be checked. State the exact values the program should display.", "repair": "Write the expected name, correct count and that elapsed time is shown in seconds."},
                {"pattern": "missing boundaries", "response": "Test both endpoints and one value just outside each endpoint.", "repair": f"Add rows for {bad_low}, {min_chars}, {max_chars} and {bad_high}."},
                {"pattern": "only normal data", "response": "Add abnormal type tests and extreme boundary tests.", "repair": "Include abc, 5.5, blank name and shorter attempt rows."},
            ],
            "Activity 3 is worth 6 marks; the official bands are 0, 1–2, 3–4 and 5–6.",
            "If the limits became 6–12, write the four boundary test values.",
        ),
        _decision(
            "u4-test-2", "Keep expected results separate from real run evidence",
            "Leave Actual Result blank until you actually run the program. Record observed output and actions honestly.",
            9, "record the outcomes of your testing and any actions taken in your test plan document.",
            "Never invent test evidence. The worked plan shows expected results only; actual results must come from a real run.",
            "Expected results are filled in; actual results are blank.",
            "Run the program in the Python workspace, copy the real observed output into Actual Result, and note any fix and retest.",
            "Is the worked plan's illustrative 7.5 seconds real test evidence?",
            "No. It is labelled illustrative and cannot be submitted as evidence of a run.",
            "Evidence must come from executing the program; an Atlas illustration is teaching material.",
            "Actual Result empty.",
            "Actual Result remains empty until the learner runs the code; real runs are saved as evidence and can be inserted.",
            "Run the code in the sandbox; only a saved real run can fill Actual Result.",
            "Testing shows an iterative process identifying and resolving errors (Activity 4 testing descriptor).",
            depth,
            ["Where do actual results come from?", "What should you write if a test fails?", "Should you change expected results to match a buggy program?"],
            [
                {"pattern": "invented actual result", "response": "Actual results must come from a real execution. Run the code, then record what appeared.", "repair": "Use the Run button and attach the saved observed output."},
                {"pattern": "edited expected to pass", "response": "Do not rewrite the expected result to match a bug. Record the failure, fix the logic and retest.", "repair": "Keep the expected result, note the bug and record the retest."},
            ],
            "Fabricated evidence is a study-policy breach as well as an assessment problem.",
            "Run one boundary test yourself. Which actual output did you observe?",
        ),
    ]

    program_decisions = [
        _decision(
            "u4-code-1", "Validate input with a loop that can recover",
            "Use helper functions to validate names and the count. Reject non-whole numbers without crashing and repeat until valid.",
            f"{min_chars}–{max_chars} inclusive (Information page 7)",
            f"Minimum number of characters = {min_chars}; Maximum number of characters = {max_chars}",
            "`int(raw)` raises ValueError for 'abc' or '5.5'; catching it prevents a crash and lets the loop ask again.",
            "Starter contains imports only.",
            "Reveal validate_name and read_character_count. Both use while True, validate, print a clear message and continue/return.",
            f"What happens if the user types 5.5?",
            "It is rejected as not a whole number; the prompt repeats.",
            "int('5.5') raises ValueError; 5.5 is not a whole number of characters.",
            "Count accepted without validation.",
            "Whole-number and inclusive range validation loop back to the same prompt with specific messages.",
            "Test abc, 5.5, 4, 5, 15 and 16.",
            "Robust validation and error checking are explicit program descriptors; the examiner report's poor response crashed or looped forever.",
            depth,
            ["What exception does int('abc') raise?", "What are the inclusive limits?", "Which loop repeats until input is valid?"],
            [
                {"pattern": "checks range before number", "response": "Comparing text with numbers raises TypeError. Validate whole number first, then range.", "repair": "Wrap int() in try/except and only compare after conversion."},
                {"pattern": "off-by-one", "response": f"Check the endpoints: {min_chars} and {max_chars} are valid, {bad_low} and {bad_high} are not.", "repair": f"Use MIN_CHARS <= count <= MAX_CHARS."},
            ],
            "Program band 4 requires accurate validation and checking procedures throughout.",
            f"Change MIN_CHARS/MAX_CHARS to 6 and 12. Which lines and tests must change?",
        ),
        _decision(
            "u4-code-2", "Generate, display, time and compare",
            "Generate exactly numChars characters, display them, measure only the typing entry and count matching positions.",
            "Set Task Brief page 6",
            "• calculate the time taken by the user to enter the group of characters • calculate the number of characters entered correctly.",
            "`random.choice` inside a loop/comprehension gives exactly count characters. `perf_counter` before and after input measures elapsed time. The comparison loop uses range(len(target)).",
            "Validation helpers exist; main() needs the test logic.",
            "Reveal generate_target, count_correct and main(). Run the deterministic test harness to see a real result for the worked code.",
            "Target ABCDEF, attempt ABXDYF: how many positions match?",
            "Four: positions 1, 2, 4 and 6.",
            "C vs X and E vs Y differ; the other four positions match.",
            "No generation or comparison code.",
            "Worked code passes the deterministic normal, boundary and abnormal tests.",
            "Inspect the real sandbox output; note that a generated random target varies between runs.",
            "Program band 4: precise logical operations, fully functional, accurate and informative output.",
            depth,
            ["Which loop repeats numChars times?", "Where must start_time be placed?", "How do you handle a shorter attempt?", "What is the default comparison case rule?"],
            [
                {"pattern": "loop stops at first mismatch", "response": "The comparison must continue after a mismatch. Check that position increments on both branches.", "repair": "Compare using a for loop over positions and only increment correct on equality."},
                {"pattern": "timer reversed", "response": "Use stop_time - start_time.", "repair": "Read start_time before input and stop_time immediately after."},
                {"pattern": "index error", "response": "A shorter attempt has no character at some positions. Check position < len(attempt) first.", "repair": "Guard the comparison or compare zip(target, attempt) plus missing positions as incorrect."},
            ],
            "Examiner report page 31 shows a real poor response with an infinite loop after one incorrect character; the fix is to advance position unconditionally.",
            "Run a shortened attempt such as AB. What count and output do you observe?",
        ),
        _decision(
            "u4-code-3", "Build iterative testing evidence and an evaluation",
            "Record a real failing expectation, the cause, the change and a retest. Then evaluate requirements, quality, conventions and changes with evidence.",
            "Page 9 Activity 4 and Activity 5",
            "• test your solution throughout the development process to ensure that it functions as expected • record the outcomes of your testing and any actions taken in your test plan document.",
            "The testing band rewards an iterative process that identifies and resolves errors and improves efficiency, with clear comments on what happened.",
            "A working program and test plan exist.",
            "Run each planned test in the sandbox. Save real outputs into Actual Result. For any failure, record the observed output, diagnose it, change the code and run an adjacent regression test.",
            "If test 15 fails because 'abc' crashes the program, what must the retest show?",
            "The same abc input is rejected with a clear message, the prompt repeats, and a following valid count works.",
            "A fix is only evidenced by rerunning the failing case and a nearby case that could regress.",
            "No testing evidence recorded.",
            "The test plan's Actual Result column contains genuine saved run outputs; the evaluation cites requirement → evidence → judgement → improvement.",
            "Check every claim in the evaluation against a real run or code line.",
            "Testing band 3 (5–6 marks) requires an iterative process; evaluation band 4 (10–12 marks) requires fully supported judgements.",
            depth,
            ["Which test failed?", "What was the actual output?", "What exact change fixed it?", "Which retest proves the fix?", "Which requirement does it affect?"],
            [
                {"pattern": "tested but no action", "response": "Describe the failure, the cause, the change and the retest, not just 'it worked'.", "repair": "Add cause → change → retest evidence for each failure."},
                {"pattern": "evaluation lists features", "response": "A list is not an evaluation. Link each requirement to observed evidence and judge how well it is met.", "repair": "Use requirement → evidence → judgement → effect on user → remaining limitation."},
            ],
            "Testing and evaluation are separately marked (6 and 12 marks); the examiner report shows strong and weak examples.",
            "Take one real failing test from your own run and write a four-sentence evidence paragraph.",
        ),
    ]

    worked_eval = (
        "The program meets the explicit input, validation, random target, timing, comparison and output requirements. "
        "For example, read_character_count uses 5 <= count <= 15, so 4 is rejected and 5 is accepted; the deterministic test harness shows "
        "'Ada Lovelace', 'Time taken: 2.50 seconds' and the matching count. Names and counts are validated in loops, so invalid text does not crash the program. "
        "The implementation uses meaningful names, snake_case naming conventions, small helper functions, docstrings and comments, with constants for the limits, making it readable and maintainable. "
        "One limitation is that matching is case-sensitive: typing abcde for target ABCDE scores 0, which is a deliberate assumption but could be changed with .upper() if the client prefers case-insensitive matching. "
        "During development, the count validation originally accepted any positive integer; testing 4 exposed the gap, so the inclusive bounds were added and boundary tests were rerun. "
        "If I extended the program, I would display accuracy as a percentage and allow a configurable number of attempts. "
        "This is an illustrative Atlas evaluation using illustrative runs, not a claim that a learner executed those runs."
    )
    eval_decisions = [
        _decision(
            "u4-eval-1", "Turn evidence into justified judgements",
            "Structure the evaluation around requirements, quality/performance, coding conventions and development changes, citing observed evidence for each judgement.",
            "Page 9 Activity 5",
            "You should cover: • how well your solution meets the requirements of the scenario • the quality and performance of your program • the choices you made about coding conventions • the changes you made during the development process.",
            "The top evaluation band requires accurate technical vocabulary, fully supported justification of changes and coding conventions, coherent links to requirements, and valid supported judgements.",
            "A draft lists 'I used functions and validation and it works'.",
            "Reveal the worked evaluation paragraph by paragraph. Each judgement is paired with a specific piece of evidence or a labelled limitation.",
            "Which sentence in the worked evaluation makes a limitation explicit?",
            "The case-sensitive matching limitation: typing abcde for ABCDE scores 0; .upper() would change it.",
            "A strong evaluation acknowledges a real limitation and its effect on the user instead of claiming perfection.",
            "Feature list with unsupported claims.",
            "Four requirement/quality paragraphs with evidence, plus a justified change and a limitation.",
            "For each claim, ask: what evidence in my code or real run proves this?",
            "Evaluation bands 1–3, 4–6, 7–9 and 10–12; the examiner report rewards truthful, supported judgement and penalises unsupported or superficial claims.",
            depth,
            ["What evidence supports the validation claim?", "Which coding convention choice can you justify?", "What limitation affects a user?", "Which change did you actually make and retest?"],
            [
                {"pattern": "unsupported praise", "response": "Replace 'it works well' with the requirement, the observed result and a judgement.", "repair": "Write requirement → evidence → judgement → user impact."},
                {"pattern": "no changes justified", "response": "Explain one real change during development, why it was needed, what you altered and what the retest showed.", "repair": "Use the failing test record as evidence."},
                {"pattern": "focus on other activities", "response": "Keep the evaluation on the program and coding process, not the flowchart or pseudocode.", "repair": "Remove unrelated activity commentary and deepen program evidence."},
            ],
            "Activity 5 is worth 12 marks; no marks are invented by Atlas. Any Atlas estimate is labelled and tied to the published descriptors.",
            "Write one paragraph about a real bug you fixed, using cause → change → retest → effect.",
        ),
    ]

    return [
        {
            "id": "u4-a1-flowchart", "number": 1, "part": "Part S", "title": "Activity 1 · Flowchart", "short_title": "Flowchart",
            "marks": 10, "advised_minutes": 70, "tool": "flowchart", "submission": "activity1flowchart_[Registration number]_[surname]_[first letter of first name] as PDF",
            "requirement": f"Produce a BCS flowchart for the typing speed and accuracy program. Counts are whole numbers from {min_chars} to {max_chars} inclusive.",
            "brief": "Plan the complete logic with accurate BCS symbols, clear labels, complete links and robust retry paths.",
            "steps": ht.u4_flow_steps(min_chars, max_chars),
            "worked": {"flowchart": flow, "pseudocode": pseudo, "trace_cases": trace_cases, "explanation": "Every path reaches END. Invalid count routes loop back to INPUT numChars; timing wraps INPUT attempt; comparison loops through each position."},
            "checks": [
                {"id": "has_start_end", "label": "One START and one END oval", "type": "flow_structure"},
                {"id": "bcs_symbols", "label": "Uses input/output, process, decision and terminator shapes correctly", "type": "flow_structure"},
                {"id": "whole_number", "label": "Rejects non-whole-number counts before range comparison", "type": "flow_logic"},
                {"id": "inclusive_range", "label": f"Range check includes {min_chars} and {max_chars} and rejects {bad_low}/{bad_high}", "type": "flow_logic"},
                {"id": "retry_loop", "label": "Invalid count returns to INPUT numChars with a useful error message", "type": "flow_logic"},
                {"id": "labels", "label": "Every decision has exactly two labelled exits (Yes/No)", "type": "flow_structure"},
                {"id": "timer", "label": "Timing starts after displaying the target and stops after the attempt", "type": "flow_logic"},
                {"id": "comparison", "label": "Compares corresponding positions and accumulates matches", "type": "flow_logic"},
                {"id": "outputs", "label": "Outputs full name, elapsed time and correct count before END", "type": "flow_logic"},
            ],
            "mark_bands": [
                {"band": "Band 0", "marks": "0", "descriptor": "No rewardable material."},
                {"band": "Band 1", "marks": "1–3", "descriptor": "Limited or inaccurate BCS symbols; arbitrary breakdown; limited coverage of inputs, outputs and processes; incomplete links or limited handling of unexpected events."},
                {"band": "Band 2", "marks": "4–7", "descriptor": "BCS symbols mostly accurate; relevant breakdown lacking detail; coverage of most inputs/outputs/processes; complete links but possibly inefficient; accurate handling of some unexpected events."},
                {"band": "Band 3", "marks": "8–10", "descriptor": "Accurate BCS symbols; detailed relevant breakdown; full coverage with consistent naming; complete efficient links with accurate robust procedures for unexpected events."},
            ],
            "examiner_evidence": [
                {"label": "Official example · Band 3 (9 marks)", "source": "January 2026 examiner report pp. 8–11", "finding": "Accurate BCS symbols, validation, full coverage, generation loop and comparison loop — but a logic error in the range check still limited it to the middle of Band 3.", "lesson": "A strong chart can still contain one error. Find the range check and repair it in your own copy; Atlas does not promise the repair earns the tenth mark."},
                {"label": "Official poor example · Band 1 (1 mark)", "source": "January 2026 examiner report pp. 12–13", "finding": "Correct BCS symbols but incomplete process, dead ends, incorrect logic and no final outputs.", "lesson": "Dead ends and missing outputs prevent a chart from fulfilling the scenario."},
            ],
            "common_mistakes": [
                {"mistake": "Accepts any positive number", "why": f"4 is positive but below the minimum {min_chars}.", "fix": f"Add both bounds: {min_chars} <= numChars <= {max_chars}."},
                {"mistake": "Uses strict > and < comparisons", "why": f"5 or 15 would be rejected although the paper includes both endpoints.", "fix": "Use >= and <=."},
                {"mistake": "Rejects invalid input and stops", "why": "There is no second prompt after an invalid count.", "fix": "Connect the error output back to INPUT numChars."},
                {"mistake": "Checks a number before handling text", "why": "Text cannot be compared numerically; conversion fails.", "fix": "Use a whole-number validation step before the range check and test text followed by a valid number."},
                {"mistake": "Branch labels reversed", "why": "A valid count loops and an invalid one continues.", "fix": "Read the diamond aloud and trace each labelled exit; an inverted question with inverted labels is also valid."},
            ],
            "transfer": {"prompt": f"Change the limits to {min_chars + 1}–{max_chars - 1} and redraw the range check and retry path.", "answer": f"The range condition becomes {min_chars + 1} <= numChars <= {max_chars - 1}; boundary tests become {min_chars}, {min_chars + 1}, {max_chars - 1}, {max_chars}."},
        },
        {
            "id": "u4-a2-pseudocode", "number": 2, "part": "Part S", "title": "Activity 2 · Pseudocode", "short_title": "Pseudocode",
            "marks": 10, "advised_minutes": 70, "tool": "pseudocode", "submission": "activity2pseudocode_[Registration number]_[surname]_[first letter of first name] as PDF",
            "requirement": "Produce unambiguous, indented pseudocode that a developer could use to create the program.",
            "brief": "Use standard keywords and show hierarchy, sequence, validation, generation, timing, comparison and all outputs.",
            "steps": ht.u4_pseudo_steps(min_chars, max_chars, pseudo),
            "worked": {"pseudocode": pseudo, "flowchart": flow, "trace_cases": trace_cases, "explanation": "The worked pseudocode uses REPEAT … UNTIL for count validation, a WHILE loop for comparison and explicit outputs. Equivalent loop structures and clear variable names are accepted."},
            "checks": [
                {"id": "validation_loop", "label": f"Count validation repeats until a whole number from {min_chars} to {max_chars} is entered", "type": "pseudo"},
                {"id": "indentation", "label": "Blocks are consistently indented", "type": "pseudo"},
                {"id": "generation", "label": "Generates and displays exactly numChars random characters", "type": "pseudo"},
                {"id": "timing", "label": "Starts timing after display and stops after input; elapsed = stop − start", "type": "pseudo"},
                {"id": "comparison", "label": "Compares corresponding positions, counts matches and terminates", "type": "pseudo"},
                {"id": "outputs", "label": "Outputs full name, elapsed time with units and correct count", "type": "pseudo"},
            ],
            "mark_bands": [
                {"band": "Band 0", "marks": "0", "descriptor": "No rewardable material."},
                {"band": "Band 1", "marks": "1–3", "descriptor": "Some hierarchy/indentation; sequence partly incomplete/incorrect; inconsistent naming; inaccurate logical operations."},
                {"band": "Band 2", "marks": "4–7", "descriptor": "Appropriate hierarchies/indentation but not always consistent; sequence complete but inefficient or minor inaccuracies; appropriate naming; precise most logical operations."},
                {"band": "Band 3", "marks": "8–10", "descriptor": "Consistent hierarchy and indentation; complete, efficient sequence producing correct outcomes; precise logical operations; consistent naming."},
            ],
            "examiner_evidence": [
                {"label": "Official example · Band 3 (10 marks)", "source": "January 2026 examiner report pp. 14–15", "finding": "All requirements covered; appropriate hierarchy/indentation; validation loops; counter for correct characters; detailed output."},
                {"label": "Official poor example · Band 1 (3 marks)", "source": "January 2026 examiner report pp. 16–17", "finding": "The page is headed 'Good response' but the explicit commentary says the solution is incomplete: no validation loop, no characters generated, no checks on characters input and no results generated.", "lesson": "Trust the explicit examiner commentary and evidence, not a heading."},
            ],
            "common_mistakes": [
                {"mistake": "Loop repeats without reading a new count", "why": "It can never recover from invalid input.", "fix": "Place INPUT numChars inside the loop."},
                {"mistake": "Timer starts before target is displayed", "why": "Reading time is wrongly included.", "fix": "Start timing after OUTPUT target."},
                {"mistake": "Counter increases on every iteration", "why": "Every position would look correct.", "fix": "Increment correct only inside the match branch."},
            ],
            "transfer": {"prompt": "Rewrite the count validation using a WHILE loop instead of REPEAT … UNTIL.", "answer": f"Set a valid flag/read count before the loop; WHILE count is not a whole number or outside {min_chars}–{max_chars}, output the message and INPUT numChars again."},
        },
        {
            "id": "u4-a3-testplan", "number": 3, "part": "Part S", "title": "Activity 3 · Test plan", "short_title": "Test plan",
            "marks": 6, "advised_minutes": 35, "tool": "testplan", "submission": "activity3testplan_[Registration number]_[surname]_[first letter of first name] as PDF",
            "requirement": "Complete Testplan.rtf with test number, purpose, test data and specific expected result, ready to add actual results in Activity 4.",
            "brief": "Plan normal, abnormal and extreme tests. Separate expected results from real observed results.",
            "steps": ht.u4_testplan_steps(min_chars, max_chars, testplan),
            "worked": {"rows": testplan, "illustrative_note": "Worked expected results are teaching examples; Actual Result stays blank until a real run.", "coverage": {"normal": 3, "abnormal": 5, "extreme": 4}},
            "checks": [
                {"id": "coverage", "label": "Includes normal, abnormal and extreme data", "type": "testplan"},
                {"id": "boundaries", "label": f"Covers {bad_low}, {min_chars}, {max_chars} and {bad_high}", "type": "testplan"},
                {"id": "specific_expected", "label": "Expected results are specific (names, count, time with units), not generic 'works'", "type": "testplan"},
                {"id": "invalid_types", "label": "Tests non-numeric and decimal counts and invalid names", "type": "testplan"},
                {"id": "accuracy", "label": "Tests both all-correct and partly-incorrect position-by-position accuracy", "type": "testplan"},
                {"id": "evidence_integrity", "label": "Actual results only come from real runs; no invented evidence", "type": "testplan"},
            ],
            "mark_bands": [
                {"band": "Band 0", "marks": "0", "descriptor": "No rewardable material."},
                {"band": "Band 1", "marks": "1–2", "descriptor": "Too narrow to confirm a working solution; limited normal/abnormal/extreme data; expected results generic or mostly inaccurate."},
                {"band": "Band 2", "marks": "3–4", "descriptor": "Adequate to confirm a working solution with some normal, abnormal and extreme data; expected results accurate but may lack detail."},
                {"band": "Band 3", "marks": "5–6", "descriptor": "Thorough range of normal, abnormal and extreme data; expected results specific and accurate based on identified test data."},
            ],
            "examiner_evidence": [
                {"label": "Official example · Band 2 (4 marks)", "source": "January 2026 examiner report p. 25", "finding": "A range of data with specific expected results; strong enough to confirm a working solution, though not the top band."},
                {"label": "Official poor example · Band 1 (1 mark)", "source": "January 2026 examiner report p. 27", "finding": "Tests parts of the solution and some validation, but no real test data in the table.", "lesson": "Purpose alone is not test data."},
            ],
            "common_mistakes": [
                {"mistake": "Expected result says 'works'", "why": "It cannot be checked objectively.", "fix": "State exact name, count and that elapsed time is shown in seconds."},
                {"mistake": "Only tests valid counts", "why": "Misses invalid types and endpoints.", "fix": f"Add {bad_low}, {bad_high}, abc, 5.5, blank/digit names and shorter attempt."},
                {"mistake": "Fills Actual Result without running", "why": "Fabricated evidence is dishonest and invalid.", "fix": "Run the program and record the real output."},
            ],
            "transfer": {"prompt": f"For limits 6–12, list the four boundary values and the expected result for a partly incorrect 6-character attempt.", "answer": "5 (invalid), 6 (valid), 12 (valid), 13 (invalid). Example target ABCDEF vs ABXDYF gives 4 of 6 correct."},
        },
        {
            "id": "u4-a4-program", "number": 4, "part": "Part S", "title": "Activity 4 · Program & testing", "short_title": "Program & testing",
            "marks": 30, "advised_minutes": 140, "tool": "python", "submission": "activity4code_… as .txt and PDF; activity4testing_… as PDF",
            "requirement": "Write, test and debug the complete program in a C-family language or Python 3.4+, and record genuine iterative testing evidence.",
            "brief": "Implement validation, random target generation, display, timing, position-by-position accuracy and outputs. Save code with comments and a completed test plan.",
            "steps": ht.u4_python_steps(min_chars, max_chars, py["code"]),
            "worked": {"python": py, "testing_log": [
                {"test": 5, "observed": "Illustrative: count 4 was accepted by the first draft because only count > 0 was checked.", "cause": "Lower bound missing; positive is not the same as >= 5.", "change": "Replaced with 5 <= count <= 15 and added a non-numeric ValueError handler.", "retest": "Counts 4, 5, 15 and 16 were rerun; 4 and 16 rejected, 5 and 15 accepted.", "labelled": "illustrative"},
                {"test": 8, "observed": "Illustrative: entering abc crashed the first draft with ValueError.", "cause": "int() was called without handling invalid text.", "change": "Added try/except ValueError inside the input loop.", "retest": "abc then 5 produced a clear message and continued; the comparison test still gave 3 of 5.", "labelled": "illustrative"},
            ], "program_marks": 24, "testing_marks": 6},
            "checks": [
                {"id": "validation", "label": f"Validates whole-number counts inclusively ({min_chars}–{max_chars}) and recovers", "type": "python"},
                {"id": "names", "label": "Validates names without crashing on blank or digit input", "type": "python"},
                {"id": "generate", "label": "Generates and displays exactly numChars random characters", "type": "python"},
                {"id": "timing", "label": "Measures elapsed time around the typing attempt only", "type": "python"},
                {"id": "accuracy", "label": "Counts matching positions, continuing after mismatches", "type": "python"},
                {"id": "outputs", "label": "Outputs full name, elapsed time in seconds and correct count", "type": "python"},
                {"id": "tests", "label": "Deterministic tests pass and genuine run evidence is recorded", "type": "python"},
            ],
            "mark_bands": [
                {"band": "Program Band 0", "marks": "0", "descriptor": "No rewardable material."},
                {"band": "Program Band 1", "marks": "1–6", "descriptor": "Limited accurate syntax/indentation, illogical structure, vague comments, imprecise logic, limited output, minimal validation."},
                {"band": "Program Band 2", "marks": "7–12", "descriptor": "Mostly accurate syntax, some logical structure, some informative comments, functional with minimal errors, accurate mostly informative outputs, some validation."},
                {"band": "Program Band 3", "marks": "13–18", "descriptor": "Accurate syntax throughout, logical structure with mostly clear comments, efficient and appropriate conventions, precise logic, accurate informative outputs, accurate validation."},
                {"band": "Program Band 4", "marks": "19–24", "descriptor": "Accurate syntax throughout; clear consistent comments; highly efficient optimised code; precise error-free logic; accurate informative outputs; robust validation and checking throughout."},
                {"band": "Testing Band 0", "marks": "0", "descriptor": "No rewardable material."},
                {"band": "Testing Band 1", "marks": "1–2", "descriptor": "Limited/linear process, minimal identification and resolution of errors."},
                {"band": "Testing Band 2", "marks": "3–4", "descriptor": "Iterative process identifies and resolves some errors; partial understanding of errors and fixes."},
                {"band": "Testing Band 3", "marks": "5–6", "descriptor": "Iterative process identifies/resolves errors and improves efficiency; clear detailed understanding of errors and fixes."},
            ],
            "examiner_evidence": [
                {"label": "Official good program · Band 4 (22 marks)", "source": "January 2026 examiner report p. 30", "finding": "Fully meets requirements, accurate syntax/indentation, clear comments, robust validation, informative output — but a small error initialising the count variable as a string cost some polish."},
                {"label": "Official poor program · Band 1 (6 marks)", "source": "January 2026 examiner report p. 31", "finding": "An infinite loop occurs if one character is incorrect, elapsed time subtraction is reversed and output is incomplete.", "lesson": "Test an incorrect character early; ensure position advances on both branches."},
                {"label": "Official testing examples", "source": "January 2026 examiner report pp. 35, 37", "finding": "Band 2 (4 marks) shows outputs and some error resolution; Band 1 (1 mark) shows very limited testing with no resolution.", "lesson": "Record the actual output, the error, the fix and the retest."},
            ],
            "common_mistakes": [
                {"mistake": "Infinite loop after mismatch", "why": "position only increments inside the match branch.", "fix": "Increment position after ENDIF on every pass."},
                {"mistake": "Time reversed or zero", "why": "startTime − stopTime or timer placed around the wrong section.", "fix": "stop − start, with clocks immediately before and after input."},
                {"mistake": "Count variable initialised as string", "why": "String concatenation/counting breaks; examiner report page 30 shows this error.", "fix": "Initialise correct = 0 as an integer."},
                {"mistake": "Invented test evidence", "why": "Actual Result must be observed from a real run.", "fix": "Run in the sandbox and attach the real output."},
            ],
            "transfer": {"prompt": f"Change the limits to 6–12 and make matching case-insensitive. List every change and rerun the boundary and accuracy tests.", "answer": "Change MIN_CHARS=6, MAX_CHARS=12, update prompt/test data, compare attempt[position].upper() with target[position].upper(); rerun 5/6/12/13 and a lowercase attempt."},
        },
        {
            "id": "u4-a5-evaluation", "number": 5, "part": "Part S", "title": "Activity 5 · Evaluation", "short_title": "Evaluation",
            "marks": 12, "advised_minutes": 45, "tool": "evaluation", "submission": "activity5evaluation_[Registration number]_[surname]_[first letter of first name] as PDF",
            "requirement": "Evaluate how well the program meets the scenario, its quality and performance, coding convention choices and changes made during development.",
            "brief": "Write justified, evidence-based judgements. Use real run evidence; do not invent results.",
            "steps": ht.u4_evaluation_steps(),
            "worked": {"text": worked_eval, "structure": [
                {"heading": "Requirements met", "evidence": "Validation bounds, generation, display, timing, comparison, outputs", "judgement": "Meets explicit requirements; case sensitivity is a documented assumption."},
                {"heading": "Quality and performance", "evidence": "Small helper functions, O(n) comparison loop, clear messages", "judgement": "Efficient for 5–15 characters; readable and robust."},
                {"heading": "Coding conventions", "evidence": "snake_case names, docstrings, comments, constants MIN_CHARS/MAX_CHARS", "judgement": "Consistent and maintainable; changing limits needs one constant edit."},
                {"heading": "Development changes", "evidence": "Range bug at 4 and ValueError on abc; fixed and retested", "judgement": "Iterative improvement supported by real run evidence."},
                {"heading": "Limitations and improvements", "evidence": "Case-sensitive matching; single attempt; no percentage", "judgement": "Reasonable next steps with user impact."},
            ], "illustrative": True},
            "checks": [
                {"id": "requirements", "label": "Evaluates each requirement with evidence and judgement", "type": "evaluation"},
                {"id": "quality", "label": "Judges quality/performance with technical vocabulary", "type": "evaluation"},
                {"id": "conventions", "label": "Justifies coding convention choices", "type": "evaluation"},
                {"id": "changes", "label": "Justifies real changes made during development with retest evidence", "type": "evaluation"},
                {"id": "limitations", "label": "Identifies a genuine limitation and improvement", "type": "evaluation"},
                {"id": "evidence_integrity", "label": "Claims are supported by real evidence or clearly labelled illustration", "type": "evaluation"},
            ],
            "mark_bands": [
                {"band": "Band 0", "marks": "0", "descriptor": "No rewardable material."},
                {"band": "Band 1", "marks": "1–3", "descriptor": "Superficial understanding; limited/unsupported justification of changes and coding conventions; limited links to requirements; limited judgements."},
                {"band": "Band 2", "marks": "4–6", "descriptor": "Some accurate understanding; some valid justification lacking support; some logical links to requirements; some valid judgements; mostly accurate vocabulary."},
                {"band": "Band 3", "marks": "7–9", "descriptor": "Mostly accurate and detailed understanding; valid mostly supported justification of changes and conventions; coherent links to requirements; valid supported judgements; accurate vocabulary."},
                {"band": "Band 4", "marks": "10–12", "descriptor": "Accurate detailed understanding throughout; fully supported justification of changes and coding conventions; coherent links to requirements throughout; valid fully supported judgements; fluent accurate vocabulary."},
            ],
            "examiner_evidence": [
                {"label": "Official strong evaluation · Band 4 (12 marks)", "source": "January 2026 examiner report p. 39", "finding": "Well structured, accurate technical concepts, justified development changes (test 15 crash), coding conventions justified, coherent links to requirements, supported overall judgement."},
                {"label": "Official weaker evaluation · Band 2 (4 marks)", "source": "January 2026 examiner report p. 40", "finding": "Truthful about the timer/count not working, with some idea of a fix, but no real understanding of the changes needed to make a working solution.", "lesson": "A truthful limitation is a start; explain the actual cause and fix precisely."},
            ],
            "common_mistakes": [
                {"mistake": "Listing features without judgement", "why": "It does not evaluate quality or effect on the user.", "fix": "Use requirement → evidence → judgement → limitation."},
                {"mistake": "Claiming tests passed without evidence", "why": "Unsupported and potentially fabricated.", "fix": "Cite saved real runs only."},
                {"mistake": "Evaluating the flowchart instead of the program", "why": "Activity 5 asks about the program solution and coding process.", "fix": "Focus on implementation, performance, conventions and code changes."},
            ],
            "transfer": {"prompt": "Write a supported judgement about one limitation of your program and what you would change next.", "answer": "Example: 'Matching is case-sensitive, so a user who types abcde for ABCDE scores 0. This could frustrate users, so I would compare .upper() strings and retest the all-correct and partly-incorrect cases.'"},
        },
    ]


def _requirements_without_annotations(reqs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for r in reqs:
        item = dict(r)
        item["annotation_ids"] = []
        out.append(item)
    return out


def _u4_annotations(min_chars: int, max_chars: int) -> list[dict[str, Any]]:
    return ht.u4_annotations(min_chars, max_chars)


def build_u4_lesson(seed: int | None = None) -> dict[str, Any]:
    generated = seed is not None
    if generated:
        s = int(seed)
        limits_cycle = [(6, 12), (7, 14), (4, 10), (8, 13)]
        min_chars, max_chars = limits_cycle[(s - 1) % len(limits_cycle)]
        lesson_id = f"u4-typing-variant-{s}"
        title = f"Typing speed and accuracy — Atlas practice variant {s}"
        source_kind = "generated"
        paper_code = f"ATLAS-U4-T{s:02d}"
        series = f"Generated variant {s}"
        file_id = ""
        docs = [
            {"role": "practice_booklet", "file_id": "", "name": f"Atlas practice booklet — Typing speed variant {s}", "pages": 7, "status": "generated", "note": "Atlas-authored practice booklet. Not a Pearson paper."},
        ]
        source_status = {
            "question_paper": "generated", "mark_scheme": "none", "examiner_report": "none",
            "note": "Generated variant: no official examiner judgement or matched mark scheme applies. Atlas checks are practice feedback only.",
        }
        total_marks = 68
        duration = {"minutes": 360, "label": "Practice booklet · suggested 6-hour rehearsal (not an official duration)", "verified": False}
        variation_notes = [
            f"Character limits changed from the original 5–15 to {min_chars}–{max_chars} inclusive.",
            f"Every worked boundary case, pseudocode condition, Python constant and test-plan expectation uses {min_chars} and {max_chars}.",
            "The original PDF and official January 2026 documents remain unchanged.",
        ]
    else:
        min_chars, max_chars = 5, 15
        lesson_id = "u4-jan2026-typing"
        title = "Typing speed and accuracy — January 2026"
        source_kind = "original"
        paper_code = "W84476A"
        series = "January 2026"
        file_id = U4_PAPER_ID
        docs = [
            {"role": "question_paper", "file_id": U4_PAPER_ID, "name": "w84476a-btec-l3-computing-31771h-unit-4-jan-2026.pdf", "pages": 9, "status": "exact", "note": "Original Pearson question paper · 31771H · W84476A · January 2026."},
            {"role": "mark_scheme", "file_id": U4_SCHEME_ID, "name": "31771h-unit-4-rms-20260318.pdf", "pages": 10, "status": "exact", "note": "Matched January 2026 mark scheme · 31771H_2601_MS. Band descriptors for Activities 1–5."},
            {"role": "examiner_report", "file_id": U4_REPORT_ID, "name": "31771h-unit-4-pef-20260318.pdf", "pages": 41, "status": "exact", "note": "Matched January 2026 examiner report · 31771H_2601_ER. Official marked examples and commentary."},
        ]
        source_status = {"question_paper": "exact", "mark_scheme": "exact", "examiner_report": "exact", "note": "Matched January 2026 question paper, mark scheme and examiner report."}
        total_marks = 68
        duration = {"minutes": 360, "label": "6 supervised hours across the assessment week (not one sitting)", "verified": True, "parts": [{"label": "Whole task", "minutes": 360}]}
        variation_notes = []

    facts = {
        "unit_id": "unit4", "paper_ref": "31771H", "paper_code": paper_code, "series": series,
        "total_marks": total_marks, "min_chars": min_chars, "max_chars": max_chars,
        "inputs": ["first name", "last name", "number of characters to generate"],
        "processes": ["generate a random group of characters", "display the characters", "allow the user to enter the characters", "calculate time taken", "calculate number of characters entered correctly"],
        "outputs": ["user's full name", "time taken to enter the group of characters", "number of characters entered correctly"],
        "activities": [
            {"number": 1, "title": "Flowchart", "marks": 10, "advised_minutes": 70, "submission": "activity1flowchart_… PDF"},
            {"number": 2, "title": "Pseudocode", "marks": 10, "advised_minutes": 70, "submission": "activity2pseudocode_… PDF"},
            {"number": 3, "title": "Test plan", "marks": 6, "advised_minutes": 35, "submission": "activity3testplan_… PDF"},
            {"number": 4, "title": "Program and testing", "marks": 30, "advised_minutes": 140, "submission": "activity4code_… .txt + PDF; activity4testing_… PDF"},
            {"number": 5, "title": "Evaluation", "marks": 12, "advised_minutes": 45, "submission": "activity5evaluation_… PDF"},
        ],
        "assessment_note": "The official Activity 4 breakdown is 24 marks for the program and 6 marks for testing. Activity 4 total is 30 marks.",
        "official_limits_quote": f"Minimum number of characters = {min_chars}; Maximum number of characters = {max_chars}",
    }
    activities = _u4_activities(min_chars, max_chars, generated)
    return {
        "id": lesson_id,
        "unit_id": "unit4",
        "source_kind": source_kind,
        "lesson_version": LESSON_VERSION,
        "title": title,
        "subtitle": f"BTEC L3 Computing · Unit 4 Software Design and Development Project · 31771H",
        "paper_ref": "31771H",
        "paper_code": paper_code,
        "series": series,
        "file_id": file_id,
        "file_name": docs[0]["name"],
        "source_docs": docs,
        "source_status": source_status,
        "total_marks": total_marks,
        "duration": duration,
        "variant_seed": seed,
        "pack_version": PACK_VERSION,
        "family_id": "u4-typing",
        "family_title": "Typing speed and accuracy",
        "variation_notes": variation_notes,
        "facts": facts,
        "requirements": _requirements_without_annotations(ht.u4_requirements(min_chars, max_chars)) if generated else ht.u4_requirements(min_chars, max_chars),
        "annotations": _u4_annotations(min_chars, max_chars) if not generated else [],
        "activities": activities,
        "examiner_examples": [
            {"activity": "Activity 1", "label": "Band 3 · 9 marks", "source": "Report pp. 8–11", "summary": "Strong BCS chart with validation and loops, but a logic error in the range check.", "images_available": True, "pages": [8, 9, 10, 11]},
            {"activity": "Activity 1", "label": "Band 1 · 1 mark", "source": "Report pp. 12–13", "summary": "Dead ends, incorrect logic, no final outputs.", "images_available": True, "pages": [12, 13]},
            {"activity": "Activity 2", "label": "Band 3 · 10 marks", "source": "Report pp. 14–15", "summary": "Full requirements, hierarchy, validation loops, counter, detailed output.", "images_available": True, "pages": [14, 15]},
            {"activity": "Activity 2", "label": "Band 1 · 3 marks", "source": "Report pp. 16–17", "summary": "Page says 'Good response' but explicit commentary: incomplete, no validation loop, no generation or results.", "images_available": True, "pages": [16, 17]},
            {"activity": "Activity 3", "label": "Band 2 · 4 marks", "source": "Report p. 25", "summary": "Range of data and specific expected results; not top band.", "images_available": True, "pages": [25]},
            {"activity": "Activity 3", "label": "Band 1 · 1 mark", "source": "Report p. 27", "summary": "No real test data provided in the table.", "images_available": True, "pages": [27]},
            {"activity": "Activity 4", "label": "Program Band 4 · 22 marks", "source": "Report p. 30", "summary": "Fully meets requirements, clear comments, robust validation; small string initialisation error in count.", "images_available": True, "pages": [30]},
            {"activity": "Activity 4", "label": "Program Band 1 · 6 marks", "source": "Report p. 31", "summary": "Infinite loop on one incorrect character, reversed time subtraction, partial output.", "images_available": True, "pages": [31]},
            {"activity": "Activity 4", "label": "Testing Band 2 · 4 marks", "source": "Report p. 35", "summary": "Outputs shown and some error resolution, but superficial.", "images_available": True, "pages": [35]},
            {"activity": "Activity 4", "label": "Testing Band 1 · 1 mark", "source": "Report p. 37", "summary": "Very limited testing, no meaningful resolution.", "images_available": True, "pages": [37]},
            {"activity": "Activity 5", "label": "Evaluation Band 4 · 12 marks", "source": "Report p. 39", "summary": "Well structured, justified changes and conventions, coherent links, supported judgement.", "images_available": True, "pages": [39]},
            {"activity": "Activity 5", "label": "Evaluation Band 2 · 4 marks", "source": "Report p. 40", "summary": "Truthful about broken timer/count, some idea of fix, limited understanding.", "images_available": True, "pages": [40]},
        ],
        "official_document_notes": {
            "mark_scheme_file": U4_SCHEME_ID if not generated else "",
            "examiner_report_file": U4_REPORT_ID if not generated else "",
            "note": "Official examiner marks belong only to the original January 2026 paper examples. Generated variants carry Atlas practice checks and never official marks.",
        },
    }


# ---------------------------------------------------------------------------
# Unit 3 — January 2023 · 31770H · smart town (W67963A + W67964A)
# ---------------------------------------------------------------------------

U3_RATES = {
    "Project Manager": 35,
    "Senior Software Engineer": 40,
    "Junior Software Engineer": 23,
    "Senior Network Engineer": 35,
    "Junior Network Engineer": 22,
    "App Developer": 35,
}

U3_EQUIPMENT = [
    {"id": "e-cameras", "name": "Solar powered smart cameras", "amount": 1119.99, "task_id": "t5"},
    {"id": "e-chargers", "name": "Car chargers", "amount": 1799.94, "task_id": "t5"},
    {"id": "e-lighting", "name": "Smart lighting", "amount": 2598.00, "task_id": "t5"},
    {"id": "e-heating", "name": "Smart heating sensors", "amount": 449.50, "task_id": "t5"},
    {"id": "e-cabling", "name": "Cabling", "amount": 29900.00, "task_id": "t4"},
    {"id": "e-routers", "name": "Routers", "amount": 2258.00, "task_id": "t4"},
    {"id": "e-bins", "name": "Smart bins", "amount": 7500.00, "task_id": "t5"},
    {"id": "e-server", "name": "Server", "amount": 10000.00, "task_id": "t3"},
    {"id": "e-desktops", "name": "Desktop computers", "amount": 2500.00, "task_id": "t6"},
]


def _u3_project(
    *,
    seed: int | None = None,
    rate_override: float | None = None,
    start_date: str = "2023-01-09",
    deadline: str = "2023-03-27",
    budget: float = 90000,
) -> dict[str, Any]:
    snw_rate = float(rate_override if rate_override is not None else U3_RATES["Senior Network Engineer"])
    rates = dict(U3_RATES)
    rates["Senior Network Engineer"] = snw_rate
    resources = [
        {"id": "r-pm", "name": "You (Project Manager)", "role": "Project Manager", "rate_per_hour": rates["Project Manager"]},
        {"id": "r-ssw", "name": "Kia Hails", "role": "Senior Software Engineer", "rate_per_hour": rates["Senior Software Engineer"]},
        {"id": "r-jsw", "name": "Arian Malkine", "role": "Junior Software Engineer", "rate_per_hour": rates["Junior Software Engineer"]},
        {"id": "r-snw", "name": "Sophia Hurrell", "role": "Senior Network Engineer", "rate_per_hour": rates["Senior Network Engineer"]},
        {"id": "r-jnw1", "name": "Sarah Bailey", "role": "Junior Network Engineer", "rate_per_hour": rates["Junior Network Engineer"]},
        {"id": "r-jnw2", "name": "Robyn Williams", "role": "Junior Network Engineer", "rate_per_hour": rates["Junior Network Engineer"]},
        {"id": "r-jnw3", "name": "Abbie Knipe", "role": "Junior Network Engineer", "rate_per_hour": rates["Junior Network Engineer"]},
        {"id": "r-app", "name": "Emily Newell", "role": "App Developer", "rate_per_hour": rates["App Developer"]},
    ]
    tasks = [
        {"id": "t1", "name": "Project initiation and PID", "resource_ids": ["r-pm"], "work_hours": 24, "predecessors": [], "allowed_resource_ids": ["r-pm"], "hours_by_resource": {"r-pm": 24}, "notes": "3 working days for project initiation and PID."},
        {"id": "t2", "name": "Requirements and solution design", "resource_ids": ["r-pm"], "work_hours": 16, "predecessors": [{"id": "t1", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-pm"], "hours_by_resource": {"r-pm": 16}, "notes": "Translate the brief into requirements, architecture and test approach."},
        {"id": "t3", "name": "Install and configure server", "resource_ids": ["r-snw"], "work_hours": 80, "predecessors": [{"id": "t2", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-snw"], "hours_by_resource": {"r-snw": 80}, "notes": "10 complex function points × 8 hours = 80 hours. Senior Network Engineer. Server hardware £10,000 is a separate equipment line."},
        {"id": "t4", "name": "Install network infrastructure", "resource_ids": ["r-snw"], "work_hours": 90, "predecessors": [{"id": "t3", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-snw", "r-jnw1", "r-jnw2", "r-jnw3"], "hours_by_resource": {"r-snw": 90, "r-jnw1": 126, "r-jnw2": 126, "r-jnw3": 126}, "notes": "18 general function points: Senior Network Engineer 5 h × 18 = 90 hours, or Junior Network Engineer 7 h × 18 = 126 hours. Includes cabling and routers."},
        {"id": "t5", "name": "Install cameras, sensors, lights and smart bins", "resource_ids": ["r-jnw1"], "work_hours": 140, "predecessors": [{"id": "t2", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-jnw1", "r-jnw2", "r-jnw3", "r-snw"], "hours_by_resource": {"r-jnw1": 140, "r-jnw2": 140, "r-jnw3": 140, "r-snw": 100}, "notes": "20 general function points × 7 hours = 140 hours (Junior Network Engineer) or 5 h × 20 = 100 hours (Senior Network Engineer)."},
        {"id": "t6", "name": "Install and configure technical hub hardware", "resource_ids": ["r-jnw2"], "work_hours": 56, "predecessors": [{"id": "t2", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-jnw1", "r-jnw2", "r-jnw3", "r-snw"], "hours_by_resource": {"r-jnw1": 56, "r-jnw2": 56, "r-jnw3": 56, "r-snw": 40}, "notes": "8 general function points × 7 hours = 56 hours (Junior Network Engineer) or 5 h × 8 = 40 hours (Senior Network Engineer). Desktop computers are a separate equipment line."},
        {"id": "t7", "name": "Install and configure technical hub software", "resource_ids": ["r-ssw"], "work_hours": 80, "predecessors": [{"id": "t3", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-ssw"], "hours_by_resource": {"r-ssw": 80}, "notes": "10 complex function points × 8 hours = 80 hours. Senior Software Engineer."},
        {"id": "t8", "name": "Create customised council app", "resource_ids": ["r-app"], "work_hours": 90, "predecessors": [{"id": "t2", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-app", "r-ssw", "r-jsw"], "hours_by_resource": {"r-app": 90, "r-ssw": 90, "r-jsw": 126}, "notes": "18 general function points: App Developer/Senior Software 5 h × 18 = 90 hours; Junior Software 7 h × 18 = 126 hours."},
        {"id": "t9", "name": "Set up back-end of customised app", "resource_ids": ["r-ssw"], "work_hours": 96, "predecessors": [{"id": "t8", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-ssw", "r-app"], "hours_by_resource": {"r-ssw": 96, "r-app": 96}, "notes": "12 complex function points × 8 hours = 96 hours. Senior Software Engineer or App Developer (both 8 h/complex). Overlaps t7 on Kia Hails — a resource conflict to discuss."},
        {"id": "t10", "name": "Software testing", "resource_ids": ["r-jsw"], "work_hours": 98, "predecessors": [{"id": "t7", "type": "FS", "lag": 0}, {"id": "t9", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-jsw", "r-ssw", "r-app"], "hours_by_resource": {"r-jsw": 98, "r-ssw": 70, "r-app": 70}, "notes": "14 general function points: Junior Software 7 h × 14 = 98 hours; Senior Software/App Developer 5 h × 14 = 70 hours."},
        {"id": "t11", "name": "Hardware testing", "resource_ids": ["r-jnw3"], "work_hours": 154, "predecessors": [{"id": "t5", "type": "FS", "lag": 0}, {"id": "t6", "type": "FS", "lag": 0}, {"id": "t3", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-jnw1", "r-jnw2", "r-jnw3", "r-snw"], "hours_by_resource": {"r-jnw1": 154, "r-jnw2": 154, "r-jnw3": 154, "r-snw": 110}, "notes": "22 general function points: Junior Network 7 h × 22 = 154 hours; Senior Network 5 h × 22 = 110 hours."},
        {"id": "t12", "name": "Rectify hardware faults", "resource_ids": ["r-jnw3"], "work_hours": 80, "predecessors": [{"id": "t11", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-jnw1", "r-jnw2", "r-jnw3", "r-snw"], "hours_by_resource": {"r-jnw1": 80, "r-jnw2": 80, "r-jnw3": 80, "r-snw": 80}, "notes": "Minimum 2 major faults × 2 days + 6 minor faults × 1 day = 10 task-days = 80 hours. Assumption from page 9."},
        {"id": "t13", "name": "Hardware regression testing", "resource_ids": ["r-jnw2"], "work_hours": 240, "predecessors": [{"id": "t12", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-jnw1", "r-jnw2", "r-jnw3", "r-snw"], "hours_by_resource": {"r-jnw1": 240, "r-jnw2": 240, "r-jnw3": 240, "r-snw": 240}, "notes": "10 hardware faults × 3 days regression = 30 task-days = 240 hours. Robyn Williams is free after hub hardware."},
        {"id": "t14", "name": "Rectify software faults", "resource_ids": ["r-jsw"], "work_hours": 96, "predecessors": [{"id": "t10", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-jsw", "r-ssw", "r-app"], "hours_by_resource": {"r-jsw": 96, "r-ssw": 96, "r-app": 96}, "notes": "Minimum 2 major × 2 days + 8 minor × 1 day = 12 task-days = 96 hours."},
        {"id": "t15", "name": "Software regression testing", "resource_ids": ["r-jsw"], "work_hours": 240, "predecessors": [{"id": "t14", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-jsw", "r-ssw", "r-app"], "hours_by_resource": {"r-jsw": 240, "r-ssw": 240, "r-app": 240}, "notes": "10 software faults × 3 days regression = 30 task-days = 240 hours."},
        {"id": "t16", "name": "Training and handover", "resource_ids": ["r-pm"], "work_hours": 24, "predecessors": [{"id": "t13", "type": "FS", "lag": 0}, {"id": "t15", "type": "FS", "lag": 0}], "allowed_resource_ids": ["r-pm"], "hours_by_resource": {"r-pm": 24}, "notes": "Training and closure activities after successful regression testing."},
        {"id": "t17", "name": "Go-live and closure", "milestone": True, "predecessors": [{"id": "t16", "type": "FS", "lag": 0}], "notes": "Go-live milestone and project closure."},
    ]
    cost_items = [dict(x) for x in U3_EQUIPMENT]
    project = {
        "id": f"u3-smart-town-{seed or 'original'}",
        "name": f"Smart town — phase 1{' (Atlas variant ' + str(seed) + ')' if seed else ''}",
        "start_date": start_date,
        "deadline": deadline,
        "budget": budget,
        "calendar": {"workdays": [0, 1, 2, 3, 4], "hours_per_day": 8, "holidays": []},
        "resources": resources,
        "tasks": tasks,
        "cost_items": cost_items,
        "meta": {
            "source": "Unit 3 January 2023 past paper" if seed is None else "Atlas generated Unit 3 practice variant",
            "notes": "Function-point hours, wages, equipment costs, dates, budget and fault assumptions are scenario facts. Schedule dates are calculated from dependencies and the Mon–Fri 8-hour calendar.",
        },
    }
    return project


def _u3_facts(project: dict[str, Any], *, seed: int | None = None, issue_delay: int = 4, absence_weeks: str = "second and third", security_delay: int = 8) -> dict[str, Any]:
    rates = {r["role"]: r["rate_per_hour"] for r in project["resources"]}
    # Use the actual resource row so a rate override is visible everywhere.
    snw = next(r for r in project["resources"] if r["id"] == "r-snw")
    budget = float(project["budget"])
    snw_rate = float(snw["rate_per_hour"])
    server_labour = 80 * snw_rate
    server_equipment = 10000.0
    server_subtotal = server_labour + server_equipment
    remaining = budget - server_subtotal
    return {
        "unit_id": "unit3", "paper_ref": "31770H", "paper_code": "W67963A + W67964A",
        "series": "January 2023" if seed is None else f"Atlas variant {seed}",
        "total_marks": 66, "part_a_marks": 36, "part_b_marks": 30,
        "client": "Local council", "sponsor": "Imran Hussain (Council Leader)", "company": "SmartOneDevices Ltd",
        "project_manager": "You", "project": "Smart town technology hub — phase 1",
        "start_date": project["start_date"], "deadline": project["deadline"], "budget": budget,
        "hours_per_day": 8, "days_per_week": 5,
        "team": [
            {"name": "Imran Hussain", "role": "Council Leader / sponsor"},
            {"name": "You", "role": "Project Manager"},
            {"name": "Kia Hails", "role": "Senior Software Engineer"},
            {"name": "Arian Malkine", "role": "Junior Software Engineer"},
            {"name": "Sophia Hurrell", "role": "Senior Network Engineer"},
            {"name": "Sarah Bailey", "role": "Junior Network Engineer"},
            {"name": "Robyn Williams", "role": "Junior Network Engineer"},
            {"name": "Abbie Knipe", "role": "Junior Network Engineer"},
            {"name": "Emily Newell", "role": "App Developer"},
        ],
        "rates": rates,
        "senior_network_rate": snw_rate,
        "server_task": {
            "points": 10, "point_type": "complex", "hours_per_point": 8, "hours": 80,
            "working_days": 10, "rate": snw_rate, "labour": server_labour,
            "equipment": server_equipment, "subtotal": server_subtotal, "budget_remaining": remaining,
            "rate_source_note": "January 2023 paper page 7: Senior Network Engineer £35 per hour. (The planning note's £55 example was a transcription error; the actual PDF says £35.)" if seed is None and abs(snw_rate - 35) < 0.001 else "Generated practice rate: all worked answers and costs use this rate.",
        },
        "requirements": [
            "monitor CO2 levels", "allow users to monitor traffic and parking levels in the town",
            "monitor energy usage and efficiency of buildings", "enhance public and government engagement",
            "monitor waste disposal", "enable intelligent street lighting",
        ],
        "benefits": [
            "ensure at least 40% saving on utility bills for the council", "ensure safer communities",
            "encourage economic development", "improve sustainability", "improve public health and wellbeing",
            "improve efficiency of public services", "lead to greener solutions",
        ],
        "deliverables": [
            "sensors and cameras to monitor the environment", "customised council app",
            "installation and configuration of a new server", "installation of network infrastructure",
            "installation of hardware and software in technological hub",
        ],
        "fault_assumptions": {
            "hardware_major": 2, "hardware_minor": 6, "software_major": 2, "software_minor": 8,
            "major_repair_days": 2, "minor_repair_days": 1, "regression_days_per_fault": 3,
            "hardware_repair_task_days": 10, "hardware_regression_task_days": 30,
            "software_repair_task_days": 12, "software_regression_task_days": 30,
        },
        "part_b_issues": {
            "cabling_delay_days": issue_delay,
            "absence": f"Senior Software Engineer (Kia Hails) ill and off during the {absence_weeks} week(s) of the project",
            "security_delay_days": security_delay,
            "security_issue": f"Security issues after the network went live required immediate shutdown and script updates, causing an {security_delay}-day delay.",
        },
        "assessment_breakdown": [
            {"activity": "Activity 1 · PID", "marks": 22, "advised_minutes": 90, "part": "Part A"},
            {"activity": "Activity 2 · Gantt chart, resource list and cost plan", "marks": 14, "advised_minutes": 60, "part": "Part A", "note": "14 marks jointly across the three outputs; no official sub-split is assumed."},
            {"activity": "Activity 3 · Project checkpoint report", "marks": 8, "advised_minutes": 45, "part": "Part B"},
            {"activity": "Activity 4 · Sponsor email", "marks": 22, "advised_minutes": 75, "part": "Part B"},
        ],
        "evidence_status_note": "January 2023 has the original combined Part A and Part B paper only in this Library. No matched January 2023 mark scheme or examiner report was verified. Cross-series examiner advice (January 2022 and June 2022 reports and the sample marked learner work) is labelled by year and purpose; no mark-band or submark predictions are invented.",
        "rate_override": snw_rate,
        "seed": seed,
    }


def _u3_activities(facts: dict[str, Any], project: dict[str, Any], computed: dict[str, Any], *, generated: bool) -> list[dict[str, Any]]:
    server = facts["server_task"]
    issues = facts["part_b_issues"]
    summary = computed["summary"]
    total_cost = summary["total_cost"]
    budget = summary["budget"]
    variance = summary["variance"]
    deadline = computed["deadline"]
    finish_date = summary["finish_date"]
    late_days = summary["late_working_days"]
    rate = facts["senior_network_rate"]
    start = facts["start_date"]
    deadline_s = facts["deadline"]
    deadline_long = _long_date(deadline_s)
    start_long = _long_date(start)
    budget_s = f"£{budget:,.0f}"
    server_labour_s = f"£{server['labour']:,.2f}"
    server_subtotal_s = f"£{server['subtotal']:,.2f}"
    remaining_s = f"£{server['budget_remaining']:,.2f}"
    rate_text = f"£{rate:g}"
    depth = _depth(
        "Use the exact paper facts, show units and working, and separate evidence from assumptions.",
        f"Highlight the source: start {start}, deadline {deadline_s}, budget {budget_s}, Senior Network Engineer {rate_text}/hour and the 10 complex points at 8 hours each. Carry each fact into the PID, schedule, resource list and cost plan.",
        f"Work through the reasoning in small steps: 10 × 8 = 80 hours; 80 × {rate_text} = {server_labour_s}; add the £10,000 server equipment line once to get {server_subtotal_s}; subtract from {budget_s} to leave {remaining_s} before other work. For Part B, trace each event to affected tasks and keep observed facts separate from proposed mitigations.",
        f"Extremely detailed: check every unit, dependency and calendar rule. Compare the common error of multiplying 10 days by {rate_text} with the correct 80 hours × {rate_text}. Explain why a rate change moves labour and budget but not task dates, why weekends add no labour hours, why overlapping delays cannot simply be added, and which statements are paper facts, Atlas practice assumptions or cross-series examiner advice.",
    )

    # Key project schedule values for worked narrative.
    task_by_id = {t["id"]: t for t in computed["tasks"]}
    t3 = task_by_id["t3"]
    t4 = task_by_id["t4"]
    t5 = task_by_id["t5"]
    t6 = task_by_id["t6"]
    t7 = task_by_id["t7"]
    t8 = task_by_id["t8"]
    t9 = task_by_id["t9"]
    t10 = task_by_id["t10"]
    t11 = task_by_id["t11"]
    t13 = task_by_id["t13"]
    t15 = task_by_id["t15"]
    t17 = task_by_id["t17"]

    pid_sections = [
        {"id": "project_details", "title": "Project details", "template_hint": "Project title, sponsor, client, project manager, start, completion, estimated cost.", "worked": {
            "project_title": "Smart town technology hub — phase 1",
            "project_sponsor": "Imran Hussain, Council Leader",
            "project_client": "Local council",
            "project_manager": "You, SmartOneDevices Ltd",
            "start_date": start,
            "completion_date": deadline,
            "estimated_cost": f"Forecast {total_cost:,.2f} against the {budget:,.0f} allocated budget (see cost plan). The paper's initial budget is {budget_s}.",
        }, "check": "Uses scenario names, dates and budget; estimated cost is consistent with the cost plan."},
        {"id": "business_case", "title": "Business case (already populated — keep intact)", "template_hint": "The template already lists the council's expected benefits. Add lines only if needed; do not delete them.", "worked": {
            "preserved_items": facts["benefits"],
            "commentary": "The business case is already populated in Project_Initiation_Document.rtf. It states what the council hopes to achieve; these are intended benefits, not proof that a 40% saving has yet occurred. A measurable success criterion needs a baseline, measurement method and review point, which are planning assumptions to agree with the sponsor.",
        }, "check": "All original business-case bullets remain; distinguishes intended benefit from measured outcome."},
        {"id": "objectives", "title": "SMART objectives", "template_hint": "SMART objective | Achieved? | Date and Comments", "worked": {
            "rows": [
                {"objective": f"Install and configure the new server, network infrastructure and technical hub within the {budget_s} budget by {deadline_long}, recording actual costs against the cost plan.", "date": deadline_long, "comment": "Specific deliverables, measurable cost and deadline; linked to Activity 2."},
                {"objective": f"Deploy the customised council app and agreed sensors/cameras/lighting/bins so the hub monitors CO2, traffic/parking, energy, waste and street lighting by {deadline_long}.", "date": deadline_long, "comment": "Specific functions from the brief; measurable through acceptance checks."},
                {"objective": "Complete hardware and software testing with all planned faults rectified and regression-tested before go-live (target: zero open critical defects at handover).", "date": "Before go-live", "comment": "Measurable quality gate; planning assumption for defect closure."},
                {"objective": "Establish a baseline and measurement method so the council can verify whether utility bills reduce by at least 40% after go-live; agree a 3-month review period as a planning assumption.", "date": "Review after 3 months", "comment": "The 40% target is from the brief; the measurement period is an explicit assumption, not an official requirement."},
                {"objective": "Hand over documented, configured systems and train the relevant council staff so they can operate the hub, with completion evidence recorded.", "date": deadline_long, "comment": "Specific and time-bound; training numbers are not given in the brief, so state any target as an assumption."},
            ],
        }, "check": "Each objective is specific, measurable, achievable, relevant and time-bound; assumptions are labelled."},
        {"id": "scope", "title": "Scope", "template_hint": "Project aims, management/control, background, purpose, responsibilities, materials.", "worked": {
            "aims": "Create a technology hub that monitors how the town is used to increase efficiency and reduce environmental impact.",
            "in_scope": ["CO2 monitoring", "traffic and parking monitoring", "building energy usage/efficiency", "public and government engagement", "waste disposal monitoring", "intelligent street lighting", "sensors/cameras", "customised council app", "new server and network infrastructure", "technical hub hardware and software"],
            "out_of_scope": "Town-wide rollout beyond phase 1 and benefits realisation after handover are outside this phase; state assumptions clearly.",
            "responsibilities": "SmartOneDevices Ltd manages delivery; You are Project Manager; named engineers and app developer deliver work packages; council sponsor approves scope and budget.",
            "materials": "Use the supplied PID, checkpoint report and email templates; maintain PID, Gantt chart, resource list, cost plan and checkpoint evidence.",
        }, "check": "Scope matches the brief; boundaries and responsibilities are specific."},
        {"id": "assumptions_constraints", "title": "Assumptions and constraints", "template_hint": "Assumption/Constraint | Validated by | Status | Comments", "worked": {
            "assumptions": [
                {"item": "Staff work five days a week, eight hours a day.", "validated_by": "Set task brief p. 9", "status": "Given", "comments": "Basis for converting hours into working days."},
                {"item": "Minimum fault assumptions: hardware 2 major + 6 minor; software 2 major + 8 minor; 2 days per major, 1 per minor, 3 days regression each.", "validated_by": "Brief p. 9", "status": "Given", "comments": "Used to size repair and regression tasks; actual counts may be higher."},
                {"item": "Named staff are available at their stated rates and can work in parallel unless assigned to the same task.", "validated_by": "Project manager planning assumption", "status": "Assumption", "comments": "Part B shows Kia Hails is absent weeks 2–3, so availability must be monitored."},
                {"item": "Equipment prices and wages remain fixed for the project.", "validated_by": "Finance Manager costings p. 7", "status": "Assumption", "comments": "Any price change would require a cost-plan revision."},
            ],
            "constraints": [
                {"item": f"Allocated budget {budget_s}.", "validated_by": "Brief p. 9", "status": "Given", "comments": "Budget is a limit; forecast overrun must be reported, not hidden."},
                {"item": f"Start {start}; completion requested by {deadline_s}.", "validated_by": "Brief p. 9", "status": "Given", "comments": "Schedule must be checked against this deadline."},
                {"item": "Internet access is not permitted during the supervised assessment.", "validated_by": "Paper instructions", "status": "Given", "comments": "Applies to the assessment, not the project's technical design."},
            ],
        }, "check": "Constraints and assumptions are scenario-specific, justified and reference their source."},
        {"id": "risks", "title": "Risk management strategy", "template_hint": "Risk | Probability | Impact | Severity | Contingency Plan", "worked": {
            "rows": [
                {"risk": "Cabling or equipment delivery is delayed, blocking installation.", "probability": "Medium (3)", "impact": "High (3)", "severity": "High (9)", "contingency": "Order early, track delivery milestones, agree a recovery plan and re-sequence non-dependent tasks."},
                {"risk": "Key engineer is absent or leaves during delivery.", "probability": "Medium (3)", "impact": "High (3)", "severity": "High (9)", "contingency": "Cross-train another engineer, document work, reassign tasks and check resource availability."},
                {"risk": "Security vulnerability after network go-live forces shutdown.", "probability": "Medium (2)", "impact": "High (3)", "severity": "High (6)", "contingency": "Security review and penetration checks before go-live, rollback plan, script update procedure and controlled change window."},
                {"risk": "More hardware/software faults than the minimum assumptions.", "probability": "Medium (3)", "impact": "Medium (2)", "severity": "Medium (6)", "contingency": "Use the planned fault/regression allowance, prioritise critical faults and report schedule/cost impact to the sponsor."},
                {"risk": "Requirements creep adds unplanned features.", "probability": "Low (2)", "impact": "Medium (2)", "severity": "Low (4)", "contingency": "Formal change control through the sponsor; assess cost/time impact before accepting."},
            ],
            "scale": "Probability and impact scored 1 (Low) to 3 (High); severity = probability × impact.",
        }, "check": "Risks are scenario-specific with a consistent scale and actionable contingencies."},
        {"id": "deliverables", "title": "Deliverables", "template_hint": "Item | Components | Description", "worked": {
            "rows": [
                {"item": "Server and network", "components": "Server, routers, cabling", "description": "Installed, configured and tested infrastructure."},
                {"item": "Smart town devices", "components": "Cameras, car chargers, lighting, heating sensors, smart bins", "description": "Installed and connected to the hub."},
                {"item": "Customised council app", "components": "Front end and back end", "description": "App for council users to monitor the town services."},
                {"item": "Technical hub", "components": "Hardware, software, desktops", "description": "Configured hub with monitoring software."},
                {"item": "Project documentation and handover", "components": "PID, Gantt, resource list, cost plan, checkpoint report, sponsor email, training", "description": "Approved project documents and trained users."},
            ],
        }, "check": "Deliverables cover all systems named in the brief."},
        {"id": "stakeholders", "title": "Stakeholders and communication plan", "template_hint": "Stakeholder | Responsibility; Communication Plan: Stakeholder(s) | Frequency | Type | Purpose", "worked": {
            "stakeholders": [
                {"stakeholder": "Imran Hussain / local council", "responsibility": "Sponsor, requirements, budget approval, benefits realisation"},
                {"stakeholder": "You (Project Manager)", "responsibility": "Planning, monitoring, reporting, risk and change control"},
                {"stakeholder": "SmartOneDevices team", "responsibility": "Design, build, install, test and handover"},
                {"stakeholder": "Subcontractors", "responsibility": "Specialist work as agreed"},
                {"stakeholder": "Town residents and visitors", "responsibility": "Users affected by services and engagement features"},
            ],
            "communication": [
                {"stakeholders": "Sponsor (Imran Hussain)", "frequency": "Weekly and at checkpoints", "type": "Face-to-face/video plus written report", "purpose": "Progress, budget, risks, decisions"},
                {"stakeholders": "Project team", "frequency": "Daily stand-up / weekly review", "type": "Meeting and shared task board", "purpose": "Coordinate tasks, blockers and handoffs"},
                {"stakeholders": "Subcontractors", "frequency": "As scheduled / milestone", "type": "Email and phone/video", "purpose": "Delivery dates and quality"},
                {"stakeholders": "Council staff/users", "frequency": "Before go-live and at handover", "type": "Workshop and written guide", "purpose": "Training, feedback and acceptance"},
            ],
        }, "check": "Includes sponsor, team, subcontractors and users with a mix of communication types."},
        {"id": "quality", "title": "Quality management and team structure", "template_hint": "Use the PID sections for management and control; include quality gates in the checkpoint report.", "worked": {
            "quality_gates": ["Requirements sign-off", "Design review", "Code and configuration review", "Hardware/software test plan execution", "Fault repair and regression evidence", "Sponsor acceptance before go-live"],
            "team_structure": "Sponsor Imran Hussain → Project Manager You → Senior Software Engineer Kia Hails, Senior Network Engineer Sophia Hurrell, App Developer Emily Newell → Junior Software Engineer Arian Malkine, Junior Network Engineers Sarah Bailey, Robyn Williams, Abbie Knipe. Subcontractors report to the Project Manager.",
        }, "check": "Quality gates and reporting lines are explicit."},
    ]

    pid_decisions = [
        _decision(
            "u3-pid-1", "Keep the populated business case and turn benefits into measurable criteria",
            "Use the template's business case as the intended benefits; turn the 40% utility saving and other benefits into measurable planning criteria.",
            "5", "ensure at least 40% saving on utility bills for the council",
            "The business case is already populated in Project_Initiation_Document.rtf. The target is a planned benefit; no achieved saving exists yet.",
            "PID template open with business case populated; SMART objectives table empty.",
            "Keep every business-case bullet. Add SMART objectives that name a measurable target, a date and a review method; label any measurement period as a planning assumption.",
            "Does the 40% utility saving prove the project succeeded once the system is installed?",
            "No. It is a target. You need a baseline, like-for-like measurement period and evidence before claiming it was achieved.",
            "The paper only states the intended benefit; the review period is not specified, so label it as an assumption.",
            "Business case present; objectives empty.",
            "Business case preserved; SMART objective links the 40% target to a baseline and review period.",
            "For each benefit, ask: how would the council measure it and when?",
            "No matched January 2023 scheme is available; cross-series examiner advice (June 2022) stresses SMART objectives with reasons and fewer generic statements.",
            depth,
            ["Which section is already populated?", "What magnitude counts as success for utility bills?", "How would the council compare before and after?", "What date or review point applies?"],
            [
                {"pattern": "generic objective", "response": "Name the system, the measurable target and the date so progress can be checked.", "repair": "Add a number, unit and date to the objective."},
                {"pattern": "claims saving achieved", "response": "The project has not been delivered yet; this is a planning target, not achieved evidence.", "repair": "Write 'establish baseline and verify at least 40% saving after review'."},
            ],
            "Activity 1 is worth 22 marks; no finer official split is assumed for January 2023.",
            "Rewrite 'reduce costs' as a SMART objective using a measurable target and date.",
        ),
        _decision(
            "u3-pid-2", "Transfer constraints, assumptions and risks from the paper",
            "Copy the real dates, budget, hours, fault assumptions and team into the PID; add scenario-specific risks with a consistent 3-point scale and contingencies.",
            "9", f"The project has an allocated budget of {budget_s}.",
            f"The brief gives concrete constraints (start {start_long}, finish {deadline_long}, {budget_s}, 5 days × 8 hours) and fault assumptions. Cross-series examiner reports criticise generic risks and unsupported constraints.",
            "Constraints and risk table empty.",
            "Add constraints/assumptions with source and comments. Add 4–5 scenario-specific risks scored 1–3 for probability and impact; severity = product; each needs a contingency that reduces likelihood or impact.",
            "Which risk does Part B later reveal, and what contingency should have been planned?",
            f"Cabling delay ({issues['cabling_delay_days']} days), engineer absence ({issues['absence']}) and a post-go-live security incident ({issues['security_delay_days']}-day delay). Contingencies: delivery tracking/re-sequencing, cross-training/documentation, pre-go-live security review and rollback plan.",
            "Part B issues are not yet revealed in Part A; the lesson uses them to show why sensible risk planning matters. In the actual Part A attempt you would not know them yet.",
            "Generic risks with no source links.",
            "Risks are scenario-specific, consistently scored and have actionable contingencies.",
            "Check every constraint/assumption against a page in the brief.",
            "Cross-series examiner reports (Jan 2022 p. 7; Jun 2022 pp. 9–10) criticise generic risks, missing justifications and made-up matrices.",
            depth,
            ["What start date, deadline and budget are given?", "What fault assumptions are given?", "Which 3-point scale will you use?", "What can you do before the risk happens?"],
            [
                {"pattern": "generic risk", "response": "Name the event, why it is plausible here and the specific affected work.", "repair": "Tie the risk to cabling, the named engineers or the network go-live."},
                {"pattern": "inconsistent matrix", "response": "Use one consistent scale and calculate severity as probability × impact.", "repair": "Score each factor 1–3 and show the product."},
            ],
            "Cross-series advice: complete the justification column and relate constraints to the scenario.",
            "Add one risk that is unique to this smart-town project and explain its contingency.",
        ),
        _decision(
            "u3-pid-3", "Complete stakeholders, deliverables, scope and quality",
            "Make the remaining PID sections scenario-specific: scope, deliverables, stakeholders, communication, team structure and quality.",
            "6", "• sensors and cameras to monitor the environment • a customised council app • the installation and configuration of a new server • the installation of network infrastructure • the installation of hardware and software in technological hub.",
            "Cross-series examiners note that generic PID sections lose credit. Each section must transfer detail from the brief.",
            "Business case and objectives drafted; remaining sections mostly blank.",
            "Reveal worked stakeholders, deliverables, communication plan and quality gates. Check each deliverable maps to the brief.",
            "Which communication method and frequency would you use for the sponsor, and why?",
            "Weekly written progress plus a checkpoint meeting: the sponsor needs budget, risk and decision information, not daily task detail.",
            "Communication should match the audience's decisions and the project stage.",
            "Blank sections.",
            "All PID sections completed with scenario-specific content and a coherent structure.",
            "Compare each section with the template prompts.",
            "Cross-series reports reward complete, scenario-based PIDs and clear quality management.",
            depth,
            ["Who is the sponsor?", "Which deliverables are named in the brief?", "What is the difference between a stakeholder and a deliverable?", "What quality gate happens before go-live?"],
            [
                {"pattern": "copied template", "response": "Remove generic placeholders and write the actual smart-town facts.", "repair": "Use the worked section structure with scenario specifics."},
                {"pattern": "missing quality", "response": "Quality management is more than testing; name who checks what and when.", "repair": "Add quality gates, owners and acceptance evidence."},
            ],
            "No invented submarks; complete each PID section with evidence from the paper.",
            "Choose one deliverable and write its acceptance check.",
        ),
    ]

    # Gantt decisions reference real computed project values.
    gantt_decisions = [
        _decision(
            "u3-gantt-1", "Calculate effort before placing a bar",
            f"Compute the server installation effort from function points, convert it to working days and calculate labour separately from equipment.",
            "7–9", f"Senior Network Engineer £{rate:g} per hour; installing and configuring server (10 complex function points); eight hours per complex function point; 5 days a week, 8 hours a day.",
            f"10 complex points × 8 hours = {server['hours']} hours. At {rate_text}/hour, labour = {server_labour_s}. One full-time engineer at 8 hours/day needs {server['working_days']} working days. The £10,000 server equipment line is separate and must not be double-counted.",
            "Gantt workspace open on the baseline project; server task t3 selected.",
            f"Set task t3 to 80 hours assigned to Sophia Hurrell at {rate_text}/hour; calendar Mon–Fri 8h/day; start {start} → finish {t3['finish']} ({t3['duration_days']} working days). Add the £10,000 Server equipment line linked to t3 once.",
            f"If the start moves from Monday 9 January to Tuesday 10 January, what happens to effort and labour cost?",
            "Effort stays 80 hours and labour stays unchanged; the bar shifts one working day later, so the finish moves by one working day (plus any weekend crossed).",
            "Duration depends on hours and availability, not on the calendar date or hourly rate.",
            "No server task or costs.",
            f"Server task: {t3['duration_days']} working days, {t3['start']} → {t3['finish']}, labour {server_labour_s}; equipment £10,000 separate; subtotal {server_subtotal_s}.",
            "Reconcile task hours × rate with the cost plan row; confirm equipment appears once.",
            "Applying the hourly rate to days (10 days × rate) is a unit error. Keep units visible at every step.",
            depth,
            ["What are the units of a complex function point here?", "How many hours does one full-time engineer work per day?", "Which line is equipment rather than labour?"],
            [
                {"pattern": "rate × days", "response": "The hourly rate must multiply hours, not days. 10 days × rate gives the wrong magnitude.", "repair": "Multiply 80 hours by the hourly rate."},
                {"pattern": "double counts server", "response": "The server hardware is separate from labour; include it once as an equipment line.", "repair": "Keep £10,000 on the Server equipment row only."},
                {"pattern": "strict endpoint", "response": f"Check the brief's exact rate; this scenario uses {rate_text}/hour for the Senior Network Engineer.", "repair": f"Use {rate_text}/hour and recompute labour."},
            ],
            "Activity 2 is 14 marks jointly across Gantt, resource list and cost plan; no official sub-split is assumed.",
            f"Change the rate to {rate + 7:g}/hour. Recalculate labour, subtotal and remaining budget; explain why the bar dates do not move.",
        ),
        _decision(
            "u3-gantt-2", "Build a real schedule with dependencies and resources",
            "Sequence lifecycle tasks on a real working calendar, assign named resources and link genuine dependencies.",
            "8–9", f"It has been estimated that the staff would work five days a week, eight hours a day. Imran Hussain has requested the project starts on {start_long} and would like it completed by {deadline_long}.",
            "A Gantt chart needs tasks, dates, durations, overlaps and named resources. The server task is on the critical network path; hardware/software testing, repairs and regression must be planned, not ignored.",
            "Baseline project contains 17 tasks with function-point hours and named resources.",
            f"Reveal the computed baseline: network infrastructure {t4['start']} → {t4['finish']}; software testing {t10['start']} → {t10['finish']}; hardware testing {t11['start']} → {t11['finish']}; regression ends {max(t13['finish'], t15['finish'])}; go-live milestone {t17['finish']}.",
            "Which resource is double-booked in the baseline, and what are the two ways to fix it?",
            "Kia Hails is assigned to hub software (t7) and app back-end (t9) with overlapping dates. Reassign the back-end to Emily Newell (App Developer, allowed by the paper) or delay t9 until t7 finishes; reassignment keeps the schedule moving.",
            "Resource overload is detected by summing daily assigned hours; it is a scheduling issue separate from the dependency logic.",
            "No schedule.",
            f"Real dates and working-day bars; overload flagged for Kia Hails; deadline status: finish {finish_date} vs deadline {deadline} ({late_days} working days late).",
            "Inspect the Resource Sheet for overload dates and check the Gantt chart against the working calendar.",
            "The cross-series reports stress lifecycle order, resources on the Gantt chart and testing before go-live.",
            depth,
            ["Which task must finish before the server can start?", "What does FS mean?", "Who is assigned to t7 and t9?", "What happens if two tasks need the same person on the same day?"],
            [
                {"pattern": "no resources", "response": "A bar without an owner does not show who does the work. Assign a named resource from the team.", "repair": "Use the resource sheet to assign each work package."},
                {"pattern": "weekend work", "response": "The paper specifies five days a week; weekend days must not add labour hours.", "repair": "Use the Mon–Fri calendar and let tasks skip weekends."},
                {"pattern": "testing after go-live", "response": "Testing and regression must happen before go-live. Add or fix the dependency.", "repair": "Link go-live after training and regression."},
            ],
            "Use only mark allocations supported by the paper (14 marks jointly for Activity 2).",
            "Move the server task one working day later. Which successor dates move and which parallel tasks stay unchanged?",
        ),
        _decision(
            "u3-gantt-3", "Reconcile Gantt, resource list and cost plan — and face the budget honestly",
            f"Produce three separate PDFs that agree with each other. Check forecast against the {budget_s} budget and deadline.",
            "11", "Produce the following project planning documentation … (a) a Gantt chart (b) a resource list (c) a cost plan.",
            f"The cost plan includes labour (hours × rate) and equipment. The baseline forecast must be checked against the {budget_s} budget; any overrun or late finish must be reported, not hidden.",
            "Schedule and resource assignments are drafted.",
            f"Reveal the reconciled totals: labour £{summary['labour_cost']:,.2f} + equipment £{summary['equipment_cost']:,.2f} = £{total_cost:,.2f}. Budget {budget_s}; variance £{variance:,.2f} ({'remaining' if variance >= 0 else 'over budget'}). Deadline {deadline}; forecast finish {finish_date}.",
            "Which costs change if you reassign a task from a £40/hour engineer to a £35/hour developer, and which do not?",
            "Labour cost changes by hours × rate difference; equipment and task dates do not change unless the resource's availability/duration changes. The budget variance changes accordingly.",
            "Keep a change log: any edit to hours, rate, assignment or calendar must update all three outputs.",
            "Draft totals not reconciled.",
            "Gantt, resource list and cost plan agree on names, durations, rates, assignments and totals; overrun/late finish is visible.",
            "Cross-check three rows: server labour, equipment total, one overloaded resource.",
            "No official sub-split for Activity 2; report only paper-supported totals.",
            depth,
            ["Does every task have an owner?", "Is every equipment line included exactly once?", "What is forecast minus budget?", "What is the finish date against the deadline?"],
            [
                {"pattern": "hides overrun", "response": "An over-budget forecast must stay visible with the actual limit. Show variance and options; do not raise the budget silently.", "repair": "Display budget, forecast and overrun; review affordable alternatives or record an explicit decision."},
                {"pattern": "missing resource", "response": "A task without an assignment breaks the resource list reconciliation.", "repair": "Assign a qualified team member and recheck cost."},
            ],
            "The budget guard warns before over-budget edits, suggests alternatives and supports explicit override and Undo.",
            f"Find one affordable change that reduces the forecast without hiding the deadline impact. Record its effect on cost and finish date.",
        ),
    ]

    checkpoint_decisions = [
        _decision(
            "u3-check-1", "Log the Part B issues with facts, impact, action and owner",
            "Record the three Part B events separately from proposed mitigations. Do not invent new completion dates or costs.",
            "16", f"Delivery of the cabling was delayed by {issues['cabling_delay_days']} days. The Senior Software Engineer became ill and was off during the {issues['absence']}. Security issues arose after the network went live, this required an immediate shut down and updating of the scripts. This meant a delay of {issues['security_delay_days']} days.",
            "The Senior Software Engineer is Kia Hails (software), not Sophia Hurrell (Senior Network Engineer). The three events affect different work and may overlap; delays cannot simply be added.",
            "Part A baseline plan preserved; Part B issue brief open.",
            "Reveal the issues log: date raised, raised by, description, action taken, date closed/status. Keep observed facts in one column and proposed responses in another.",
            "Can you add 4 + 10 + 8 days to get the total delay?",
            "No. The cabling delay, absence and security incident affect different tasks and overlap; calendar days and working days differ. The effect must be traced through dependencies and resource availability.",
            "Adding durations ignores parallelism and weekends. Only affected dependent tasks move.",
            "Checkpoint report blank.",
            "All three issues logged with fact, consequence, owner, action and status; no invented evidence.",
            "Match each issue to the affected task in the baseline Gantt.",
            "No matched January 2023 mark scheme; Activity 3 is 8 marks. Cross-series reports reward complete issues logs and genuine lessons learned.",
            depth,
            ["Who became ill, and what is their role?", "Which task does the cabling delay affect?", "What immediate action did the security issue require?", "Which delays might overlap?"],
            [
                {"pattern": "confuses engineers", "response": "Kia Hails is the Senior Software Engineer who was absent; Sophia Hurrell is the Senior Network Engineer who installs the server.", "repair": "Name both roles accurately and trace each event to its own tasks."},
                {"pattern": "adds delays", "response": "Do not simply add 4 + absence + 8. Trace dependencies and overlap.", "repair": "Show affected tasks and state the forecast range/assumption."},
                {"pattern": "invents finish date", "response": "Without a recalculated schedule, state the affected work and uncertainty rather than inventing a completion date.", "repair": "Use the Gantt workspace to recalculate or mark the new date as an estimate with assumptions."},
            ],
            "Keep facts, mitigations and uncertainties distinct.",
            "Which issue is most likely to affect the critical path, and what evidence supports that?",
        ),
        _decision(
            "u3-check-2", "Separate completed work, issues log and transferable lessons",
            "Complete the checkpoint report sections: summary of work completed, issues log, quality/tolerance status, and lessons learned.",
            "17", "It must include information from the start of the project to completion including: • a summary of the work completed by the project team • an issues log • a summary of lessons learned.",
            "Lessons learned are not a second evaluation. They identify cause → impact → what should change on future projects.",
            "Issues log drafted; products/quality and lessons sections blank.",
            "Reveal worked products table, tolerance status and lessons learned rows: cabling lead time, cross-training for key-person absence, security hardening before go-live, change control and regression evidence.",
            "What makes a lesson 'transferable'?",
            "It states what happened, why, the impact, and a specific change another project can adopt.",
            "A lesson that says 'communicate better' is not specific enough to transfer.",
            "Blank lessons section.",
            "Report covers completed products, quality status and specific transferable lessons.",
            "Read each lesson aloud: does it name a future action?",
            "Cross-series reports warn that students often write evaluation instead of lessons learned; quality management is often omitted.",
            depth,
            ["What work has been completed?", "What quality checks were done?", "What would you do differently next time?", "Who owns the action?"],
            [
                {"pattern": "evaluation instead of lessons", "response": "Keep the report focused on progress, issues, quality and transferable lessons; save final judgements for the sponsor email.", "repair": "Rewrite as cause → impact → future practice."},
                {"pattern": "missing quality", "response": "Add quality activities, tolerance status and acceptance evidence.", "repair": "List reviews, tests, defect tracking and sign-off."},
            ],
            "Activity 3 is worth 8 marks; no official sub-split is invented.",
            "Write one lesson learned from the security incident and one from the engineer absence.",
        ),
    ]

    email_decisions = [
        _decision(
            "u3-email-1", "Lead with the decision and report the final cost honestly",
            "Write to Imran Hussain as sponsor, using the Email.rtf template. Lead with the project outcome and the decision/information he needs, then explain final cost with justification.",
            "18", "final cost of the project with justification of any over/underspend",
            "The paper states the project is signed off, performing well, improved efficiency and positive environmental impact, and only minor hub updates were needed after security fixes. It does not give actual measured figures for every benefit; do not invent them.",
            "Email template has From, To, Subject only.",
            "Reveal worked email structure: To Imran Hussain; Subject; purpose; final cost table; success criteria with evidence and limitations; lifecycle evaluation; lessons and recommendations; next steps.",
            f"If the forecast cost is £{total_cost:,.2f} against {budget_s}, what must the email say?",
            f"State the final cost and the £{abs(variance):,.2f} over/under-spend with its causes (e.g., equipment and labour, fault repair/regression, any scope change) and proposed action; never hide an overrun.",
            "The sponsor must be able to see the budget position and why it changed.",
            "Blank email.",
            "Clear subject, audience-aware opening, final cost with variance and justified causes.",
            "Check every cost figure against the reconciled cost plan.",
            "Activity 4 is 22 marks; no matched scheme or sub-splits are invented.",
            depth,
            ["Who is the audience?", "What decision or information do they need first?", "What was the original budget and final forecast?", "Why did the difference happen?"],
            [
                {"pattern": "buries cost", "response": "Put the cost position near the top and explain the variance clearly.", "repair": "Open with outcome, cost and the decision required."},
                {"pattern": "invents final figures", "response": "Use only figures supported by the cost plan and paper; label any estimate.", "repair": "Cite the reconciled cost plan and state assumptions."},
            ],
            "Sponsor communication should be clear, concise and evidence-based.",
            "Rewrite the opening paragraph so a busy sponsor understands the result and ask in two sentences.",
        ),
        _decision(
            "u3-email-2", "Evaluate success criteria and the lifecycle with evidence",
            "Assess performance against the benefits and the project management across the lifecycle, separating reported outcomes from unverified claims.",
            "18", "how the project has performed against the success criteria • an evaluation of how successful the project management has been throughout the stages of the project lifecycle",
            "The paper reports efficiency improvements and positive environmental impact after sign-off, but does not provide measured values for every benefit. Say what is evidenced, what is not yet measured and what evidence is still needed.",
            "Draft email lists benefits without evidence.",
            "Reveal a success-criteria table: each benefit → paper-reported outcome → evidence strength → next measurement/action. Evaluate initiation, planning, execution, monitoring/control and closure.",
            "Can the email claim the council achieved a verified 40% utility saving?",
            "Not from the paper alone. The 40% saving was a target; the paper reports improved efficiency and positive environmental impact, so say the saving still requires measurement against a baseline.",
            "Never turn a planned benefit into a measured outcome without evidence.",
            "No success-criteria evaluation.",
            "Each criterion is judged with evidence or explicitly marked unverified; lifecycle stages are evaluated.",
            "Underline every claim and write its evidence source.",
            "Cross-series examiner reports reward evaluation of success criteria linked to objectives and the full lifecycle; unreferenced claims limit marks.",
            depth,
            ["Which outcomes does page 18 actually state?", "Which benefits still need measurement?", "What went well in each lifecycle stage?", "What went wrong and how was it controlled?"],
            [
                {"pattern": "claims all benefits proven", "response": "Only claim what the paper supports. Mark unmeasured benefits as requiring evidence.", "repair": "Add an evidence-status column to the success criteria."},
                {"pattern": "no lifecycle", "response": "Evaluate initiation, planning, execution, monitoring/control and closure explicitly.", "repair": "Use one short paragraph per stage with evidence."},
            ],
            "Evidence-based judgement, not optimism, is the standard.",
            "Choose one benefit and write a sentence that states its status and the evidence needed to confirm it.",
        ),
        _decision(
            "u3-email-3", "Transfer lessons and recommend next steps",
            "Summarise key lessons from successes and issues, explain how they transfer to future projects and recommend justified next steps.",
            "18", "a summary of the lessons learned, with an explanation of the key lessons that it would be helpful to transfer to future projects, including successes as well as project issues.",
            "The paper asks for successes as well as issues. Recommendations should follow from evidence and be proportionate.",
            "Issues and success criteria evaluated.",
            "Reveal worked lessons: early delivery tracking, cross-training/documentation, pre-go-live security checks, controlled change windows, regression testing and evidence-based benefits measurement. Include successes such as the team delivering a working system and effective issue response.",
            "Which lesson from the engineer's absence would help a future project?",
            "Cross-train a second engineer and keep design/configuration documentation current so work can be reassigned without losing momentum.",
            "The lesson is transferable because it names a concrete practice, not just 'plan better'.",
            "No lessons or recommendations.",
            "Balanced lessons covering successes and issues, with clear transfer and justified recommendations.",
            "Check each recommendation traces to an issue or success in the report.",
            "Cross-series reports reward transferable lessons that consider impact and relevance; including successes is explicitly required by this paper.",
            depth,
            ["What went well?", "What went wrong?", "What specific practice should change?", "What should the sponsor decide or approve next?"],
            [
                {"pattern": "only negatives", "response": "The paper explicitly asks for successes as well as issues.", "repair": "Add at least one success and why it worked."},
                {"pattern": "vague recommendation", "response": "Name the owner, action and timing for each recommendation.", "repair": "Turn the lesson into a specific next step."},
            ],
            "The email is marked as a whole out of 22; no unsupported submarks are shown.",
            "Write one recommendation for the next phase of the smart-town rollout, linked to a lesson.",
        ),
    ]

    # Checkout facts and worked answers.
    cost_rows = []
    for r in computed["resources"]:
        if r["assigned_hours"] > 0:
            cost_rows.append({"item": f"{r['name']} — {r['role']}", "detail": f"{r['assigned_hours']:g} hours × £{r['rate_per_hour']:g}/hour", "cost": r["cost"]})
    equipment_rows = [{"item": c["name"], "detail": "Equipment (paper costing)", "cost": c["amount"]} for c in computed["cost_items"]]

    worked_email = f"""From: You, Project Manager, SmartOneDevices Ltd
To: Imran Hussain, Council Leader
Subject: Smart town phase 1 — completion, final cost and lessons for phase 2

Dear Imran,

The phase 1 smart-town system has been signed off and is performing well: it monitors the town's services and has improved service efficiency and environmental impact. Following the security fixes, only minor technological hub updates were required. This email confirms the final cost position, evaluates performance against the success criteria and the project lifecycle, and sets out lessons for future projects.

1. Final cost
The reconciled plan forecasts a final cost of £{total_cost:,.2f} against the £{budget:,.0f} allocated budget, a variance of £{abs(variance):,.2f} {'under budget' if variance >= 0 else 'over budget'}. Labour is £{summary['labour_cost']:,.2f} (function-point hours × the paper's hourly rates) and equipment is £{summary['equipment_cost']:,.2f}. The main cost pressure is the planned fault repair and regression allowance plus the server/equipment lines; no equipment has been counted twice. The £10,000 server equipment line is separate from the Senior Network Engineer's {server['hours']:g}-hour labour ({server_labour_s} at {rate_text}/hour). {('To bring the forecast within budget, phase 2 should review scope, sequencing and resource choices before committing; any overrun requires explicit sponsor approval.' if variance < 0 else 'The remaining headroom should be protected as a contingency.')}

2. Performance against success criteria
- Utility bills (target at least 40% saving): the system is installed and monitoring energy usage, but the paper does not provide a measured saving. A like-for-like baseline and review period are required before claiming the 40% target is met.
- CO2, traffic/parking, waste and intelligent street lighting: the hub is monitoring the smart town and performing well; acceptance evidence should be retained for each service.
- Efficiency of public services and environmental impact: the paper reports improvements and a positive environmental impact; these are reported outcomes, while quantified baselines would strengthen future benefits realisation.
- Safer communities, economic development, public health/wellbeing and greener solutions: these remain longer-term benefits; report them as outcomes to track rather than claiming they are fully proven at phase 1 sign-off.

3. Project management across the lifecycle
Initiation: the PID captured the council's aims, scope, team and constraints. Planning: the Gantt chart, resource list and cost plan allocated named staff, function-point hours, equipment and testing/regression time. Execution: the team delivered the server, network, devices, app and hub, but the cabling delay ({issues['cabling_delay_days']} days), Kia Hails's absence in the {issues['absence']} and the post-go-live security incident ({issues['security_delay_days']}-day delay) affected progress. Monitoring and control: the checkpoint report logged each issue, separated facts from proposed actions and preserved the baseline for comparison. Closure: sign-off was achieved after security fixes and minor updates. The project finished {late_days} working day(s) after the {deadline} deadline in the baseline forecast; the checkpoint and this email record that variance rather than hiding it.

4. Lessons learned for future projects
- Track equipment and cabling deliveries early and hold a recovery plan; the {issues['cabling_delay_days']}-day cabling delay showed the value of delivery milestones and re-sequencing non-dependent work.
- Cross-train and document key roles. The Senior Software Engineer's absence in weeks 2–3 affected software work; a documented deputy would reduce single-person dependency.
- Build security review and rollback into pre-go-live gates. The post-go-live security issue required an immediate shutdown and script updates; earlier testing and controlled change windows would reduce risk.
- Reconcile schedule, resources and cost continuously. Overlapping delays cannot simply be added; trace them through dependencies and resource availability, and flag resource overloads (for example, the same engineer assigned to overlapping software tasks).
- Plan benefits measurement at the start. Agree baselines and review dates so the 40% utility target and other benefits can be evidenced, not assumed.

5. Recommended next steps
Approve phase 2 planning with a benefits-measurement baseline, a named deputy for key roles and a security/change-control gate before go-live. We will retain the phase 1 baseline, checkpoint report and cost plan as the reference for any scope or budget decisions.

Kind regards,
You
Project Manager, SmartOneDevices Ltd"""

    worked_pid_text = "\n\n".join(
        f"{sec['title']}\n" + (sec['worked'].get('commentary') or sec['worked'].get('aims') or (sec['worked'].get('rows') and '\n'.join(' | '.join(str(v) for v in row.values()) for row in sec['worked']['rows'])) or "")
        for sec in pid_sections
    )

    return [
        {
            "id": "u3-a1-pid", "number": 1, "part": "Part A", "title": "Activity 1 · Project Initiation Document", "short_title": "PID",
            "marks": 22, "advised_minutes": 90, "tool": "pid", "submission": "activity1PID_[Registration number #]_[surname]_[first letter of first name] as PDF",
            "requirement": "Complete the Project Initiation Document template for the smart-town project. The business case is already populated.",
            "brief": "Complete project details, objectives, scope, assumptions/constraints, risk management, deliverables, stakeholders, team structure, communication plan and quality.",
            "steps": pid_decisions,
            "worked": {"sections": pid_sections, "text": worked_pid_text, "template_file": "f_e632ca73ed2e440e", "business_case_preserved": facts["benefits"]},
            "checks": [
                {"id": "business_case", "label": "Keeps the pre-populated business case intact", "type": "pid"},
                {"id": "objectives", "label": "Includes SMART objectives with measure, date and relevance", "type": "pid"},
                {"id": "scope", "label": "Scope matches the smart-town brief and states boundaries", "type": "pid"},
                {"id": "constraints", "label": "Constraints and assumptions are specific and sourced", "type": "pid"},
                {"id": "risks", "label": "Risks are scenario-specific, scored consistently and have actionable contingencies", "type": "pid"},
                {"id": "stakeholders", "label": "Stakeholders, communication plan, deliverables and team structure are complete", "type": "pid"},
                {"id": "quality", "label": "Quality management and control are addressed", "type": "pid"},
            ],
            "mark_bands": [],
            "assessment_note": "January 2023 has no verified matched mark scheme in the Library. Activity 1 is worth 22 marks. Cross-series examiner advice from January 2022 and June 2022 is labelled below and is not a January 2023 scheme.",
            "examiner_evidence": [
                {"label": "Cross-series advice · June 2022", "source": "Unit 3 examiner report July 2022 pp. 7–12", "finding": "Learners struggle with SMART objectives, generic constraints/risks and communication plans. Risk matrices must use a consistent scale with realistic contingencies.", "cross_series": True},
                {"label": "Cross-series advice · January 2022", "source": "Unit 3 examiner report January 2022 pp. 7–8, 12", "finding": "Transfer scenario detail into the PID; use lifecycle stages for objectives and complete justification columns. Generic answers lose credit.", "cross_series": True},
                {"label": "Sample marked learner work", "source": "Unit 3 External Sample Marked Learner Work (Nov 2020)", "finding": "Reference example of how PID sections and evidence are structured; not a January 2023 judgement.", "cross_series": True},
            ],
            "common_mistakes": [
                {"mistake": "Rewriting or deleting the business case", "why": "The paper says it is already populated; keep it and add lines only if needed.", "fix": "Preserve all seven benefit bullets."},
                {"mistake": "Generic risks/constraints", "why": "Cross-series examiners repeatedly penalise content that could fit any project.", "fix": "Tie every risk and constraint to named dates, rates, people, equipment or tests."},
                {"mistake": "Confusing benefit with achieved result", "why": "The 40% saving is a target, not evidence of achievement.", "fix": "Write a measurable objective with baseline/review assumption."},
            ],
            "transfer": {"prompt": "Change the Senior Network Engineer's rate and the project budget. Which PID fields change and which stay the same?", "answer": "Project details estimated cost, assumptions/constraints and any objective mentioning cost change; the business case, sponsor, team names and dates stay unless varied."},
        },
        {
            "id": "u3-a2-planning", "number": 2, "part": "Part A", "title": "Activity 2 · Gantt chart, resource list & cost plan", "short_title": "Gantt, resources & costs",
            "marks": 14, "advised_minutes": 60, "tool": "gantt", "submission": "activity2gantt_…, activity2resource_…, activity2cost_… as three PDFs",
            "requirement": "Produce three separate but reconciled outputs: a Gantt chart, a resource list and a cost plan for the smart-town project.",
            "brief": "Use the paper's function points, hours, wages, equipment costs, calendar, deadline and budget. Reconcile all three deliverables.",
            "steps": gantt_decisions,
            "worked": {
                "project": project,
                "computed": computed,
                "task_by_id": {k: {"start": v["start"], "finish": v["finish"], "duration_days": v["duration_days"], "cost": v["cost"], "work_hours": v["work_hours"]} for k, v in task_by_id.items()},
                "cost_rows": cost_rows,
                "equipment_rows": equipment_rows,
                "cost_summary": {"labour": summary["labour_cost"], "equipment": summary["equipment_cost"], "total": total_cost, "budget": budget, "variance": variance},
                "reconciliation": [
                    f"Server task t3: {t3['work_hours']:g} h × {rate_text}/h = {server_labour_s}; Server equipment £10,000 appears once separately; subtotal {server_subtotal_s}; {remaining_s} of budget before other work.",
                    f"Baseline forecast: labour £{summary['labour_cost']:,.2f} + equipment £{summary['equipment_cost']:,.2f} = £{total_cost:,.2f}. Variance against {budget_s}: £{variance:,.2f}.",
                    f"Deadline {deadline}; computed finish {finish_date} ({late_days} working days late). Resource conflict: Kia Hails is overallocated while t7 and t9 overlap.",
                ],
                "pdf_outputs": ["gantt", "resources", "cost"],
            },
            "checks": [
                {"id": "server_task", "label": f"Server task: 80 hours, {t3['duration_days']} working days, assigned to Senior Network Engineer at {rate_text}/hour", "type": "gantt"},
                {"id": "costs", "label": "Labour uses hours × rate; server equipment counted once separately", "type": "gantt"},
                {"id": "calendar", "label": "Uses Mon–Fri 8-hour working calendar and excludes weekends from labour", "type": "gantt"},
                {"id": "dependencies", "label": "Has genuine dependencies including testing/regression before go-live", "type": "gantt"},
                {"id": "resources", "label": "Every work package has a named resource; resource list reconciles with assignments", "type": "gantt"},
                {"id": "budget_deadline", "label": "Shows budget variance and deadline status honestly", "type": "gantt"},
                {"id": "three_outputs", "label": "Exports separate Gantt, resource list and cost plan PDFs", "type": "gantt"},
            ],
            "mark_bands": [],
            "assessment_note": "Activity 2 is worth 14 marks jointly across the three outputs. No official sub-split is assumed; no matched January 2023 scheme is available.",
            "examiner_evidence": [
                {"label": "Cross-series advice · June 2022", "source": "Unit 3 examiner report July 2022 pp. 13–16", "finding": "Gantt charts need tasks, dates, durations, milestones, overlaps and allocated resources. Resource lists should reflect functional point analysis and costs include staff hours and hardware/software.", "cross_series": True},
                {"label": "Cross-series advice · January 2022", "source": "Unit 3 examiner report January 2022 pp. 8–9", "finding": "Missing resource allocations limit marks; allocation should show who does what and when.", "cross_series": True},
            ],
            "common_mistakes": [
                {"mistake": "Rate applied to days", "why": "10 days × hourly rate gives £350 (or £550), not the labour cost of 80 hours.", "fix": "Multiply 80 hours by the hourly rate."},
                {"mistake": "Double-counting server equipment", "why": "Adding £10,000 inside the labour line inflates cost.", "fix": "Keep the Server equipment row separate once."},
                {"mistake": "Missing resources or weekends", "why": "A bar with no owner or labour on weekends breaks reconciliation.", "fix": "Assign named resources and use the Mon–Fri 8-hour calendar."},
                {"mistake": "Hiding over-budget/late forecast", "why": "The sponsor cannot make an informed decision.", "fix": "Show budget, forecast, variance and deadline status; propose options."},
            ],
            "transfer": {"prompt": f"If the Senior Network Engineer rate changes from £{rate:g} to £{rate + 7:g}, recalculate server labour, subtotal, remaining budget and the full forecast. Explain why dates stay unchanged.", "answer": f"Server labour = 80 × £{rate + 7:g} = £{80 * (rate + 7):,.2f}; subtotal £{80 * (rate + 7) + 10000:,.2f}; remaining budget £{budget - (80 * (rate + 7) + 10000):,.2f}. Forecast rises by £{80 * 7:,.2f}. Dates stay unchanged because duration depends on hours and availability, not hourly rate."},
        },
        {
            "id": "u3-a3-checkpoint", "number": 3, "part": "Part B", "title": "Activity 3 · Project checkpoint report", "short_title": "Checkpoint report",
            "marks": 8, "advised_minutes": 45, "tool": "checkpoint", "submission": "activity3checkpoint_[Registration number #]_[surname]_[first letter of first name] as PDF",
            "requirement": "Produce the Project Checkpoint Report using the template: summary of work completed, issues log and lessons learned.",
            "brief": "Review delivery from start to completion, log the Part B issues and explain transferable lessons. Refer to Part A and adjust outcomes only with evidence.",
            "steps": checkpoint_decisions,
            "worked": {
                "template_file": "f_5377b439b00c4d70",
                "products": [
                    {"product": "Server and network", "work": f"Installed and configured; cabling delayed by {issues['cabling_delay_days']} days; security incident investigated and scripts updated", "status": "Complete"},
                    {"product": "Devices and technical hub", "work": "Cameras, sensors, lights, bins, hub hardware/software installed; hardware and software testing completed with fault repairs and regression", "status": "Complete"},
                    {"product": "Council app", "work": "Created and back-end configured; software testing completed", "status": "Complete"},
                    {"product": "Project documents and handover", "work": "PID, Gantt, resource list, cost plan updated; training/handover completed", "status": "Complete"},
                ],
                "issues_log": [
                    {"date": "Week 1–2 (Part B)", "raised_by": "Supplier / Project Manager", "description": f"Cabling delivery delayed by {issues['cabling_delay_days']} days, affecting network and dependent installation work.", "action": "Escalated to supplier, tracked revised delivery, re-sequenced non-dependent work and updated the Gantt chart.", "status": "Closed"},
                    {"date": "Weeks 2–3", "raised_by": "Project Manager", "description": f"{issues['absence']}.", "action": "Redistributed software tasks, documented handover and monitored impact on back-end, hub software and testing.", "status": "Closed"},
                    {"date": "Post-go-live", "raised_by": "Network team / security review", "description": f"{issues['security_issue']}", "action": "Immediate shutdown, scripts updated, security rechecked and controlled restart; minor hub updates completed.", "status": "Closed"},
                ],
                "quality": {"time": f"Variance recorded against {deadline_long} deadline; baseline preserved.", "cost": f"Forecast £{total_cost:,.2f} against £{budget:,.0f}; variance £{variance:,.2f}.", "quality": "Hardware and software testing, fault repair and regression completed; sponsor sign-off achieved after security fixes."},
                "lessons": [
                    {"lesson": "Order cabling early and track delivery milestones.", "cause": f"Cabling arrived {issues['cabling_delay_days']} days late.", "impact": "Network installation and dependent work slipped.", "transfer": "Agree supplier lead times and a recovery plan at procurement; re-sequence non-dependent tasks."},
                    {"lesson": "Cross-train key roles and document work.", "cause": "Senior Software Engineer absent in weeks 2–3.", "impact": "Software delivery capacity reduced.", "transfer": "Maintain a deputy and up-to-date design/configuration notes for every critical role."},
                    {"lesson": "Complete security checks before network go-live.", "cause": f"Security issues after go-live forced shutdown and script updates ({issues['security_delay_days']}-day delay).", "impact": "Service interruption and schedule slip.", "transfer": "Add a security gate, rollback plan and controlled change window before go-live."},
                    {"lesson": "Trace delays through dependencies rather than adding them.", "cause": "Cabling, absence and security incident overlapped across different work.", "impact": "Simple addition overstates or misstates delay.", "transfer": "Use the Gantt chart and resource calendar to recalculate affected tasks and report assumptions."},
                ],
                "recalculated_note": "Part B does not provide enough actual progress data to invent a precise new completion date. State the affected work, assumptions and uncertainty; if you model a scenario in Gantt Studio, label it as your assumption.",
            },
            "checks": [
                {"id": "completed_work", "label": "Summarises work completed by the team", "type": "checkpoint"},
                {"id": "issues", "label": "Issues log includes cabling delay, Senior Software Engineer absence and post-go-live security incident", "type": "checkpoint"},
                {"id": "roles", "label": "Distinguishes Senior Software Engineer (Kia Hails) from Senior Network Engineer (Sophia Hurrell)", "type": "checkpoint"},
                {"id": "overlap", "label": "Recognises delays may overlap and should not simply be added", "type": "checkpoint"},
                {"id": "quality", "label": "Reports quality/tolerance status and completed testing", "type": "checkpoint"},
                {"id": "lessons", "label": "Lessons are transferable (cause → impact → future practice), not an evaluation", "type": "checkpoint"},
                {"id": "no_invented", "label": "No invented completion date or completion evidence", "type": "checkpoint"},
            ],
            "mark_bands": [],
            "assessment_note": "Activity 3 is worth 8 marks; no matched January 2023 scheme or official sub-split is available.",
            "examiner_evidence": [
                {"label": "Cross-series advice · June 2022", "source": "Unit 3 examiner report July 2022 pp. 17–18", "finding": "Checkpoint reports should complete most sections with a full issues log and genuine lessons learned; quality management is often omitted.", "cross_series": True},
                {"label": "Cross-series advice · January 2022", "source": "Unit 3 examiner report January 2022 p. 10", "finding": "Lessons learned should inform future working practices; students often write an evaluation instead.", "cross_series": True},
            ],
            "common_mistakes": [
                {"mistake": "Confusing the two senior engineers", "why": "The absent engineer is the Senior Software Engineer, not the network engineer who installs the server.", "fix": "Use names and roles from page 6."},
                {"mistake": "Adding 4 + absence + 8 days", "why": "Overlapping delays affect different tasks and calendars.", "fix": "Trace affected tasks and state assumptions/uncertainty."},
                {"mistake": "Writing an evaluation", "why": "The checkpoint asks for progress, issues, quality and transferable lessons.", "fix": "Save final success judgements for the sponsor email."},
            ],
            "transfer": {"prompt": f"If the cabling delay changed to {issues['cabling_delay_days'] + 1} days, which parts of the checkpoint report change?", "answer": "The issues log description/action, affected products, revised schedule assumptions and the cabling lesson; unaffected issues and completed work remain the same."},
        },
        {
            "id": "u3-a4-email", "number": 4, "part": "Part B", "title": "Activity 4 · Sponsor email", "short_title": "Sponsor email",
            "marks": 22, "advised_minutes": 75, "tool": "email", "submission": "activity4email_[Registration number #]_[surname]_[first letter of first name] as PDF",
            "requirement": "Write an email to Imran Hussain using Email.rtf covering final cost, success criteria, project management across the lifecycle, and lessons learned.",
            "brief": "Give a clear, evidence-based account for the sponsor. Separate reported outcomes from unverified claims and include successes as well as issues.",
            "steps": email_decisions,
            "worked": {"text": worked_email, "template_file": "f_f66b41438fb4431c", "subject": "Smart town phase 1 — completion, final cost and lessons for phase 2", "from": "You, Project Manager, SmartOneDevices Ltd", "to": "Imran Hussain, Council Leader", "success_criteria_table": [
                {"criterion": "At least 40% saving on utility bills", "status": "Target — not yet measured in paper", "evidence": "Paper says system monitors energy usage; no achieved percentage given.", "next_step": "Agree baseline and like-for-like review period."},
                {"criterion": "Monitor CO2, traffic/parking, energy, waste and street lighting", "status": "System performing well", "evidence": "Page 18: new system performing well and able to monitor the smart town effectively.", "next_step": "Retain acceptance evidence for each service."},
                {"criterion": "Improve efficiency of public services and environmental impact", "status": "Reported improvement", "evidence": "Page 18: improved efficiency and positive environmental impact in first phase.", "next_step": "Add quantified measures for phase 2."},
                {"criterion": "Safer communities, economic development, public health/wellbeing, greener solutions", "status": "Longer-term benefits to track", "evidence": "Stated as intended benefits on page 5; not quantified in the paper.", "next_step": "Define indicators and review dates with the council."},
            ]},
            "checks": [
                {"id": "recipient", "label": "Addressed to Imran Hussain from the project manager with a clear subject", "type": "email"},
                {"id": "cost", "label": "States final cost, budget and justified variance", "type": "email"},
                {"id": "criteria", "label": "Evaluates performance against success criteria with evidence", "type": "email"},
                {"id": "lifecycle", "label": "Evaluates project management across the lifecycle stages", "type": "email"},
                {"id": "lessons", "label": "Summarises transferable lessons including successes and issues", "type": "email"},
                {"id": "evidence", "label": "Does not claim unmeasured benefits are proven", "type": "email"},
                {"id": "recommendations", "label": "Gives clear, justified next steps", "type": "email"},
            ],
            "mark_bands": [],
            "assessment_note": "Activity 4 is worth 22 marks; no matched January 2023 scheme or official sub-split is available.",
            "examiner_evidence": [
                {"label": "Cross-series advice · June 2022", "source": "Unit 3 examiner report July 2022 pp. 21–22", "finding": "Stronger emails evaluate quality success criteria and lifecycle with transferable lessons; weaker ones list criteria without explaining how they were met.", "cross_series": True},
            ],
            "common_mistakes": [
                {"mistake": "Claiming 40% saving achieved", "why": "The paper gives a target, not a measured saving.", "fix": "State it requires baseline measurement."},
                {"mistake": "No cost variance", "why": "The sponsor asked for final cost with justification of over/underspend.", "fix": "Report forecast, budget, variance and causes."},
                {"mistake": "Only negative lessons", "why": "The paper explicitly asks for successes as well as issues.", "fix": "Include at least one success and why it worked."},
            ],
            "transfer": {"prompt": "If the project finished under budget, how would the cost paragraph and lessons change?", "answer": "State the underspend amount and its causes, explain what will happen to remaining headroom, and include cost control as a success lesson; never invent a saving without cost-plan evidence."},
        },
    ]


def _u3_annotations(facts: dict[str, Any]) -> list[dict[str, Any]]:
    return ht.u3_annotations(facts)


def build_u3_lesson(seed: int | None = None) -> dict[str, Any]:
    generated = seed is not None
    if generated:
        s = int(seed)
        # Related Atlas variant: change rate, budget and dates while keeping the scenario structure.
        rate_cycle = [42.0, 38.0, 45.0, 40.0]
        rate = rate_cycle[(s - 1) % len(rate_cycle)]
        budget = 95000 if s % 2 == 1 else 92000
        start_date = "2023-01-09" if s % 2 == 1 else "2023-01-16"
        deadline = "2023-03-27" if s % 2 == 1 else "2023-04-03"
        delay = 4 if s % 2 == 1 else 5
        security_delay = 8 if s % 2 == 1 else 6
        absence_weeks = "second and third" if s % 2 == 1 else "first and second"
        lesson_id = f"u3-smart-town-variant-{s}"
        title = f"Smart town project management — Atlas practice variant {s}"
        source_kind = "generated"
        paper_code = f"ATLAS-U3-T{s:02d}"
        series = f"Generated variant {s}"
        file_id = ""
        docs = [
            {"role": "practice_booklet", "file_id": "", "name": f"Atlas practice booklet — Smart town variant {s}", "pages": 12, "status": "generated", "note": "Atlas-authored practice booklet. Not a Pearson paper."},
        ]
        source_status = {
            "question_paper": "generated", "mark_scheme": "none", "examiner_report": "none",
            "note": "Generated variant: no official examiner report or matched mark scheme applies. Atlas checks are practice feedback only.",
        }
        variation_notes = [
            f"Senior Network Engineer rate changed from the original £35/hour to £{rate:g}/hour; all labour, subtotal, forecast and written comparisons use £{rate:g}.",
            f"Budget changed to £{budget:,.0f}; start {start_date}; deadline {deadline}.",
            f"Part B issue details changed: cabling delay {delay} days, absence weeks {absence_weeks}, security delay {security_delay} days.",
            "The original January 2023 PDF and facts remain unchanged.",
        ]
    else:
        rate = 35.0
        budget = 90000
        start_date = "2023-01-09"
        deadline = "2023-03-27"
        delay = 4
        security_delay = 8
        absence_weeks = "second and third"
        lesson_id = "u3-jan2023-smart-town"
        title = "Smart town project management — January 2023"
        source_kind = "original"
        paper_code = "W67963A + W67964A"
        series = "January 2023"
        file_id = U3_PAPER_ID
        docs = [
            {"role": "question_paper", "file_id": U3_PAPER_ID, "name": "BTEC-Computing-31770H-Part-A-and-Part-B-Unit-3-Jan-2023.pdf", "pages": 18, "status": "exact", "note": "Original combined Pearson paper: Part A W67963A (36 marks) and Part B W67964A (30 marks), 66 marks total."},
            {"role": "mark_scheme", "file_id": "", "name": "No verified January 2023 mark scheme", "pages": 0, "status": "missing", "note": "No matched scheme for January 2023 was verified in the Library. Do not invent bands or submarks."},
            {"role": "examiner_report", "file_id": "", "name": "No verified January 2023 examiner report", "pages": 0, "status": "missing", "note": "Cross-series reports (Jan 2022, Jun 2022) and sample marked work are labelled by year and purpose; they are not January 2023 judgements."},
            {"role": "cross_series_report", "file_id": U3_REPORT_JAN22_ID, "name": "Unit3_Examiner_Report_Jan2022.pdf", "pages": 13, "status": "cross_series", "note": "Cross-series examiner advice (January 2022). Not a January 2023 report."},
            {"role": "cross_series_report", "file_id": U3_REPORT_JUN22_ID, "name": "Unit3_Examiner_Report_June2022.pdf", "pages": 24, "status": "cross_series", "note": "Cross-series examiner advice (July/June 2022). Not a January 2023 report."},
            {"role": "sample_marked_work", "file_id": U3_SAMPLE_ID, "name": "Unit-3-External-Sample-Marked-Learner-Work-…pdf", "pages": 49, "status": "cross_series", "note": "Sample marked learner work (November 2020). Not a January 2023 judgement."},
        ]
        source_status = {
            "question_paper": "exact", "mark_scheme": "missing", "examiner_report": "missing",
            "cross_series_advice": "available", "note": "Original paper exact. No matched January 2023 mark scheme or examiner report; no official bands or submarks are shown.",
        }
        variation_notes = []

    project = _u3_project(seed=seed, rate_override=rate, start_date=start_date, deadline=deadline, budget=budget)
    computed = compute_project(project)
    facts = _u3_facts(project, seed=seed, issue_delay=delay, absence_weeks=absence_weeks, security_delay=security_delay)
    facts.update({
        "paper_code": paper_code, "series": series,
        "source_kind": source_kind,
        "duration": {
            "parts": [
                {"part": "Part A", "minutes": 180, "label": "3 supervised hours (one-week window)", "verified": True},
                {"part": "Part B", "minutes": 120, "label": "2 supervised hours (three-day window)", "verified": True},
            ],
            "total_guided_hours": 5,
            "note": "Part A and Part B are separately timed windows; Part A is completed before Part B.",
        } if not generated else {
            "parts": [{"part": "Part A", "minutes": 180, "label": "Suggested practice 3 hours", "verified": False}, {"part": "Part B", "minutes": 120, "label": "Suggested practice 2 hours", "verified": False}],
            "total_guided_hours": 5,
            "note": "Suggested practice timings for the generated booklet; not official.",
        },
    })
    activities = _u3_activities(facts, project, computed, generated=generated)
    for act in activities:
        if act["id"] == "u3-a2-planning":
            act["steps"] = ht.u3_planning_steps(facts, project, computed)
    lesson = {
        "id": lesson_id,
        "unit_id": "unit3",
        "source_kind": source_kind,
        "lesson_version": LESSON_VERSION,
        "title": title,
        "subtitle": "BTEC L3 Computing · Unit 3 Planning and Management of Computing Projects · 31770H",
        "paper_ref": "31770H",
        "paper_code": paper_code,
        "series": series,
        "file_id": file_id,
        "file_name": docs[0]["name"],
        "source_docs": docs,
        "source_status": source_status,
        "total_marks": 66,
        "duration": facts["duration"],
        "variant_seed": seed,
        "pack_version": PACK_VERSION,
        "family_id": "u3-smart-town",
        "family_title": "Smart town project management",
        "variation_notes": variation_notes,
        "facts": facts,
        "requirements": _requirements_without_annotations(ht.u3_requirements(facts)) if generated else ht.u3_requirements(facts),
        "annotations": _u3_annotations(facts) if not generated else [],
        "activities": activities,
        "examiner_examples": [
            {"activity": "Cross-series · Activity 1", "label": "Cross-series advice", "source": "Jan 2022 pp. 7–8, 12; Jun 2022 pp. 7–12", "summary": "SMART objectives, scenario-specific constraints/risks, consistent matrix, complete justification columns, mixed communication methods.", "cross_series": True, "file_id": U3_REPORT_JAN22_ID},
            {"activity": "Cross-series · Activity 2", "label": "Cross-series advice", "source": "Jan 2022 pp. 8–9; Jun 2022 pp. 13–16", "summary": "Resources on the Gantt chart, lifecycle order, functional point analysis reflected in resources and costs, separate cost/resources evidence.", "cross_series": True, "file_id": U3_REPORT_JUN22_ID},
            {"activity": "Cross-series · Activity 3", "label": "Cross-series advice", "source": "Jan 2022 p. 10; Jun 2022 pp. 17–18", "summary": "Complete issues log, quality management, transferable lessons rather than evaluation.", "cross_series": True, "file_id": U3_REPORT_JUN22_ID},
            {"activity": "Cross-series · Activity 4", "label": "Cross-series advice", "source": "Jun 2022 pp. 21–22", "summary": "Evaluate success criteria with evidence and lifecycle; explain how criteria were met; transferable lessons including impact.", "cross_series": True, "file_id": U3_REPORT_JUN22_ID},
        ],
        "official_document_notes": {
            "mark_scheme_file": "", "examiner_report_file": "",
            "note": "No January 2023 matched mark scheme or examiner report is present. All cross-series advice is labelled by year and purpose; Atlas estimates are never official marks.",
        },
        "planning_note_correction": (
            "The planning handoff's worked example used £55/hour for the Senior Network Engineer. The actual January 2023 paper page 7 table states £35/hour; this lesson uses the paper's £35, giving 80h × £35 = £2,800 labour, £12,800 with the £10,000 server, and £77,200 remaining from the £90,000 budget before other work."
            if not generated else
            f"Atlas practice variant: the brief changes the Senior Network Engineer rate to £{rate:g}/hour and the budget to £{budget:,.0f}, starting {_long_date(start_date)} with a {_long_date(deadline)} deadline. The original January 2023 paper and facts remain unchanged in the original lesson."
        ),
    }
    return ht.attach_u3_frames(lesson)


# ---------------------------------------------------------------------------
# Catalog and lookup
# ---------------------------------------------------------------------------

def catalog() -> dict[str, Any]:
    return {
        "lessons": [
            {
                "id": "u4-jan2026-typing", "unit_id": "unit4", "source_kind": "original",
                "family_id": "u4-typing", "family_title": "Typing speed and accuracy",
                "title": "Unit 4 · January 2026 — Typing speed and accuracy",
                "subtitle": "31771H · W84476A · 68 marks · 6 supervised hours",
                "paper_code": "W84476A", "series": "January 2026", "file_id": U4_PAPER_ID,
                "marks": 68, "activity_count": 5, "has_mark_scheme": True, "has_examiner_report": True,
                "duration_minutes": 360, "duration_verified": True,
                "activities": [
                    {"id": "u4-a1-flowchart", "number": 1, "title": "Activity 1 · Flowchart", "short_title": "Flowchart", "marks": 10, "tool": "flowchart"},
                    {"id": "u4-a2-pseudocode", "number": 2, "title": "Activity 2 · Pseudocode", "short_title": "Pseudocode", "marks": 10, "tool": "pseudocode"},
                    {"id": "u4-a3-testplan", "number": 3, "title": "Activity 3 · Test plan", "short_title": "Test plan", "marks": 6, "tool": "testplan"},
                    {"id": "u4-a4-program", "number": 4, "title": "Activity 4 · Program & testing", "short_title": "Program & testing", "marks": 30, "tool": "python"},
                    {"id": "u4-a5-evaluation", "number": 5, "title": "Activity 5 · Evaluation", "short_title": "Evaluation", "marks": 12, "tool": "evaluation"},
                ],
            },
            {
                "id": "u4-typing-variant-1", "unit_id": "unit4", "source_kind": "generated",
                "family_id": "u4-typing", "family_title": "Typing speed and accuracy",
                "title": "Unit 4 · Atlas practice — Typing speed (variant 1)",
                "subtitle": "Generated booklet · limits 6–12 · 68 marks",
                "paper_code": "ATLAS-U4-T01", "series": "Generated variant 1", "file_id": "",
                "marks": 68, "activity_count": 5, "has_mark_scheme": False, "has_examiner_report": False,
                "duration_minutes": 360, "duration_verified": False,
                "activities": [
                    {"id": "u4-a1-flowchart", "number": 1, "title": "Activity 1 · Flowchart", "short_title": "Flowchart", "marks": 10, "tool": "flowchart"},
                    {"id": "u4-a2-pseudocode", "number": 2, "title": "Activity 2 · Pseudocode", "short_title": "Pseudocode", "marks": 10, "tool": "pseudocode"},
                    {"id": "u4-a3-testplan", "number": 3, "title": "Activity 3 · Test plan", "short_title": "Test plan", "marks": 6, "tool": "testplan"},
                    {"id": "u4-a4-program", "number": 4, "title": "Activity 4 · Program & testing", "short_title": "Program & testing", "marks": 30, "tool": "python"},
                    {"id": "u4-a5-evaluation", "number": 5, "title": "Activity 5 · Evaluation", "short_title": "Evaluation", "marks": 12, "tool": "evaluation"},
                ],
            },
            {
                "id": "u4-practice-parcel", "unit_id": "unit4", "source_kind": "generated",
                "family_id": "u4-parcel", "family_title": "Parcel collection", "practice": True,
                "title": "Unit 4 · Atlas practice — Parcel collection",
                "subtitle": "Atlas-authored booklet · Parcel collection · 1–6 parcels · higher band price · 68 marks",
                "paper_code": "ATLAS-U4-PARCEL", "series": "Atlas practice", "file_id": "",
                "marks": 68, "activity_count": 5, "has_mark_scheme": False, "has_examiner_report": False,
                "duration_minutes": 360, "duration_verified": False,
                "activities": [
                    {"id": "u4-a1-flowchart", "number": 1, "title": "Activity 1 · Flowchart", "short_title": "Flowchart", "marks": 10, "tool": "flowchart"},
                    {"id": "u4-a2-pseudocode", "number": 2, "title": "Activity 2 · Pseudocode", "short_title": "Pseudocode", "marks": 10, "tool": "pseudocode"},
                    {"id": "u4-a3-testplan", "number": 3, "title": "Activity 3 · Test plan", "short_title": "Test plan", "marks": 6, "tool": "testplan"},
                    {"id": "u4-a4-program", "number": 4, "title": "Activity 4 · Program & testing", "short_title": "Program & testing", "marks": 30, "tool": "python"},
                    {"id": "u4-a5-evaluation", "number": 5, "title": "Activity 5 · Evaluation", "short_title": "Evaluation", "marks": 12, "tool": "evaluation"},
                ],
            },
            {
                "id": "u4-practice-cinema", "unit_id": "unit4", "source_kind": "generated",
                "family_id": "u4-cinema", "family_title": "Cinema bookings", "practice": True,
                "title": "Unit 4 · Atlas practice — Cinema bookings",
                "subtitle": "Atlas-authored booklet · Cinema bookings · 40 seats · age prices · 10% group discount",
                "paper_code": "ATLAS-U4-CINEMA", "series": "Atlas practice", "file_id": "",
                "marks": 68, "activity_count": 5, "has_mark_scheme": False, "has_examiner_report": False,
                "duration_minutes": 360, "duration_verified": False,
                "activities": [
                    {"id": "u4-a1-flowchart", "number": 1, "title": "Activity 1 · Flowchart", "short_title": "Flowchart", "marks": 10, "tool": "flowchart"},
                    {"id": "u4-a2-pseudocode", "number": 2, "title": "Activity 2 · Pseudocode", "short_title": "Pseudocode", "marks": 10, "tool": "pseudocode"},
                    {"id": "u4-a3-testplan", "number": 3, "title": "Activity 3 · Test plan", "short_title": "Test plan", "marks": 6, "tool": "testplan"},
                    {"id": "u4-a4-program", "number": 4, "title": "Activity 4 · Program & testing", "short_title": "Program & testing", "marks": 30, "tool": "python"},
                    {"id": "u4-a5-evaluation", "number": 5, "title": "Activity 5 · Evaluation", "short_title": "Evaluation", "marks": 12, "tool": "evaluation"},
                ],
            },
            {
                "id": "u4-practice-hotel", "unit_id": "unit4", "source_kind": "generated",
                "family_id": "u4-hotel", "family_title": "Hotel reservations", "practice": True,
                "title": "Unit 4 · Atlas practice — Hotel reservations",
                "subtitle": "Atlas-authored booklet · Hotel reservations · dates, capacity, services · 68 marks",
                "paper_code": "ATLAS-U4-HOTEL", "series": "Atlas practice", "file_id": "",
                "marks": 68, "activity_count": 5, "has_mark_scheme": False, "has_examiner_report": False,
                "duration_minutes": 360, "duration_verified": False,
                "activities": [
                    {"id": "u4-a1-flowchart", "number": 1, "title": "Activity 1 · Flowchart", "short_title": "Flowchart", "marks": 10, "tool": "flowchart"},
                    {"id": "u4-a2-pseudocode", "number": 2, "title": "Activity 2 · Pseudocode", "short_title": "Pseudocode", "marks": 10, "tool": "pseudocode"},
                    {"id": "u4-a3-testplan", "number": 3, "title": "Activity 3 · Test plan", "short_title": "Test plan", "marks": 6, "tool": "testplan"},
                    {"id": "u4-a4-program", "number": 4, "title": "Activity 4 · Program & testing", "short_title": "Program & testing", "marks": 30, "tool": "python"},
                    {"id": "u4-a5-evaluation", "number": 5, "title": "Activity 5 · Evaluation", "short_title": "Evaluation", "marks": 12, "tool": "evaluation"},
                ],
            },
            {
                "id": "u4-practice-car-rental", "unit_id": "unit4", "source_kind": "generated",
                "family_id": "u4-car-rental", "family_title": "Car rental", "practice": True,
                "title": "Unit 4 · Atlas practice — Car rental",
                "subtitle": "Atlas-authored booklet · Car rental · mileage threshold · separate refundable deposit",
                "paper_code": "ATLAS-U4-CAR", "series": "Atlas practice", "file_id": "",
                "marks": 68, "activity_count": 5, "has_mark_scheme": False, "has_examiner_report": False,
                "duration_minutes": 360, "duration_verified": False,
                "activities": [
                    {"id": "u4-a1-flowchart", "number": 1, "title": "Activity 1 · Flowchart", "short_title": "Flowchart", "marks": 10, "tool": "flowchart"},
                    {"id": "u4-a2-pseudocode", "number": 2, "title": "Activity 2 · Pseudocode", "short_title": "Pseudocode", "marks": 10, "tool": "pseudocode"},
                    {"id": "u4-a3-testplan", "number": 3, "title": "Activity 3 · Test plan", "short_title": "Test plan", "marks": 6, "tool": "testplan"},
                    {"id": "u4-a4-program", "number": 4, "title": "Activity 4 · Program & testing", "short_title": "Program & testing", "marks": 30, "tool": "python"},
                    {"id": "u4-a5-evaluation", "number": 5, "title": "Activity 5 · Evaluation", "short_title": "Evaluation", "marks": 12, "tool": "evaluation"},
                ],
            },
            {
                "id": "u4-practice-sports", "unit_id": "unit4", "source_kind": "generated",
                "family_id": "u4-sports", "family_title": "Sports competition", "practice": True,
                "title": "Unit 4 · Atlas practice — Sports competition",
                "subtitle": "Atlas-authored booklet · Sports competition · scores, averages, tie rule · 68 marks",
                "paper_code": "ATLAS-U4-SPORTS", "series": "Atlas practice", "file_id": "",
                "marks": 68, "activity_count": 5, "has_mark_scheme": False, "has_examiner_report": False,
                "duration_minutes": 360, "duration_verified": False,
                "activities": [
                    {"id": "u4-a1-flowchart", "number": 1, "title": "Activity 1 · Flowchart", "short_title": "Flowchart", "marks": 10, "tool": "flowchart"},
                    {"id": "u4-a2-pseudocode", "number": 2, "title": "Activity 2 · Pseudocode", "short_title": "Pseudocode", "marks": 10, "tool": "pseudocode"},
                    {"id": "u4-a3-testplan", "number": 3, "title": "Activity 3 · Test plan", "short_title": "Test plan", "marks": 6, "tool": "testplan"},
                    {"id": "u4-a4-program", "number": 4, "title": "Activity 4 · Program & testing", "short_title": "Program & testing", "marks": 30, "tool": "python"},
                    {"id": "u4-a5-evaluation", "number": 5, "title": "Activity 5 · Evaluation", "short_title": "Evaluation", "marks": 12, "tool": "evaluation"},
                ],
            },
            {
                "id": "u3-jan2023-smart-town", "unit_id": "unit3", "source_kind": "original",
                "family_id": "u3-smart-town", "family_title": "Smart town project management",
                "title": "Unit 3 · January 2023 — Smart town project management",
                "subtitle": "31770H · W67963A + W67964A · 66 marks · Part A 3h + Part B 2h",
                "paper_code": "W67963A + W67964A", "series": "January 2023", "file_id": U3_PAPER_ID,
                "marks": 66, "activity_count": 4, "has_mark_scheme": False, "has_examiner_report": False,
                "duration_minutes": 300, "duration_verified": True,
                "activities": [
                    {"id": "u3-a1-pid", "number": 1, "title": "Activity 1 · PID", "short_title": "PID", "marks": 22, "tool": "pid"},
                    {"id": "u3-a2-planning", "number": 2, "title": "Activity 2 · Gantt, resources & costs", "short_title": "Gantt, resources & costs", "marks": 14, "tool": "gantt"},
                    {"id": "u3-a3-checkpoint", "number": 3, "title": "Activity 3 · Checkpoint report", "short_title": "Checkpoint report", "marks": 8, "tool": "checkpoint"},
                    {"id": "u3-a4-email", "number": 4, "title": "Activity 4 · Sponsor email", "short_title": "Sponsor email", "marks": 22, "tool": "email"},
                ],
            },
            {
                "id": "u3-smart-town-variant-1", "unit_id": "unit3", "source_kind": "generated",
                "family_id": "u3-smart-town", "family_title": "Smart town project management",
                "title": "Unit 3 · Atlas practice — Smart town (variant 1)",
                "subtitle": "Generated booklet · £42/hour network engineer · £95,000 budget",
                "paper_code": "ATLAS-U3-T01", "series": "Generated variant 1", "file_id": "",
                "marks": 66, "activity_count": 4, "has_mark_scheme": False, "has_examiner_report": False,
                "duration_minutes": 300, "duration_verified": False,
                "activities": [
                    {"id": "u3-a1-pid", "number": 1, "title": "Activity 1 · PID", "short_title": "PID", "marks": 22, "tool": "pid"},
                    {"id": "u3-a2-planning", "number": 2, "title": "Activity 2 · Gantt, resources & costs", "short_title": "Gantt, resources & costs", "marks": 14, "tool": "gantt"},
                    {"id": "u3-a3-checkpoint", "number": 3, "title": "Activity 3 · Checkpoint report", "short_title": "Checkpoint report", "marks": 8, "tool": "checkpoint"},
                    {"id": "u3-a4-email", "number": 4, "title": "Activity 4 · Sponsor email", "short_title": "Sponsor email", "marks": 22, "tool": "email"},
                ],
            },
            {
                "id": "u3-practice-school-network", "unit_id": "unit3", "source_kind": "generated",
                "family_id": "u3-school-network", "family_title": "School network upgrade", "practice": True,
                "title": "Unit 3 · Atlas practice — School network upgrade",
                "subtitle": "Atlas-authored booklet · School network upgrade · 66 marks · Part A 3h + Part B 2h suggested",
                "paper_code": "ATLAS-U3-NET", "series": "Atlas practice", "file_id": "",
                "marks": 66, "activity_count": 4, "has_mark_scheme": False, "has_examiner_report": False,
                "duration_minutes": 300, "duration_verified": False,
                "activities": [
                    {"id": "u3-a1-pid", "number": 1, "title": "Activity 1 · PID", "short_title": "PID", "marks": 22, "tool": "pid"},
                    {"id": "u3-a2-planning", "number": 2, "title": "Activity 2 · Gantt, resources & costs", "short_title": "Gantt, resources & costs", "marks": 14, "tool": "gantt"},
                    {"id": "u3-a3-checkpoint", "number": 3, "title": "Activity 3 · Checkpoint report", "short_title": "Checkpoint report", "marks": 8, "tool": "checkpoint"},
                    {"id": "u3-a4-email", "number": 4, "title": "Activity 4 · Sponsor email", "short_title": "Sponsor email", "marks": 22, "tool": "email"},
                ],
            },
            {
                "id": "u3-practice-cinema-platform", "unit_id": "unit3", "source_kind": "generated",
                "family_id": "u3-cinema-platform", "family_title": "Cinema booking platform", "practice": True,
                "title": "Unit 3 · Atlas practice — Cinema booking platform",
                "subtitle": "Atlas-authored booklet · Cinema booking platform · 66 marks · Part A 3h + Part B 2h suggested",
                "paper_code": "ATLAS-U3-CINEMA", "series": "Atlas practice", "file_id": "",
                "marks": 66, "activity_count": 4, "has_mark_scheme": False, "has_examiner_report": False,
                "duration_minutes": 300, "duration_verified": False,
                "activities": [
                    {"id": "u3-a1-pid", "number": 1, "title": "Activity 1 · PID", "short_title": "PID", "marks": 22, "tool": "pid"},
                    {"id": "u3-a2-planning", "number": 2, "title": "Activity 2 · Gantt, resources & costs", "short_title": "Gantt, resources & costs", "marks": 14, "tool": "gantt"},
                    {"id": "u3-a3-checkpoint", "number": 3, "title": "Activity 3 · Checkpoint report", "short_title": "Checkpoint report", "marks": 8, "tool": "checkpoint"},
                    {"id": "u3-a4-email", "number": 4, "title": "Activity 4 · Sponsor email", "short_title": "Sponsor email", "marks": 22, "tool": "email"},
                ],
            },
            {
                "id": "u3-practice-hospital-appointments", "unit_id": "unit3", "source_kind": "generated",
                "family_id": "u3-hospital-appointments", "family_title": "Hospital appointments system", "practice": True,
                "title": "Unit 3 · Atlas practice — Hospital appointments system",
                "subtitle": "Atlas-authored booklet · Hospital appointments system · 66 marks · Part A 3h + Part B 2h suggested",
                "paper_code": "ATLAS-U3-HOSP", "series": "Atlas practice", "file_id": "",
                "marks": 66, "activity_count": 4, "has_mark_scheme": False, "has_examiner_report": False,
                "duration_minutes": 300, "duration_verified": False,
                "activities": [
                    {"id": "u3-a1-pid", "number": 1, "title": "Activity 1 · PID", "short_title": "PID", "marks": 22, "tool": "pid"},
                    {"id": "u3-a2-planning", "number": 2, "title": "Activity 2 · Gantt, resources & costs", "short_title": "Gantt, resources & costs", "marks": 14, "tool": "gantt"},
                    {"id": "u3-a3-checkpoint", "number": 3, "title": "Activity 3 · Checkpoint report", "short_title": "Checkpoint report", "marks": 8, "tool": "checkpoint"},
                    {"id": "u3-a4-email", "number": 4, "title": "Activity 4 · Sponsor email", "short_title": "Sponsor email", "marks": 22, "tool": "email"},
                ],
            },
            {
                "id": "u3-practice-retail-stock", "unit_id": "unit3", "source_kind": "generated",
                "family_id": "u3-retail-stock", "family_title": "Retail stock-management rollout", "practice": True,
                "title": "Unit 3 · Atlas practice — Retail stock-management rollout",
                "subtitle": "Atlas-authored booklet · Retail stock-management rollout · 66 marks · Part A 3h + Part B 2h suggested",
                "paper_code": "ATLAS-U3-STOCK", "series": "Atlas practice", "file_id": "",
                "marks": 66, "activity_count": 4, "has_mark_scheme": False, "has_examiner_report": False,
                "duration_minutes": 300, "duration_verified": False,
                "activities": [
                    {"id": "u3-a1-pid", "number": 1, "title": "Activity 1 · PID", "short_title": "PID", "marks": 22, "tool": "pid"},
                    {"id": "u3-a2-planning", "number": 2, "title": "Activity 2 · Gantt, resources & costs", "short_title": "Gantt, resources & costs", "marks": 14, "tool": "gantt"},
                    {"id": "u3-a3-checkpoint", "number": 3, "title": "Activity 3 · Checkpoint report", "short_title": "Checkpoint report", "marks": 8, "tool": "checkpoint"},
                    {"id": "u3-a4-email", "number": 4, "title": "Activity 4 · Sponsor email", "short_title": "Sponsor email", "marks": 22, "tool": "email"},
                ],
            },
        ],
        "modes": ["watch", "guided", "exam"],
        "explanation_depths": ["concise", "standard", "detailed", "extremely_detailed"],
        "note": "Original pilot papers are tied to Library documents by id. Generated variants are Atlas practice booklets and never inherit official examiner marks.",
    }


def get_lesson(lesson_id: str) -> dict[str, Any] | None:
    lesson_id = str(lesson_id or "").strip()
    if lesson_id == "u4-jan2026-typing":
        return build_u4_lesson(None)
    if lesson_id == "u3-jan2023-smart-town":
        return build_u3_lesson(None)
    if lesson_id.startswith("u4-typing-variant-"):
        try:
            seed = int(lesson_id.rsplit("-", 1)[-1])
        except ValueError:
            return None
        if 1 <= seed <= 99:
            return build_u4_lesson(seed)
    if lesson_id.startswith("u4-practice-"):
        key = lesson_id[len("u4-practice-"):]
        builder = hp.FAMILY_BUILDERS.get(f"u4-{key}")
        if builder:
            return hp.build_family_lesson(builder())
    if lesson_id.startswith("u3-practice-"):
        from . import hm_u3_practice as u3p
        return u3p.build_practice_lesson(lesson_id)
    if lesson_id.startswith("u3-smart-town-variant-"):
        try:
            seed = int(lesson_id.rsplit("-", 1)[-1])
        except ValueError:
            return None
        if 1 <= seed <= 99:
            return build_u3_lesson(seed)
    return None


def variant_id_for(unit_id: str, seed: int) -> str:
    return f"u4-typing-variant-{seed}" if unit_id == "unit4" else f"u3-smart-town-variant-{seed}"
