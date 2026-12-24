"""Reviewed teaching frames, requirement links and measured annotations for HoldMyHand.

Every meaningful teaching action gets a stable step id, a short action title, a
brief instruction and a deterministic frame describing what is visible. Frames
are cumulative for flowcharts (nodes/edges), reveal limits for code and tool
state for test plans, evaluations and the Unit 3 schedule.
"""
from __future__ import annotations

from typing import Any

from .hm_u4_extras import U4_TYPING_EXTRAS

U4_FLOW_ACT = "u4-a1-flowchart"
U4_PSEUDO_ACT = "u4-a2-pseudocode"
U4_TEST_ACT = "u4-a3-testplan"
U4_PROGRAM_ACT = "u4-a4-program"
U4_EVAL_ACT = "u4-a5-evaluation"
U4_ALL_ACTS = [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_TEST_ACT, U4_PROGRAM_ACT, U4_EVAL_ACT]

U3_PID_ACT = "u3-a1-pid"
U3_PLAN_ACT = "u3-a2-planning"
U3_CHECK_ACT = "u3-a3-checkpoint"
U3_EMAIL_ACT = "u3-a4-email"
U3_ALL_ACTS = [U3_PID_ACT, U3_PLAN_ACT, U3_CHECK_ACT, U3_EMAIL_ACT]


def _long_date(iso: str) -> str:
    from datetime import date
    try:
        d = date.fromisoformat(str(iso))
        return f"{d.day} {d.strftime('%B %Y')}"
    except Exception:
        return str(iso)


def _depth(concise: str, standard: str, detailed: str, extremely_detailed: str) -> dict[str, str]:
    return {"concise": concise, "standard": standard, "detailed": detailed, "extremely_detailed": extremely_detailed}


def make_step(
    sid: str, title: str, goal: str, *, page: int | str, quote: str, explanation: str = "",
    reqs: tuple[str, ...] | list[str] = (), frame: dict[str, Any] | None = None,
    pause_for: str | None = None, why: str = "", demo: str = "",
    prediction: tuple[str, str, str] | None = None, result: tuple[str, str, str] | None = None,
    depth: dict[str, str] | None = None, hints: list[str] | None = None,
    errors: list[dict[str, str]] | None = None, assessment: str = "", transfer: str = "",
    starting: str = "",
) -> dict[str, Any]:
    why_text = why or explanation or goal
    pred = prediction or ("", "", "")
    res = result or ("", "", "")
    step: dict[str, Any] = {
        "id": sid,
        "title": title,
        "goal": goal,
        "evidence": {"page": page, "quote": quote, "explanation": explanation or why_text},
        "starting_point": starting or "The previous step is visible on screen.",
        "demonstration": {"summary": demo or goal},
        "prediction": {"prompt": pred[0], "answer": pred[1], "explanation": pred[2]},
        "result": {"before": res[0], "after": res[1], "check": res[2]},
        "why": why_text,
        "depth": depth or _depth(
            why_text,
            f"{goal} {why_text}".strip(),
            f"{goal} {why_text} Check the highlighted phrase on page {page} and the active shape or line.".strip(),
            f"{goal} {why_text} Work through the visible change one piece at a time, then predict the next state before pressing Next.",
        ),
        "hints": hints if hints is not None else [],
        "error_recovery": errors or [],
        "assessment_link": assessment or f"Links to the reviewed requirement on page {page}.",
        "transfer": transfer or "Change one value in the worked example and predict the new result.",
        "requirement_ids": list(reqs),
    }
    if frame:
        step["frame"] = frame
    if pause_for:
        step["pause_for"] = pause_for
    return step


# ---------------------------------------------------------------------------
# Unit 4 · January 2026 typing lesson — requirements and annotations
# ---------------------------------------------------------------------------

def u4_requirements(min_chars: int, max_chars: int) -> list[dict[str, Any]]:
    return [
        {"id": "req-u4-inputs", "title": "Collect first name, last name and character count", "page": 6,
         "quote": "The user should enter this information: • first name • last name • the number of characters the program should generate.",
         "description": "Three inputs are collected before validation. Names are asked for once; only an invalid count is asked again.",
         "activity_ids": [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_TEST_ACT, U4_PROGRAM_ACT], "annotation_ids": ["u4-ann-13"]},
        {"id": "req-u4-limits", "title": f"Count must be a whole number from {min_chars} to {max_chars}", "page": 7,
         "quote": f"Minimum number of characters = {min_chars}; Maximum number of characters = {max_chars}",
         "description": "Both endpoints are inclusive. Non-whole-number input is rejected with a clear message and the count prompt repeats.",
         "activity_ids": [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_TEST_ACT, U4_PROGRAM_ACT], "annotation_ids": ["u4-ann-6", "u4-ann-7"]},
        {"id": "req-u4-generate", "title": "Generate a random group of characters", "page": 6,
         "quote": "generate a random group of characters",
         "description": "Generate exactly numChars random characters and store them as the target.",
         "activity_ids": [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_PROGRAM_ACT], "annotation_ids": ["u4-ann-1"]},
        {"id": "req-u4-display", "title": "Display the target before typing", "page": 6,
         "quote": "display the characters the user must enter",
         "description": "Show the generated target on screen before the typing entry and before the clock starts.",
         "activity_ids": [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_PROGRAM_ACT], "annotation_ids": ["u4-ann-2"]},
        {"id": "req-u4-timing", "title": "Time only the user's typing entry", "page": 6,
         "quote": "calculate the time taken by the user to enter the group of characters",
         "description": "Read the clock immediately before and after the attempt and subtract start from stop.",
         "activity_ids": [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_PROGRAM_ACT], "annotation_ids": ["u4-ann-3", "u4-ann-14"]},
        {"id": "req-u4-accuracy", "title": "Count characters entered correctly by position", "page": 6,
         "quote": "calculate the number of characters entered correctly.",
         "description": "Compare attempt[position] with target[position]. A mismatch skips the increment but position still advances.",
         "activity_ids": [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_TEST_ACT, U4_PROGRAM_ACT], "annotation_ids": ["u4-ann-4"]},
        {"id": "req-u4-outputs", "title": "Display full name, time taken and correct count", "page": 6,
         "quote": "Display: – the user's full name – the time taken to enter the group of characters – the number of characters entered correctly.",
         "description": "All three outputs appear with clear labels and units after the comparison loop and before END.",
         "activity_ids": [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_PROGRAM_ACT, U4_EVAL_ACT], "annotation_ids": ["u4-ann-5"]},
        {"id": "req-u4-flowchart-task", "title": "Activity 1: BCS flowchart", "page": 8,
         "quote": "Produce a flowchart, using British Computing Society symbols",
         "description": "Accurate BCS symbols, complete links, robust retry paths and every path reaching END.",
         "activity_ids": [U4_FLOW_ACT], "annotation_ids": ["u4-ann-8"]},
        {"id": "req-u4-pseudocode-task", "title": "Activity 2: unambiguous pseudocode", "page": 8,
         "quote": "Produce pseudocode that a software developer could use",
         "description": "Consistent hierarchy, indentation, precise logical operations and consistent naming.",
         "activity_ids": [U4_PSEUDO_ACT], "annotation_ids": ["u4-ann-9"]},
        {"id": "req-u4-testplan-task", "title": "Activity 3: plan the testing", "page": 8,
         "quote": "Use the document testplan.rtf to plan the testing of your complete program.",
         "description": "Normal, abnormal and extreme data with specific expected results; actual results are added only after real runs.",
         "activity_ids": [U4_TEST_ACT], "annotation_ids": ["u4-ann-10"]},
        {"id": "req-u4-program-task", "title": "Activity 4: write the program", "page": 9,
         "quote": "write a program that meets the scenario requirements",
         "description": "A complete, commented program that validates input, generates and displays the target, times the entry and counts correct positions.",
         "activity_ids": [U4_PROGRAM_ACT], "annotation_ids": ["u4-ann-15"]},
        {"id": "req-u4-testing-task", "title": "Activity 4: test throughout development", "page": 9,
         "quote": "record the outcomes of your testing and any actions taken in your test plan document.",
         "description": "Record the failing test, observed output, cause, change and retest. Never invent actual results.",
         "activity_ids": [U4_PROGRAM_ACT, U4_TEST_ACT, U4_EVAL_ACT], "annotation_ids": ["u4-ann-11"]},
        {"id": "req-u4-evaluation-task", "title": "Activity 5: evaluate the solution", "page": 9,
         "quote": "Evaluate your program solution.",
         "description": "Cover requirements, quality and performance, coding conventions and development changes with evidence.",
         "activity_ids": [U4_EVAL_ACT], "annotation_ids": ["u4-ann-12"]},
    ]


def _ann_full(
    aid: str, page: int, rect: dict[str, float], quote: str, label: str, explanation: str,
    activity_id: str, requirement_ids: list[str], activity_ids: list[str], *,
    anchor_quote: str | None = None, prefix: str = "", suffix: str = "",
    rects: list[dict[str, float]] | None = None, layer: str = "teacher", kind: str = "highlight",
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": aid, "page": page, "rect": rect, "quote": quote, "label": label,
        "explanation": explanation, "activity_id": activity_id, "layer": layer, "kind": kind,
        "requirement_ids": requirement_ids, "activity_ids": activity_ids,
        "anchor": {"quote": anchor_quote or quote, "prefix": prefix, "suffix": suffix, "page": page},
    }
    if rects:
        out["rects"] = rects
    return out


def _r(x: float, y: float, w: float, h: float = 0.018) -> dict[str, float]:
    return {"x": round(x, 4), "y": round(y, 4), "w": round(w, 4), "h": round(h, 4)}


def u4_annotations(min_chars: int, max_chars: int) -> list[dict[str, Any]]:
    """Measured rectangles from the W84476A PDF text bounds (normalized page fractions)."""
    outputs_lines = [_r(0.1476, 0.5710, 0.1635), _r(0.1476, 0.5995, 0.3958), _r(0.1476, 0.6280, 0.3648)]
    inputs_lines = [
        _r(0.0857, 0.2577, 0.3243),
        _r(0.0857, 0.2862, 0.1149),
        _r(0.0857, 0.3147, 0.1122),
        _r(0.0857, 0.3432, 0.4976),
    ]
    return [
        _ann_full("u4-ann-1", 6, _r(0.1167, 0.4001, 0.3280), "generate a random group of characters", "Random group",
                  "The program must generate the characters itself; a fixed string would not meet the brief.",
                  U4_FLOW_ACT, ["req-u4-generate"], [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_PROGRAM_ACT],
                  prefix="rate. The program should: • ", suffix=" • display the characters th"),
        _ann_full("u4-ann-2", 6, _r(0.1167, 0.4286, 0.3504), "display the characters the user must enter", "Display target",
                  "The target must be shown before the user types; this happens before timing starts.",
                  U4_FLOW_ACT, ["req-u4-display"], [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_PROGRAM_ACT],
                  prefix="andom group of characters • ", suffix=" • allow the user to enter t"),
        _ann_full("u4-ann-3", 6, _r(0.1167, 0.4855, 0.5687), "calculate the time taken by the user to enter the group of characters", "Time taken",
                  "Timing wraps the user's typing entry, not the whole program.",
                  U4_FLOW_ACT, ["req-u4-timing"], [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_PROGRAM_ACT],
                  prefix="r to enter the characters • ", suffix=" • calculate the number of c"),
        _ann_full("u4-ann-4", 6, _r(0.1167, 0.5140, 0.4416), "calculate the number of characters entered correctly.", "Accuracy",
                  "Count matching characters in corresponding positions, continuing after a mismatch.",
                  U4_FLOW_ACT, ["req-u4-accuracy"], [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_TEST_ACT, U4_PROGRAM_ACT],
                  prefix="r the group of characters • ", suffix=" • Display: – the user’s ful"),
        _ann_full("u4-ann-5", 6, _r(0.1167, 0.5710, 0.4267, 0.0712),
                  "the user's full name – the time taken to enter the group of characters – the number of characters entered correctly.",
                  "Required outputs", "All three values must be displayed with meaningful labels and units.",
                  U4_FLOW_ACT, ["req-u4-outputs"], [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_PROGRAM_ACT, U4_EVAL_ACT],
                  anchor_quote="the user’s full name", prefix="• Display: – ", suffix=" – the time taken to enter",
                  rects=outputs_lines),
        _ann_full("u4-ann-6", 7, _r(0.0857, 0.1609, 0.2964), f"Minimum number of characters = {min_chars}", "Lower limit",
                  f"Counts below {min_chars} are invalid, including {min_chars - 1}.",
                  U4_TEST_ACT, ["req-u4-limits"], [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_TEST_ACT, U4_PROGRAM_ACT],
                  prefix="aximum number of characters ", suffix=" Maximum number of character"),
        _ann_full("u4-ann-7", 7, _r(0.0857, 0.1894, 0.3098), f"Maximum number of characters = {max_chars}", "Upper limit",
                  f"Counts above {max_chars} are invalid, including {max_chars + 1}.",
                  U4_TEST_ACT, ["req-u4-limits"], [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_TEST_ACT, U4_PROGRAM_ACT],
                  prefix="um number of characters = 5 ", suffix=" "),
        _ann_full("u4-ann-8", 8, _r(0.0857, 0.2220, 0.6998, 0.0309), "Produce a flowchart, using British Computing Society symbols", "Activity 1",
                  "BCS symbols must be accurate throughout; every branch reaches END.",
                  U4_FLOW_ACT, ["req-u4-flowchart-task"], [U4_FLOW_ACT],
                  prefix="tions indicated. Activity 1 ", suffix=", to plan the logic and proc"),
        _ann_full("u4-ann-9", 8, _r(0.0857, 0.4236, 0.6739), "Produce pseudocode that a software developer could use", "Activity 2",
                  "Hierarchy, indentation and precise logical operations are assessed.",
                  U4_PSEUDO_ACT, ["req-u4-pseudocode-task"], [U4_PSEUDO_ACT],
                  prefix="ty 1 = 10 marks) Activity 2 ", suffix=" to create the program. Save"),
        _ann_full("u4-ann-10", 8, _r(0.0857, 0.6086, 0.6481), "Use the document testplan.rtf to plan the testing of your complete program.", "Activity 3",
                  "Columns: test number, purpose, test data, expected result; actual results are added in Activity 4.",
                  U4_TEST_ACT, ["req-u4-testplan-task"], [U4_TEST_ACT],
                  prefix="ty 2 = 10 marks) Activity 3 ", suffix=" You should complete these c"),
        _ann_full("u4-ann-11", 9, _r(0.1167, 0.1727, 0.6867, 0.031), "test your solution throughout the development process", "Activity 4 testing",
                  "Record genuine outcomes and actions; iterative testing earns higher bands.",
                  U4_PROGRAM_ACT, ["req-u4-testing-task"], [U4_PROGRAM_ACT, U4_TEST_ACT, U4_EVAL_ACT],
                  prefix="the scenario requirements • ", suffix=" to ensure that it functions"),
        _ann_full("u4-ann-12", 9, _r(0.0857, 0.5500, 0.2680), "Evaluate your program solution.", "Activity 5",
                  "Cover requirements, quality/performance, coding conventions and development changes.",
                  U4_EVAL_ACT, ["req-u4-evaluation-task"], [U4_EVAL_ACT],
                  prefix="ty 4 = 30 marks) Activity 5 ", suffix=" You should cover: • how wel"),
        _ann_full("u4-ann-13", 6, _r(0.0857, 0.2577, 0.4976, 0.1035),
                  "The user should enter this information: • first name • last name • the number of characters the program should generate.",
                  "Inputs: names and count",
                  "Collect the first name, last name and character count once. Only an invalid count should be asked again.",
                  U4_FLOW_ACT, ["req-u4-inputs"], [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_TEST_ACT, U4_PROGRAM_ACT],
                  anchor_quote="The user should enter this information:", prefix="", suffix=" • first name",
                  rects=inputs_lines),
        _ann_full("u4-ann-14", 6, _r(0.1167, 0.4571, 0.3111), "allow the user to enter the characters", "Typing entry",
                  "The user types the characters here. Start the clock immediately before this input and stop it immediately after.",
                  U4_FLOW_ACT, ["req-u4-timing"], [U4_FLOW_ACT, U4_PSEUDO_ACT, U4_PROGRAM_ACT],
                  prefix="r to enter the characters • ", suffix=" • calculate the time taken"),
        _ann_full("u4-ann-15", 9, _r(0.1167, 0.1443, 0.4526), "write a program that meets the scenario requirements", "Activity 4 program",
                  "The program must implement every scenario requirement, not just the count validation.",
                  U4_PROGRAM_ACT, ["req-u4-program-task"], [U4_PROGRAM_ACT],
                  prefix="You should: • ", suffix=" • test your solution throughout"),
    ]


# ---------------------------------------------------------------------------
# Unit 4 · Flowchart teaching frames
# ---------------------------------------------------------------------------

def u4_flow_steps(min_chars: int, max_chars: int) -> list[dict[str, Any]]:
    bad_low, bad_high = min_chars - 1, max_chars + 1
    # (id, title, goal, new nodes, new edges, active ids, reqs, pause_for, extra)
    plan = [
        ("u4-flow-01", "Start with a START oval", "Start the flowchart with one START oval.",
         ["start"], [], ["start"], ["req-u4-flowchart-task"], None, {}),
        ("u4-flow-02", "Input the first name", "Add an INPUT parallelogram for firstName and connect START to it.",
         ["first"], ["e1"], ["first", "e1"], ["req-u4-inputs"], None, {}),
        ("u4-flow-03", "Input the last name", "Add a second INPUT for lastName and connect it after firstName.",
         ["last"], ["e2"], ["last", "e2"], ["req-u4-inputs"], None, {}),
        ("u4-flow-04", "Input the character count", "Add INPUT numChars so the user chooses how many characters to generate.",
         ["count"], ["e3"], ["count", "e3"], ["req-u4-inputs"], None, {}),
        ("u4-flow-05", "Ask: is numChars a whole number?", "Add a decision that checks the count is a whole number. Yes goes to the range check; No goes to an error output.",
         ["num_dec", "num_err", "range_dec"], ["e4", "e5", "e6"], ["num_dec", "e5", "e6"], ["req-u4-limits"], "prediction",
         {"prediction": ("What should happen if the user types abc?", "No exit → OUTPUT an error → back to INPUT numChars",
                         "Text cannot be compared as a number, so the whole-number check fails before any range comparison.")}),
        ("u4-flow-06", "Send a non-number back to the count", "Connect the whole-number error OUTPUT straight back to INPUT numChars. Keep the names already entered.",
         [], ["e7"], ["num_err", "e7"], ["req-u4-limits"], "retry",
         {"why": "Returning to INPUT numChars keeps the first and last name. Returning to START would ask for them again.",
          "prediction": ("After abc is rejected, which shape runs next?", "INPUT numChars", "The retry arrow goes to the count input, not START.")}),
        ("u4-flow-07", "Check the range 5 to 15", "Ask: is numChars between the limits? Yes goes on to generate; No goes to the range error output.",
         ["range_err", "generate"], ["e8", "e9"], ["range_dec", "e8", "e9"], ["req-u4-limits"], "prediction",
         {"prediction": (f"Ada chose {bad_low}. Which question should the program ask again?",
                         "INPUT numChars — only the count.", f"{bad_low} is a whole number but fails the inclusive {min_chars}–{max_chars} range check.")}),
        ("u4-flow-08", "Send an out-of-range count back", f"Connect the range error OUTPUT back to INPUT numChars. Ada chose {bad_low}: keep her name and ask for the number again.",
         [], ["e10"], ["range_err", "e10"], ["req-u4-limits"], "retry",
         {"prediction": (f"Ada now enters {min_chars}. Which exit does the range decision take?", "Yes — generation continues.",
                         f"{min_chars} is included because the test uses >= and <=.")}),
        ("u4-flow-09", "Generate the target", "Generate exactly numChars random characters and store them in target.",
         [], [], ["generate"], ["req-u4-generate"], None, {"variables": {"numChars": 5, "target": "ABCDE"}}),
        ("u4-flow-10", "Display the target", "OUTPUT the generated target so the user can read it before typing.",
         ["show"], ["e11"], ["show", "e11"], ["req-u4-display"], "output",
         {"outputs": ["ABCDE"], "why": "The user must see the characters before the clock starts."}),
        ("u4-flow-11", "Start the clock after the target", "Read startTime = current time only after the target is on screen.",
         ["start_timer"], ["e12"], ["start_timer", "e12"], ["req-u4-timing"], None, {"variables": {"startTime": 12.0}}),
        ("u4-flow-12", "Let the user type the attempt", "Add INPUT attempt. The clock is running around this input only.",
         ["attempt"], ["e13"], ["attempt", "e13"], ["req-u4-timing"], "input", {"variables": {"attempt": "ABXDY"}}),
        ("u4-flow-13", "Stop the clock and subtract", "Read stopTime after the entry and calculate elapsed = stopTime − startTime.",
         ["stop_timer"], ["e14"], ["stop_timer", "e14"], ["req-u4-timing"], "output",
         {"variables": {"startTime": 12.0, "stopTime": 19.5, "elapsed": 7.5},
          "prediction": ("startTime is 12.0 s and stopTime is 19.5 s. What is elapsed?", "7.5 seconds", "Subtract start from stop."),
          "outputs": ["7.5 seconds"]}),
        ("u4-flow-14", "Initialise the counter and position", "Set correct = 0 and position = 1 before the comparison loop.",
         ["init"], ["e15"], ["init", "e15"], ["req-u4-accuracy"], None, {"variables": {"correct": 0, "position": 1}}),
        ("u4-flow-15", "Test the loop condition", "Ask: is position <= numChars? Yes compares this position; No exits to the outputs.",
         ["loop_dec"], ["e16"], ["loop_dec", "e16"], ["req-u4-accuracy"], "prediction",
         {"variables": {"position": 1, "numChars": 5},
          "prediction": ("position = 1 and numChars = 5. Which exit is taken?", "Yes → compare attempt[1] with target[1].",
                         "Position 1 is within 1–5, so the loop body runs.")}),
        ("u4-flow-16", "Compare the two characters at position", "Add the match decision. Yes adds 1 to correct; No skips straight to position = position + 1.",
         ["match_dec", "inc_correct", "inc_pos"], ["e17", "e19", "e20"], ["match_dec", "e19", "e20"], ["req-u4-accuracy"], "prediction",
         {"variables": {"position": 1, "target": "ABCDE", "attempt": "ABXDY", "correct": 0},
          "prediction": ("Target ABCDE, attempt ABXDY. Position 3 is C vs X. What happens to correct and position?",
                         "correct stays 2; position moves on to 4.", "A mismatch does not stop the loop or reset the score.")}),
        ("u4-flow-17", "Count a matching position", "Position 1 matches: A = A. Add 1 to correct.",
         [], [], ["inc_correct"], ["req-u4-accuracy"], None,
         {"variables": {"position": 1, "target": "A", "attempt": "A", "correct": 1}, "why": "Only a match increases correct."}),
        ("u4-flow-18", "Keep the score on a mismatch", "X differs from C at position 3. Take the No branch to position = position + 1 without increasing correct.",
         [], [], ["match_dec", "e20"], ["req-u4-accuracy"], "prediction",
         {"variables": {"position": 3, "target": "C", "attempt": "X", "correct": 2},
          "prediction": ("Why does position still advance after a mismatch?", "Every position must be checked once; only correct is skipped.",
                         "Otherwise the loop would compare position 3 again forever.")}),
        ("u4-flow-19", "Advance position and return to the loop", "Add 1 to position on both paths, then follow the loop arrow back to position <= numChars.",
         [], ["e21", "e22"], ["inc_pos", "e21", "e22"], ["req-u4-accuracy"], None,
         {"variables": {"position": 4, "correct": 2},
          "why": "The increment happens after both branches so the loop always makes progress."}),
        ("u4-flow-20", "Leave the loop when position passes numChars", "position 6 is greater than numChars 5, so take No to the outputs.",
         ["out"], ["e18"], ["loop_dec", "e18", "out"], ["req-u4-accuracy"], None,
         {"variables": {"position": 6, "numChars": 5, "correct": 3}, "why": "All five positions have been compared exactly once."}),
        ("u4-flow-21", "Display the three required outputs", "OUTPUT the full name, elapsed time in seconds and correct count with clear labels.",
         [], [], ["out"], ["req-u4-outputs"], "output",
         {"outputs": ["Ada Lovelace", "7.5 seconds", "3 of 5"], "variables": {"elapsed": 7.5, "correct": 3, "numChars": 5},
          "why": "The brief requires all three values, not just the correct count."}),
        ("u4-flow-22", "Finish with END", "Connect the outputs to one END oval. Every retry and comparison arrow is already in place.",
         ["end"], ["e23"], ["end", "e23"], ["req-u4-outputs", "req-u4-flowchart-task"], None,
         {"why": "Both retry arrows, the comparison branch, the position increment and the loop return all appear before END."}),
    ]
    nodes: list[str] = []
    edges: list[str] = []
    steps: list[dict[str, Any]] = []
    req_by_id = {r["id"]: r for r in u4_requirements(min_chars, max_chars)}
    for sid, title, goal, add_nodes, add_edges, active, reqs, pause, extra in plan:
        for n in add_nodes:
            if n not in nodes:
                nodes.append(n)
        for e in add_edges:
            if e not in edges:
                edges.append(e)
        frame: dict[str, Any] = {"node_ids": list(nodes), "edge_ids": list(edges), "active_ids": list(active)}
        for key in ("variables", "outputs", "tool_state"):
            if key in extra:
                frame[key] = extra[key]
        x = U4_TYPING_EXTRAS.get(sid, {})
        primary = req_by_id.get(reqs[0], {})
        steps.append(make_step(
            sid, title, goal, page=primary.get("page", 6), quote=primary.get("quote", ""),
            explanation=primary.get("description", "") or x.get("why", ""),
            reqs=reqs, frame=frame, pause_for=pause, why=extra.get("why") or x.get("why", ""),
            prediction=extra.get("prediction"), hints=x.get("hints", []), result=("", "", x.get("check", "")),
            assessment="Activity 1 is assessed on accurate BCS symbols, full coverage, complete links and robust retry paths.",
            transfer="Change the limits to 6–12 and state which two shapes change.",
        ))
    return steps


# ---------------------------------------------------------------------------
# Unit 4 · Pseudocode teaching frames
# ---------------------------------------------------------------------------

def u4_pseudo_steps(min_chars: int, max_chars: int, pseudo: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_id = {line["id"]: i + 1 for i, line in enumerate(pseudo)}
    bad_low = min_chars - 1
    plan = [
        ("u4-pseudo-01", "Start with START and the two names", "Start with START and INPUT the first name and last name once.",
         "p_start", "p_last", ["req-u4-pseudocode-task", "req-u4-inputs"], None, {}, {}),
        ("u4-pseudo-02", "Open REPEAT and input the count inside it", "Put INPUT numChars inside REPEAT so an invalid count can be asked again without re-entering the names.",
         "p_input_count", "p_input_count_2", ["req-u4-limits"], "input", {}, {}),
        ("u4-pseudo-03", "Check the value is a whole number", "Test isWholeNumber(numChars) first; if it fails, OUTPUT a clear message.",
         "p_check_number", "p_error_number", ["req-u4-limits"], "prediction",
         {"variables": {"raw": "abc"}, "prediction": ("The user types abc. What does isWholeNumber return?", "No → OUTPUT \"Enter a whole number\" → loop repeats.",
                                                        "Text cannot be parsed as a whole number, so the range check is never reached.")}, {}),
        ("u4-pseudo-04", "Check the range and repeat", "Otherwise test numChars < 5 OR numChars > 15. An out-of-range value shows the message and the loop asks for the count again.",
         "p_check_range", "p_check_end", ["req-u4-limits"], "retry",
         {"variables": {"raw": "4"}, "prediction": (f"Ada enters {bad_low}. Which line runs next?", "Line 5 INPUT numChars runs again; the names are kept.",
                                                    "UNTIL is still false, so the REPEAT body starts again at the count input.")}, {}),
        ("u4-pseudo-05", "Close the validation loop", "Close REPEAT with UNTIL the count is a whole number and within the inclusive limits.",
         "p_until", "p_until", ["req-u4-limits"], None, {}, {}),
        ("u4-pseudo-06", "Generate and display the target", "Generate exactly numChars characters and OUTPUT the target before timing starts.",
         "p_generate", "p_show_target", ["req-u4-generate", "req-u4-display"], "output",
         {"variables": {"numChars": 5, "target": "ABCDE"}, "outputs": ["ABCDE"]}, {}),
        ("u4-pseudo-07", "Start the clock and read the attempt", "Read startTime with CURRENT_TIME(), then INPUT attempt. Read stopTime immediately after the entry.",
         "p_start_timer", "p_input_attempt", ["req-u4-timing"], "input",
         {"variables": {"startTime": 12.0, "attempt": "ABXDY"}}, {}),
        ("u4-pseudo-08", "Subtract the clock readings", "Read stopTime and set elapsed = stopTime − startTime.",
         "p_stop_timer", "p_elapsed", ["req-u4-timing"], "output",
         {"variables": {"startTime": 12.0, "stopTime": 19.5, "elapsed": 7.5}, "outputs": ["7.5 seconds"],
          "prediction": ("startTime 12.0 s, stopTime 19.5 s. What is elapsed?", "7.5 seconds", "Subtract start from stop.")}, {}),
        ("u4-pseudo-09", "Initialise correct and position", "Before the loop set correct = 0 and position = 1.",
         "p_init", "p_init_pos", ["req-u4-accuracy"], None, {"variables": {"correct": 0, "position": 1}}, {}),
        ("u4-pseudo-10", "Enter the comparison loop", "WHILE position <= numChars DO compares one position per pass.",
         "p_loop", "p_loop", ["req-u4-accuracy"], None, {"variables": {"position": 1, "numChars": 5}}, {}),
        ("u4-pseudo-11", "Count a matching position only", "IF attempt[position] = target[position] THEN add 1 to correct. A mismatch skips the increment.",
         "p_compare", "p_compare_end", ["req-u4-accuracy"], "prediction",
         {"variables": {"position": 3, "target": "C", "attempt": "X", "correct": 2},
          "prediction": ("At position 3, X differs from C. Which line runs next?", "Line 24: SET position = position + 1; correct stays 2.",
                         "The IF body is skipped and both paths meet after ENDIF.")}, {}),
        ("u4-pseudo-12", "Advance position on every pass", "Add 1 to position after ENDIF so it advances on both matches and mismatches.",
         "p_inc_pos", "p_inc_pos", ["req-u4-accuracy"], "prediction",
         {"variables": {"position": 4, "correct": 2},
          "prediction": ("Why is the position increment outside the IF?", "It must run on every pass so the loop always makes progress.",
                         "Inside the IF, a mismatch would leave position unchanged and loop forever.")}, {}),
        ("u4-pseudo-13", "Return to the loop condition and exit", "ENDWHILE returns to WHILE. When position is 6, the condition is No and the loop ends.",
         "p_loop_end", "p_loop_end", ["req-u4-accuracy"], None,
         {"variables": {"position": 6, "numChars": 5, "correct": 3}}, {}),
        ("u4-pseudo-14", "Output the three required values", "OUTPUT the full name, elapsed seconds and correct of numChars with clear labels.",
         "p_output_name", "p_output_correct", ["req-u4-outputs"], "output",
         {"variables": {"elapsed": 7.5, "correct": 3, "numChars": 5}, "outputs": ["Ada Lovelace", "7.5 seconds", "3 of 5"]}, {}),
        ("u4-pseudo-15", "End after the outputs", "Finish with END after all three outputs.",
         "p_end", "p_end", ["req-u4-outputs"], None, {}, {}),
    ]
    steps: list[dict[str, Any]] = []
    req_by_id = {r["id"]: r for r in u4_requirements(min_chars, max_chars)}
    for sid, title, goal, first_id, last_id, reqs, pause, extra, _ in plan:
        a = by_id[first_id]; b = by_id[last_id]
        frame: dict[str, Any] = {"pseudocode_lines": [a, b], "pseudocode_until": b, "active_ids": [f"line-{i}" for i in range(a, b + 1)]}
        for key in ("variables", "outputs", "tool_state"):
            if key in extra:
                frame[key] = extra[key]
        x = U4_TYPING_EXTRAS.get(sid, {})
        primary = req_by_id.get(reqs[0], {})
        steps.append(make_step(
            sid, title, goal, page=primary.get("page", 8), quote=primary.get("quote", ""),
            explanation=primary.get("description", "") or x.get("why", ""),
            reqs=reqs, frame=frame, pause_for=pause, why=extra.get("why") or x.get("why", ""),
            prediction=extra.get("prediction"), hints=x.get("hints", []), result=("", "", x.get("check", "")),
            assessment="Activity 2 is assessed on hierarchy, indentation, precise logical operations and consistent naming.",
            transfer="Rewrite the count validation as a WHILE loop and state what must happen before it.",
        ))
    return steps


# ---------------------------------------------------------------------------
# Unit 4 · Python teaching frames
# ---------------------------------------------------------------------------

def _line_of(lines: list[str], needle: str, start: int = 1) -> int:
    for i in range(max(1, start) - 1, len(lines)):
        if needle in lines[i]:
            return i + 1
    return 1


def _def_range(lines: list[str], def_line: int) -> tuple[int, int]:
    end = len(lines)
    for i in range(def_line, len(lines)):
        if lines[i].startswith("def ") or lines[i].startswith('if __name__'):
            end = i
            break
    while end > def_line and not lines[end - 1].strip():
        end -= 1
    return def_line, end


def u4_python_steps(min_chars: int, max_chars: int, code: str) -> list[dict[str, Any]]:
    lines = code.splitlines()
    total = len(lines)
    def_validate = _line_of(lines, "def validate_name")
    def_count = _line_of(lines, "def read_character_count")
    def_generate = _line_of(lines, "def generate_target")
    def_correct = _line_of(lines, "def count_correct")
    def_main = _line_of(lines, "def main")
    guard = _line_of(lines, 'if __name__ == "__main__":')
    consts = (1, _line_of(lines, "LETTERS =") )
    r_validate = _def_range(lines, def_validate)
    r_count = _def_range(lines, def_count)
    r_generate = _def_range(lines, def_generate)
    r_correct = _def_range(lines, def_correct)
    m_names = (def_main, _line_of(lines, "count = read_character_count()"))
    m_gen = (_line_of(lines, "target = generate_target(count)"), _line_of(lines, "print(target)"))
    m_timing = (_line_of(lines, "start_time = time.perf_counter()"), _line_of(lines, "stop_time = time.perf_counter()"))
    m_elapsed = (_line_of(lines, "elapsed = stop_time - start_time"), _line_of(lines, "correct = count_correct(target, attempt)"))
    m_outputs = (_line_of(lines, "Typing test result"), _line_of(lines, 'print(f"Correct characters'))
    m_guard = (guard, total)
    plan = [
        ("u4-code-01", "Set up imports and inclusive limits", "Start with the imports and the constants MIN_CHARS and MAX_CHARS for the inclusive limits.",
         consts, ["req-u4-program-task"], None, {"variables": {"MIN_CHARS": min_chars, "MAX_CHARS": max_chars}}, {}),
        ("u4-code-02", "Validate each name in a loop", "Ask for a name until it contains letters, spaces, hyphens or apostrophes. Ask again with a clear message if it is blank or has digits.",
         r_validate, ["req-u4-inputs"], None, {}, {}),
        ("u4-code-03", "Validate the count without crashing", "Read the count in a loop: convert with int(), catch ValueError, then check the inclusive range and repeat with a clear message.",
         r_count, ["req-u4-limits"], "retry",
         {"variables": {"MIN_CHARS": min_chars, "MAX_CHARS": max_chars},
          "prediction": ("The user types 5.5. What does int('5.5') do?", "Raises ValueError, so the loop prints the message and asks again.",
                         "5.5 is not a whole number of characters.")}, {}),
        ("u4-code-04", "Generate the random target", "Generate exactly count uppercase letters using random.choice.",
         r_generate, ["req-u4-generate"], None, {}, {}),
        ("u4-code-05", "Compare positions and count matches", "Compare target[position] with attempt[position]. Count only when both positions exist and the characters are equal.",
         r_correct, ["req-u4-accuracy"], "prediction",
         {"prediction": ("Target ABCDE, attempt ABXDY. What does count_correct return?", "3 — positions 1, 2 and 4 match.",
                         "X and Y differ; the loop still checks every position.")}, {}),
        ("u4-code-06", "Read the names and validated count once", "main() reads the first name, last name and validated count once.",
         m_names, ["req-u4-inputs", "req-u4-limits"], "input", {"variables": {"first_name": "Ada", "last_name": "Lovelace", "count": 5}}, {}),
        ("u4-code-07", "Generate and display the target", "Generate the target, tell the user how many characters to type and print the target before starting the clock.",
         m_gen, ["req-u4-generate", "req-u4-display"], "output", {"variables": {"target": "ABCDE"}, "outputs": ["ABCDE"]}, {}),
        ("u4-code-08", "Time only the typing entry", "Read start_time with perf_counter, ask for the attempt with input(), then read stop_time immediately after.",
         m_timing, ["req-u4-timing"], "input", {"variables": {"start_time": 12.0, "attempt": "ABXDY"}}, {}),
        ("u4-code-09", "Calculate elapsed time and correct positions", "Subtract the two clock readings for elapsed, then count matching positions.",
         m_elapsed, ["req-u4-timing", "req-u4-accuracy"], None, {"variables": {"stop_time": 19.5, "elapsed": 7.5, "correct": 3}}, {}),
        ("u4-code-10", "Print the three labelled results", "Print the full name, elapsed time in seconds and correct characters out of count with clear labels.",
         m_outputs, ["req-u4-outputs"], "output", {"outputs": ["Ada Lovelace", "7.5 seconds", "3 of 5"]}, {}),
        ("u4-code-11", "Run main() and test genuinely", "Call main() only when the file is run directly. Run the deterministic tests, then save a real interactive run as testing evidence.",
         m_guard, ["req-u4-program-task", "req-u4-testing-task"], None,
         {"tool_state": {"deterministic_tests": True, "interactive_evidence_required": True}}, {}),
    ]
    steps: list[dict[str, Any]] = []
    req_by_id = {r["id"]: r for r in u4_requirements(min_chars, max_chars)}
    for sid, title, goal, (a, b), reqs, pause, extra, _ in plan:
        frame: dict[str, Any] = {"python_lines": [a, b], "python_until": b, "active_ids": [f"py-{i}" for i in range(a, b + 1)]}
        for key in ("variables", "outputs", "tool_state"):
            if key in extra:
                frame[key] = extra[key]
        x = U4_TYPING_EXTRAS.get(sid, {})
        primary = req_by_id.get(reqs[0], {})
        steps.append(make_step(
            sid, title, goal, page=primary.get("page", 9 if sid == "u4-code-11" else 6),
            quote=primary.get("quote", ""),
            explanation=primary.get("description", "") or x.get("why", ""),
            reqs=reqs, frame=frame, pause_for=pause, why=extra.get("why") or x.get("why", ""),
            prediction=extra.get("prediction"), hints=x.get("hints", []), result=("", "", x.get("check", "")),
            assessment="Activity 4 program (24 marks) and testing (6 marks) are assessed separately.",
            transfer="Change MIN_CHARS and MAX_CHARS to 6 and 12. List the lines and tests that must change.",
        ))
    return steps


# ---------------------------------------------------------------------------
# Unit 4 · Test plan and evaluation frames
# ---------------------------------------------------------------------------

def u4_testplan_steps(min_chars: int, max_chars: int, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    bad_low, bad_high = min_chars - 1, max_chars + 1
    plan = [
        ("u4-test-01", "Plan the count boundaries first", f"Start with the count limits: normal values inside {min_chars}–{max_chars}, boundary values at {min_chars} and {max_chars}, and invalid values {bad_low} and {bad_high}.",
         0, "purpose", ["req-u4-testplan-task", "req-u4-limits"], None,
         {"purpose": ("Which count is the smallest valid value?", f"{min_chars} — the lower endpoint is inclusive.", f"{bad_low} is rejected; {min_chars} is accepted.")}, {}),
        ("u4-test-02", "Add normal and partly incorrect attempts", "Add normal cases: every character correct, some characters incorrect (ABCDE vs ABXDY gives 3 of 5) and extra characters typed.",
         3, "data", ["req-u4-accuracy"], None,
         {"prediction": ("Target ABCDE, attempt ABXDY. What is the specific expected count?", "3 of 5 — positions 1, 2 and 4 match.",
                         "Position 3 C vs X and position 5 E vs Y differ.")}, {}),
        ("u4-test-03", "Add the four boundary tests", f"Add rows for {bad_low} (reject), {min_chars} (accept), {max_chars} (accept) and {bad_high} (reject).",
         7, "data", ["req-u4-limits"], None,
         {"prediction": (f"Which count sits exactly on the upper boundary and must be accepted?", f"{max_chars} — the range uses <= {max_chars}.",
                         f"{bad_high} is one above and must be rejected.")}, {}),
        ("u4-test-04", "Add abnormal type and name tests", "Add abnormal rows for abc, 5.5, a blank first name, digits in a last name and a shorter attempt.",
         12, "data", ["req-u4-limits", "req-u4-inputs"], None, {}, {}),
        ("u4-test-05", "Keep actual results for real runs only", "Leave Actual Result blank until you run the program. Then copy only the observed output, note the cause of any failure and record the retest.",
         12, "actual", ["req-u4-testing-task"], "input",
         {"why": "The worked 7.5 seconds is an illustration, not evidence that the learner ran a test.",
          "prediction": ("Is the illustrative 7.5 seconds real test evidence?", "No — it is labelled illustrative.", "Evidence must come from executing the program.")}, {}),
    ]
    steps: list[dict[str, Any]] = []
    req_by_id = {r["id"]: r for r in u4_requirements(min_chars, max_chars)}
    for sid, title, goal, visible, focus, reqs, pause, extra, _ in plan:
        frame = {"tool_state": {"rows_visible": min(visible, len(rows)), "rows_total": len(rows), "focus": focus,
                                "covered_types": sorted({str(r.get("type") or "") for r in rows[:visible] if r.get("type")})}}
        x = U4_TYPING_EXTRAS.get(sid, {})
        primary = req_by_id.get(reqs[0], {})
        steps.append(make_step(
            sid, title, goal, page=primary.get("page", 8), quote=primary.get("quote", ""),
            explanation=primary.get("description", "") or x.get("why", ""),
            reqs=reqs, frame=frame, pause_for=pause, why=extra.get("why") or x.get("why", ""),
            prediction=extra.get("prediction"), hints=x.get("hints", []), result=("", "", x.get("check", "")),
            assessment="Activity 3 is worth 6 marks; actual results are recorded in Activity 4 testing evidence.",
            transfer="If the limits became 6–12, write the four boundary values.",
        ))
    return steps


def u4_evaluation_steps() -> list[dict[str, Any]]:
    plan = [
        ("u4-eval-01", "Judge each requirement with evidence", "Name a requirement, cite a code line or test result, then judge how well it is met.",
         "requirements", ["req-u4-evaluation-task", "req-u4-outputs"], None,
         {"why": "A feature list is not an evaluation; each judgement needs evidence."}, {}),
        ("u4-eval-02", "Judge quality and performance", "Use technical vocabulary to judge efficiency, robustness and readability: helper functions, one pass over the characters and clear error messages.",
         "quality", ["req-u4-evaluation-task"], None, {}, {}),
        ("u4-eval-03", "Justify coding conventions", "Name the conventions you chose — snake_case names, docstrings, comments and constants — and explain why they help a maintainer.",
         "conventions", ["req-u4-evaluation-task"], None, {}, {}),
        ("u4-eval-04", "Describe a real change and retest", "Record a real bug found during development: the failing test, the cause, the change and the retest that proved it.",
         "changes", ["req-u4-testing-task"], "input",
         {"prediction": ("A boundary test failed because the loop used > instead of >=. What should the evaluation report?",
                         "The failing input, the cause, the corrected condition and the rerun boundary results.",
                         "A fix is only evidenced by rerunning the failing case and a nearby regression case.")}, {}),
        ("u4-eval-05", "State a limitation and a justified improvement", "Identify one genuine limitation, explain its effect on the user and propose an improvement you would make next.",
         "limitations", ["req-u4-evaluation-task"], None,
         {"why": "A strong evaluation acknowledges a real limitation instead of claiming perfection."}, {}),
    ]
    steps: list[dict[str, Any]] = []
    req_by_id = {r["id"]: r for r in u4_requirements(5, 15)}
    for sid, title, goal, section, reqs, pause, extra, _ in plan:
        x = U4_TYPING_EXTRAS.get(sid, {})
        primary = req_by_id.get(reqs[0], {})
        steps.append(make_step(
            sid, title, goal, page=primary.get("page", 9), quote=primary.get("quote", "Evaluate your program solution."),
            explanation=primary.get("description", ""),
            reqs=reqs, frame={"tool_state": {"section": section}}, pause_for=pause,
            why=extra.get("why") or x.get("why", ""), prediction=extra.get("prediction"),
            hints=x.get("hints", []), result=("", "", x.get("check", "")),
            assessment="Activity 5 is worth 12 marks; no official mark is invented by Atlas.",
            transfer="Write one evidence-backed paragraph about a limitation and what you would change next.",
        ))
    return steps


# ---------------------------------------------------------------------------
# Unit 3 · requirements and annotations
# ---------------------------------------------------------------------------


def respace_flow(flow: dict[str, Any], *, main_cx: float = 440, right_cx: float = 880, v_gap: float = 76) -> dict[str, Any]:
    """Give lesson flowcharts generous breathing room and clean orthogonal ports.

    - Nodes are aligned into a main column and a right-hand branch column so
      straight arrows stay straight.
    - Rows are separated by a generous vertical gap (v_gap) instead of the
      cramped default spacing.
    - Edges without explicit sides get minimal-turn sides: straight vertical
      between adjacent rows, straight horizontal across a row, a top-to-side
      L for retries, a left-side lane for loop-backs and a right-side lane for
      loop exits that skip over the loop body.
    """
    nodes = flow.get("nodes") or []
    if not nodes:
        return flow
    col_of: dict[str, str] = {}
    for n in nodes:
        cx = float(n["x"]) + float(n["w"]) / 2
        col = "right" if cx > 650 else "main"
        col_of[n["id"]] = col
        n["x"] = round((right_cx if col == "right" else main_cx) - float(n["w"]) / 2, 1)
    order = sorted(nodes, key=lambda n: float(n["y"]) + float(n["h"]) / 2)
    rows: list[dict[str, Any]] = []
    for n in order:
        cy = float(n["y"]) + float(n["h"]) / 2
        if rows and abs(cy - rows[-1]["cy"]) <= 46:
            rows[-1]["nodes"].append(n)
        else:
            rows.append({"cy": cy, "nodes": [n]})
    row_of: dict[str, int] = {}
    cursor = 28.0
    for ri, row in enumerate(rows):
        row_h = max(float(n["h"]) for n in row["nodes"])
        for n in row["nodes"]:
            n["y"] = round(cursor + (row_h - float(n["h"])) / 2, 1)
            row_of[n["id"]] = ri
        cursor += row_h + v_gap
    flow["viewBox"] = {"w": 1200, "h": round(cursor + 24)}
    by_id = {n["id"]: n for n in nodes}
    for e in flow.get("edges") or []:
        a = by_id.get(e.get("from")); b = by_id.get(e.get("to"))
        if not a or not b:
            continue
        if e.get("fromSide") and e.get("toSide"):
            continue
        ca, cb = col_of[a["id"]], col_of[b["id"]]
        ra, rb = row_of[a["id"]], row_of[b["id"]]
        if ca != cb:
            if ra == rb:
                e["fromSide"] = "right" if cb == "right" else "left"
                e["toSide"] = "left" if cb == "right" else "right"
            elif rb < ra:
                e["fromSide"] = "top"
                e["toSide"] = "right" if cb == "main" else "left"
            else:
                e["fromSide"] = "right" if ca == "main" else "left"
                e["toSide"] = "left" if cb == "right" else "right"
        else:
            if rb == ra + 1:
                e["fromSide"], e["toSide"] = "bottom", "top"
            elif rb > ra:
                e["fromSide"], e["toSide"] = "right", "right"
            else:
                if ca == "main":
                    e["fromSide"], e["toSide"] = "left", "left"
                else:
                    e["fromSide"], e["toSide"] = "right", "bottom"
    return flow

def u3_requirements(facts: dict[str, Any]) -> list[dict[str, Any]]:
    rate = facts["senior_network_rate"]
    budget = float(facts["budget"])
    return [
        {"id": "req-u3-benefits", "title": "Intended benefits including 40% utility saving", "page": 5,
         "quote": "ensure at least 40% saving on utility bills for the council",
         "description": "These are intended benefits, not measured outcomes. The 40% saving is not proven by the paper.",
         "activity_ids": [U3_PID_ACT, U3_EMAIL_ACT], "annotation_ids": ["u3-ann-1"]},
        {"id": "req-u3-requirements", "title": "System requirements for the smart town", "page": 5,
         "quote": "monitor CO2 levels … monitor traffic and parking … monitor energy usage … enhance public and government engagement … monitor waste disposal … enable intelligent street lighting",
         "description": "Six monitoring and engagement functions define the scope.", "activity_ids": [U3_PID_ACT], "annotation_ids": ["u3-ann-2"]},
        {"id": "req-u3-deliverables", "title": "Required deliverables", "page": 6,
         "quote": "sensors and cameras … customised council app … new server … network infrastructure … hardware and software in technological hub",
         "description": "Each deliverable maps to work packages in the schedule.", "activity_ids": [U3_PID_ACT, U3_PLAN_ACT], "annotation_ids": ["u3-ann-3"]},
        {"id": "req-u3-roles", "title": "Sponsor and project manager", "page": 6,
         "quote": "Council Leader Imran Hussain; Project Manager You",
         "description": "Imran Hussain is the sponsor/client; you are the project manager for SmartOneDevices Ltd.", "activity_ids": [U3_PID_ACT, U3_CHECK_ACT, U3_EMAIL_ACT], "annotation_ids": ["u3-ann-4"]},
        {"id": "req-u3-rates", "title": "Hourly staff rates", "page": 7,
         "quote": "Project Manager £35 … Senior Software Engineer £40 … Junior Software Engineer £23 … Senior Network Engineer £35 … Junior Network Engineer £22 … App Developer £35",
         "description": f"Senior Network Engineer is £{rate:g}/hour in this lesson. Multiply hours by rate, never days by rate.", "activity_ids": [U3_PID_ACT, U3_PLAN_ACT, U3_CHECK_ACT, U3_EMAIL_ACT], "annotation_ids": ["u3-ann-5"]},
        {"id": "req-u3-equipment", "title": "Equipment costs", "page": 7,
         "quote": "Solar powered smart cameras … Car chargers … Smart lighting … Smart heating sensors … Cabling … Routers … Smart bins … Server … Desktop computers",
         "description": "Equipment is separate from labour. The £10,000 server line appears once.", "activity_ids": [U3_PID_ACT, U3_PLAN_ACT, U3_EMAIL_ACT], "annotation_ids": ["u3-ann-6"]},
        {"id": "req-u3-function-points", "title": "Function-point effort rates", "page": 8,
         "quote": "The Senior Network Engineer needs five hours per general function point and eight hours per complex function point.",
         "description": "Complex points take 8 hours each for senior roles; general points take 5 hours for senior roles and 7 for junior roles.", "activity_ids": [U3_PLAN_ACT], "annotation_ids": ["u3-ann-7"]},
        {"id": "req-u3-server-effort", "title": "Server installation effort", "page": 9,
         "quote": "installing and configuring server (10 complex function points)",
         "description": "10 complex points × 8 hours = 80 hours = 10 working days for one full-time engineer.", "activity_ids": [U3_PLAN_ACT], "annotation_ids": ["u3-ann-8"]},
        {"id": "req-u3-calendar", "title": "Five-day, eight-hour working calendar", "page": 9,
         "quote": "It has been estimated that the staff would work five days a week, eight hours a day.",
         "description": "Weekends are non-working; 8 hours per working day converts hours to days.", "activity_ids": [U3_PLAN_ACT], "annotation_ids": ["u3-ann-9"]},
        {"id": "req-u3-dates", "title": "Project start and deadline", "page": 9,
         "quote": "project starts on 9 January 2023 … completed by 27 March 2023",
         "description": "Start on 9 January 2023 and check the forecast against the 27 March 2023 deadline.", "activity_ids": [U3_PID_ACT, U3_PLAN_ACT, U3_EMAIL_ACT], "annotation_ids": ["u3-ann-10"]},
        {"id": "req-u3-faults", "title": "Hardware and software fault assumptions", "page": 9,
         "quote": "at least two major faults … six minor faults … software … two major … eight minor … two days … one day … further three days regression testing",
         "description": "Hardware: 2×2 + 6×1 = 10 repair days; 10 faults × 3 = 30 regression days. Software: 2×2 + 8×1 = 12; 10×3 = 30.", "activity_ids": [U3_PID_ACT, U3_PLAN_ACT], "annotation_ids": ["u3-ann-11"]},
        {"id": "req-u3-budget", "title": "Allocated budget", "page": 9,
         "quote": f"The project has an allocated budget of £{budget:,.0f}.",
         "description": f"Budget is £{budget:,.0f}. Report forecast and variance honestly; the baseline forecast may exceed it.", "activity_ids": [U3_PID_ACT, U3_PLAN_ACT, U3_CHECK_ACT, U3_EMAIL_ACT], "annotation_ids": ["u3-ann-12"]},
        {"id": "req-u3-business-case", "title": "Pre-populated business case", "page": 10,
         "quote": "The ‘Business case’ section has already been populated.",
         "description": "Keep the populated business case intact and complete the remaining PID sections.", "activity_ids": [U3_PID_ACT], "annotation_ids": ["u3-ann-13"]},
        {"id": "req-u3-partb-issues", "title": "Part B issues: cabling, absence and security", "page": 16,
         "quote": "Delivery of the cabling was delayed by four days. The Senior Software Engineer became ill … Security issues arose after the network went live … delay of eight days.",
         "description": "Three distinct events affect different work; Kia Hails is the Senior Software Engineer; delays may overlap.", "activity_ids": [U3_CHECK_ACT, U3_EMAIL_ACT], "annotation_ids": ["u3-ann-14"]},
        {"id": "req-u3-email", "title": "Sponsor email coverage", "page": 18,
         "quote": "final cost … success criteria … project lifecycle … lessons learned",
         "description": "Cover all four bullets for Imran Hussain; include successes and issues; do not invent measured benefits.", "activity_ids": [U3_EMAIL_ACT], "annotation_ids": ["u3-ann-15"]},
    ]


def u3_annotations(facts: dict[str, Any]) -> list[dict[str, Any]]:
    rate = facts["senior_network_rate"]
    budget = float(facts["budget"])
    defs = [
        ("u3-ann-1", 5, _r(0.1024, 0.6534, 0.4667, 0.018), "ensure at least 40% saving on utility bills for the council", "40% utility target",
         "This is an intended benefit/target, not evidence that a 40% saving has been achieved. Plan how it will be measured.", U3_PID_ACT,
         ["req-u3-benefits"], [U3_PID_ACT, U3_EMAIL_ACT], "• ", " • ensure safer communities"),
        ("u3-ann-2", 5, _r(0.1024, 0.5133, 0.5014, 0.0974), "monitor CO2 levels … monitor traffic and parking … monitor energy usage … enhance public and government engagement … monitor waste disposal … enable intelligent street lighting",
         "System requirements", "Six monitoring/engagement functions define the system scope.", U3_PID_ACT,
         ["req-u3-requirements"], [U3_PID_ACT], "", ""),
        ("u3-ann-3", 6, _r(0.1024, 0.0855, 0.5281, 0.0809), "sensors and cameras … customised council app … new server … network infrastructure … hardware and software in technological hub",
         "Required deliverables", "Each requirement maps to project deliverables and work packages.", U3_PID_ACT,
         ["req-u3-deliverables"], [U3_PID_ACT, U3_PLAN_ACT], " developed will require: • ", " to monitor the environment "),
        ("u3-ann-4", 6, _r(0.4373, 0.2196, 0.1240, 0.0961), "Council Leader Imran Hussain; Project Manager You",
         "Sponsor and project manager", "Imran Hussain is the sponsor/client; you are the project manager for SmartOneDevices Ltd.", U3_PID_ACT,
         ["req-u3-roles"], [U3_PID_ACT, U3_CHECK_ACT, U3_EMAIL_ACT], "", ""),
        ("u3-ann-5", 7, _r(0.2420, 0.0961, 0.3040, 0.2157), "Project Manager £35 … Senior Software Engineer £40 … Junior Software Engineer £23 … Senior Network Engineer £35 … Junior Network Engineer £22 … App Developer £35",
         "Hourly rates", f"Use the actual table: Senior Network Engineer is £{rate:g}/hour. Multiply by hours, never days.", U3_PLAN_ACT,
         ["req-u3-rates"], [U3_PID_ACT, U3_PLAN_ACT, U3_CHECK_ACT, U3_EMAIL_ACT], "ct. Job title Cost per hour ", " Senior Software Engineer £"),
        ("u3-ann-6", 7, _r(0.2080, 0.3721, 0.4300, 0.3173), "Solar powered smart cameras … Car chargers … Smart lighting … Smart heating sensors … Cabling … Routers … Smart bins … Server … Desktop computers",
         "Equipment costs", "Equipment is separate from labour. The Server line is £10,000 and must appear once.", U3_PLAN_ACT,
         ["req-u3-equipment"], [U3_PID_ACT, U3_PLAN_ACT, U3_EMAIL_ACT], "of the equipment. Item Cost ", " £1119.99 Car chargers £179"),
        ("u3-ann-7", 8, _r(0.0712, 0.4512, 0.6526, 0.0309), "The Senior Network Engineer needs five hours per general function point and eight hours per complex function point.",
         "Function-point rates", "Complex points take 8 hours each; general points take 5 hours for senior roles.", U3_PLAN_ACT,
         ["req-u3-function-points"], [U3_PLAN_ACT], "", ""),
        ("u3-ann-8", 9, _r(0.1024, 0.1188, 0.5201, 0.018), "installing and configuring server (10 complex function points)",
         "Server effort", "10 complex points × 8 hours = 80 hours = 10 working days for one full-time engineer.", U3_PLAN_ACT,
         ["req-u3-server-effort"], [U3_PLAN_ACT], "complex function points) • ", " • installing network infra"),
        ("u3-ann-9", 9, _r(0.0714, 0.2471, 0.6980, 0.018), "It has been estimated that the staff would work five days a week, eight hours a day.",
         "Working calendar", "Weekends are non-working; 8 hours per working day converts hours to days.", U3_PLAN_ACT,
         ["req-u3-calendar"], [U3_PLAN_ACT], " general function points). ", " Imran Hussain has requeste"),
        ("u3-ann-10", 9, _r(0.0714, 0.2755, 0.6941, 0.0309), "project starts on 9 January 2023 … completed by 27 March 2023",
         "Start and deadline", "Plan must start 9 Jan 2023 and be checked against the 27 Mar 2023 deadline.", U3_PLAN_ACT,
         ["req-u3-dates"], [U3_PID_ACT, U3_PLAN_ACT, U3_EMAIL_ACT], "n Hussain has requested the ", " and would like it complete"),
        ("u3-ann-11", 9, _r(0.0714, 0.3207, 0.7156, 0.1899), "at least two major faults … six minor faults … software … two major … eight minor … two days … one day … further three days regression testing",
         "Fault assumptions", "Hardware: 2×2 + 6×1 = 10 repair task-days; 10 faults × 3 = 30 regression task-days. Software: 2×2 + 8×1 = 12; 10×3 = 30.", U3_PLAN_ACT,
         ["req-u3-faults"], [U3_PID_ACT, U3_PLAN_ACT], " during hardware testing: • ", " will be found • at least si"),
        ("u3-ann-12", 9, _r(0.0714, 0.5248, 0.4000, 0.018), f"The project has an allocated budget of £{budget:,.0f}.",
         "Budget limit", f"Budget is £{budget:,.0f}. Report forecast and variance honestly.", U3_PLAN_ACT,
         ["req-u3-budget"], [U3_PID_ACT, U3_PLAN_ACT, U3_CHECK_ACT, U3_EMAIL_ACT], "e days regression testing. ", " "),
        ("u3-ann-13", 10, _r(0.0714, 0.3229, 0.4631, 0.018), "The 'Business case' section has already been populated.",
         "PID business case", "Keep the populated business case intact; complete the remaining PID sections.", U3_PID_ACT,
         ["req-u3-business-case"], [U3_PID_ACT], "", ""),
        ("u3-ann-14", 16, _r(0.0714, 0.2541, 0.7358, 0.1046), "Delivery of the cabling was delayed by four days. The Senior Software Engineer became ill … Security issues arose after the network went live … delay of eight days.",
         "Part B issues", "Three distinct events affecting different work; Kia Hails is the Senior Software Engineer; delays may overlap.", U3_CHECK_ACT,
         ["req-u3-partb-issues"], [U3_CHECK_ACT, U3_EMAIL_ACT], "", ""),
        ("u3-ann-15", 18, _r(0.1024, 0.2945, 0.7161, 0.0974), "final cost … success criteria … project lifecycle … lessons learned",
         "Email requirements", "Cover all four bullets for Imran Hussain; include successes as well as issues and do not invent measured benefits.", U3_EMAIL_ACT,
         ["req-u3-email"], [U3_EMAIL_ACT], "of a written account of: • ", " of the project with justifi"),
    ]
    out = []
    for aid, page, rect, quote, label, expl, act, reqs, acts, prefix, suffix in defs:
        out.append(_ann_full(aid, page, rect, quote, label, expl, act, reqs, acts,
                             anchor_quote=quote.split(" … ")[0] if " … " in quote else quote, prefix=prefix, suffix=suffix))
    return out


# ---------------------------------------------------------------------------
# Unit 3 · progressive schedule steps and requirement frames
# ---------------------------------------------------------------------------

def u3_planning_steps(facts: dict[str, Any], project: dict[str, Any], computed: dict[str, Any], req_map: dict[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    from .gantt_engine import analyse_budget
    server = facts["server_task"]
    summary = computed["summary"]
    tasks = {t["id"]: t for t in computed.get("tasks") or []}
    anchor = facts.get("anchor_task") or {}
    a_tid = anchor.get("task_id", "t3")
    a_name = anchor.get("task_name", "Install and configure server")
    a_rid = anchor.get("resource_id", "r-snw")
    a_rname = anchor.get("resource_name", "Sophia Hurrell")
    a_role = anchor.get("role", "Senior Network Engineer")
    next_tid = anchor.get("next_task_id", "t4")
    next_name = anchor.get("next_task_name", "Install network infrastructure")
    milestone_id = anchor.get("milestone_task_id", "t17")
    equipment_name = anchor.get("equipment_name", "Server")
    t3 = tasks.get(a_tid, {})
    t4 = tasks.get(next_tid, {})
    t17 = tasks.get(milestone_id, {})
    rate = facts["senior_network_rate"]
    budget = float(facts["budget"])
    total = summary["total_cost"]
    variance = summary["variance"]
    over = summary["over_budget"]
    finish = summary["finish_date"]
    deadline = facts["deadline"]
    late = summary["late_working_days"]
    overloaded = summary.get("overloaded_resources") or []
    critical = computed.get("critical_path") or computed.get("critical_task_ids") or []
    points = int(server.get("points") or 10)
    hpp = float(server.get("hours_per_point") or 8)
    hours = float(server.get("hours") or points * hpp)
    work_days = int(server.get("working_days") or round(hours / 8))
    analysis = analyse_budget(project, computed, budget)
    best = (analysis.get("alternatives") or [None])[0]
    steps: list[dict[str, Any]] = []

    def add(sid, title, goal, page, quote, reqs, state, *, pause=None, pred=None, why="", vars_=None):
        ev_page, ev_quote = page, quote
        if req_map:
            first = req_map.get(reqs[0]) if reqs else None
            if first:
                ev_page, ev_quote = first.get("page", page), first.get("quote", quote)
        frame: dict[str, Any] = {"tool_state": state}
        if vars_:
            frame["variables"] = vars_
        steps.append(make_step(
            sid, title, goal, page=ev_page, quote=ev_quote,
            explanation="Work from the brief facts: each change is shown on the schedule, resource sheet or cost plan.",
            reqs=reqs, frame=frame, pause_for=pause, why=why, prediction=pred,
            assessment="Activity 2 is worth 14 marks jointly across the Gantt chart, resource list and cost plan; no official sub-mark split is assumed.",
            transfer="Change the key hourly rate and state what changes in the forecast and what stays the same.",
        ))

    add("u3-gantt-01", "Start from the brief", f"Read the brief: {facts.get('client', 'the client')} needs {facts.get('project', 'the project')} starting {_long_date(facts['start_date'])}, completed by {_long_date(deadline)}, with a £{budget:,.0f} budget and {len(facts.get('deliverables') or [])} deliverables.",
        9, "project starts on 9 January 2023 … completed by 27 March 2023", ["req-u3-dates", "req-u3-budget", "req-u3-deliverables"],
        {"stage": "brief", "budget": budget, "start_date": facts["start_date"], "deadline": deadline, "deliverables": facts.get("deliverables") or []},
        vars_={"budget": budget, "start_date": facts["start_date"], "deadline": deadline})
    add("u3-gantt-02", "Set the working calendar", "Set the calendar to Monday–Friday, eight hours per day. Weekends are shaded and add no labour hours.",
        9, "It has been estimated that the staff would work five days a week, eight hours a day.", ["req-u3-calendar"],
        {"stage": "calendar", "workdays": [0, 1, 2, 3, 4], "hours_per_day": 8}, vars_={"hours_per_day": 8})
    add("u3-gantt-03", "Create the key delivery task", f"Create task {a_tid}: {a_name}. Place it after its predecessor tasks so the sequence starts from the brief.",
        9, "installing and configuring server (10 complex function points)", ["req-u3-server-effort"],
        {"stage": "task", "task_id": a_tid, "task_name": t3.get("name", a_name), "predecessors": [p.get("id") for p in t3.get("predecessors") or []]})
    add("u3-gantt-04", "Turn function points into effort", f"{t3.get('name', a_name)} has {points:g} {server.get('point_type', 'complex')} function points at {hpp:g} hours each: {points:g} × {hpp:g} = {hours:g} hours.",
        9, "installing and configuring server (10 complex function points)", ["req-u3-server-effort", "req-u3-function-points"],
        {"stage": "effort", "task_id": a_tid, "points": points, "hours_per_point": hpp, "work_hours": hours},
        pause="prediction", vars_={"points": points, "hours_per_point": hpp, "work_hours": hours},
        pred=(f"{points:g} function points take {hpp:g} hours each. How many hours is that?", f"{hours:g} hours", f"{points:g} × {hpp:g} = {hours:g}."))
    add("u3-gantt-05", "Assign the named engineer and rate", f"Assign {a_rname} ({a_role}) at £{rate:g} per hour from the rate table.",
        7, "Project Manager £35 … Senior Software Engineer £40 … Junior Software Engineer £23 … Senior Network Engineer £35 … Junior Network Engineer £22 … App Developer £35",
        ["req-u3-rates", "req-u3-server-effort"],
        {"stage": "resource", "task_id": a_tid, "resource_id": a_rid, "resource_name": a_rname, "role": a_role, "rate_per_hour": rate},
        vars_={"rate": rate})
    add("u3-gantt-06", "Convert hours to working days", f"At eight hours per working day, {hours:g} hours takes {work_days} working days for one full-time person: {t3.get('start', '')} to {t3.get('finish', '')}.",
        9, "It has been estimated that the staff would work five days a week, eight hours a day.", ["req-u3-calendar", "req-u3-server-effort"],
        {"stage": "duration", "task_id": a_tid, "work_hours": hours, "hours_per_day": 8, "duration_days": work_days,
         "start": t3.get("start"), "finish": t3.get("finish")},
        pause="prediction", vars_={"duration_days": work_days},
        pred=(f"{hours:g} hours at 8 hours per day for one full-time engineer: how many working days?", f"{work_days} working days", f"{hours:g} ÷ 8 = {work_days:g} working days; weekends are skipped."))
    add("u3-gantt-07", "Calculate labour and keep equipment separate", f"Labour is {hours:g} hours × £{rate:g} = £{server['labour']:,.2f}. Add the £{server['equipment']:,.2f} {equipment_name.lower()} equipment lines once: subtotal £{server['subtotal']:,.2f}, leaving £{server['budget_remaining']:,.2f} of the budget before other work.",
        7, "Solar powered smart cameras … Car chargers … Smart lighting … Smart heating sensors … Cabling … Routers … Smart bins … Server … Desktop computers",
        ["req-u3-rates", "req-u3-equipment", "req-u3-budget"],
        {"stage": "assignment_cost", "task_id": a_tid, "resource_id": a_rid, "work_hours": hours, "rate_per_hour": rate,
         "labour": server["labour"], "equipment": server["equipment"], "subtotal": server["subtotal"], "budget_remaining": server["budget_remaining"]},
        pause="prediction", vars_={"labour": server["labour"], "equipment": server["equipment"], "subtotal": server["subtotal"]},
        pred=(f"{hours:g} hours at £{rate:g} per hour, plus £{server['equipment']:,.0f} for {equipment_name.lower()}: what is the subtotal?", f"£{server['subtotal']:,.2f} — £{server['labour']:,.2f} labour plus £{server['equipment']:,.2f} equipment.", "Hours × rate gives labour; equipment is a separate line added once."))
    add("u3-gantt-08", "Link the next task with a dependency", f"Link {next_name} ({next_tid}) to finish after {a_name} ({a_tid}). Its start moves to {t4.get('start', '')} and finish to {t4.get('finish', '')}.",
        9, "installing and configuring server (10 complex function points)", ["req-u3-function-points", "req-u3-calendar"],
        {"stage": "dependency", "task_id": next_tid, "predecessor_id": a_tid, "type": "FS", "lag": 0,
         "start": t4.get("start"), "finish": t4.get("finish")})
    add("u3-gantt-09", "Build the remaining work packages", "Build every work package from the function-point tables, assign named resources and check for overloads.",
        8, "The Senior Network Engineer needs five hours per general function point and eight hours per complex function point.", ["req-u3-function-points", "req-u3-faults"],
        {"stage": "schedule", "task_count": len(computed.get("tasks") or []), "resource_count": len(computed.get("resources") or []),
         "overloaded_resources": overloaded},
        pause="prediction", vars_={"task_count": len(computed.get("tasks") or [])},
        pred=("Check the resource sheet: is any named resource overallocated?", "Yes — the resource flagged as overloaded is booked on overlapping tasks." if overloaded else "No — every resource stays within eight hours per day.",
              "Overallocated resources show a conflict that must be resolved by sequencing or reassigning work."))
    add("u3-gantt-10", "Add the go-live milestone", f"Training and handover finish before the go-live milestone {milestone_id} on {t17.get('start', finish)}.",
        9, "It has been estimated that the staff would work five days a week, eight hours a day.", ["req-u3-dates", "req-u3-calendar"],
        {"stage": "milestone", "task_id": milestone_id, "milestone": True, "date": t17.get("start", finish)})
    add("u3-gantt-11", "Read the forecast, variance and critical path",
        f"Forecast total is £{total:,.2f} against a £{budget:,.0f} budget (variance £{variance:,.2f}); finish {finish} against the {deadline} deadline ({late} working days late). Highlight the critical path.",
        9, f"The project has an allocated budget of £{budget:,.0f}.", ["req-u3-budget", "req-u3-dates"],
        {"stage": "summary", "forecast": total, "budget": budget, "variance": variance, "over_budget": over,
         "finish_date": finish, "deadline": deadline, "late_working_days": late, "critical_task_ids": critical,
         "overloaded_resources": overloaded},
        pause="prediction", vars_={"forecast": total, "budget": budget, "variance": variance},
        pred=(f"The baseline forecast is £{total:,.2f} against £{budget:,.0f}. Is the plan over or under budget, and by how much?", f"{'Over' if over else 'Under'} budget by £{abs(variance):,.2f}.", "Variance = budget − forecast."))
    add("u3-gantt-12", "Face the budget conflict honestly",
        f"Face the budget conflict: the £{budget:,.0f} budget is {'infeasible' if over else 'met'} — forecast £{total:,.2f}. Review each proposal before accepting.",
        9, f"The project has an allocated budget of £{budget:,.0f}.", ["req-u3-budget", "req-u3-rates"],
        {"stage": "conflict", "forecast": total, "budget": budget, "shortfall": abs(variance) if over else 0, "infeasible_baseline": over,
         "overloaded_resources": overloaded, "requires_explicit_decision": True,
         "alternatives_count": len(analysis.get("alternatives") or []),
         "best_alternative": ({"id": best["id"], "label": best["label"], "cost": best["cost"], "delta_cost": best["delta_cost"], "fits_budget": best["fits_budget"], "shortfall": best["shortfall"], "finish_date": best["finish_date"]} if best else None),
         "feasible_after_best_alternative": analysis.get("feasible_after_best_alternative"), "remaining_shortfall": analysis.get("remaining_shortfall")},
        why=analysis.get("explanation", "") + " Atlas never silently deletes required equipment or scope. Each suggestion shows its forecast, trade-off and finish date for review before acceptance; Undo restores the previous plan.")
    add("u3-gantt-13", "Export and reconcile the three outputs", "Export the Gantt chart, resource list and cost plan as three separate PDFs and check that every total, owner and date agrees.",
        8, "Produce a Gantt chart, resource list and cost plan", ["req-u3-budget", "req-u3-rates", "req-u3-equipment"],
        {"stage": "report", "exports": ["gantt", "resources", "cost"], "reconciled": True})
    return steps


def attach_u3_frames(lesson: dict[str, Any]) -> dict[str, Any]:
    """Attach requirement ids and deterministic frames to the non-schedule Unit 3 steps."""
    mapping = {
        U3_PID_ACT: [
            (["req-u3-benefits", "req-u3-business-case"], {"tool_state": {"section": "business_case"}}),
            (["req-u3-dates", "req-u3-budget", "req-u3-rates", "req-u3-faults", "req-u3-roles"], {"tool_state": {"section": "objectives_constraints_risks"}}),
            (["req-u3-requirements", "req-u3-deliverables", "req-u3-roles"], {"tool_state": {"section": "scope_stakeholders_quality"}}),
        ],
        U3_CHECK_ACT: [
            (["req-u3-partb-issues", "req-u3-roles"], {"tool_state": {"section": "issues_log"}}),
            (["req-u3-partb-issues", "req-u3-budget"], {"tool_state": {"section": "completed_work_quality_lessons"}}),
        ],
        U3_EMAIL_ACT: [
            (["req-u3-budget", "req-u3-rates", "req-u3-equipment"], {"tool_state": {"section": "final_cost"}}),
            (["req-u3-benefits", "req-u3-partb-issues", "req-u3-dates"], {"tool_state": {"section": "success_criteria_lifecycle"}}),
            (["req-u3-partb-issues", "req-u3-benefits"], {"tool_state": {"section": "lessons_recommendations"}}),
        ],
    }
    reqs_by_id = {r["id"]: r for r in lesson.get("requirements") or []}
    for act in lesson.get("activities") or []:
        rows = mapping.get(act["id"])
        if not rows:
            continue
        for step, (req_ids, frame) in zip(act.get("steps") or [], rows):
            step["requirement_ids"] = req_ids
            step["frame"] = frame
            first = reqs_by_id.get(req_ids[0])
            if first and not (step.get("evidence") or {}).get("quote"):
                step["evidence"] = {"page": first["page"], "quote": first["quote"], "explanation": first.get("description", "")}
    return lesson
