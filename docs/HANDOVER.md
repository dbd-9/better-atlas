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
Not checked: Firefox (Playwright's build isn't installed) and Safari; AI marking of a whole mock; AI marks for Unit 3, test plans and testing evidence against real examiner marks, because the Library has no marked examples of those.

## Known limits
- The marker is too low on strong answers. Against 22 examiner-marked answers: band 1 was within 2 marks 9 times out of 10; evaluations worth 12 got 6 and 7; code worth 22-24 got 12-18. The code in the reports may be extracts, which would explain part of that. `mark()` sends up to three marked Library answers as a standard (`examiner.anchors`), never the one being marked. The prompt was tuned on the same 22, so don't tune further without new examples.
- Unit 3 costing: the written justification is saved but not scored.
- Setting up a mock adds its generated paper to the practice scenarios.

## Left
- Start the app with `./scripts/start.sh`; the first start creates the `mocks` table and adds the new scenarios.
