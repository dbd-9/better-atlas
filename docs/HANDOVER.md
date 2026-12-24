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
- Examples come from `data/marked_examples.json` when it exists (195 pieces: 134 Unit 4 answers, 61 Unit 3), and from the PDF text of the reports otherwise. `data/marker-test/build_examples.py` rebuilds it. It is Pearson's text, so it stays out of git; without it the marker has fewer, shorter examples.
- Results with GPT-6.2 Sol, default effort. Tuning answers: 11% of marks out on average. Fresh answers: 15% on 20 with the prompt in 13da6ea, 16% on another 24 with the current one. 38 of the 44 fell inside the current ranges, which were set from those 44. Quote the fresh figures.
- No unseen Unit 4 answers are left. Any further tuning needs new marked work to check it.
- Tried without a clear gain: medium effort, marking twice, 14 examples instead of 6, Claude Opus (its errors match GPT's, correlation 0.79 on 18 answers) and averaging the two. A strict "count the four things" rule made evaluations worse.
- Unit 3: the 54 pieces from examiner reports are `guess_only`. They feed Beat the examiner, not the marker. Tested on 23 December over five exams, leaving out the exam being marked (`u3sections.py`, `u3score.py`): giving the marker up to 12 of them made no difference on 35 answers and made prompts about two-thirds longer. The marker keeps the 7 whole pieces of marked student work.
- Unit 3 results from that test, 38 extracts: 16% out on average, 32 inside the ranges, which were set from the same 38. Strong work comes out about 18% too low and weak work about 12% too high. No cost plans were checked, and the reports print extracts, so whole answers may behave differently.
- About 1 reply in 20 couldn't be read as marks. `mark()` now asks once more.
- What's left looks like differences between examiners, most of all on evaluations. Weak evaluations come out too high.
- `out/unit3-2022-06`, `2023-01`, `2023-06` and `2024-06` were typed up from page images. The Gantt charts were read by eye, so small slips are possible.
- `data/marker-test/` also has the transcriptions (`out/`), cached replies (`runs/`), `bench.py`, `mix.py` and `u3check.py`. The scripts expect to sit next to `gold/out`, `gold/runs` and a copy of the database called `lib.db`.

## Merge with the original project (24 December)
- Merged `v1.2.1` and `v1.3.0-unstable` from danisyntax/atlas. Its author calls 1.3.0 unstable. `origin/main` was left out on purpose: it adds Pearson books and papers, and this fork is public.
- Routes stay split into `backend/app/routes/`. The original keeps them in `main.py`, so expect clashes there on the next update. Its HoldMyHand, Gantt and Python-input routes are in `routes/holdmyhand.py`.
- `study_policy.py` keeps the original's function names, but the checks on the student's own questions always allow. `unsafe_material` still drops text in files and web pages that gives the AI orders. `REFUSAL` is only used when the provider itself declines.
- Daily minutes, weekday targets and rest days live in `preferences.py`. The Schedule page's figure for a date wins over them.
- The new look is `frontend/src/apple-theme.css`, loaded last and kept as the original wrote it. This fork's pages are styled in their own CSS files.
- `test_ai.py` and `test_review.py` fail if they run after `test_schedule.py` (it leaves the app offline). The normal order is fine.
