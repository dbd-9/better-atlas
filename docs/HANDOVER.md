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

## AI marker (finished 23 December)
- `marking.py` holds the prompt, the notes for each activity and `SPREAD`, the width of the range shown. The AI rates each quality in the band descriptions before giving a mark. `examiner.anchors` sends up to six marked answers, taken from every band.
- Examples come from `data/marked_examples.json` when it exists (142 full answers, 8 of them Unit 3), and from the PDF text of the reports otherwise. `data/marker-test/build_examples.py` rebuilds it. It is Pearson's text, so it stays out of git; without it the marker has fewer, shorter examples.
- Results with GPT-6.2 Sol, default effort. Tuning answers: 11% of marks out on average. Fresh answers: 15% on 20 with the prompt in 13da6ea, 16% on another 24 with the current one. 38 of the 44 fell inside the current ranges, which were set from those 44. Quote the fresh figures.
- No unseen Unit 4 answers are left. Any further tuning needs new marked work to check it.
- Tried without a clear gain: medium effort, marking twice, 14 examples instead of 6, Claude Opus (its errors match GPT's, correlation 0.79 on 18 answers) and averaging the two. A strict "count the four things" rule made evaluations worse.
- What's left looks like differences between examiners, most of all on evaluations. Weak evaluations and weak Unit 3 work come out too high.
- `data/marker-test/` also has the transcriptions (`out/`), cached replies (`runs/`), `bench.py`, `mix.py` and `u3check.py`. The scripts expect to sit next to `gold/out`, `gold/runs` and a copy of the database called `lib.db`.
