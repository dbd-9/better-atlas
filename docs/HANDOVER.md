# Exam tools: handover

Goal: turn Atlas from "study content" into exam practice for two real exams.
Unit 4 is 5, 6 and 7 January 2027 (three 2-hour sittings, 68 marks). Unit 3 is Part A on 12 January (3 h, 36 marks) and Part B on 14 January (2 h, 30 marks).

## Shared pieces (done)
- `backend/app/marking.py`: `ACTIVITIES`, `public_rubric(id)`, `mark(activity_id, answer, scenario)`, `self_mark(activity_id, marks)`.
  Activity ids: u4-flowchart, u4-pseudocode, u4-testplan, u4-code, u4-testing, u4-evaluation, u3-pid, u3-plans, u3-checkpoint, u3-email.
  `mark` is one slow AI call (5-60 s) and never raises. It returns `status: "marked"` with mark, low, high, max, score (0-10), criteria and next_fix, or `status: "unmarked"` with reason (off, short, error) and message.
- `frontend/src/exam/Marks.tsx`: `<MarkResult result={...} />` renders either shape. Types: `Marked`, `MarkCriterion`.
- Routers `writing`, `costing`, `mocks`, `examiner` are registered in `main.py`. Tabs `writing`, `costing`, `examiner` are in `pages/Practice.tsx`. `/mock` is in `App.tsx`.

## House rules
- Open no database connection around an AI call: read, close, mark, then open again to save.
- Save marked practice with `_save_attempt(conn, tool, scenario_id, score, payload, feedback, unit_id)` from `routes/common.py`, and return `"reward": latest_reward(conn)`. XP and coins follow from that. Tool names: pseudocode, testing, evaluation, costing, mock.
- After saving, the frontend dispatches `window.dispatchEvent(new CustomEvent('atlas:progress-updated', { detail: { source: '<tool>' } }))`.
- UI copy is short, plain British English: sentence case, no jargon, no hype, no long paragraphs. Show one thing at a time.
- Use existing classes (`card`, `card-pad`, `btn btn-primary|secondary|ghost`, `badge`, `seg`, `textarea`, `input`, `page`, `empty-state`) and CSS variables from `styles.css`. It must work at 320 px wide and in dark mode.
- Keep code small. No new dependencies. Never paste Pearson's text into the source.
- Drafts autosave. Losing typed work is the worst possible bug.

## Status (22 December 2026)
All seven parts are built: marker, writing lab, timed mocks, costing, planner, less solar, Beat the examiner.

Checked: 241 backend tests; 34 Playwright tests in desktop Chromium; `exam-tools.spec.ts` also at 390 px dark and 320 px in Chromium; one real AI marking and Beat the examiner in a browser; startup on a copy of the real database.
Not checked: Firefox (Playwright's build isn't installed) and Safari; AI marking of a whole mock; AI marks from providers other than Codex.

## Known limits
- Unit 3 costing: the written justification is saved but not scored.
- Setting up a mock adds its generated paper to the practice scenarios.

## Left
- Start the app with `./scripts/start.sh`; the first start creates the `mocks` table and adds the new scenarios.

## AI marker (finished 22 December)
- `marking.py` holds the prompt, the notes for each activity and `SPREAD`, the width of the range shown. `examiner.anchors` sends up to six marked answers, taken from every band.
- Examples come from `data/marked_examples.json` when it exists (142 full answers, 8 of them Unit 3), and from the PDF text of the reports otherwise. `data/marker-test/build_examples.py` rebuilds it. It is Pearson's text, so it stays out of git; without it the marker has fewer, shorter examples.
- Results with GPT-6.2 Sol, default effort. Tuning answers (90): 11% of marks out on average, 67% in the same band, 80 inside the range. Held-back answers (20): 15% out, 35% in the same band, 15 inside the range. Quote the held-back figures.
- Held-back series: June 2019, January 2022, June 2022, January 2023, June 2023. 20 of the 44 answers in them have been used. The other 24 are unused, so don't read them or tune on them. Running `bench.py test codex-cli:gpt-6.2-sol:default v5` marks only the ones left.
- `data/marker-test/` also has the transcriptions (`out/`), cached replies (`runs/`), `bench.py` and `u3check.py`. The scripts expect to sit next to `gold/out`, `gold/runs` and a copy of the database called `lib.db`.
- Tried and dropped: medium effort (no better) and marking twice (nearly the same mark both times).
- Weak spots: evaluations, and weak Unit 3 work coming out too high. Unit 3 has too few fully marked answers to tune further.
