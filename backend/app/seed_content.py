"""Curated content for Atlas — Units 3 & 4 only.

Everything here is seeded into SQLite on first run. It is deliberately concise:
short cards, concrete examples, examiner-report evidence.
"""
from __future__ import annotations

NOW_DATE = "2026-12-19"

UNITS = [
    {
        "id": "unit4",
        "code": "31771H",
        "short": "Unit 4",
        "title": "Software Design and Development Project",
        "max_marks": 68,
        "target_distinction": 55,
        "target_merit": 41,
        "target_pass": 27,
        "exam_window": "",
        "sessions_summary": "3 supervised sessions × 2 hours",
        "description": "Flowcharts, pseudocode, test plans, Python quote program, testing evidence and evaluation.",
        "accent": "blue",
        "boundaries": [
            {"series": "Jun 2026", "D": 55, "M": 41, "P": 27, "N": 13},
            {"series": "Jan 2026", "D": 52, "M": 38, "P": 25, "N": 12},
            {"series": "Jun 2025", "D": 55, "M": 42, "P": 29, "N": 16},
        ],
    },
    {
        "id": "unit3",
        "code": "31770H",
        "short": "Unit 3",
        "title": "Planning and Management of Computing Projects",
        "max_marks": 66,
        "target_distinction": 46,
        "target_merit": 33,
        "target_pass": 22,
        "exam_window": "",
        "sessions_summary": "Part A 3 hrs · Part B 2 hrs",
        "description": "PID, SMART objectives, Gantt/resource/cost plans, risks, quality, checkpoint report and sponsor email.",
        "accent": "purple",
        "boundaries": [
            {"series": "Jun 2026", "D": 41, "M": 30, "P": 20, "N": 10},
            {"series": "Jan 2026", "D": 40, "M": 30, "P": 20, "N": 10},
            {"series": "Jun 2024", "D": 46, "M": 33, "P": 21, "N": 10},
        ],
    },
]

EXAM_SESSIONS = [
    {"id": "u4-s1", "unit_id": "unit4", "label": "Unit 4 · Session 1", "part": "Part S", "date": "2027-01-05", "start_time": "13:15", "end_time": "15:15", "room": "P314", "sort": 1},
    {"id": "u4-s2", "unit_id": "unit4", "label": "Unit 4 · Session 2", "part": "Part S", "date": "2027-01-06", "start_time": "09:30", "end_time": "11:30", "room": "P308A", "sort": 2},
    {"id": "u4-s3", "unit_id": "unit4", "label": "Unit 4 · Session 3", "part": "Part S", "date": "2027-01-07", "start_time": "09:30", "end_time": "11:30", "room": "P308A", "sort": 3},
    {"id": "u3-a", "unit_id": "unit3", "label": "Unit 3 · Part A", "part": "Part A", "date": "2027-01-12", "start_time": "13:15", "end_time": "16:15", "room": "P314", "sort": 4},
    {"id": "u3-b", "unit_id": "unit3", "label": "Unit 3 · Part B", "part": "Part B", "date": "2027-01-14", "start_time": "09:30", "end_time": "11:30", "room": "P308A", "sort": 5},
]

U4_COMPONENTS = [
    {"key": "flowchart", "name": "Activity 1 · Flowchart", "mark": 7, "max": 10, "minutes": 45},
    {"key": "pseudocode", "name": "Activity 2 · Pseudocode", "mark": 3, "max": 10, "minutes": 35},
    {"key": "test_plan", "name": "Activity 3 · Test plan", "mark": 0, "max": 6, "minutes": 30},
    {"key": "program", "name": "Activity 4 · Program", "mark": 8, "max": 24, "minutes": 120},
    {"key": "testing", "name": "Activity 4 · Testing evidence", "mark": 2, "max": 6, "minutes": 25},
    {"key": "evaluation", "name": "Activity 5 · Evaluation", "mark": 4, "max": 12, "minutes": 35},
]

DEFAULT_SETTINGS = {
    "user_name": "",
    "daily_minutes": 60,
    "theme": "system",
    "paused_dates": [],
    "setup_complete": False,
    "ai_mode": "offline",
    "last_seed_version": 1,
}

# ---------------------------------------------------------------------------
# LEARN — bite-size cards, each with a quick check
# ---------------------------------------------------------------------------

LESSONS = [
    {
        "id": "u4-flowchart-symbols",
        "unit_id": "unit4",
        "title": "Flowcharts: BCS symbols & structure",
        "subtitle": "The five shapes, arrows and a clean path from Start to End",
        "minutes": 8,
        "priority": True,
        "icon": "Workflow",
        "source": "June 2026 Unit 4 examiner report · mark-scheme band descriptors",
        "practice": {"label": "Build a flowchart", "to": "/practice?tab=flowchart&scenario=solar-quote"},
        "cards": [
            {
                "title": "Five BCS symbols. That's the whole kit.",
                "body": [
                    "**Terminator** (rounded oval): Start and End only.",
                    "**Input / Output** (parallelogram): getting data in, showing data out.",
                    "**Process** (rectangle): a calculation or assignment, like `area ← length × width`.",
                    "**Decision** (diamond): a question with **two** exits — Yes and No.",
                    "**Flow line** (arrow): shows direction. Use a connector circle if a line has to jump.",
                ],
                "callout": "If a shape doesn't fit one of those five jobs, you probably don't need it.",
                "check": {"question": "Which symbol shows a calculation such as area ← length × width?", "options": ["Parallelogram", "Diamond", "Rectangle", "Rounded oval"], "answer": 2, "explain": "Rectangles are processes (calculations/assignments). Parallelograms are input/output; diamonds are decisions."},
            },
            {
                "title": "Every chart needs one clear spine",
                "body": [
                    "Start at the **top**, flow generally **downwards**, finish at **End**.",
                    "Input → validate → process → decision → output → End.",
                    "You can import validation that came before, but follow the scenario — don't invent bands or limits.",
                    "Don't squeeze it all onto one page if that makes the flow hard to follow. Split with connectors.",
                ],
                "callout": "June 2026 examiner report: learners who tried to fit everything on one page made their flowcharts harder to follow.",
                "check": {"question": "What is the best first fix if a flowchart is too cramped to follow?", "options": ["Use smaller text", "Split it into connected sections with connectors", "Remove the End symbol", "Delete the validation"], "answer": 1, "explain": "Clarity earns marks — use connectors and keep the sequence readable."},
            },
            {
                "title": "Decisions: label both exits, always",
                "body": [
                    "A diamond asks a **yes/no question**: `length ≥ 5 AND length ≤ 15?`",
                    "Write **Yes** and **No** on the arrows leaving it. Never leave them bare.",
                    "Both exits must go somewhere useful — no dead ends floating in space.",
                    "Keep the question in the diamond; put the action on the arrow or in the next shape.",
                ],
                "callout": "The June 2026 report flags reversed Yes/No labels and missing labels as common mark-losing errors.",
                "check": {"question": "A decision box has only one arrow leaving it. What's wrong?", "options": ["Nothing", "It needs two labelled exits and both paths must continue", "The diamond must be a rectangle", "It needs another Start"], "answer": 1, "explain": "Every decision has two possible outcomes; both need labelled flow lines and a continuation."},
            },
            {
                "title": "Invalid input must loop back — not quit",
                "body": [
                    "When a validation check fails, show an **error output**, then route back to **ask again**.",
                    "Exiting the program on bad data is a classic Band-1/2 limiter.",
                    "Check the boundaries in the scenario exactly: for length it was **5 to 15 inclusive**, width **3 to 5 inclusive**.",
                    "Add a presence check where the scenario needs it (e.g. name/address can't be empty).",
                ],
                "example": {"title": "Roof width loop", "lines": ["INPUT roofWidth", "Is width ≥ 3 AND width ≤ 5?  —No→  OUTPUT \"Enter 3–5\"  → back to INPUT roofWidth", "                                  —Yes→ continue"]},
                "callout": "An error that sends the user back to the prompt is a correction loop. An error that ends the program is a dead end.",
                "check": {"question": "What should the 'No' branch of a validation decision do?", "options": ["End the program", "Go straight to the output quote", "Output an error and loop back to the input", "Ignore the value"], "answer": 2, "explain": "Robust flowcharts let the user correct mistakes without restarting."},
            },
            {
                "title": "Exam-room checklist (30 seconds)",
                "body": [
                    "Start and End present, and every path can reach End?",
                    "Every decision has two labelled exits?",
                    "Every invalid path loops back to re-enter (no dead ends)?",
                    "All inputs, bands, calculations and outputs from the scenario included?",
                    "Labels use consistent names that match the scenario?",
                ],
                "check": {"question": "Which of these is NOT a flowchart checklist item?", "options": ["Both decision exits labelled", "No dead ends", "Every path reaches End", "Include your Python code in the diamond"], "answer": 3, "explain": "Flowcharts show logic, not language-specific code. Keep it clear and scenario-accurate."},
            },
        ],
    },
    {
        "id": "u4-flowchart-logic",
        "unit_id": "unit4",
        "title": "Flowchart logic: validation, loops & bands",
        "subtitle": "Turn a wordy scenario into decisions that mark-scheme markers love",
        "minutes": 9,
        "priority": True,
        "icon": "GitBranch",
        "source": "Unit 4 mark-scheme bands · June 2026 examiner report",
        "practice": {"label": "Test your logic in the builder", "to": "/practice?tab=flowchart&scenario=solar-quote"},
        "cards": [
            {
                "title": "Translate limits into exact comparisons",
                "body": [
                    "\"Between 5 and 15 metres\" in the scenario means **5 ≤ length ≤ 15** (inclusive).",
                    "Write the whole question in the diamond: `length ≥ 5 AND length ≤ 15?`",
                    "Keep the error message consistent with the limits. The June 2026 report spotted learners asking for 3–15 in the prompt but checking 5–15 in code.",
                    "Decimals count: the value can be `5.5`, so the logic must accept numbers, not just whole numbers.",
                ],
                "check": {"question": "Which condition correctly checks a roof length of 5–15 metres inclusive?", "options": ["length > 5 OR length < 15", "length ≥ 5 AND length ≤ 15", "length > 5 AND length < 15", "length = 5 OR 15"], "answer": 1, "explain": "Inclusive means 5 and 15 are allowed, and both conditions must hold."},
            },
            {
                "title": "Loop vs proceed: draw the return arrow",
                "body": [
                    "**Valid branch** → next input or calculation.",
                    "**Invalid branch** → OUTPUT an error message → arrow back up to the input shape.",
                    "In a flowchart you draw the return line explicitly. In Python, the `while` loop does the same job.",
                    "If there are several inputs, each one gets its own validation loop.",
                ],
                "example": {"title": "Length loop", "lines": ["INPUT roofLength", "valid = roofLength ≥ 5 AND roofLength ≤ 15?", "  No → OUTPUT \"Must be 5–15\" → back to INPUT roofLength", "  Yes → INPUT roofWidth"]},
                "check": {"question": "Where should the 'No' arrow go after printing an error message?", "options": ["To End", "Back to the matching input shape", "To the quote output", "Nowhere"], "answer": 1, "explain": "It must give the user another chance to enter valid data."},
            },
            {
                "title": "Bands: make the arithmetic visible",
                "body": [
                    "A strong flowchart doesn't just say \"work out quote\" — it shows **how**: `area ← length × width`.",
                    "Each band sets the panel count, max output and installation fee; show the band decision then the assignments.",
                    "Then show the price calculation: `(195 × panels) + 1200 + installation fee`.",
                    "Output the customer details, panel count, max power, total and a short cost breakdown.",
                ],
                "example": {"title": "Solar bands", "lines": ["15–21 → 8 panels · 3kW · £2,300 install", "22–29 → 12 panels · 4.5kW · £2,300 install", "30–39 → 16 panels · 6.4kW · £4,200 install", "40+   → 20 panels · 8kW · £4,200 install", "Price = 195 × panels + 1200 + install"]},
                "callout": "June 2026 report: test plans and flowcharts should cover every roof-area band and show the final invoice calculation.",
                "check": {"question": "For a 5 m × 5 m roof (area 25 m²), what is the correct band and price?", "options": ["8 panels, £5,060", "12 panels, £5,840", "16 panels, £8,520", "20 panels, £9,300"], "answer": 1, "explain": "25 m² falls in 22–29: 12 panels, 4.5 kW. Price = 195×12 + 1200 + 2300 = £5,840."},
            },
            {
                "title": "Unexpected paths & no-match",
                "body": [
                    "What if no band matches (e.g. area under 15)? Show an output like \"No matching band\" before End.",
                    "Every diamond branch should end somewhere intentional — either back at an input or at End.",
                    "Use connectors for long return arrows so lines don't cross the whole page.",
                    "Trace one valid and one invalid example through your chart before submitting.",
                ],
                "check": {"question": "An area of 12 m² matches no band. What should the flowchart do?", "options": ["Quote 8 panels anyway", "Output 'No matching band' and reach End", "Loop back to Start forever", "Ignore it"], "answer": 1, "explain": "Handle the unexpected case: say no band matches, then finish cleanly."},
            },
        ],
    },
    {
        "id": "u4-testplans",
        "unit_id": "unit4",
        "title": "Test plans that earn 6/6",
        "subtitle": "Normal, abnormal and extreme data with specific expected results",
        "minutes": 9,
        "priority": True,
        "icon": "ClipboardCheck",
        "source": "June 2026 Unit 4 examiner report · Activity 3 mark grid",
        "practice": {"label": "Build a test plan", "to": "/practice?tab=testplan&scenario=solar-quote-testplan"},
        "cards": [
            {
                "title": "What a Band 3 test plan proves",
                "body": [
                    "A **thorough** plan tests normal, abnormal **and** extreme data.",
                    "Expected results are **specific and accurate** — numbers and messages, not \"works\" or \"error\".",
                    "It confirms a working solution: every input rule, every band and every price calculation.",
                    "The June 2026 examiner report says test plan and testing remain the weakest activities. That's your fastest place to gain marks.",
                ],
                "check": {"question": "Which expected result would earn credit for a valid 5×5 roof?", "options": ["\"Quote appears\"", "\"It works correctly\"", "\"12 panels, 4.5 kW, total £5,840, install fee £2,300\"", "\"No errors\""], "answer": 2, "explain": "Specific, accurate expected values are what separate Band 2 from Band 3."},
            },
            {
                "title": "Normal, abnormal, extreme — know the difference",
                "body": [
                    "**Normal**: everyday valid data. e.g. length 8, width 4 → area 32 → 16 panels.",
                    "**Abnormal**: data that should be rejected. e.g. length 20, width 2, or `abc` for a number.",
                    "**Extreme**: valid data on the edges of the rules. e.g. length 5 or 15, width 3 or 5, area exactly 15 or 40.",
                    "Aim for at least 8 well-chosen tests covering all three types.",
                ],
                "check": {"question": "A roof width of 3 m is best classified as…", "options": ["Abnormal, because it is unusual", "Extreme valid data: the lower boundary (3–5)", "Invalid", "Normal only"], "answer": 1, "explain": "3 m is allowed (3–5 inclusive) and sits on the boundary, so it's an extreme test."},
            },
            {
                "title": "Cover every band and every calculation",
                "body": [
                    "The examiner expects tests for **each roof area band**: 8, 12, 16 and 20 panels.",
                    "Check the prices your tests should produce: £5,060 · £5,840 · £8,520 · £9,300.",
                    "Cover both invalid dimensions: below/above length (5–15) and width (3–5).",
                    "Include a non-numeric entry like `abc` to test data-type handling, and presence checks for name/address if required.",
                ],
                "example": {"title": "Four normal tests that cover every band", "lines": ["5 × 4 = 20 m²  → 8 panels, 3 kW, £5,060", "5 × 5 = 25 m²  → 12 panels, 4.5 kW, £5,840", "8 × 4 = 32 m²  → 16 panels, 6.4 kW, £8,520", "10 × 4 = 40 m² → 20 panels, 8 kW, £9,300"]},
                "check": {"question": "Which four totals must your normal tests show for the four bands?", "options": ["£5,060 / £5,840 / £8,520 / £9,300", "£5,840 four times", "£195 / £1,200 / £2,300 / £4,200", "£3,000 / £4,000 / £5,000 / £6,000"], "answer": 0, "explain": "These totals come from 195×panels + 1200 + installation fee for each band."},
            },
            {
                "title": "Write test data the marker can follow",
                "body": [
                    "**Purpose**: what rule are you testing? e.g. \"Validate roof length below 5\".",
                    "**Test data**: exact inputs you'll type, in order. e.g. name, address, length 4, length 7, width 4.",
                    "**Expected result**: exact output/behaviour. e.g. error message, accepts 7, quote £5,060.",
                    "**Actual result & comments**: add real evidence when testing your program — screenshots are useful, the examiner confirms.",
                ],
                "check": {"question": "Which test-data entry is specific enough for Activity 3?", "options": ["\"some numbers\"", "\"length 5, width 5 plus invalid 4 and 16\"", "\"valid inputs\"", "\"roof stuff\""], "answer": 1, "explain": "Exact values — including the invalid ones you'll try — make the test repeatable."},
            },
            {
                "title": "Activity 4 testing: before → change → after",
                "body": [
                    "A strong testing record shows an **iterative** process: a real error, the change, and the retest.",
                    "Use real output/screenshots as evidence, and say what the result proves.",
                    "Link each test back to the test plan (same data and expected result).",
                    "Explain *why* the fix improves efficiency or robustness — that's the top band.",
                ],
                "check": {"question": "Which comment shows the clearest understanding of a fix?", "options": ["\"Fixed it.\"", "\"Changed width prompt; now invalid 'abc' is caught by ValueError inside the while loop, so the user is re-prompted and the retest passes with 4 → £5,060.\"", "\"The code runs now.\"", "\"There was an error before.\""], "answer": 1, "explain": "It names the error, the change, why the change works, and evidence from the retest."},
            },
        ],
    },
    {
        "id": "u4-pseudocode",
        "unit_id": "unit4",
        "title": "Pseudocode: language-agnostic & precise",
        "subtitle": "Avoid common Band 1 mistakes in Activity 2",
        "minutes": 7,
        "icon": "ListTree",
        "source": "June 2026 Unit 4 examiner report · Activity 2 mark grid",
        "practice": {"label": "Practise Python logic", "to": "/practice?tab=python&scenario=py-bands"},
        "cards": [
            {
                "title": "Pseudocode is a design language — not Python",
                "body": [
                    "A third party should be able to turn your pseudocode into **any** supported language.",
                    "So avoid `f-strings`, `float(input())`, `.append()` and other language-specific syntax.",
                    "Use clear structural keywords: INPUT, OUTPUT, IF…THEN…ELSE…ENDIF, WHILE…ENDWHILE, FOR…ENDFOR.",
                    "Indent consistently to show hierarchy.",
                ],
                "check": {"question": "Which line is best pseudocode?", "options": ["length = float(input(\"Length: \"))", "INPUT roofLength", "roofLength: float = float(input())", "input(\"Length\")"], "answer": 1, "explain": "INPUT roofLength is language-neutral and readable."},
            },
            {
                "title": "Show every calculation — don't skip the maths",
                "body": [
                    "The June 2026 report notes learners left out key processes like how the number of panels is worked out and how the final cost is calculated.",
                    "Write the formula, not just \"calculate price\".",
                    "Use meaningful names consistently: `roofLength`, `roofWidth`, `roofArea`, `panels`, `maxOutput`, `installationFee`, `finalPrice`.",
                    "Include every input, validation, calculation, decision and output from the scenario.",
                ],
                "example": {"title": "Precise enough", "lines": ["roofArea ← roofLength × roofWidth", "finalPrice ← (195 × panels) + 1200 + installationFee", "OUTPUT \"Total: £\", finalPrice"]},
                "check": {"question": "Which pseudocode line is precise enough for the price?", "options": ["price = work it out", "finalPrice ← (195 × panels) + 1200 + installationFee", "print(price)", "Calculate quote"], "answer": 1, "explain": "It shows the exact formula and names every value."},
            },
            {
                "title": "Logical operations: precise, not vague",
                "body": [
                    "Write full conditions with AND / OR / NOT and brackets.",
                    "`length ≥ 5 AND length ≤ 15` is precise; `length between 5 and 15` is acceptable but comparisons are clearer.",
                    "Avoid `if invalid` without saying what invalid means.",
                    "Make sure loops eventually end and every branch does something.",
                ],
                "check": {"question": "Which condition is the most precise for valid width?", "options": ["width is okay", "width ≠ 0", "width ≥ 3 AND width ≤ 5", "width between 3–5 or something"], "answer": 2, "explain": "Explicit comparisons remove ambiguity."},
            },
            {
                "title": "Structure = hierarchy + sequence",
                "body": [
                    "Top-to-bottom order: inputs → validation loops → calculations → band selection → outputs.",
                    "Indent the body of every loop and IF so a reader can see what belongs inside it.",
                    "Use one consistent style for assignment (`←` or `=`), blocks and naming.",
                    "Band 3 needs complete, efficient sequence and correct outcomes — not extra decoration.",
                ],
                "check": {"question": "Why is indentation important in pseudocode?", "options": ["It looks nice", "It shows which steps belong inside loops and IF blocks", "It makes it run faster", "It is only needed in Python"], "answer": 1, "explain": "Consistent hierarchy makes logic readable and proves you understand control flow."},
            },
        ],
    },
    {
        "id": "u4-python",
        "unit_id": "unit4",
        "title": "Python quote program: validated & clean",
        "subtitle": "Loops, ValueError, bands and one correct total",
        "minutes": 9,
        "icon": "Code2",
        "source": "June 2026 Unit 4 examiner report · Activity 4 mark grid",
        "practice": {"label": "Open the Python lab", "to": "/practice?tab=python&scenario=py-bands"},
        "cards": [
            {
                "title": "Validation loop that survives bad typing",
                "body": [
                    "`float(input(...))` crashes on `abc` unless you catch **ValueError**.",
                    "Put the prompt **inside** the loop so the user is asked again.",
                    "Only leave the loop when the value is a number **and** in range.",
                    "Use a `while True` with `break`, or a `valid = False` flag loop.",
                ],
                "example": {"title": "Robust number loop", "lines": ["while True:", "    try:", "        length = float(input(\"Roof length (5–15 m): \"))", "    except ValueError:", "        print(\"Please enter a number.\")", "        continue", "    if 5 <= length <= 15:", "        break", "    print(\"Length must be between 5 and 15.\")"]},
                "callout": "Keep the width prompt inside the loop so it can ask again.",
                "check": {"question": "What happens in the original code when the user types 'abc' for roof width?", "options": ["It asks again", "ValueError stops the program", "It uses 0", "It prints the quote"], "answer": 1, "explain": "float('abc') raises ValueError; without try/except the program crashes."},
            },
            {
                "title": "Choose one band — with if / elif",
                "body": [
                    "The original code used separate `if` statements. For certain values more than one can fire, producing two quotes.",
                    "Use **one if / elif / else chain** so exactly one band is chosen.",
                    "Cover each band from the scenario and include an `else` for no match.",
                    "Watch the limits: 15–21, 22–29, 30–39 and 40+. Don't change them.",
                ],
                "example": {"title": "One band only", "lines": ["if 15 <= area <= 21:", "    panels, max_output, install = 8, 3, 2300", "elif 22 <= area <= 29:", "    panels, max_output, install = 12, 4.5, 2300", "elif 30 <= area <= 39:", "    panels, max_output, install = 16, 6.4, 4200", "elif area >= 40:", "    panels, max_output, install = 20, 8, 4200", "else:", "    panels = None"]},
                "check": {"question": "Why did the original program print two quotes?", "options": ["It used elif", "It used separate if statements that both matched", "The print was too long", "The roof was too big"], "answer": 1, "explain": "Separate ifs all run when their conditions match. Chained elif picks one."},
            },
            {
                "title": "Price it once, then print the breakdown",
                "body": [
                    "`final_price = 195 * panels + 1200 + install_fee`",
                    "Use integer arithmetic for whole-pound prices, or format with `:.0f` if you used floats.",
                    "Print a clear breakdown: customer, address, panels, max output, total, and each cost line.",
                    "Check the installation fee matches the band: £2,300 for 8/12 panels, £4,200 for 16/20.",
                ],
                "check": {"question": "What is the final price for 16 panels?", "options": ["£5,840", "£8,520", "£9,300", "£6,320"], "answer": 1, "explain": "195×16 = 3120; + 1200 + 4200 = £8,520."},
            },
            {
                "title": "Save every quote without overwriting",
                "body": [
                    "Build the quote as one string, use the **same string** for printing and saving — screen and file then always match.",
                    "Open `quotation.txt` in **append** mode (`\"a\"`) and write a separator/newline.",
                    "Use `with open(...) as f:` so the file closes cleanly.",
                    "Test: run twice, check both quotes are in the file.",
                ],
                "example": {"title": "One source of truth", "lines": ["quote = f\"Quote for {name} ... Total: £{final_price}\"", "print(quote)", "with open(\"quotation.txt\", \"a\", encoding=\"utf-8\") as f:", "    f.write(quote + \"\\n\\n\")"]},
                "check": {"question": "Which file mode adds a new quote without deleting earlier ones?", "options": ["\"w\"", "\"r\"", "\"a\"", "\"x\""], "answer": 2, "explain": "Append mode ('a') adds to the end of the file. 'w' overwrites."},
            },
            {
                "title": "Comments and structure: Band 3 craft",
                "body": [
                    "Comment **why** and what each block does: inputs, validation, band rules, price, output/file save.",
                    "Name variables clearly: `roofLength`, `roofWidth`, `roofArea`, `installationFee`.",
                    "Keep constants at the top: `PANEL_PRICE = 195`, `INVERTER_PRICE = 1200`.",
                    "The examiner runs and reads your code. Test it after every change.",
                ],
                "check": {"question": "Which comment is most useful for a maintainer?", "options": ["# loop", "# Validate roof width: 3–5 m inclusive; re-prompt on bad input", "# this is code", "# input"], "answer": 1, "explain": "Informative comments explain purpose and rules, not just restate syntax."},
            },
        ],
    },
    {
        "id": "u4-testing",
        "unit_id": "unit4",
        "title": "Testing evidence: before → change → after",
        "subtitle": "Show how each test led to a change and a retest",
        "minutes": 7,
        "icon": "FlaskConical",
        "source": "June 2026 Unit 4 examiner report · Activity 4 testing mark grid",
        "practice": {"label": "Run the test plan lab", "to": "/practice?tab=testplan&scenario=solar-quote-testplan"},
        "cards": [
            {
                "title": "Show a real iteration",
                "body": [
                    "Pick real failures from testing: duplicate quote, invalid width crash, missing save-file, wrong band.",
                    "For each: state the **test**, the **before** failure (with output), the **change**, and the **after** pass.",
                    "Show actual output/screenshots — the examiner says this is very useful evidence.",
                    "Explain *why* the change worked, not just what you typed.",
                ],
                "check": {"question": "Which sequence earns the most credit for testing?", "options": ["\"I tested it and it worked.\"", "Before fail → the change made → after pass, with real output", "A list of every line of code", "Saying there were no errors"], "answer": 1, "explain": "The mark grid rewards an iterative process with identification, resolution and understanding."},
            },
            {
                "title": "Cover the errors examiners see every series",
                "body": [
                    "Bad data types: `abc` for width/length → should re-prompt, not crash.",
                    "Out-of-range values: length 4/16, width 2/6 → re-prompt.",
                    "Duplicate quotes from separate `if`s → one band only.",
                    "Save file missing or overwritten → `quotation.txt` appends and matches the screen.",
                ],
                "check": {"question": "A test with width 'abc' crashes the program. What should the fix achieve?", "options": ["Ignore the error", "Catch ValueError, show a message and re-prompt without restarting", "Exit the program", "Accept 'abc' as 0"], "answer": 1, "explain": "Robust validation handles the error and lets the user continue."},
            },
            {
                "title": "Test plan ↔ testing evidence",
                "body": [
                    "Your test plan promises specific expected results; your testing evidence shows whether they happened.",
                    "Use the same test data and expected totals in both, so a marker can trace the link.",
                    "Don't hide failed tests — a fixed failure is exactly what 'iterative' means.",
                    "Include a mix of normal, abnormal and extreme cases.",
                ],
                "check": {"question": "What should link your test plan and your testing evidence?", "options": ["Nothing, they are separate", "The same test data and expected results", "Only the final screenshot", "Only the code comments"], "answer": 1, "explain": "Traceability between planned tests and actual testing shows a systematic process."},
            },
            {
                "title": "Explain the improvement",
                "body": [
                    "Top-band comments show clear understanding of the error, the fix and the effect.",
                    "Mention efficiency/robustness: \"moving the prompt inside the loop lets the program recover from any invalid entry instead of terminating\".",
                    "Finish with the retest evidence: what output proves it now passes?",
                    "Keep each entry focused — a short, precise paragraph beats a wall of text.",
                ],
                "check": {"question": "Which sentence best explains why a fix improved the program?", "options": ["\"I changed the code and it worked better.\"", "\"Catching ValueError inside the prompt loop prevents a crash on non-numeric input, so every invalid entry is re-asked.\"", "\"The code is longer now.\"", "\"I fixed the error.\""], "answer": 1, "explain": "It links the change to robustness and explains the mechanism."},
            },
        ],
    },
    {
        "id": "u4-evaluation",
        "unit_id": "unit4",
        "title": "Evaluation: justify, don't narrate",
        "subtitle": "Support a Band 3 evaluation with evidence",
        "minutes": 7,
        "icon": "Scale",
        "source": "June 2026 Unit 4 examiner report · Activity 5 mark grid",
        "practice": {"label": "Try a Unit 3 style judgement", "to": "/learn/u3-email"},
        "cards": [
            {
                "title": "Evaluate the code, process & requirements",
                "body": [
                    "Activity 5 is about the **final program**: its quality, how you developed it, and how far it meets the scenario.",
                    "The June 2026 report says describing the flowchart, pseudocode and testing does **not** gain credit here.",
                    "Don't write a step-by-step diary of everything you did — that's Band 1.",
                    "Make judgements and back them with evidence from your code.",
                ],
                "check": {"question": "Which topic belongs in the Activity 5 evaluation?", "options": ["A step-by-step account of drawing the flowchart", "A judgement on how well the validation handles bad input, with evidence", "A description of the pseudocode lines", "Your test plan table"], "answer": 1, "explain": "Focus on the final code, the development process and requirement coverage — with supported judgements."},
            },
            {
                "title": "Justify changes and coding conventions",
                "body": [
                    "**Changes**: why did you switch to `elif`, move prompts into loops, or store the quote once for screen+file?",
                    "**Conventions**: why clear variable names, constants, comments and consistent indentation?",
                    "Tie each choice to a benefit: fewer errors, easier maintenance, accurate quotes, robust input.",
                    "Use accurate technical vocabulary: validation, iteration, selection, exception handling, maintainability.",
                ],
                "check": {"question": "Which sentence is a justified judgement about a coding convention?", "options": ["\"I used variable names.\"", "\"Using descriptive names like roofArea and installationFee makes the pricing logic easier for another programmer to maintain and check.\"", "\"Comments are good.\"", "\"I indented the code.\""], "answer": 1, "explain": "It names the convention, gives a reason and links it to a concrete benefit."},
            },
            {
                "title": "Link to the scenario, not generic praise",
                "body": [
                    "\"The program meets most requirements\" is weak unless you say **which** and **how**.",
                    "Example: \"The quote includes customer details, panel count, max output and itemised costs, so a customer can see why the price is what it is.\"",
                    "If something doesn't meet a requirement, say so and say how you'd improve it.",
                    "Acknowledge limits: e.g. decimals between bands, missing presence checks.",
                ],
                "check": {"question": "Which judgement is specific and supported?", "options": ["\"The program is very good.\"", "\"The quote meets the scenario because it outputs the customer's details, 12 panels, 4.5 kW and a £5,840 itemised total for a 25 m² roof.\"", "\"It works perfectly for everything.\"", "\"The code is nice.\""], "answer": 1, "explain": "It names the requirements and provides concrete evidence from the scenario."},
            },
            {
                "title": "Band 3 evaluation skeleton (short!)",
                "body": [
                    "**1. Requirements met** — 2–3 sentences with specific program evidence.",
                    "**2. Quality & robustness** — validation, error handling, single-band logic, file saving; judge strengths and limits.",
                    "**3. Development process** — the key changes (e.g. duplicate quote → `elif`; prompts into loops; ValueError) and why they improved the program.",
                    "**4. Coding conventions** — naming, constants, comments, indentation, maintainability.",
                    "**5. Overall judgement + improvement** — would it work for a customer? What would you change next?",
                ],
                "check": {"question": "Which structure best fits a top-band evaluation?", "options": ["Chronological diary from start to finish", "Requirements → quality → process → conventions → overall judgement, all supported", "Only strengths", "Copied requirements list"], "answer": 1, "explain": "It makes supported judgements about the code, process, conventions and scenario coverage."},
            },
        ],
    },
    # ----------------------------- UNIT 3 -----------------------------
    {
        "id": "u3-mission",
        "unit_id": "unit3",
        "title": "Unit 3 decoded: what Parts A & B demand",
        "subtitle": "66 marks, two supervised sessions, one scenario",
        "minutes": 7,
        "priority": True,
        "icon": "Compass",
        "source": "31770H specification · June 2022 & January 2022 examiner reports",
        "practice": {"label": "Try a Unit 3 task", "to": "/practice?tab=unit3&task=u3-pid"},
        "cards": [
            {
                "title": "The shape of the assessment",
                "body": [
                    "**Part A (3 hours, 36 marks):** Activity 1 — Project Initiation Document (22 marks); Activity 2 — Gantt chart, resource list and cost plan (14 marks).",
                    "**Part B (2 hours, 30 marks):** Activity 3 — Project Checkpoint Report; Activity 4 — email to the project sponsor (22 marks).",
                    "The structure is the same every series; only the scenario changes. Learn the routine, then apply the scenario details.",
                    "Both parts use the same scenario — Part B refers back to your Part A documents.",
                ],
                "check": {"question": "How many marks is Part A of Unit 3?", "options": ["22", "30", "36", "66"], "answer": 2, "explain": "Part A is 36 marks (PID 22 + planning docs 14); Part B is 30 marks; total 66."},
            },
            {
                "title": "Markers reward scenario detail, not generic templates",
                "body": [
                    "Every section must use names, dates, constraints, budgets and issues **from the brief**.",
                    "Examiners repeatedly flag generic deliverables, generic risks and objectives copied without context.",
                    "Use the templates — then fill them with the scenario's specifics and justify choices.",
                    "Use the words from the scenario for stakeholders, systems, milestones and objectives.",
                ],
                "check": {"question": "What is the most common reason Unit 3 answers lose marks?", "options": ["Too much scenario detail", "Generic answers that could fit any project", "Using the template", "Writing too concisely"], "answer": 1, "explain": "Examiners want answers rooted in the given scenario, not generic project-management boilerplate."},
            },
            {
                "title": "Time plan for the hall",
                "body": [
                    "Part A (3 hrs): ~15 min read + plan; ~85 min PID; ~45 min Gantt/resources; ~25 min cost check; ~10 min proofread.",
                    "Part B (2 hrs): ~10 min read scenario/update; ~45 min checkpoint report; ~50 min sponsor email; ~15 min check totals, names and dates.",
                    "Spend the reading time highlighting: dates, budget, staffing issues, deliverables, success criteria, constraints.",
                    "Keep a running glossary of names/roles so the email and report stay consistent.",
                ],
                "check": {"question": "In Part A, roughly how long should you spend reading and planning before writing?", "options": ["No time — start typing", "About 15 minutes", "One hour", "90 minutes"], "answer": 1, "explain": "A short structured read/highlight (about 15 minutes) pays back across all activities."},
            },
            {
                "title": "Resources to master before exam week",
                "body": [
                    "PID structure + SMART objectives + risk matrix + communication plan.",
                    "Gantt chart that shows tasks, dates, durations, dependencies, milestones **and resources**.",
                    "Cost plan that adds up staff hours, hardware, software and contingency.",
                    "Checkpoint report: progress, issues log, quality, lifecycle review, lessons learned.",
                    "Sponsor email: professional, evidence-based evaluation against success criteria.",
                ],
                "check": {"question": "Which item is NOT part of Part A?", "options": ["PID", "Gantt chart", "Project Checkpoint Report", "Cost plan"], "answer": 2, "explain": "The checkpoint report is Activity 3 in Part B."},
            },
        ],
    },
    {
        "id": "u3-pid",
        "unit_id": "unit3",
        "title": "PID: mirror the scenario, not a template",
        "subtitle": "Objectives, deliverables, constraints, risks and communication",
        "minutes": 10,
        "priority": True,
        "icon": "FileText",
        "source": "31770H examiner reports (2022) · PID mark scheme",
        "practice": {"label": "Build a PID", "to": "/practice?tab=unit3&task=u3-pid"},
        "cards": [
            {
                "title": "Transfer the scenario facts",
                "body": [
                    "The PID shows the project is worth doing and defines what success looks like.",
                    "Populate **business case, objectives, scope, deliverables, constraints/assumptions, stakeholders** from the brief.",
                    "For constraints and assumptions, add a **justification** column — links to the scenario earn marks.",
                    "Say what is **out of scope** too; it shows you understood boundaries.",
                ],
                "check": {"question": "Which deliverable entry is strongest?", "options": ["\"A working system\"", "\"A tested online booking module with a staff user guide by 12 March, per the scenario's requirements\"", "\"Software and documents\"", "\"The project outputs\""], "answer": 1, "explain": "It is specific, measurable, dated and tied to the scenario."},
            },
            {
                "title": "SMART objectives — the #1 weak spot",
                "body": [
                    "**S**pecific, **M**easurable, **A**chievable, **R**elevant, **T**ime-bound.",
                    "Write 4–6 objectives, ideally mapped to lifecycle stages: analysis, design, implementation, testing, evaluation/review.",
                    "Include a measurable target and a date or duration from the scenario.",
                    "Example: \"Design the new booking database schema and obtain sponsor sign-off by 20 February.\"",
                ],
                "example": {"title": "Weak vs SMART", "lines": ["Weak: \"Plan the project properly.\"", "SMART: \"Train 25 call-centre staff on the new order system in four 2-hour sessions by 14 March, with 90% attendance.\""]},
                "callout": "Examiners say learners still don't understand SMART objectives — they are a recurring source of lost marks.",
                "check": {"question": "Which objective is SMART?", "options": ["\"Improve the system.\"", "\"Test the new checkout module against all 20 test cases and fix critical defects by 5 March.\"", "\"Make users happy.\"", "\"Complete the project soon.\""], "answer": 1, "explain": "It is specific, measurable (20 test cases / critical defects), time-bound (5 March) and relevant."},
            },
            {
                "title": "Risks: specific + real matrix + contingency",
                "body": [
                    "Identify at least 2–3 risks that belong to **this** scenario (staff absence, supplier delay, data migration failure).",
                    "Use a standard likelihood × impact matrix (3-point scale is fine) and place each risk.",
                    "Every risk needs a practical contingency — what you'll actually do if it happens.",
                    "Avoid generic risks that could apply to any project without linking them to the scenario.",
                ],
                "check": {"question": "Which risk entry would score best?", "options": ["\"Covid could happen\" — high risk", "\"Senior developer absent for 2 days during data migration: likelihood medium, impact high → cross-train backup developer and shift migration to 18–19 Feb.\"", "\"Something might go wrong\"", "\"The project could be late\" without action"], "answer": 1, "explain": "It is specific to the scenario, rated on a proper matrix and has a concrete contingency."},
            },
            {
                "title": "Communication plan & stakeholders",
                "body": [
                    "List stakeholders with role and interest: sponsor, project team, end users, IT support, suppliers.",
                    "For each, state **what** you communicate, **how** (email, meeting, call, report — mix the types), **how often**, and **why**.",
                    "Match frequency to need: sponsor wants milestone summaries; the team needs daily stand-ups.",
                    "Keep the organisation chart/structure consistent with names in the brief.",
                ],
                "check": {"question": "A good communication-plan row includes…", "options": ["Just a name and email", "Audience, purpose, method, frequency and owner", "Only meetings", "Only frequency"], "answer": 1, "explain": "Examiners look for audience + type + frequency + purpose, with a sensible mix of methods."},
            },
        ],
    },
    {
        "id": "u3-plans",
        "unit_id": "unit3",
        "title": "Gantt, resources & cost plans",
        "subtitle": "A sequence the examiner can believe — with people and prices",
        "minutes": 10,
        "priority": True,
        "icon": "GanttChartSquare",
        "source": "31770H examiner reports (2022) · Activity 2 mark scheme",
        "practice": {"label": "Build a project plan", "to": "/practice?tab=unit3&task=u3-plans"},
        "cards": [
            {
                "title": "Gantt charts must tell a logical story",
                "body": [
                    "Show tasks with start dates, end dates and durations; bars should match the dates.",
                    "Follow the **project lifecycle**: analysis → design → development → testing → installation/implementation → review.",
                    "Show dependencies/overlaps and mark key **milestones** (e.g. sponsor sign-off, go-live).",
                    "Testing must happen **before** installation/implementation. Don't have tasks starting before their inputs exist.",
                ],
                "callout": "Examiners: a Gantt chart with no resources allocated is incomplete, and inconsistent timings lose marks.",
                "check": {"question": "Which ordering is logically correct?", "options": ["Install system → test system → design system", "Design → build → test → install → review", "Test → design → build", "Review → build → design"], "answer": 1, "explain": "Follow the lifecycle: design and build happen before testing, and installation follows successful testing."},
            },
            {
                "title": "Allocate resources to every task",
                "body": [
                    "The Gantt chart should show **who/what** does each task, not just bars.",
                    "Use roles/names from the scenario (developer, tester, DBA, trainer, project manager).",
                    "Include hardware, software, rooms, licences and training materials in the resource list.",
                    "Check availability: don't schedule the DBA on days the scenario says they are absent.",
                ],
                "check": {"question": "Which weakness limits marks most in a Gantt chart?", "options": ["Colourful bars", "No resources allocated to tasks", "Too many milestones", "Listing dates"], "answer": 1, "explain": "Task allocation to resources is essential to show who does what, and when."},
            },
            {
                "title": "Cost plans: include everything, then total it",
                "body": [
                    "Staff costs = hours × hourly/day rate for every person and task.",
                    "Add hardware, software/licences, training, contingency and any scenario-specific costs.",
                    "Show subtotals and a **final estimated total**; make sure the arithmetic adds up.",
                    "Compare the total with the scenario budget and flag any variance or omission.",
                ],
                "example": {"title": "A cost table an examiner can check", "lines": ["Item | Calculation | Cost", "Developer (60 hrs × £35) | 60 × 35 | £2,100", "Test devices (5 × £120) | 5 × 120 | £600", "Training materials | 25 × £8 | £200", "Total | | £2,900"]},
                "check": {"question": "Which item is most often forgotten in cost plans?", "options": ["Project title", "Staff hours and hardware/software costs, leading to a final total", "The colour scheme", "The Gantt chart title"], "answer": 1, "explain": "Examiners want all labour and material costs, with an estimated total."},
            },
            {
                "title": "Make Part A and Part B agree",
                "body": [
                    "The dates and tasks in your Gantt chart are the baseline for the checkpoint report in Part B.",
                    "Keep milestone names consistent between PID, Gantt, cost plan and checkpoint report.",
                    "If the Part B scenario introduces delays or staffing issues, compare against your Part A plan.",
                    "Save your Part A files in the required naming format so you can refer to them in Part B.",
                ],
                "check": {"question": "Why should milestone names stay consistent across your documents?", "options": ["It looks tidy", "It lets you evaluate progress against the plan and shows coherent project control", "It saves typing", "It replaces testing"], "answer": 1, "explain": "Examiners reward logical links between planning (Part A) and monitoring/evaluation (Part B)."},
            },
        ],
    },
    {
        "id": "u3-risk-quality",
        "unit_id": "unit3",
        "title": "Risk, quality & communication",
        "subtitle": "The concepts examiners say learners leave out",
        "minutes": 8,
        "icon": "ShieldCheck",
        "source": "31770H specification · examiner reports (2022)",
        "practice": {"label": "Practise examiner traps", "to": "/practice?tab=traps&unit=unit3"},
        "cards": [
            {
                "title": "Quality management is more than testing",
                "body": [
                    "Quality management sets the **policies and procedures** that make deliverables and processes meet the standard.",
                    "Define **who is responsible** for quality checks at each stage, and what evidence they need.",
                    "Include acceptance criteria / success criteria and how you'll review them.",
                    "Examiners note quality management is often left out or too vague to apply.",
                ],
                "check": {"question": "Which answer best describes quality management?", "options": ["Only fixing bugs at the end", "Policies, procedures and responsibilities that ensure deliverables and processes meet agreed standards", "Testing the code once", "The project budget"], "answer": 1, "explain": "Quality management covers standards, responsibilities, checks and review across the project — not just testing."},
            },
            {
                "title": "Risk control: avoid, reduce, transfer, accept",
                "body": [
                    "After rating risks, choose a response: **avoid** (change the plan), **reduce** (mitigate), **transfer** (e.g. supplier warranty/insurance), or **accept** (with contingency).",
                    "Name an **owner** and a trigger/review point for each major risk.",
                    "Link responses to the scenario: e.g. cross-train a backup for a single-point-of-failure developer.",
                    "Update risks as the project changes — Part B may add new issues.",
                ],
                "check": {"question": "Cross-training a second developer so a key person's absence doesn't stop the project is which response?", "options": ["Avoid", "Reduce/mitigate", "Transfer", "Ignore"], "answer": 1, "explain": "It reduces the likelihood or impact of the risk."},
            },
            {
                "title": "Communication & stakeholder engagement",
                "body": [
                    "Stakeholders have different needs: sponsor wants milestones and budget; users need training and notice; team needs tasks.",
                    "Choose the right channel: face-to-face for sensitive/decision talks, email for records, calls for quick issues, reports for governance.",
                    "Set frequency and purpose; show feedback loops (how you'll capture and act on concerns).",
                    "In Part B, the email to the sponsor is itself evidence of stakeholder communication.",
                ],
                "check": {"question": "What is weak about a communication plan that only lists weekly emails?", "options": ["Nothing", "It lacks a mix of methods matched to audience and purpose", "It has too many stakeholders", "Email is never allowed"], "answer": 1, "explain": "Examiners look for an appropriate mix of types, audiences, frequencies and purposes."},
            },
            {
                "title": "Change control & project constraints",
                "body": [
                    "A scope change needs an impact check on time, cost and quality before approval.",
                    "Use a simple change log: request, reason, impact, decision, approver, date.",
                    "Constraints (budget, deadline, staff availability, compliance) shape every plan; assumptions must be stated and justified.",
                    "Mentioning change control in Part B shows you understand how projects stay controlled.",
                ],
                "check": {"question": "A sponsor asks for an extra feature mid-project. What should happen first?", "options": ["Build it immediately", "Assess the impact on time, cost and quality, then approve/reject through change control", "Ignore the sponsor", "Remove testing"], "answer": 1, "explain": "Change control evaluates impact before the plan changes."},
            },
        ],
    },
    {
        "id": "u3-checkpoint",
        "unit_id": "unit3",
        "title": "Checkpoint report: progress, issues, lessons",
        "subtitle": "Report what happened against the plan — not a second evaluation",
        "minutes": 8,
        "icon": "ClipboardList",
        "source": "31770H examiner reports (2022) · Activity 3 guidance",
        "practice": {"label": "Write a checkpoint report", "to": "/practice?tab=unit3&task=u3-checkpoint"},
        "cards": [
            {
                "title": "Use the part B brief — exactly",
                "body": [
                    "The issues log must contain the issues **raised in the Part B brief**, not invented ones.",
                    "For each issue: description, impact, action taken, owner, date, status.",
                    "Examiners saw learners add many irrelevant issues and lose marks; inaccurate logs score poorly.",
                    "Compare actual progress with the Part A baseline (milestones/dates).",
                ],
                "check": {"question": "Which issues belong in your checkpoint issues log?", "options": ["Every risk you can imagine", "The specific issues raised in the Part B scenario update", "Only technical bugs", "None — issues are not assessed"], "answer": 1, "explain": "Use the real issues from the Part B brief, with impact, action, owner and date."},
            },
            {
                "title": "Summarise progress with evidence",
                "body": [
                    "State what is complete, in progress and delayed against milestones.",
                    "Use numbers/dates from the scenario: days lost, budget used, deliverables signed off.",
                    "Say what work remains and any revised dates.",
                    "Keep it factual and concise — the report is for project control.",
                ],
                "check": {"question": "Which progress line is strongest?", "options": ["\"Most stuff is done.\"", "\"Analysis and design signed off by 14 Feb; data migration delayed 2 days by senior developer absence; testing starts 2 Mar, one day late.\"", "\"The project is going well.\"", "\"We did some tasks.\""], "answer": 1, "explain": "It uses milestones, dates and the actual scenario disruption."},
            },
            {
                "title": "Lessons learned ≠ evaluation",
                "body": [
                    "A lesson learned explains what went wrong/well, **why**, and what you'll do differently on the next project.",
                    "Make it transferable: a process change another team could reuse.",
                    "Examiners saw learners turn this into an evaluation or stay too vague.",
                    "Write 2–4 specific, future-focused lessons tied to the scenario issues.",
                ],
                "example": {"title": "Weak vs strong", "lines": ["Weak: \"We learned to communicate better.\"", "Strong: \"The DBA's unavailability delayed migration because only one person had database rights. Next time, assign a second DBA and document handover before the build phase starts.\""]},
                "check": {"question": "Which sentence is a proper lesson learned?", "options": ["\"The project was successful overall.\"", "\"Testing was delayed by two days.\"", "\"Because only one developer knew the payment module, absence caused delay; future projects should pair-programme it and keep a runbook.\"", "\"The team worked hard.\""], "answer": 2, "explain": "It identifies cause, impact and a transferable future change."},
            },
            {
                "title": "Review quality & the lifecycle",
                "body": [
                    "Say whether quality criteria were met, with evidence: testing results, sign-offs, defect counts.",
                    "Review the phases: what went well/poorly in analysis, design, build, testing?",
                    "Tie back to objectives and success criteria from the PID.",
                    "Be balanced — supported weaknesses alongside strengths read as genuine evaluation.",
                ],
                "check": {"question": "What should a quality review include?", "options": ["Only 'quality was good'", "Evidence of whether quality criteria/standards were met, with responsibilities and outcomes", "A list of risks", "Only the budget"], "answer": 1, "explain": "Quality review compares outcomes with agreed standards and objectives, backed by evidence."},
            },
        ],
    },
    {
        "id": "u3-email",
        "unit_id": "unit3",
        "title": "Sponsor email & exam timing",
        "subtitle": "Evaluate outcomes, not just retell the story",
        "minutes": 8,
        "icon": "Mail",
        "source": "31770H examiner reports (2022) · Activity 4 guidance",
        "practice": {"label": "Draft a sponsor email", "to": "/practice?tab=unit3&task=u3-email"},
        "cards": [
            {
                "title": "Structure of a top-band sponsor email",
                "body": [
                    "Subject line, professional greeting, purpose, structured body, clear next steps and sign-off.",
                    "Sections: progress vs objectives → success criteria evaluation → issues/decisions → lessons/recommendations → thanks/next steps.",
                    "Use the sponsor's name and project name from the scenario.",
                    "Keep tone courteous, confident and evidence-based — no blaming individuals.",
                ],
                "check": {"question": "What is the main purpose of the sponsor email in Activity 4?", "options": ["To list every task completed", "To evaluate project success and performance against objectives and recommend next steps", "To ask for more time", "To repeat the PID"], "answer": 1, "explain": "The email reports and evaluates the project to the sponsor — outcomes, criteria, lessons and recommendations."},
            },
            {
                "title": "Evaluate success criteria with evidence",
                "body": [
                    "Take the objectives/success criteria from the scenario and say **how far** each was met, with evidence.",
                    "Don't just list criteria — explain how success was demonstrated (or missed).",
                    "Mention the lifecycle: which stages went well or badly and what that meant.",
                    "Include what people affected by the project said or experienced where relevant.",
                ],
                "check": {"question": "Which line best evaluates a success criterion?", "options": ["\"The project had success criteria.\"", "\"The system was delivered on time, but the 99.9% uptime target was not evidenced during the two-week pilot, so it remains unproven.\"", "\"Everything was successful.\"", "\"We met our objectives.\""], "answer": 1, "explain": "It makes a supported judgement about a specific criterion, including a limitation."},
            },
            {
                "title": "Use project-management language accurately",
                "body": [
                    "Terms to use correctly: milestone, deliverable, baseline, scope, risk, issue, quality assurance, change control, lessons learned, benefits.",
                    "Link theory to what happened: \"Because change control was applied when the sponsor requested the extra report, the go-live date moved by three days with no scope creep.\"",
                    "Avoid name-dropping terms with no explanation.",
                    "Balance strengths and weaknesses; recommend realistic improvements.",
                ],
                "check": {"question": "Which sentence uses project-management vocabulary accurately?", "options": ["\"The Gantt chart was very synergistic.\"", "\"The testing milestone slipped by two days after the DBA absence, but the contingency plan protected the go-live date.\"", "\"Risk matrix is a type of email.\"", "\"We did quality by testing.\""], "answer": 1, "explain": "Milestone, slippage and contingency are used correctly in context."},
            },
            {
                "title": "Part B exam-room plan (2 hours)",
                "body": [
                    "Read the update carefully: highlight new issues, dates, stakeholder views and changes.",
                    "Use your Part A plan (PID/Gantt) to compare planned vs actual progress.",
                    "Write the checkpoint report first while details are fresh, then the email.",
                    "Leave 10–15 minutes to check: all issues included, success criteria evaluated, names/dates consistent, professional tone.",
                ],
                "check": {"question": "What should you check last in Part B?", "options": ["That the font is nice", "Consistency of names, dates, issues and evaluation across the report and email", "Only spelling", "Nothing"], "answer": 1, "explain": "Coherence and accurate scenario detail across both documents protect your marks."},
            },
        ],
    },
]

# ---------------------------------------------------------------------------
# EXAMINER INSIGHTS
# ---------------------------------------------------------------------------

EXAMINER_INSIGHTS = [
    {"id": "u4-ins-1", "unit_id": "unit4", "title": "Label every decision exit — Yes AND No", "detail": "Common errors included reversing the Yes/No labels on decision boxes or omitting them entirely. Both exits must be labelled and lead somewhere.", "tag": "Flowcharts", "source": "June 2026 Unit 4 examiner report", "file": "31771h-unit-4-pef-20260812.pdf", "page": "p.5"},
    {"id": "u4-ins-2", "unit_id": "unit4", "title": "No dead ends; let users correct mistakes", "detail": "Some learners left dead ends when a test failed, or exited the program on invalid data instead of re-prompting. Validation failures should loop back to the input.", "tag": "Flowcharts", "source": "June 2026 Unit 4 examiner report", "file": "31771h-unit-4-pef-20260812.pdf", "page": "p.5"},
    {"id": "u4-ins-3", "unit_id": "unit4", "title": "Don't cram the whole flowchart onto one page", "detail": "Many learners tried to fit everything on one page, which reduced clarity. Use connectors and keep the flow readable.", "tag": "Flowcharts", "source": "June 2026 Unit 4 examiner report", "file": "31771h-unit-4-pef-20260812.pdf", "page": "p.5"},
    {"id": "u4-ins-4", "unit_id": "unit4", "title": "Presence checks + range checks", "detail": "Strong answers validated roof dimensions and rejected out-of-range values, and some added presence checks for name inputs. Weak answers focused on ranges alone.", "tag": "Flowcharts", "source": "June 2026 Unit 4 examiner report", "file": "31771h-unit-4-pef-20260812.pdf", "page": "p.5"},
    {"id": "u4-ins-5", "unit_id": "unit4", "title": "Pseudocode should not look like Python", "detail": "Some pseudocode closely resembled the final code, reducing clarity for a reader who doesn't know language-specific functions. Keep it language-agnostic and show calculations in full.", "tag": "Pseudocode", "source": "June 2026 Unit 4 examiner report", "file": "31771h-unit-4-pef-20260812.pdf", "page": "p.5"},
    {"id": "u4-ins-6", "unit_id": "unit4", "title": "Test plans & testing remain the weakest area", "detail": "Many learners were stuck in mark band 1 for Activity 3 and Activity 4 testing. Build a thorough plan covering each roof area and the final invoice.", "tag": "Test plans", "source": "June 2026 Unit 4 examiner report", "file": "31771h-unit-4-pef-20260812.pdf", "page": "p.5"},
    {"id": "u4-ins-7", "unit_id": "unit4", "title": "Include screenshots of actual output", "detail": "For Activity 4 testing, screenshots of actual output are very useful evidence that the code was tested. Pair them with what changed and why.", "tag": "Testing", "source": "June 2026 Unit 4 examiner report", "file": "31771h-unit-4-pef-20260812.pdf", "page": "p.6"},
    {"id": "u4-ins-8", "unit_id": "unit4", "title": "Your code is run and read", "detail": "Strong code validated inputs and handled wrong data types (e.g. non-numeric dimensions, numeric characters in names). Comments should be consistently clear and informative.", "tag": "Python", "source": "June 2026 Unit 4 examiner report", "file": "31771h-unit-4-pef-20260812.pdf", "page": "p.6"},
    {"id": "u4-ins-9", "unit_id": "unit4", "title": "Evaluation is not a diary", "detail": "A step-by-step account of actions lands in Band 1. Focus on the code, your development process and how far the program meets the scenario. Describing flowchart/pseudocode/testing earns no credit here.", "tag": "Evaluation", "source": "June 2026 Unit 4 examiner report", "file": "31771h-unit-4-pef-20260812.pdf", "page": "p.6"},
    {"id": "u3-ins-1", "unit_id": "unit3", "title": "SMART objectives are still the biggest gap", "detail": "Many learners still don't write SMART objectives. Make them specific, measurable, achievable, relevant and time-bound — and map them to lifecycle stages.", "tag": "PID", "source": "June 2022 & January 2022 Unit 3 examiner reports", "file": "Unit3_Examiner_Report_June2022.pdf", "page": "p.2"},
    {"id": "u3-ins-2", "unit_id": "unit3", "title": "Transfer scenario detail into the PID", "detail": "Objectives, deliverables and constraints need relevance to the scenario instead of generic wording. Complete the justification column for constraints/assumptions.", "tag": "PID", "source": "June 2022 Unit 3 examiner report", "file": "Unit3_Examiner_Report_June2022.pdf", "page": "p.3"},
    {"id": "u3-ins-3", "unit_id": "unit3", "title": "Gantt charts without resources are incomplete", "detail": "Resources and costs must be allocated to tasks. Follow the lifecycle, keep timings consistent, and test before installation/development.", "tag": "Planning", "source": "June 2022 & January 2022 Unit 3 examiner reports", "file": "Unit3_Examiner_Report_June2022.pdf", "page": "p.4"},
    {"id": "u3-ins-4", "unit_id": "unit3", "title": "Risk needs a proper matrix + contingency", "detail": "Identify 2–3 sensible, scenario-specific risks with a real 3-point matrix and a contingency that actually deals with the risk. Generic risks cap your marks.", "tag": "Risk", "source": "June 2022 Unit 3 examiner report", "file": "Unit3_Examiner_Report_June2022.pdf", "page": "p.3"},
    {"id": "u3-ins-5", "unit_id": "unit3", "title": "Lessons learned ≠ evaluation", "detail": "Write transferable lessons for future projects. Many learners turned this section into an evaluation or wrote vague statements.", "tag": "Checkpoint report", "source": "June 2022 Unit 3 examiner report", "file": "Unit3_Examiner_Report_June2022.pdf", "page": "p.2"},
    {"id": "u3-ins-6", "unit_id": "unit3", "title": "Quality management is often missing", "detail": "State quality policies/procedures and responsibilities for deliverables and processes. Vague or omitted quality content loses marks.", "tag": "Quality", "source": "June 2022 Unit 3 examiner report", "file": "Unit3_Examiner_Report_June2022.pdf", "page": "p.5"},
    {"id": "u3-ins-7", "unit_id": "unit3", "title": "Use the Part B issues — no invented ones", "detail": "The issues log should record the issues raised in Part B, with action taken and date completed. Invented or irrelevant issues lose marks.", "tag": "Checkpoint report", "source": "June 2022 Unit 3 examiner report", "file": "Unit3_Examiner_Report_June2022.pdf", "page": "p.5"},
    {"id": "u3-ins-8", "unit_id": "unit3", "title": "Sponsor email: evaluate against success criteria", "detail": "Don't just list objectives. Explain how far each was met, review the project lifecycle, and use supported judgements about quality and performance.", "tag": "Sponsor email", "source": "June 2022 Unit 3 examiner report", "file": "Unit3_Examiner_Report_June2022.pdf", "page": "p.6"},
]

# ---------------------------------------------------------------------------
# FLOWCHART SCENARIOS
# ---------------------------------------------------------------------------

# Permanent non-solar lab scenarios, built from the past-paper templates: id part -> template.
PAST_TOPICS = {
    "currency": "currency-exchange",
    "pizza": "pizza-calculator",
    "property": "property-commission",
    "lawn": "lawn-work",
    "parcel": "parcel-calculator",
}

FLOW_SCENARIOS = [
    {
        "id": "solar-quote",
        "title": "Solar quotation — full flowchart",
        "unit_id": "unit4",
        "difficulty": "Exam scenario",
        "minutes": 25,
        "priority": True,
        "source": "Unit 4 solar quotation scenario · June 2026 examiner report",
        "brief": "TechSolar quotes customers for roof solar systems. Ask for customer name and address, then roof length (5–15 m inclusive) and roof width (3–5 m inclusive). Reject invalid values and loop back to ask again. Calculate roof area = length × width and pick the band: 15–21 m² → 8 panels, 3 kW, £2,300 install; 22–29 m² → 12 panels, 4.5 kW, £2,300 install; 30–39 m² → 16 panels, 6.4 kW, £4,200 install; 40+ m² → 20 panels, 8 kW, £4,200 install. Quote = £195 per panel + £1,200 inverter + installation fee. Output the customer details, panels, max power, total and cost breakdown. If no band matches, output 'No matching band'.",
        "prices": {"panel": 195, "inverter": 1200},
        "bands": [
            {"range": "15–21 m²", "panels": 8, "power": 3, "install": 2300},
            {"range": "22–29 m²", "panels": 12, "power": 4.5, "install": 2300},
            {"range": "30–39 m²", "panels": 16, "power": 6.4, "install": 4200},
            {"range": "40+ m²", "panels": 20, "power": 8, "install": 4200},
        ],
        "checklist": [
            "Start and End symbols",
            "Input name & address",
            "Input length & width",
            "Validate length 5–15 with retry loop",
            "Validate width 3–5 with retry loop",
            "Calculate area = length × width",
            "Choose one of the four bands (8/12/16/20 panels)",
            "Calculate price = 195 × panels + 1200 + installation fee",
            "Output the quote",
            "No-match path or error handling",
        ],
        "starter_nodes": [
            {"id": "n1", "type": "start", "label": "START", "x": 420, "y": 40},
        ],
        "starter_edges": [],
    },
    {
        "id": "validated-age",
        "title": "Warm-up: validated age check",
        "unit_id": "unit4",
        "difficulty": "Warm-up",
        "minutes": 10,
        "priority": False,
        "source": "BCS flowchart fundamentals",
        "brief": "Ask the user to input their age. If it is not a whole number between 11 and 18 inclusive, output 'Invalid age' and loop back to ask again. When valid, output 'Eligible' and end.",
        "prices": {},
        "bands": [],
        "checklist": [
            "Start and End symbols",
            "Input age",
            "Validate age 11–18 with retry loop",
            "Output 'Invalid age' on failure",
            "Output 'Eligible' on success",
        ],
        "starter_nodes": [
            {"id": "n1", "type": "start", "label": "START", "x": 420, "y": 40},
        ],
        "starter_edges": [],
    },
]

# ---------------------------------------------------------------------------
# TEST PLAN SCENARIO
# ---------------------------------------------------------------------------

TESTPLAN_SCENARIOS = [
    {
        "id": "solar-quote-testplan",
        "title": "Solar quotation — full test plan",
        "unit_id": "unit4",
        "difficulty": "Exam scenario",
        "minutes": 25,
        "source": "Unit 4 Activity 3 · June 2026 examiner report",
        "brief": "Build a thorough test plan for the solar quotation program. Cover normal, abnormal and extreme data. Every band must be checked (including panels, max power and final total), alongside roof length/width validation, bad data types and boundary values.",
        "prices": {"panel": 195, "inverter": 1200},
        "bands": [
            {"label": "15–21 m²", "panels": 8, "power": 3, "install": 2300, "total": 5060, "example": "5 m × 4 m = 20 m²"},
            {"label": "22–29 m²", "panels": 12, "power": 4.5, "install": 2300, "total": 5840, "example": "5 m × 5 m = 25 m²"},
            {"label": "30–39 m²", "panels": 16, "power": 6.4, "install": 4200, "total": 8520, "example": "8 m × 4 m = 32 m²"},
            {"label": "40+ m²", "panels": 20, "power": 8, "install": 4200, "total": 9300, "example": "10 m × 4 m = 40 m²"},
        ],
        "starter_rows": [
            {"id": "r1", "type": "normal", "purpose": "", "data": "", "expected": "", "actual": "", "comments": ""},
        ],
        "checklist": [
            "At least 8 tests with normal, abnormal and extreme rows",
            "Each band (8, 12, 16, 20 panels) tested with accurate total",
            "Max power and panel count included in expected results",
            "Length validation below 5 and above 15",
            "Width validation below 3 and above 5",
            "Non-numeric input (e.g. abc) handled",
            "Boundary values 5, 15, 3 and 5 tested",
            "Expected results are specific, not 'error' or 'works'",
        ],
    },
]

# ---------------------------------------------------------------------------
# PYTHON SCENARIOS
# ---------------------------------------------------------------------------

PYTHON_SCENARIOS = [
    {
        "id": "py-hello",
        "title": "Hello, solar customer",
        "unit_id": "unit4",
        "level": "Starter",
        "minutes": 10,
        "concepts": ["input", "variables", "f-strings"],
        "description": "Get used to the Python lab: read two inputs and print a clean confirmation.",
        "brief": "Ask for the customer's name and address. Then print exactly two lines:\n  Hello <name>\n  Address: <address>",
        "requirements": [
            "Use input() to read the name and address (in that order).",
            "Print `Hello <name>` on the first line.",
            "Print `Address: <address>` on the second line.",
        ],
        "examples": [{"input": "Alex\n12 Solar Road", "output": "Hello Alex\nAddress: 12 Solar Road"}],
        "starter": "name = input(\"Enter customer name: \")\n# your code here\n",
        "tests": [
            {"name": "Typical customer", "runs": [{"stdin": "Alex\n12 Solar Road\n", "stdout_contains": ["Hello Alex", "Address: 12 Solar Road"]}]},
            {"name": "Different name", "runs": [{"stdin": "Sam\n4 Panel Lane\n", "stdout_contains": ["Hello Sam", "Address: 4 Panel Lane"]}]},
        ],
        "static_checks": [
            {"id": "uses_input", "label": "Uses input() twice", "pattern": "input\\s*\\(", "min_count": 2, "hint": "Read both name and address with input()."},
            {"id": "uses_fstring", "label": "Uses an f-string or format for output", "pattern": "f[\"'].*\\{", "hint": "Try print(f\"Hello {name}\")."},
        ],
    },
    {
        "id": "py-length",
        "title": "Validate roof length (5–15 m)",
        "unit_id": "unit4",
        "level": "Core",
        "minutes": 15,
        "concepts": ["while loops", "try/except ValueError", "range validation"],
        "description": "Build a validation loop for the roof width.",
        "brief": "Keep asking for roof length until the user enters a number from 5 to 15 inclusive (decimals allowed).\n• If the input is not a number, print: Please enter a number.\n• If it is out of range, print: Length must be between 5 and 15.\n• When valid, print: Valid length: <value> and stop.\nThe prompt text is up to you.",
        "requirements": [
            "Use a loop so the user is asked again after invalid input.",
            "Use try/except ValueError around float(input(...)).",
            "Accept 5 and 15 themselves; reject 4.9, 15.1, negative numbers and text like abc.",
            "Print the exact feedback messages shown in the brief.",
        ],
        "examples": [{"input": "abc\n4\n8", "output": "Please enter a number.\nLength must be between 5 and 15.\nValid length: 8.0"}],
        "starter": "while True:\n    # ask for roof length and validate\n    pass\n",
        "tests": [
            {"name": "Rejects text, low and high; accepts 8", "runs": [{"stdin": "abc\n4\n16\n8\n", "stdout_contains": ["Please enter a number.", "Length must be between 5 and 15.", "Valid length: 8"]}]},
            {"name": "Accepts lower boundary 5", "runs": [{"stdin": "5\n", "stdout_contains": ["Valid length: 5"]}]},
            {"name": "Accepts upper boundary 15", "runs": [{"stdin": "15\n", "stdout_contains": ["Valid length: 15"]}]},
            {"name": "Accepts a decimal 7.5", "runs": [{"stdin": "7.5\n", "stdout_contains": ["Valid length: 7.5"]}]},
            {"name": "Rejects 15.1 before accepting 12", "runs": [{"stdin": "15.1\n12\n", "stdout_contains": ["Length must be between 5 and 15.", "Valid length: 12"]}]},
        ],
        "static_checks": [
            {"id": "while_loop", "label": "Uses a while loop", "pattern": "\\bwhile\\b", "hint": "Wrap the prompt in `while True:` or a flag-controlled while loop."},
            {"id": "try_except", "label": "Catches ValueError", "pattern": "except\\s+(ValueError|Exception)", "hint": "Catch bad numbers with `except ValueError:`."},
            {"id": "float", "label": "Converts input with float()", "pattern": "float\\s*\\(", "hint": "Use float(input(...)) so decimals are allowed."},
        ],
    },
    {
        "id": "py-bands",
        "title": "Roof area → panels, power & price",
        "unit_id": "unit4",
        "level": "Core",
        "minutes": 20,
        "concepts": ["if / elif / else", "arithmetic", "formatting"],
        "description": "Fix the double-quote bug: choose exactly one band and calculate the quote.",
        "brief": "Read roof length and roof width as numbers (assume they are valid). Calculate area = length × width and choose ONE band:\n• 15–21 → 8 panels, 3 kW, £2,300 install\n• 22–29 → 12 panels, 4.5 kW, £2,300 install\n• 30–39 → 16 panels, 6.4 kW, £4,200 install\n• 40+ → 20 panels, 8 kW, £4,200 install\nPrice = 195 × panels + 1200 + installation fee.\nPrint exactly (values change per band):\nPanels: 12\nMax power: 4.5kW\nQuote: £5840\nIf area < 15 (no matching band), print `No matching band.`",
        "requirements": [
            "Use one if / elif / else chain — never two separate ifs that could both print a quote.",
            "Use panel price 195, inverter price 1200 and the correct installation fee (2300 or 4200).",
            "Print the three output lines in the format shown (the £ sign is optional).",
            "Print `No matching band.` if no band applies (e.g. area 12).",
        ],
        "examples": [{"input": "5\n5", "output": "Panels: 12\nMax power: 4.5kW\nQuote: £5840"}],
        "starter": "length = float(input(\"Roof length: \"))\nwidth = float(input(\"Roof width: \"))\narea = length * width\n\n# Choose ONE band and calculate the quote\n",
        "tests": [
            {"name": "5×5 = 25 m² → 12 panels, 4.5 kW, £5840", "runs": [{"stdin": "5\n5\n", "stdout_regex": ["Panels\\s*:\\s*12\\b", "Max power\\s*:\\s*4\\.5\\s*kW", "Quote\\s*:\\s*£?\\s*5,?840\\b"]}]},
            {"name": "5×4 = 20 m² → 8 panels, 3 kW, £5060", "runs": [{"stdin": "5\n4\n", "stdout_regex": ["Panels\\s*:\\s*8\\b", "Max power\\s*:\\s*3(\\.0)?\\s*kW", "Quote\\s*:\\s*£?\\s*5,?060\\b"]}]},
            {"name": "8×4 = 32 m² → 16 panels, 6.4 kW, £8520", "runs": [{"stdin": "8\n4\n", "stdout_regex": ["Panels\\s*:\\s*16\\b", "Max power\\s*:\\s*6\\.4\\s*kW", "Quote\\s*:\\s*£?\\s*8,?520\\b"]}]},
            {"name": "10×4 = 40 m² → 20 panels, 8 kW, £9300", "runs": [{"stdin": "10\n4\n", "stdout_regex": ["Panels\\s*:\\s*20\\b", "Max power\\s*:\\s*8(\\.0)?\\s*kW", "Quote\\s*:\\s*£?\\s*9,?300\\b"]}]},
            {"name": "4×3 = 12 m² → no matching band", "runs": [{"stdin": "4\n3\n", "stdout_contains": ["No matching band"]}]},
            {"name": "Only one quote is printed (no duplicate)", "runs": [{"stdin": "5\n5\n", "stdout_count": {"pattern": "Quote\\s*:", "max": 1}}]},
        ],
        "static_checks": [
            {"id": "elif", "label": "Uses elif to pick one band", "pattern": "\\belif\\b", "hint": "Chain your bands with if / elif / else so only one can run."},
            {"id": "constants", "label": "Uses 195, 1200 and 2300/4200", "pattern": "4200", "hint": "Use the scenario prices: 195 per panel, 1200 inverter, 2300 or 4200 install."},
            {"id": "no_double_if", "label": "No second top-level if chain for bands", "pattern": "", "custom": "single_chain", "hint": "Use one if/elif chain; separate `if area...` blocks can print two quotes."},
        ],
    },
    {
        "id": "py-full",
        "title": "Full solar quote: validation + quote + save",
        "unit_id": "unit4",
        "level": "Exam challenge",
        "minutes": 30,
        "concepts": ["full program", "validation loops", "file append"],
        "description": "Put it all together like the real Unit 4 task: validate, quote once, and append to quotation.txt.",
        "brief": "Ask for customer name, address, roof length (5–15 inclusive, re-ask on non-number or out-of-range) and roof width (3–5 inclusive, re-ask on non-number or out-of-range).\nPrint a quote containing: customer name, address, number of panels, max power, an itemised breakdown and final total.\nUse the same bands as before (15–21 → 8/3kW/£2300; 22–29 → 12/4.5kW/£2300; 30–39 → 16/6.4kW/£4200; 40+ → 20/8kW/£4200; £195/panel + £1200 inverter).\nAlso append the quote to `quotation.txt` so a second run adds to the file rather than overwriting it.",
        "requirements": [
            "Validate length (5–15) and width (3–5) with loops that handle ValueError AND out-of-range values.",
            "Use one if/elif chain for the four bands; no duplicate quotes.",
            "Print customer name, address, panels, max power, itemised costs and final total.",
            "Append the same quote to quotation.txt (mode 'a') — running twice must keep both quotes.",
            "Use clear names and comments.",
        ],
        "examples": [{"input": "Alex\n1 Test Road\n5\n5", "output": "Quote for Alex, 1 Test Road: 12 panels, 4.5kW, total £5840"}],
        "starter": "# Full solar quote challenge\n# 1. Ask name and address\n# 2. Validate length and width with loops\n# 3. Pick one band and compute the price\n# 4. Print and append the quote to quotation.txt\n",
        "tests": [
            {"name": "Valid 5×5 → 12 panels, 4.5 kW, £5840", "runs": [{"stdin": "Alex\n1 Test Road\n5\n5\n", "stdout_regex": ["Alex", "1 Test Road", "(?:12\\s*panels|panels\\s*[:=]?\\s*12)", "4\\.5\\s*kW", "5,?840"], "stdout_count": {"pattern": "5,?840", "min": 1, "max": 3}}], "files": [{"path": "quotation.txt", "contains": ["Alex", "5840"]}]},
            {"name": "Invalid 'abc' and width 2, then valid width 4 → 8 panels, £5060", "runs": [{"stdin": "Sam\n2 Test Lane\n5\nabc\n2\n4\n", "stdout_regex": ["(?:8\\s*panels|panels\\s*[:=]?\\s*8)", "3(\\.0)?\\s*kW", "5,?060"]}], "files": [{"path": "quotation.txt", "contains": ["Sam", "5060"]}]},
            {"name": "8×4 → 16 panels, 6.4 kW, £8520", "runs": [{"stdin": "Jo\n3 Roof Way\n8\n4\n", "stdout_regex": ["(?:16\\s*panels|panels\\s*[:=]?\\s*16)", "6\\.4\\s*kW", "8,?520"]}]},
            {"name": "10×4 → 20 panels, 8 kW, £9300", "runs": [{"stdin": "Kai\n4 Sun Ave\n10\n4\n", "stdout_regex": ["(?:20\\s*panels|panels\\s*[:=]?\\s*20)", "8(\\.0)?\\s*kW", "9,?300"]}]},
            {"name": "Second run appends to quotation.txt", "runs": [{"stdin": "Alex\n1 Test Road\n5\n5\n", "stdout_contains": ["Alex"]}, {"stdin": "Second Customer\n2 Test Road\n8\n4\n", "stdout_contains": ["Second Customer"]}], "files": [{"path": "quotation.txt", "contains": ["Alex", "Second Customer", "5840", "8520"]}]},
        ],
        "static_checks": [
            {"id": "while_loop", "label": "Uses while loops for validation", "pattern": "\\bwhile\\b", "min_count": 1, "hint": "Each prompt should loop until the value is valid."},
            {"id": "try_except", "label": "Handles ValueError", "pattern": "except\\s+(ValueError|Exception)", "hint": "Catch non-numeric input with try/except."},
            {"id": "append_mode", "label": "Opens quotation.txt in append mode", "pattern": "open\\s*\\([^\\n]*quotation\\.txt[^\\n]*[\"'](a|a\\+)[\"']", "hint": "Use open('quotation.txt', 'a') so earlier quotes stay in the file."},
            {"id": "elif", "label": "Uses if / elif for bands", "pattern": "\\belif\\b", "hint": "Choose one band with if/elif."},
            {"id": "comments", "label": "Has informative comments", "pattern": "^\\s*#.+", "min_count": 2, "hint": "Add short comments explaining each block."},
        ],
    },
    {
        "id": "py-debug",
        "title": "Debug the broken quote",
        "unit_id": "unit4",
        "level": "Stretch",
        "minutes": 20,
        "concepts": ["debugging", "separate ifs vs elif", "prompt placement"],
        "description": "A deliberately buggy solar-quote program: find and fix the logic errors.",
        "brief": "This program is supposed to validate width (3–5) and print one quote for a 5×5 roof (12 panels, 4.5 kW, £5840). It has three bugs:\n1. The width prompt is outside the loop.\n2. It doesn't catch non-numeric width.\n3. Separate if statements let more than one band print.\nFix it so it asks again after invalid width (including 'abc') and prints exactly ONE quote with the right total for every band.",
        "requirements": [
            "Move the width prompt inside the loop and handle ValueError.",
            "Replace the separate band ifs with one if/elif/else chain.",
            "Keep the correct outputs: 5×5 → 12 panels, 4.5kW, £5840.",
        ],
        "examples": [{"input": "5\nabc\n2\n4\n", "output": "Valid width: 4.0\nQuote: £5060"}],
        "starter": "# Debug me!\nlength = 5\nwidth = float(input(\"Width (3-5): \"))\nwhile width < 3 or width > 5:\n    print(\"Must be 3-5\")\n\narea = length * width\nif 15 <= area <= 21:\n    print(\"8 panels, 3kW, Quote: £5060\")\nif 22 <= area <= 29:\n    print(\"12 panels, 4.5kW, Quote: £5840\")\nif 30 <= area <= 39:\n    print(\"16 panels, 6.4kW, Quote: £8520\")\nif area >= 40:\n    print(\"20 panels, 8kW, Quote: £9300\")\n",
        "tests": [
            {"name": "5×5 → exactly one quote for £5840", "runs": [{"stdin": "5\n", "stdout_contains": ["5840"], "stdout_forbidden": ["5060", "8520", "9300"], "stdout_count": {"pattern": "Quote", "max": 1}}]},
            {"name": "Recovers from abc then 2 then accepts 4 (length fixed 5 → £5060)", "runs": [{"stdin": "abc\n2\n4\n", "stdout_contains": ["5060"], "stdout_forbidden": ["Traceback", "ValueError"]}]},
            {"name": "Accepts 3 (5×3 = 15 → 8 panels £5060)", "runs": [{"stdin": "3\n", "stdout_contains": ["5060"]}]},
        ],
        "static_checks": [
            {"id": "prompt_in_loop", "label": "Prompt is inside the validation loop", "pattern": "", "custom": "prompt_in_loop", "hint": "Ask for width inside the `while` loop so it can re-prompt."},
            {"id": "try_except", "label": "Catches ValueError", "pattern": "except\\s+(ValueError|Exception)", "hint": "Use try/except around float(input(...))."},
            {"id": "elif", "label": "Uses if / elif for bands", "pattern": "\\belif\\b", "hint": "Replace the separate ifs with elif."},
        ],
    },
]

# ---------------------------------------------------------------------------
# UNIT 3 WORKSPACES
# ---------------------------------------------------------------------------

U3_TASKS = [
    {
        "id": "u3-pid",
        "title": "Project Initiation Document (PID)",
        "minutes": 35,
        "marks": 22,
        "description": "Mirror the scenario: SMART objectives, deliverables, constraints, risks and communication.",
        "brief": "Use your mock/Part A scenario. Fill every section with scenario-specific details — names, dates, constraints and justifications. Generic answers score low.",
        "fields": [
            {"id": "project_title", "label": "Project title & sponsor", "rows": 2, "placeholder": "e.g. Order Processing System replacement — Sponsor: Director of Operations", "hint": "Name the project and the person/body approving it."},
            {"id": "business_case", "label": "Business case / purpose", "rows": 3, "placeholder": "Why is the project needed? What problem does it solve and what is the expected benefit?", "hint": "Use the scenario's problem, current losses and intended outcomes."},
            {"id": "objectives", "label": "SMART objectives (one per line)", "rows": 5, "placeholder": "1. Design ... by [date] ...\n2. Train ... by [date] ...", "hint": "4–6 objectives. Give each a measurable target, a date/duration and link to analysis, design, build, test or review."},
            {"id": "scope", "label": "Scope: in and out", "rows": 3, "placeholder": "In scope: ...\nOut of scope: ...", "hint": "State explicitly what the project will NOT do."},
            {"id": "deliverables", "label": "Deliverables", "rows": 3, "placeholder": "One deliverable per line: what, quality standard, deadline", "hint": "Be concrete: document/report/system/training with a date."},
            {"id": "constraints", "label": "Constraints & assumptions + justification", "rows": 4, "placeholder": "Constraint: £X budget — because ...\nAssumption: staff available ... — because ...", "hint": "Use the scenario's real budget, deadlines and staffing. Add why each matters."},
            {"id": "risks", "label": "Risks: risk | likelihood | impact | contingency", "rows": 4, "placeholder": "e.g. Senior developer absent during migration | Medium | High | Cross-train backup developer...", "hint": "2–3 scenario-specific risks on a proper 3-point scale, each with a practical contingency."},
            {"id": "stakeholders", "label": "Stakeholders & communication plan", "rows": 4, "placeholder": "Stakeholder | purpose | method | frequency\nSponsor | milestone approval | report + meeting | fortnightly", "hint": "Mix methods (email, meeting, call, report) and match frequency to need."},
        ],
    },
    {
        "id": "u3-plans",
        "title": "Gantt, resource & cost plan",
        "minutes": 30,
        "marks": 14,
        "description": "A lifecycle-ordered plan with resources attached and costs that add up.",
        "brief": "Use your mock/Part A scenario. Write the task schedule, assign resources to every task, include milestones, then build a complete cost plan with a total.",
        "fields": [
            {"id": "tasks", "label": "Task schedule (Task | Start | End | Duration | Depends on | Resource)", "rows": 8, "placeholder": "Requirements analysis | 12 Jan | 16 Jan | 5 days | — | Business analyst\nDesign ... | ...", "hint": "At least 8 tasks. Follow analysis → design → build → test → install → review. Testing must come before installation."},
            {"id": "milestones", "label": "Milestones", "rows": 2, "placeholder": "e.g. Design sign-off — 6 Feb; Go-live — 20 Mar", "hint": "Use dates from the scenario where possible."},
            {"id": "resources", "label": "Resource list (people, hardware, software, rooms)", "rows": 4, "placeholder": "Developer × 2 (60 hrs), test devices × 5, licences × 25 ...", "hint": "Include everything the plan needs; check availability against the scenario."},
            {"id": "costs", "label": "Cost plan (Item | Calculation | Cost)", "rows": 6, "placeholder": "Developer | 60 hrs × £35 | £2,100\nTest devices | 5 × £120 | £600\n...\nTOTAL | | £...", "hint": "Include staff hours, hardware, software/licences, training and contingency. Show the final total."},
            {"id": "notes", "label": "Budget notes / assumptions", "rows": 2, "placeholder": "e.g. Rates assumed from scenario; total compared with £25,000 budget...", "hint": "Explain assumptions and compare with the budget if given."},
        ],
    },
    {
        "id": "u3-checkpoint",
        "title": "Project Checkpoint Report",
        "minutes": 25,
        "marks": 8,
        "description": "Progress against plan, the real issues from Part B, quality and transferable lessons.",
        "brief": "Use the Part B update from your mock/scenario. Only include the issues actually raised in the brief. Compare progress with your Gantt milestones.",
        "fields": [
            {"id": "progress", "label": "Progress summary vs plan", "rows": 4, "placeholder": "Completed: ...\nDelayed: ... by ... days\nNext milestone: ...", "hint": "Use milestone names, dates and scenario facts."},
            {"id": "issues", "label": "Issues log (Issue | Impact | Action taken | Owner | Date | Status)", "rows": 5, "placeholder": "Issue from Part B | effect on time/cost/quality | action | owner | date resolved | open/closed", "hint": "Only real issues from the Part B brief. Include action taken and a date."},
            {"id": "quality", "label": "Quality review", "rows": 3, "placeholder": "Quality criteria/standards met? Evidence: tests passed, sign-offs, defects...", "hint": "Say who is responsible for quality and whether criteria were met, with evidence."},
            {"id": "lifecycle", "label": "Lifecycle review", "rows": 3, "placeholder": "Analysis: ... Design: ... Build: ... Testing: ...", "hint": "What went well/poorly at each stage? Link to objectives/success criteria."},
            {"id": "lessons", "label": "Lessons learned (transferable)", "rows": 4, "placeholder": "What happened → why → what we will do differently on the next project", "hint": "2–4 future-focused lessons. Not an evaluation diary."},
        ],
    },
    {
        "id": "u3-email",
        "title": "Sponsor email",
        "minutes": 25,
        "marks": 22,
        "description": "Evaluate success criteria and project performance for the sponsor — not a task list.",
        "brief": "Write the Part B email to the project sponsor. Evaluate how far objectives and success criteria were met, review the lifecycle, discuss issues and give supported recommendations.",
        "fields": [
            {"id": "subject", "label": "Subject line", "rows": 1, "placeholder": "e.g. Project close-out: Order Processing System — outcomes and recommendations", "hint": "Specific and professional."},
            {"id": "greeting", "label": "Greeting", "rows": 1, "placeholder": "Dear [Sponsor name],", "hint": "Use the sponsor's name from the scenario."},
            {"id": "progress", "label": "Purpose & progress against objectives", "rows": 3, "placeholder": "Summarise what was delivered and compare with the PID objectives.", "hint": "Be brief on description; move quickly to evaluation."},
            {"id": "success", "label": "Success criteria evaluation", "rows": 5, "placeholder": "Criterion 1: met / partly met / not met — evidence...\nCriterion 2: ...", "hint": "Take each success criterion/objective and say how far it was met, with evidence and lifecycle links."},
            {"id": "performance", "label": "Performance: issues, quality & process", "rows": 4, "placeholder": "What went well/poorly in cost, time, quality, staffing? Use the Part B issues.", "hint": "Supported judgements — include what people affected by the project experienced where given."},
            {"id": "lessons", "label": "Lessons learned & recommendations", "rows": 3, "placeholder": "Transferable lesson → concrete recommendation for next time", "hint": "Forward-looking, specific and realistic."},
            {"id": "closing", "label": "Next steps & sign-off", "rows": 2, "placeholder": "e.g. I recommend sign-off of ...; happy to walk through the report...\nKind regards,\n[Name], Project Manager", "hint": "Professional close with a clear action or decision."},
        ],
    },
]

# ---------------------------------------------------------------------------
# EXAMINER TRAPS — quick questions
# ---------------------------------------------------------------------------

TRAPS = [
    {"id": "t1", "unit_id": "unit4", "tag": "Flowcharts", "question": "A decision diamond has one arrow leaving it. What's the best fix?", "options": ["Make it a rectangle", "Add a second labelled exit (Yes/No) that continues somewhere useful", "Delete the diamond", "Move it to the End"], "answer": 1, "explain": "Every decision has two outcomes. Both must be labelled and continue — no dead ends.", "source": "June 2026 Unit 4 examiner report"},
    {"id": "t2", "unit_id": "unit4", "tag": "Flowcharts", "question": "The user enters a roof width of 2 m (outside 3–5 m). What should the flowchart do?", "options": ["End the program immediately", "Output an error and loop back to ask for width again", "Use width = 3", "Skip validation"], "answer": 1, "explain": "Validation failures must let the user correct the data — exiting loses marks.", "source": "June 2026 Unit 4 examiner report"},
    {"id": "t3", "unit_id": "unit4", "tag": "Test plans", "question": "Which expected result is specific enough for Activity 3?", "options": ["\"Error message shown\"", "\"It works\"", "\"Rejects length 16, re-prompts, accepts 8 and width 4 → 16 panels, 6.4 kW, £8,520\"", "\"Invalid input\""], "answer": 2, "explain": "Band 3 needs specific, accurate expected results based on the test data.", "source": "Activity 3 mark grid · June 2026 examiner report"},
    {"id": "t4", "unit_id": "unit4", "tag": "Test plans", "question": "A test uses roof length 15 m and width 5 m. What type of test data is this?", "options": ["Abnormal", "Extreme (valid boundary)", "Invalid", "Random"], "answer": 1, "explain": "15 m and 5 m are allowed upper boundaries, so they are extreme valid data.", "source": "Activity 3 mark grid"},
    {"id": "t5", "unit_id": "unit4", "tag": "Pseudocode", "question": "Which line is least suitable for pseudocode?", "options": ["INPUT roofWidth", "WHILE width < 3 OR width > 5", "width = float(input(\"Width: \"))", "OUTPUT finalPrice"], "answer": 2, "explain": "float(input(...)) is Python-specific. Pseudocode should be language-agnostic.", "source": "June 2026 Unit 4 examiner report"},
    {"id": "t6", "unit_id": "unit4", "tag": "Evaluation", "question": "Which sentence belongs in a Band 3 Activity 5 evaluation?", "options": ["First I drew the flowchart, then I wrote the pseudocode...", "The evaluation covers the test plan in detail.", "The if/elif chain ensures exactly one band is chosen, so the quote total is always accurate; this makes the program robust for any valid roof.", "My program is perfect."], "answer": 2, "explain": "Evaluation focuses on the code, process and requirements with justified judgements — not a diary or description of other activities.", "source": "June 2026 Unit 4 examiner report"},
    {"id": "t7", "unit_id": "unit3", "tag": "PID", "question": "Which objective is SMART?", "options": ["\"Improve the system soon.\"", "\"Design and sign off the new booking database by 20 February.\"", "\"Make everything better.\"", "\"Work hard on the project.\""], "answer": 1, "explain": "It is specific, measurable (sign-off), time-bound (20 Feb) and relevant to the project.", "source": "31770H examiner reports"},
    {"id": "t8", "unit_id": "unit3", "tag": "Planning", "question": "A Gantt chart shows bars and dates but no resources. What is the consequence?", "options": ["Full marks — resources are optional", "It is incomplete and limits marks; tasks need resource allocation", "It only affects the cost plan", "Nothing"], "answer": 1, "explain": "Examiners state resources must be allocated; a Gantt without them is incomplete.", "source": "31770H examiner reports"},
    {"id": "t9", "unit_id": "unit3", "tag": "Checkpoint report", "question": "What should go in the issues log?", "options": ["Every risk you brainstormed", "The specific issues raised in the Part B brief, with action taken and dates", "Only budget problems", "Only technical bugs"], "answer": 1, "explain": "Invented or irrelevant issues lose marks. Use the Part B issues and record the action/date.", "source": "31770H examiner report"},
    {"id": "t10", "unit_id": "unit3", "tag": "Sponsor email", "question": "What is the strongest way to discuss a success criterion in the sponsor email?", "options": ["Copy the criterion and say 'done'", "Say how far it was met, with evidence and a link to the lifecycle/performance", "Skip it if it failed", "List all criteria without comment"], "answer": 1, "explain": "Explain how the criterion was met or missed; supported judgements earn the higher bands.", "source": "31770H examiner report"},
    {"id": "t11", "unit_id": "unit3", "tag": "Quality", "question": "Which statement is true?", "options": ["Quality management is just testing at the end", "Quality management defines policies, procedures and responsibilities so deliverables and processes meet standards", "Quality only matters for the final email", "Quality is the same as lessons learned"], "answer": 1, "explain": "Quality management covers standards, responsibilities and review across the project.", "source": "31770H examiner report"},
    {"id": "t12", "unit_id": "unit3", "tag": "Lessons learned", "question": "Which entry is a proper lesson learned?", "options": ["\"The project went well overall.\"", "\"Testing slipped two days.\"", "\"Because only one DBA had migration rights, absence delayed us; next time assign a backup DBA and document the handover.\"", "\"We should communicate more.\""], "answer": 2, "explain": "A strong lesson links cause, impact and a concrete future change.", "source": "31770H examiner report"},
]

# ---------------------------------------------------------------------------
# FLASHCARDS — short active recall
# ---------------------------------------------------------------------------

FLASHCARDS = [
    {"id": "f1", "unit_id": "unit4", "front": "Which BCS symbol is a parallelogram?", "back": "Input / Output.", "tag": "Flowcharts"},
    {"id": "f2", "unit_id": "unit4", "tag": "Flowcharts", "front": "What must every decision diamond have?", "back": "Two exits, labelled Yes and No, both leading somewhere valid."},
    {"id": "f3", "unit_id": "unit4", "tag": "Flowcharts", "front": "How should an invalid input be handled in a flowchart?", "back": "Output an error and loop back to the matching input — never end the program or leave a dead end."},
    {"id": "f-boundary", "unit_id": "unit4", "tag": "Flowcharts", "front": "A valid range is 10 to 50. Which values test its boundaries?", "back": "10 and 50 accepted; 9 and 51 rejected."},
    {"id": "f-lookup", "unit_id": "unit4", "tag": "Pseudocode", "front": "How do you turn a banded lookup table into code?", "back": "One IF / ELSE IF chain, checking each boundary once."},
    {"id": "f-validation", "unit_id": "unit4", "tag": "Flowcharts", "front": "What should validation check besides range?", "back": "Data type, empty input, format and allowed choices."},
    {"id": "f7", "unit_id": "unit4", "tag": "Test plans", "front": "Define normal, abnormal and extreme test data.", "back": "Normal = typical valid. Abnormal = should be rejected. Extreme = valid data on the boundary (e.g. 5, 15, 3, 5)."},
    {"id": "f8", "unit_id": "unit4", "tag": "Test plans", "front": "What makes an expected result Band 3?", "back": "Specific and accurate — exact values, panel counts, power, totals or messages based on the test data."},
    {"id": "f-worked", "unit_id": "unit4", "tag": "Test plans", "front": "How do you test a finished calculation?", "back": "Choose inputs, work the answer by hand, state the exact output."},
    {"id": "f10", "unit_id": "unit4", "tag": "Python", "front": "Why use if / elif instead of separate if statements for the bands?", "back": "Only one band can execute, preventing duplicate quotes when conditions overlap."},
    {"id": "f11", "unit_id": "unit4", "tag": "Python", "front": "How do you stop float(input()) crashing on 'abc'?", "back": "Put it in try/except ValueError and re-prompt inside the loop."},
    {"id": "f12", "unit_id": "unit4", "tag": "Python", "front": "Why open quotation.txt in 'a' mode?", "back": "Append mode adds new quotes without overwriting earlier ones."},
    {"id": "f13", "unit_id": "unit4", "tag": "Testing", "front": "What are the four parts of a strong testing-evidence entry?", "back": "Test + before output, the change made, why it fixes the error, and after output/retest pass."},
    {"id": "f14", "unit_id": "unit4", "tag": "Evaluation", "front": "What should Activity 5 focus on — and what should it avoid?", "back": "Focus on the final code, development process, requirements, coding conventions and supported judgements. Avoid step-by-step diaries or describing flowchart/pseudocode/testing."},
    {"id": "f15", "unit_id": "unit3", "tag": "Exam", "front": "Unit 3 marks and timings for Parts A and B?", "back": "Part A: 3 hours, 36 marks (PID 22 + Gantt/resources/cost 14). Part B: 2 hours, 30 marks (Checkpoint + sponsor email 22). Total 66."},
    {"id": "f16", "unit_id": "unit3", "tag": "PID", "front": "What does SMART stand for?", "back": "Specific, Measurable, Achievable, Relevant, Time-bound."},
    {"id": "f17", "unit_id": "unit3", "tag": "Risk", "front": "What three things should every risk row have?", "back": "Scenario-specific risk, likelihood × impact rating on a standard matrix, and a practical contingency."},
    {"id": "f18", "unit_id": "unit3", "tag": "Planning", "front": "What turns a Gantt chart from incomplete to strong?", "back": "Resources allocated to every task, logical lifecycle sequence, consistent dates/durations, dependencies and milestones."},
    {"id": "f19", "unit_id": "unit3", "tag": "Checkpoint report", "front": "How is a lesson learned different from an evaluation?", "back": "A lesson learned explains what happened, why, and what you'll do differently on future projects; it is transferable and forward-looking."},
    {"id": "f20", "unit_id": "unit3", "tag": "Quality", "front": "What is quality management?", "back": "Policies, procedures and responsibilities that ensure deliverables and processes meet agreed standards."},
    {"id": "f21", "unit_id": "unit3", "tag": "Sponsor email", "front": "What must the sponsor email evaluate?", "back": "How far objectives/success criteria were met, project lifecycle and performance (with evidence), plus lessons and recommendations."},
    {"id": "f22", "unit_id": "unit3", "tag": "Checkpoint report", "front": "Which issues go in the checkpoint issues log?", "back": "Only the specific issues raised in the Part B brief — with impact, action, owner, date and status."},
]

# ---------------------------------------------------------------------------
# TUTOR SUGGESTIONS
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# EXAM QUESTIONS — clean, structured exam-style questions (not walls of text)
# ---------------------------------------------------------------------------

_SOLAR_BANDS = [
    {"label": "15–21 m²", "panels": 8, "power": 3, "install": 2300, "total": 5060, "example": "5 m × 4 m = 20 m²"},
    {"label": "22–29 m²", "panels": 12, "power": 4.5, "install": 2300, "total": 5840, "example": "5 m × 5 m = 25 m²"},
    {"label": "30–39 m²", "panels": 16, "power": 6.4, "install": 4200, "total": 8520, "example": "8 m × 4 m = 32 m²"},
    {"label": "40+ m²", "panels": 20, "power": 8, "install": 4200, "total": 9300, "example": "10 m × 4 m = 40 m²"},
]

EXAM_QUESTIONS = [
    {
        "id": "eq-u4-flowchart-quote", "unit_id": "unit4", "priority": True, "minutes": 25,
        "title": "Activity 1 · Solar quotation flowchart", "marks": 10,
        "context": "TechSolar sells roof solar systems. Customers give their name, address, roof length and roof width. Design the flowchart for the quotation program.",
        "key_facts": [
            "**Roof length:** 5–15 m inclusive. **Roof width:** 3–5 m inclusive.",
            "**Invalid data:** non-numeric or out-of-range entries must show an error and **loop back to re-enter** — never end the program.",
            "**Area:** roof length × roof width. **No band matches →** output `No matching band` and reach END.",
            "**Price:** £195 per panel + £1,200 inverter + installation fee. **Output:** customer details, panels, max power, total and cost breakdown.",
        ],
        "bands": _SOLAR_BANDS,
        "tasks": [
            {"label": "Flowchart", "marks": 10, "prompt": "Use accurate BCS symbols, label every decision exit Yes/No and connect every path to END."},
            {"label": "Pseudocode", "marks": 10, "prompt": "Write language-agnostic pseudocode with consistent names, hierarchy and complete calculations."},
        ],
        "mark_scheme": [
            "**Band 3:** BCS symbols accurate throughout; detailed, relevant decomposition; complete and efficient links; full coverage of inputs, processes, outputs and robust error handling.",
            "**Validation:** separate type and range checks, error output, return arrow to the input; name/address presence checks strengthen the answer.",
            "**Common losses:** reversed or missing Yes/No labels, dead ends after error messages, cramming everything onto one page without connectors.",
        ],
        "route": "/practice?tab=flowchart&scenario=solar-quote", "practice_label": "Open Flowchart builder", "lesson_id": "u4-flowchart-symbols",
    },
    {
        "id": "eq-u4-testplan", "unit_id": "unit4", "priority": True, "minutes": 25,
        "title": "Activity 3 · Solar quotation test plan", "marks": 6,
        "context": "You have written the TechSolar quotation program. Produce a test plan that confirms it works for every band and handles invalid and boundary data.",
        "key_facts": [
            "**Cover every band:** 8, 12, 16 and 20 panels — with accurate totals.",
            "**Band totals:** £5,060 · £5,840 · £8,520 · £9,300.",
            "**Abnormal data:** length below 5 / above 15, width below 3 / above 5, and non-numeric input such as `abc`.",
            "**Extreme data:** boundary values 5, 15, 3 and 5 — inclusive and valid.",
        ],
        "bands": _SOLAR_BANDS,
        "tasks": [
            {"label": "Test plan", "marks": 6, "prompt": "At least 8 tests with purpose, exact test data and specific expected results (panel count, power and total)."},
            {"label": "Testing evidence", "marks": 6, "prompt": "Show an iterative record: real before output, the change made, why it fixes the error and the passing retest."},
        ],
        "mark_scheme": [
            "**Band 3:** thorough plan with normal, abnormal and extreme data; expected results are specific and accurate for the test data.",
            "**Specific, not generic:** write “12 panels, 4.5 kW, £5,840, fee £2,300”, never “quote works”.",
            "**Testing evidence:** before → change → why → after, with screenshots or actual output; explain the improvement in robustness or efficiency.",
        ],
        "route": "/practice?tab=testplan&scenario=solar-quote-testplan", "practice_label": "Open Test Plan lab", "lesson_id": "u4-testplans",
    },
    {
        "id": "eq-u4-python", "unit_id": "unit4", "priority": True, "minutes": 35,
        "title": "Activity 4 · Solar quotation program", "marks": 24,
        "context": "Write a Python program that asks for the customer's name, address, validated roof length and validated roof width, then prints a single itemised quote and saves it.",
        "key_facts": [
            "**Validate:** length 5–15 m inclusive; width 3–5 m inclusive. Handle `ValueError` and re-prompt inside the loop.",
            "**One band only:** use `if / elif / else`; never separate `if`s that can both fire.",
            "**Price:** 195 × panels + 1200 + installation fee (2300 for 8/12 panels; 4200 for 16/20 panels).",
            "**Save:** append the same quote text to `quotation.txt` each run — do not overwrite.",
        ],
        "bands": _SOLAR_BANDS,
        "tasks": [
            {"label": "Program", "marks": 24, "prompt": "Accurate syntax, logical structure, informative comments, robust validation, one quote, sensible output for a novice user."},
        ],
        "mark_scheme": [
            "**Top band:** code is highly efficient and optimised, accurate conventions throughout, robust validation for all unexpected events, precise logic, output accurate and informative.",
            "**Examiner notes:** strong code handled wrong data types (e.g. `abc` for dimensions); weak code crashed at that point.",
            "**File handling:** use one quote string for screen and file, open in append mode (`\"a\"`) and use a `with` block.",
        ],
        "route": "/practice?tab=python&scenario=py-full", "practice_label": "Open Python lab", "lesson_id": "u4-python",
    },
    {
        "id": "eq-u4-evaluation", "unit_id": "unit4", "minutes": 12,
        "title": "Activity 5 · Evaluate the quotation program", "marks": 12,
        "context": "Evaluate the final quotation program: its quality, how you developed it, and how far it meets the scenario.",
        "key_facts": [
            "**Focus on:** the code, your development process and requirement coverage — **not** the flowchart, pseudocode or testing.",
            "**Justify changes:** duplicate-quote bug → `elif`; width prompt into a loop; `ValueError` handling.",
            "**Coding conventions:** descriptive names, constants, comments, formatting and maintainability.",
            "**Make supported judgements** using evidence from your program; avoid a step-by-step diary.",
        ],
        "bands": [],
        "tasks": [
            {"label": "Evaluation", "marks": 12, "prompt": "Make supported judgements about requirements, code quality, development process and coding conventions, with a reasoned overall conclusion."},
        ],
        "mark_scheme": [
            "**Band 4:** accurate, detailed technical understanding; fully supported justification of changes and conventions; coherent links to the scenario; valid, fully supported judgements.",
            "**Structure:** requirements met → quality & robustness → development changes → coding conventions → overall judgement + next improvement.",
            "**Common loss:** a chronological account of what you did lands in Band 1 and earns little credit.",
        ],
        "route": "/learn/u4-evaluation", "practice_label": "Open evaluation module", "lesson_id": "u4-evaluation",
    },
    {
        "id": "eq-u3-part-a", "unit_id": "unit3", "priority": True, "minutes": 60,
        "title": "Part A · Project Initiation Document + Gantt, resources & costs", "marks": 36,
        "context": "You are the project manager for a computing project. Part A is completed in a 3-hour supervised session using the scenario brief.",
        "key_facts": [
            "**Activity 1 — PID (22 marks):** business case, SMART objectives, scope, deliverables, constraints & assumptions with justification, risks, stakeholders and communication plan.",
            "**Activity 2 (14 marks):** Gantt chart, resource list and cost plan. Show **resources on every task** and **testing before go-live**.",
            "**SMART objectives:** 4–6 specific, measurable, achievable, relevant and time-bound objectives mapped across the lifecycle.",
            "**Risks:** 2–3 scenario-specific risks with a correct likelihood × impact matrix and a practical contingency.",
        ],
        "bands": [],
        "tasks": [
            {"label": "PID", "marks": 22, "prompt": "Complete every section using scenario facts, names, dates and justifications — generic answers score poorly."},
            {"label": "Gantt, resources & costs", "marks": 14, "prompt": "Lifecycle-ordered schedule with resources, milestones, resource list and itemised cost plan with a checked total."},
        ],
        "mark_scheme": [
            "**Examiner warnings:** SMART objectives are the recurring weak spot; generic risks and deliverables lose marks.",
            "**Gantt:** logical lifecycle order, consistent dates/durations, milestones, resources allocated to tasks.",
            "**Costs:** staff hours × rate plus hardware, software, training and contingency; a clear final total that matches the rows.",
        ],
        "route": "/practice?tab=unit3&task=u3-pid", "practice_label": "Open PID workspace", "lesson_id": "u3-pid",
    },
    {
        "id": "eq-u3-part-b", "unit_id": "unit3", "priority": True, "minutes": 40,
        "title": "Part B · Checkpoint report + sponsor email", "marks": 30,
        "context": "The project is underway and two issues have arisen. Using your Part A documents and the Part B update, report progress and evaluate the project for the sponsor.",
        "key_facts": [
            "**Checkpoint report (8 marks):** progress vs plan, issues log from the Part B brief (impact, action, owner, date, status), quality review, lifecycle review, lessons learned.",
            "**Sponsor email (22 marks):** evaluate how far each objective/success criterion was met, with evidence and lifecycle links.",
            "**Lessons learned ≠ evaluation:** explain cause → impact → what you will do differently on **future projects**.",
            "**Use only the real issues** in the Part B brief — invented issues lose marks.",
        ],
        "bands": [],
        "tasks": [
            {"label": "Checkpoint report", "marks": 8, "prompt": "Record the real issues with actions and dates; review quality, the lifecycle and transferable lessons."},
            {"label": "Sponsor email", "marks": 22, "prompt": "Evaluate success criteria and performance, then give supported recommendations in a professional tone."},
        ],
        "mark_scheme": [
            "**Examiner warnings:** lessons learned often becomes an evaluation; quality management is often missing.",
            "**Email:** don't just list success criteria — explain how far each was met, with evidence.",
            "**Issues log:** accurate, relevant and complete; include action taken and date completed.",
        ],
        "route": "/practice?tab=unit3&task=u3-checkpoint", "practice_label": "Open Checkpoint workspace", "lesson_id": "u3-checkpoint",
    },
]

TUTOR_SUGGESTIONS = {
    "unit4": [
        "Explain BCS flowchart symbols like I'm starting from scratch.",
        "What do examiners say loses marks in test plans?",
        "Walk me through writing a validated Python quote program step by step.",
        "Give me a 5-minute recap of how to evaluate my code.",
    ],
    "unit3": [
        "What makes a SMART objective for a PID?",
        "How do I write lessons learned that aren't an evaluation?",
        "Walk me through a strong Gantt and cost plan.",
        "Quiz me on Unit 3 quality management.",
    ],
    "general": [
        "What should I focus on today for Unit 4?",
        "Compare normal, abnormal and extreme test data with examples.",
        "How do I handle invalid width in Python without crashing?",
        "Explain the examiners' top 5 warnings.",
    ],
}
