<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/atlas-wordmark-white.png">
    <img src="docs/brand/atlas-wordmark-dark.png" alt="Atlas" width="320">
  </picture>
</h1>

A clean, Apple-inspired, local-first learning hub for **Pearson BTEC Level 3 National in Computing**:

- **Unit 4 — Software Design and Development Project (31771H)** · 68 marks
- **Unit 3 — Planning and Management of Computing Projects (31770H)** · 66 marks

Atlas turns your notes, mocks, examiner reports and lessons into a focused revision workspace — without walls of reading. A first-run setup assistant personalises the app, sorts starter files into Units 3 and 4, extracts marks from your reports and connects the AI provider of your choice (or runs fully offline). Everything is stored locally in a single data folder.

---

## This fork

Better Atlas is [danisyntax/atlas](https://github.com/danisyntax/atlas) v1.3.0-unstable plus exam practice for the January 2027 papers:

- **AI marker** for written answers, with a mark range measured against real examiner marks.
- **Timed mocks**, a costing lab, a writing lab and **Beat the examiner**.
- **Schedule**: a study calendar and guided sessions that fit the time you have.
- **Subscriptions instead of API keys**: Codex, Claude Code, OpenCode or Antigravity.
- **Coins and games** earned by revising.

The original's refusal rules are switched off here. See [Study boundaries](#study-boundaries).

---

## Quick start

**New here?** Use the concise **[quick setup guide](QUICKSTART.md)** — it covers the source-ZIP download, macOS/Linux/Windows launch commands, safe preview mode, Docker and connecting a provider. **Latest stable release:** [Atlas v1.2.1](https://github.com/danisyntax/atlas/releases/tag/v1.2.1) ([source ZIP](https://github.com/danisyntax/atlas/releases/download/v1.2.1/atlas-v1.2.1-source.zip), [SHA-256 checksums](https://github.com/danisyntax/atlas/releases/download/v1.2.1/SHA256SUMS.txt)). **Pre-release (testing only, seriously unstable and buggy — not a release):** [Atlas v1.3.0-unstable](https://github.com/danisyntax/atlas/releases/tag/v1.3.0-unstable), published from [`devbranch`](https://github.com/danisyntax/atlas/tree/devbranch); [`main`](https://github.com/danisyntax/atlas/tree/main) remains at v1.1.0.

> **Security note:** Atlas is single-user and local-first with **no login or authentication**. Bind to `127.0.0.1` (the default) and never expose port `8000` directly to the public internet. Nothing leaves your computer except when you switch on AI or web features with your own credentials. The server refuses unknown `Host` names (DNS-rebinding guard) and cross-site changes, and the Python lab only runs code by default when Atlas is bound to loopback — see [Network safety](#network-safety).

**Requirements:** Python 3.12 with [uv](https://docs.astral.sh/uv/), plus Node.js 20+ / npm to build the interface. The launcher installs missing Python and frontend dependencies on its first run.

**Upgrading an existing checkout?** Run `npm ci` in `frontend/` to install the versions in the updated lockfile, then start Atlas from the repository root. Your profile and Library stay in the data folder.

```bash
cd /path/to/atlas

# macOS / Linux
./scripts/start.sh

# macOS / Linux / Windows (cross-platform launcher)
uv run --no-project --python 3.12 scripts/start.py
```

Open **http://127.0.0.1:8000**. On a brand-new data folder Atlas opens the **setup assistant**: no name, marks, files or AI key are pre-filled (the January 2027 exam sessions are), and the app starts in **Offline** mode. Everything can be changed later in **Settings** (or by reopening the assistant with **Settings → Open setup** or `/setup`).

### Safe isolated preview

Use preview mode to try the app, testing or onboarding changes without touching your real profile on port 8000:

```bash
./scripts/start.sh --preview
# or on any platform:
uv run --no-project --python 3.12 scripts/start.py --preview
```

- Listens on **http://127.0.0.1:8001** (loopback only) and keeps its build and data in `.atlas-preview/dist` and `.atlas-preview/data`.
- Rebuilds the interface by default; pass `--no-build` to reuse `.atlas-preview/dist`.
- Clears `OPENCODE_API_KEY` for the preview process so a key in `.env` is never used by the preview.
- Use `--port 8002` (etc.) to choose another port, or `--port` on a normal launch.

`scripts/start.py` creates `backend/.venv` from `backend/uv.lock` when missing (`uv sync --frozen --no-install-project`), runs `npm ci` when `frontend/node_modules/vite` is absent, builds the frontend, and launches `uvicorn` from `backend/app`. On macOS/Linux `scripts/start.sh` simply execs the local venv Python (or `uv run … scripts/start.py` when the venv is absent). For live development use `./scripts/dev.sh` (Vite on `:5173`, API on `:8000`; macOS/Linux shell).

---

## ⚠️ Unstable pre-release — v1.3.0-unstable (`devbranch` only, not a release)

> **Warning:** v1.3.0-unstable is a **pre-release** for testing on `devbranch`. It is **seriously unstable and buggy** and is not a release. For normal use, install the latest stable release, v1.2.1.

- **Whole-site Apple.com redesign:** new SF typography, generous whitespace, flat surfaces with hairline borders, pill buttons and inputs, a floating translucent sidebar, a glass top bar, a clean black hero for the next session (no purple gradients), quiet stat tiles and refined Learn, Practice, Grades, Review, Tutor, Library, Settings, HoldMyHand and Gantt screens. Light and dark mode both redone.
- **Teaching, not repeating:** the pseudocode Watch walkthrough is now a two-pane lesson. Beside the pseudocode a teacher panel alternates **What this part does → The code → Line by line → Your turn → Worked example**, translating every loop, branch, input and calculation into plain English (e.g. `WHILE NOT validDates(checkIn, checkOut) OR checkOut <= checkIn OR nights(...) > 14` becomes three readable reasons the dates are rejected). Step controls follow the lesson blocks, not raw lines.
- **Real-paper practice booklets:** Atlas practice booklets now render like Pearson BTEC papers — Myriad Pro, page frames, boxed section headings, marks/time headers, worked examples, tables and page footers — instead of stylised cards, clearly marked as Atlas-authored practice papers.
- **Gantt Watch starts blank:** Watch mode opens on an empty Gantt chart and builds the plan step by step: calendar → first task → function points to effort → named engineer and rate → working days → labour and equipment cost → linked dependency → remaining work packages → milestone → forecast and budget conflict → exports.
- **Skills installed:** `teacher-skill` (English) and `redesign-existing-projects` are installed under `~/.config/opencode/skills` and `.agents/skills`, and the Revision Guide Tutor skill now follows the Teacher Skill loop (understand → decide → teach one concept → manage → motivate).
- **Small screens and reliability:** the responsive layout was rechecked at 390 px and 320 px with no horizontal overflow; all earlier undo/redo, four-port flowchart, booklet, offline Tutor and review fixes remain in place.

## What's new in v1.2.1

- **Undo and redo that actually work:** the flowchart canvas and pseudocode editor respond to Cmd/Ctrl+Z, Shift+Cmd/Ctrl+Z and Ctrl+Y, with visible Undo/Redo buttons on the chart and editor; typing, pasting and new lines group sensibly, and plain text fields (test plan, PID, evaluation, annotations) undo/redo reliably too. The chart also supports Delete/Backspace and Escape.
- **Four connection dots restored:** every flowchart shape shows four side dots in Guided and Exam. Drag from any dot to another shape for a live dashed preview that snaps to the nearest side and labels decision branches Yes/No automatically; a click on a dot then a shape gives a tap/touch fallback, and a simple click on two shapes still works. New shapes are placed clear of existing ones and the inspector, and the canvas zooms out if a shape would not fit.
- **Practice papers are their own scenarios:** every Atlas practice family (Car rental, Cinema bookings, Hotel reservations, Parcel collection, Sports competition, and the four Unit 3 projects) renders its own authored booklet with rules, tables, examples and briefs instead of typing-speed text. Choose lists the Atlas practice families first and labels the one typing/smart-town variant clearly.
- **Clearer guidance, less on-screen clutter:** Guided steps for flowchart, pseudocode, test plan and evaluation state one action at a time with a step-specific reason, two progressive hints, a concrete check and the matched paper quote in Help — plus a **Hint** button beside Back/Next, and the flowchart step shows your chart's shape/arrow count beside the worked chart's count. Python Guided starts from the starter template; the long requirement sits in a collapsed “What this paper asks” row outside Exam; “Your answer” in Review now reads the submitted session so it appears beside the reviewed worked answer.
- **Offline Tutor greetings fixed:** “hi”, “h”, “hello”, “teach me”, “help” and “what can you do” now receive a friendly topic menu instead of the anti-cheating refusal when offline.
- **Small screens and direct links:** on 320–760 px screens the Guided flowchart and Gantt workspace scroll and keep a real working height instead of collapsing under the guide panel. Opening a direct `?lesson=…&activity=…` link now opens the requested activity even when another session is in progress, and a single rejected save no longer puts the whole app into offline mode.

### Also in v1.2.0

- **HoldMyHand standalone learning app (`/holdmyhand`):** a calm full-page Choose/Resume → Work → Review flow with a compact app bar, opt-in Paper split/full reading, popup dismissal rules and true Exam gating until manual submission. Watch plays explicit teaching frames; Guided coding shows a **Where to look while coding** panel (active step, worked lines and paper quote, with optional worked lines); Review leads with the most useful improvement first.
- **Flowchart workspace:** generous node spacing, straight arrows that only turn when needed, clean orthogonal lanes for retries and loop-backs, branch-and-destination framing in Watch, pan/zoom/Fit/Centre and accurate dragging after zoom.
- **Teaching engine and content:** January 2026 Unit 4 typing lesson rebuilt as 22 flowchart / 15 pseudocode / 11 Python steps with requirement-linked paper highlights measured from the PDFs; five complete Unit 4 practice families (**Parcel collection**, **Cinema bookings**, **Hotel reservations**, **Car rental**, **Sports competition**) and four Unit 3 practice projects (**School network upgrade**, **Cinema booking platform**, **Hospital appointments system**, **Retail stock-management rollout**) with reviewed Python programs, deterministic tests, test plans, evaluations and trace scripts.
- **Interactive Python and honest evidence:** bounded interactive runs keep the program alive for real prompts and learner input; deterministic batch tests, reviewed demonstrations and genuine interactive runs are labelled separately. Rubric grading covers non-typing families and a prefilled batch cannot count as typing-speed evidence.
- **Unit 3 Gantt Studio:** full-width Microsoft Project-style ribbon, sheet and timeline together on desktop, working calendar, dependencies, resources and rates, critical path, budget guard with previewable constraint-preserving reassignments and Undo, XML/MPP import, reports and separate Gantt/resource/cost PDF exports. The smart-town £90,000 baseline is shown honestly as infeasible with a £10,747.43 shortfall after the best staff-only reassignment.
- **Settings centre:** searchable 10-section settings (profile, exam schedule, exam practice, HoldMyHand, paper & annotations, Gantt & editors, appearance & accessibility, AI & privacy, offline & sync, library/storage/exports) with weekly targets beyond 60 minutes, optional reminder-only timer and section resets.
- **Revision Guide Tutor & Library:** active Revision Guide teaching skill, BTEC acronym expansion, smarter local retrieval and web fallback, Finder-style Library with Exam papers section and 1:1 Pearson-style paper rendering.
- **Offline and sync:** service worker app shell including the PDF.js worker and Pyodide, IndexedDB lesson packs and annotations, offline Python, queued sync with conflict resolution and safe defaults for older downloaded packs.
- **Fixes in this release:** arrow routing and cramped flowchart layouts; guided coding now tells learners where to look; test-plan limits and pseudocode demo traces no longer show typing-only values for non-typing scenarios; Python batch placeholder works for every family; popups close on outside click/Escape with focus restore; translucent highlights stay aligned through zoom/rotation; Exam mode blocks coaching, teacher highlights, worked traces and revision exports until manual submission.

## First-run setup assistant

A centred, rounded macOS-style window over an illustrated alpine backdrop, with a small progress bar, animated horizontal step transitions, keyboard focus management and reduced-motion support. All four steps are verified in light/dark and at desktop, tablet, phone and 320 px widths.

1. **Welcome to Atlas** — optional name (“What should Atlas call you?”), and **Light / Dark / System** appearance with live previews. Saved on **Next**; the dashboard greeting adapts when a name is set and stays neutral when it is blank.
2. **Choose how to study** — **Offline** (no AI or web requests at all) or **Online** with a provider, model, plan/endpoint, reasoning effort and API key, plus **Save and test**. The same form is used in **Settings → AI & mode**. Inline validation scrolls to and focuses the field that needs attention; switching provider or endpoint clears any typed or saved key so a secret never follows you to another host.
3. **Bring your files** — **Add to Unit 3**, **Add to Unit 4** or **Sort a mix of files automatically** (files, folders and ZIPs; drag-and-drop works too). Files are uploaded and indexed immediately. Heuristic sorting auto-confirms only strong matches (≥ 90% confidence, Unit 3 or Unit 4); uncertain files appear under **Confirm N files** with their confidence score and need an explicit destination (Unit 3, Unit 4 or Inbox) before continuing. On separate AI setups an unchecked consent box enables sharing names and short excerpts with AI for uncertain files. Pending prompts auto-scroll into view and a status strip above the footer explains why **Next** is disabled.
4. **Add your marks** — enter a unit total or individual marks. A single high-confidence total or complete breakdown can fill an empty unit. Review the filename, confidence and scores before finishing. Partial reports require **Use marks** and update only the fields they contain. Check the remaining scores, which stay visible and editable. **Finish** saves marks and adds the starter files to your Library in one transaction once all pending files have a destination.

Opening a breakdown preserves your reported total, even when older marks add up to a different number. Edit a component to use the breakdown, or choose **Use total** to keep a single number. Back and Next keep your drafts. A zero counts as a mark. Clearing a reported total restores any available breakdown, and the form shows what will be used.

Opening the assistant from **Settings → Open setup** keeps existing data: profile and theme are prefilled, existing marks are never replaced unless you edit them, and the close button restores the previously saved appearance. A desktop browser keeps its own appearance choice; a new browser starts from the saved default.

---

## Offline / Online mode, providers & credentials

Atlas has two explicit modes, switched from the **top-bar pill** or the provider form:

- **Offline** — no AI calls and no web requests. Tutor uses saved lesson cards, practice questions and local excerpts. Library sorting uses local rules. Labs, PDF viewing, review cards, generators and progress tracking still work.
- **Online** — uses the configured provider and key for AI Tutor answers, optional AI file sorting, script analysis and review feedback, plus optional web fallback in Tutor (DuckDuckGo → Bing → Wikipedia, or explicit URLs). Online without a key (Offline-keyless providers aside) still summarises local sources and allows web fallback when `ATLAS_WEB_ENABLED=1`.

### Supported providers

Choose a provider in the setup assistant or **Settings → AI & mode**. Each preset fills the endpoint and protocol; **Other model…** lets you type any model ID the service supports.

| Provider | Default endpoint | API format | Starter models |
|---|---|---|---|
| **OpenCode** | `https://opencode.ai/inference/go/openai/v1` (Go) or `https://opencode.ai/inference/openai/v1` (API balance) | Chat Completions, or Responses for `gpt-*` / `codex` models | `deepseek-v4.1-flash` (DeepSeek V4.1 Flash 1214), `deepseek-v4.1-flash-fast` (DeepSeek V4.1 Flash 1214 Fast), `glm-5.3`, `gpt-5.3-codex`, `gpt-6.2-sol` |
| **OpenAI / Codex** | `https://api.openai.com/v1` | Responses | `gpt-6-luna`, `gpt-6.2-sol`, `gpt-5.3-codex` |
| **DeepSeek** | `https://api.deepseek.com` | Chat Completions | `deepseek-flash`, `deepseek-v4-pro` |
| **Z.ai / GLM** | `https://api.z.ai/api/paas/v4` | Chat Completions | `glm-5.4`, `glm-5.3` |
| **Google Gemini** | `https://generativelanguage.googleapis.com/v1beta/openai` | Chat Completions (OpenAI-compatible) | `gemini-helium` |
| **Ollama (local)** | `http://localhost:11434/v1` (editable) | Chat Completions | `qwen3:8b`, `gpt-oss:20b`; API key optional |
| **Custom API** | Your URL (editable) | Chat Completions, Responses or **Custom JSON** | Your model ID; API key optional |

Model catalogs change; the starter lists are editable starting points, not availability guarantees. Only the OpenCode provider has been exercised live in this workspace (Test connection with DeepSeek V4.1 Flash 1214 at High effort on the Go endpoint). The other presets and Custom JSON are covered by automated tests with mocked HTTP and a real round trip to a local stub server — no paid provider accounts were contacted.

**Reasoning effort** — **Model default** (omitted), **Low**, **High** or **Max**. It is sent as `reasoning_effort` on Chat Completions requests (`max` is mapped to `xhigh` in the Responses API). The selector is shown for OpenCode, OpenAI and Custom (Chat/Responses).

**OpenCode plan auto-detection** — Go subscription and API balance share the same key format but bill differently. If OpenCode rejects a request with a billing/entitlement mismatch (HTTP 402/403), Atlas retries the other official endpoint once, remembers the endpoint that worked and explains the switch. Requests to `opencode.ai` send the stable `x-opencode-session: atlas-study-hub` header and an `AtlasStudyHub/1.0` User-Agent. Selecting a `gpt-*` model on OpenCode suggests the API-balance endpoint automatically.

**How credentials are handled**

- Keys are stored **only in your local SQLite database** (`settings` table, plaintext — protect the `data/` folder) or supplied through `.env` for OpenCode. They are masked in every API response (`oc_••••5678`, or `••••` for very short values) and never sent back to the browser.
- A saved key is scoped to its provider **and** endpoint. The only exception is the two official `https://opencode.ai/…` OpenCode endpoints, which share the key. Switching provider or changing a Custom/Ollama/OpenCode endpoint clears the saved key unless you paste a new one in the same save; changing the host of a typed-but-unsaved key clears the field with a notice.
- Upstream error bodies are never returned to the browser (some providers echo credentials in error details); Atlas reports the HTTP status with a short hint instead. Redirects are not followed on AI requests.
- **Save and test** saves the selected provider and sends a short test prompt. The result appears in the same form. Your unsaved name, study limit and exam schedule stay in place.
- AI providers receive the prompts and the document excerpts that Atlas includes for the chosen feature (Tutor sources, uncertain setup files when opted in, uploaded paper text for review analysis).

### Use a subscription instead of an API key

Four providers use the official command-line tool you're already signed into, so a ChatGPT, Claude, OpenCode or Google AI plan works without an API key:

| Provider | Tool | Install | Sign in |
|---|---|---|---|
| **Codex · ChatGPT plan** | `codex` | `npm install -g @openai/codex` | `codex login` |
| **Claude Code · Claude plan** | `claude` | `curl -fsSL https://claude.ai/install.sh \| bash` | `claude`, then `/login` |
| **OpenCode · your OpenCode sign-ins** | `opencode` | `curl -fsSL https://opencode.ai/install \| bash` | `opencode auth login` |
| **Antigravity · Google plan** | `agy` | `curl -fsSL https://antigravity.google/cli/install.sh \| bash` | `agy login` |

Pick one in the setup assistant or **Settings → AI & mode** and press **Save and test**. Atlas looks for the tool on `PATH` and in the usual install folders (`~/.local/bin`, `~/.opencode/bin`, `/opt/homebrew/bin`, …). Model defaults to the plan's default; Claude Code also offers `sonnet`, `opus` and `haiku`, and **Other model…** takes any ID the tool accepts.

How Atlas runs them (`backend/app/local_cli.py`):

- Each answer is one non-interactive run in an empty temporary folder. Atlas never reads or copies the tool's credentials.
- The agent's own tools are switched off, because prompts include text from uploaded files and web pages: Claude Code runs with `--tools ""` and no MCP servers; Codex with `--ignore-user-config` (no MCP servers) and a read-only sandbox that refuses approvals; OpenCode with a private `--standalone` server whose config disables every tool and denies every permission. Antigravity has no switch that removes all tools, so it runs in plan mode with its sandbox, where headless runs refuse anything that needs approval.
- `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY` are removed from the tool's environment so it uses your subscription rather than API billing.
- Replies take a few seconds longer than a direct API call (roughly 3–8 s in testing).
- Like the Python lab, this is off unless Atlas listens on loopback or `ATLAS_ALLOW_LOCAL_CLI=1` is set, so other devices can't spend your plan. Docker images don't include these tools.

This is meant for your own use on your own computer; check each plan's terms if you want to share access.

### Study boundaries

The original Atlas turns away questions it judges to be off topic or cheating, using a word list, and limits generated code to eight lines. This fork switches that off: it's a single-person revision app, and the list also blocked ordinary exam practice such as marking a full answer. The helper functions stay in [`study_policy.py`](backend/app/study_policy.py) so later updates merge cleanly. Your AI provider's own rules still apply.

### Custom API JSON format

For **Custom API → Custom JSON**, Atlas sends exactly what you describe:

```json
{
  "body": {
    "model": "$model",
    "messages": "$messages",
    "max_tokens": "$max_tokens",
    "temperature": "$temperature"
  },
  "response_path": "choices.0.message.content",
  "key_header": "Authorization",
  "key_prefix": "Bearer "
}
```

- `body` (object, max 16 KB serialised) must contain `$messages` (a whole chat-message array) or `$prompt` (a plain-text transcript). Optional placeholders: `$model`, `$max_tokens`, `$temperature`. Other values are sent as written.
- `response_path` is a dotted path to the reply text; numeric segments index arrays (e.g. `result.0.answer`).
- `key_header` is one of `Authorization`, `X-API-Key`, `api-key`, `x-goog-api-key`; `key_prefix` is `Bearer `, `Token ` or empty. Leave the key blank for unauthenticated endpoints.
- Template keys that look like secrets (`api_key`, `authorization`, `token`, `secret`, `password`, …) are rejected because the template is shown in Settings — put credentials in the API key field.
- Endpoint URLs must be `http://` or `https://` without embedded credentials, query strings or fragments.

### `.env` fallback

`.env` (ignored by git) is optional. For OpenCode it can provide `OPENCODE_API_KEY`, `OPENCODE_MODEL` (default `deepseek-v4.1-flash`), `OPENCODE_BASE_URL` (default Go endpoint) and optional `OPENCODE_GO_BASE_URL` / `OPENCODE_API_BASE_URL`. Values saved in Settings override `.env`; the environment key is only used for the OpenCode provider pointed at an official `opencode.ai` endpoint. Other providers are configured in the app only. See `.env.example` for every variable (`ATLAS_DATA_DIR`, `ATLAS_HOST`, `PORT`, `ATLAS_MAX_GB`, `ATLAS_WEB_ENABLED`, `ATLAS_JINA_READER`, `ATLAS_ALLOW_CODE_RUN`, `ATLAS_ALLOWED_HOSTS`, `ATLAS_ALLOWED_ORIGINS`, `ATLAS_FRONTEND_DIST`).

The **sidebar divides Unit 3 and Unit 4 into two dedicated tabs** (purple for Unit 3, blue for Unit 4), with a **Shared** section underneath for **Library** and **Tutor**. Switching tabs scopes Overview, Learn, Practice, Post-exam review, Grades and the Next Session card to the active unit; on phones a compact `U3 | U4` switcher sits in the top bar. The sidebar can also be minimised to a 78 px icon rail (with `U3`/`U4` micro toggles) beside the Atlas breadcrumb; the preference is remembered across reloads. On phones/tablets the sidebar becomes a slide-out drawer.

---

## What is inside

| Page | What it does |
|---|---|
| **Overview** | Unit-scoped greeting (neutral when no name is set), next session countdown for the active unit (or an **Add exam dates** prompt when none are scheduled), today’s plan (with a quick toggle for all tasks), **streak, daily quests, level and badges**, module progress, **Study log**, active unit grade card, continue-learning, recent practice and files. Matching plan tasks tick automatically. |
| **Library** | Apple Finder-inspired split layout with color-coded sidebar & mobile rails, collapsible **Folder** view and sortable 6-column **List** view, bottom Path Bar, client + server **SHA-256 duplicate protection**, **ZIP archive contents explorer** + pack filter, and **universal Inbox textbooks** searchable from any unit. **PDFs open in a built-in PDF.js viewer** with **Extracted text** and **Re-index text** controls. Fresh installs start empty. |
| **Learn** | 13 short modules (55 bite-size cards) and 17 examiner-report insights across Units 3 & 4, filtered to the active unit tab (with a quick switch for all modules). Each card has a quick check. |
| **Practice** | Unit-scoped workspace grid: **Unit 4** highlights Flowchart builder, Test Plan lab, Python lab (mini IDE) and Exam questions (15 past-paper scenarios + generated papers); **Unit 3** highlights the four dedicated workspaces (PID, Gantt & cost, Checkpoint report, Sponsor email). Traps and Flashcards work across both units. Every check returns **1–10** with specific fixes and saves the attempt. |
| **Post-exam review** | Grid per unit (your reviews with PDF thumbnails, progress, and an upload tile), scoped to the active unit tab with a **Both** toggle. Click a review → detail page with **Mistakes / Your paper / Add mistakes** tabs. Upload a past paper or marked script, or add mistakes manually. |
| **Tutor** | Powered by the **Atlas Revision Guide** teaching skill (`backend/app/skills/revision-guide/SKILL.md`): teaches directly from confirmed files, general Inbox textbooks, built-in lessons and examiner insights with worked examples and one-question-at-a-time checks. Context-aware follow-up retrieval, BTEC acronym expansion, smart web fallback when local sources are insufficient, and strictly units-only when offline. Saves conversations. |
| **Grades** | Units 3 & 4 (single-unit when opened from the active unit tab; both on bare `/grades`). Enter a reported total or a full breakdown (Unit 4: six activities; Unit 3: Part A/B); a saved total takes priority over an old breakdown until you save a changed breakdown. Live what-if sliders, partial-score states, boundaries and “where your marks are hiding” links. |
| **Settings** | **Open setup**, Light/Dark/System theme, optional name (can be cleared), daily cap, pause today (local date), five editable exam session slots (undated until you add them), **AI & mode** (Offline/Online, provider, model, endpoint/plan, effort, API key, Save, Save and test, Remove key), library/storage paths and inbox scanner. |

### Keyboard shortcuts

- **Undo / Redo everywhere:** `⌘Z` / `⇧⌘Z` on Apple devices and `Ctrl+Z` / `Ctrl+Y` (or `Ctrl+Shift+Z`) on Windows/Linux. Both primary modifiers are accepted (never together), so external keyboards and cross-device habits work. Typing bursts are grouped into one undo step and Redo replays them; the managed history covers every text field and textarea — Tutor composer, test-plan cells, Unit 3 workspaces, flowchart labels, grades, settings, provider/setup forms, search boxes — and keeps React-controlled drafts in sync. Browser/touch “Undo” actions from the text menu use the same history.
- **Python editor:** CodeMirror keeps its own history with the same chords (`⌘Z`/`⇧⌘Z` on Apple, `Ctrl+Z`/`Ctrl+Y`/`Ctrl+Shift+Z` elsewhere).
- **Flowchart builder:** the same shortcuts undo and redo graph edits — adding, connecting, moving, deleting, relabelling and resetting shapes/connections — without touching pan or zoom. Label typing is grouped per editing burst.
- **Per-device hints:** shortcut labels in the UI are generated for the current device (`⌘K` / `⌘↵ check` on Apple devices, `Ctrl+K` / `Ctrl+↵ check` on Windows/Linux), and the command palette toggle is `⌘K` / `Ctrl+K`.

### Exam sessions

Fresh installations seed five **editable, undated** slots that match the usual BTEC Unit 3 & 4 structure:

| Slot | Default start–end | Date / room |
|---|---|---|
| Unit 4 · Session 1 | 13:15–15:15 | blank |
| Unit 4 · Session 2 | 09:30–11:30 | blank |
| Unit 4 · Session 3 | 09:30–11:30 | blank |
| Unit 3 · Part A | 13:15–16:15 | blank |
| Unit 3 · Part B | 09:30–11:30 | blank |

The January 2027 sessions and rooms are pre-filled; change them in **Settings → Exam sessions**. Blank dates stay hidden from countdowns, the sidebar and the plan phase logic. Ending time must be after the start time. Existing installations keep the dates they entered; blank sessions are filled once on upgrade.

### Daily plan

- **60 minutes/day** by default; choose anything from 15 to 240 in Settings. It never plans past your limit.
- Tasks follow the marks you are losing: recent scores and how many marks each activity carries decide what comes up. Mocks are planned until two days before an exam.
- Outside dated exam sessions the plan mixes ~60% Unit 4 / 40% Unit 3; around dated Unit 4 sessions it focuses on Unit 4 recap, and between Unit 4 and Unit 3 sessions on Unit 3. Without dates it simply builds a balanced Units 3 & 4 plan.
- Miss a day or pause today? Nothing piles up — the plan is generated fresh per day.
- Matching tasks tick automatically once the work is done. Ticking a task by hand is only a reminder and earns no XP.

### Streaks, XP and quests

Everything is worked out by replaying the local study log (`backend/app/game.py`), so past study counts and points can’t drift from the work behind them.

| Earns XP | Amount |
|---|---|
| Answer a flashcard (any rating, once per card per day) | 5, plus 3 if the AI marks it 8/10 or better |
| Avoid an examiner trap (once per trap per day) | 8, plus 4 the first time; a wrong answer earns 2 |
| Every 5 traps right in a row | 10 |
| Check your work (3/10 or better, once per scenario per day) | 10 |
| Raise your best score on a scenario | 4 per mark gained |
| Finish a module / fix a past mistake | 40 / 10 |
| Finish a daily quest | 15 |
| Finish all three quests | a chest worth 20–100 |
| Reach the 60 XP daily goal | 10 |

- **Streak:** 20 XP keeps it going. Every 5 streak days earns a freeze (up to 2) that covers a missed day automatically. Paused days and exam days never break it, and coming back after losing one earns 15 XP.
- **Quests:** three a day: recall, the lab you have passed least often, and a stretch. Once a unit’s last exam has passed, its labs stop appearing.
- **Tutor questions earn nothing**, and neither does repeating the same card, trap or score on the same day.

### Typed flashcards

Type your answer, press Enter, then say how it felt while the AI marks it out of 10. The AI's mark counts for 75% of when the card comes back and your rating for 25%, so your rating can move the result by one step at most. Marking sends the card and your answer to the AI provider you chose. In Offline mode, or if the AI fails, your rating is used alone.

### Focus blocks

| | Quick bursts | Deep session |
|---|---|---|
| Length | 15 or 20 minutes | 25 minutes + 5 break, or 50 + 10 (20 after every fourth block) |
| Pays | 15, 20, 30, then 40 coins per 15 minutes | 25 or 50 coins × 1, 1.25, 1.5, 2 |
| To keep the bonus | Leave 45 minutes between bursts | Take the whole break, then start within 15 minutes |

A block pays only if at least 10 XP of work was saved during it, and up to 300 minutes a day. The timer keeps running if you close the tab.

### Coins and Gambling

XP measures study and can’t be bought or gambled. **Coins** come from study, quests, blocks and random lucky drops (about one action in seven; twice as likely on new cards, first-time traps and lab checks).

- **Seven games:** Reels, Crash, Blackjack, Roulette, Mines, Plinko and the Climb. Each round needs a play, earned every 10 XP, and takes any stake up to all in.
- **Luck** rises with study and falls with each play. It moves the average return from about 75% to 98%, so no game pays better than studying. The odds and payouts shown are the real ones, and nothing is nudged towards a near miss. Rules live in `backend/app/games.py`.
- **Back yourself** bets up to 250 coins on your next traps, check or block, at odds in your favour. Each bet is available once a day.
- **Shop:** double coins, streak freezes, effect and sound packs, and real-life treats you price yourself.
- The games shut during focus blocks and from 23:00 to 06:00. Change or switch off the closing time, sound and effects at the bottom of the Gambling page. Effects also follow the device’s reduced-motion setting.

There is no real money anywhere in Atlas.

---

## Clean exam questions & generated past-paper scenarios

### Exam questions tab

Practice → **Exam questions** replaces walls of text with a clean exam sheet:

- **Context** in one short paragraph.
- **Key facts in bold** as separate scannable cards (limits, validation rules, formula, edge cases).
- **Band data** in at-a-glance cards when a scenario has bands.
- **What the examiner asks** as numbered tasks with mark badges.
- **Mark scheme & examiner notes** collapsed in a `<details>` panel until opened.
- Curated questions cover Unit 4 Activities 1, 3, 4 and 5 and Unit 3 Parts A and B; the side list switches between them without reloading.

The same `ScenarioBrief` component renders the brief inside the Flowchart, Test Plan and Python labs — collapsed behind **Show brief & key facts** so the interactive workspace stays above the fold.

### Generated exam papers from the Unit 4 past-paper bank

**Generate new exam paper** (or **New scenario** inside Flowchart builder, Test Plan lab and Python lab) calls `POST /api/practice/generate`. Instead of always making another solar-panel quote, it rotates fairly through a bank of **15 Unit 4 scenarios** (least-used topic next, never repeating the previous one):

- **Solar Quotation** — the original generated variant with fresh limits, bands, panel counts, power outputs and prices.
- **Real past-paper topics:** Currency Exchange (Jan 2019), Pizza Calculator (Jun 2019), Property Agency Commission (Jan 2020), Student Test Results (Jan 2021), Lawn Work (Jan 2022), Password Rating (Jun 2022), Supercar Hire (Jan 2023), Parcel Calculator (Jun 2023), Computer Games Scores (Jan 2024), Mobile Phone Price (Jun 2024), Username Password Generator (Jan 2025), Race Times (Jun 2018), Primary Maths Quiz (Jun 2025) and Typing Speed (Jan 2026).

Each generated paper includes a Unit 4 brief with real scenario data/rules, five Activity 1–5 tasks and mark scheme notes, plus a linked **Unit 3 project scenario** (client, system, budget, go-live date, users, team absence, second Part B issue, success criteria).

**New papers are checked every time.** `GET /api/practice/exam` and `POST /api/practice/generate` scan the Library database and `data/materials` inbox, so a past-paper ZIP/PDF uploaded through Library or dropped into the bulk inbox is picked up on the next page load/generation without restarting. Known papers confirm their built-in topic/series; a genuinely new paper becomes an **Unseen past paper** scenario with its extracted brief facts and its own key. The Exam questions tab shows the detected paper count, all available topics and a **Check papers** button.

**Linked labs:**

1. **Flowchart builder** — topic-specific rubric checks inputs, validation, calculations, outputs and BCS structure against the scenario brief.
2. **Test Plan lab** — topic-specific case checks for normal, abnormal, boundary and bad-data tests, plus specificity and coverage scoring.
3. **Python lab** — runnable input/output tests, sample examples and static checks for every topic except Primary Maths Quiz and Typing Speed (where random questions/timing do not suit deterministic auto-tests); a reference solution scores 10/10 for each supported topic.
4. **Unit 3 scenario** — clean exam sheet for PID/Gantt/checkpoint/email practice.

Generated scenarios persist in SQLite (latest 30 per kind; latest 3 shown as chips per lab, latest 6 bundles in Exam questions) so you can revisit them across restarts. The `pytest` suite covers generation of every template, rotation through all 15 topics, unseen-paper detection, and reference grading.

## The labs (and how scoring works)

All practice checks are deterministic, run locally, save to SQLite, and return a **score out of 10** plus checks with exact fixes. Nothing is graded on a curve.

### Accidental clears & restore

- **Unit 3 workspaces, Test plan and Python lab:** pressing **Clear** / **Reset starter** keeps a per-scenario backup of what was replaced. A **Restore cleared work** (or **Restore previous code**) button appears next to the action, survives a page reload, and brings the draft (and any feedback shown with it) back with one click; the small × dismisses the backup. Restoring puts the draft back in local auto-save.
- **Flowchart builder:** resetting the canvas or the review draft is recorded in the flowchart undo history — press `⌘Z` / `Ctrl+Z` (the confirmation toast shows your device’s shortcut) to restore it.
- **Checklist layout:** result checklists are designed to wrap long labels and fix hints inside their cards; the Unit 3 sticky results rail scrolls internally with full-height cards (no overlapping checklist/history cards), and the flowchart Result/Checks panels scroll their own content. Covered by the Playwright layout suite at desktop, phone and compact widths.

### Python lab (mini IDE)

A CodeMirror 6 editor with Python syntax highlighting, line numbers, a console, stdin box and attempt history. Five scenarios build from the skills in the Unit 4 specification:

1. **Hello, solar customer** — input/print basics.
2. **Validate roof length (5–15 m)** — `while`, `try/except ValueError`, range checks.
3. **Roof area → panels, power & price** — single `if/elif` chain, formatting, the exact totals (£5,060 / £5,840 / £8,520 / £9,300).
4. **Full solar quote** — validation for length & width, one band, itemised quote, append to `quotation.txt`. The checker runs **two separate executions in the same folder** to prove the second quote is appended, not overwritten.
5. **Debug the broken quote** — prompt outside loop, no `ValueError` handling, separate `if`s causing duplicate quotes.

Checks combine hidden/sample I/O tests (stdout matches, exact quote counts, forbidden output, files created with correct content) with static AST/regex checks (loop, exception handling, `elif`, append mode, informative comments, prompt inside loop). Reference solutions are tested at **10/10**; starters score **1–3/10**.

`Run` executes your code in a throwaway temp folder with a 3-second timeout and a minimal environment. `Check my work` runs the scenario tests. Every attempt saves the code and feedback so you can reload it.

The code runs as your user, so Atlas guards it in layers (`backend/app/sandbox_boot.py`, `python_runner.py`):

- an **audit hook** that refuses to read files outside the run folder and the Python installation (so `data/atlas.db`, `.env` and your home folder are out of reach), to write outside the run folder, to open sockets, to start processes or to load `ctypes`;
- **resource limits** on macOS/Linux: CPU time, 8 MB per file (which also caps console output), 64 open files, no child processes and, on Linux, 1 GB of memory. Windows gets the wall-clock timeout only;
- **network exposure**: Run and Check are switched off unless Atlas listens on loopback or `ATLAS_ALLOW_CODE_RUN=1` is set.

Python audit hooks are defence in depth, not a hard sandbox — determined code can get around them — so keep the runner on a machine only you can reach.

### Progress logging & persistence

Every meaningful action is written straight to SQLite (`PRAGMA synchronous=FULL`, WAL) and is independent of Offline/Online mode:

- **Lessons** — answering a quick check and pressing **Next/Finish** saves immediately with a retry (up to 3 attempts) and a visible **Saving… / Saved / Not saved — retry** indicator. `cards_done` means *cards finished*, so resuming opens the next card. A completed module reopens on its completion screen, and completion never moves backwards.
- **Flashcards** — every rating is stored in `flashcard_reviews` immediately (`today` and `saved` counters persist across reloads), and the deck keeps the next-due state. The header shows `due · new · scheduled` and `rated today · saved`.
- **Daily plan** — ticks are stored in `plan_completions`. They tick **automatically** when you:
  - finish the day’s `/learn/...` module,
  - rate enough flashcards for the recall task (e.g. 6 Unit 4 cards),
  - get a matching **Check my work** at 6+ (8+ for Python / `py-full`), or
  - answer 3 correct traps in the matching unit.
  Manual circle toggles still work, and nothing double-ticks.
- **Study log** — `/api/progress` returns persistent counters (lessons, cards, flashcards today/total, attempts, avg score, traps mastered, plan ticks) and the latest 15 activity entries; the Dashboard renders the same data.
- **Tests never touch your real data** — pytest runs in a temporary `ATLAS_DATA_DIR`, Playwright spawns disposable servers with temporary databases, and preview mode uses `.atlas-preview/data`. No app code clears progress tables on seed/restart.

### Flowchart builder — fullscreen endless sheet

The flowchart behaves like a Visio-style sheet instead of a boxed canvas:

- **The sheet fills the workspace** below the compact Practice toolbar (about 1140 × 800 px at 1440 × 950) and has no right-hand sidebar. **Fullscreen** uses the browser Fullscreen API (falling back to a fixed overlay) for a true 100 vw × 100 vh sheet; **Esc** exits.
- **Endless pan & zoom** — drag any empty part of the sheet to pan (or hold Space / middle-mouse); two-finger scroll pans; **Ctrl/⌘ + scroll** zooms at the pointer; the zoom pill has −, %, +, **Fit** and clicking the % resets to 100%. Node coordinates are no longer clamped to a 980 × 660 box.
- **Scroll where the pointer is** — wheeling over any floating overlay (the Result checklist, Checks, Brief, Inspector, scenario palette or action bars) scrolls that panel/toolbar under the pointer instead of panning the sheet behind it; panel scrolling is contained (reaching an end never hands the wheel to the canvas or page) and supports touch panning. Wheeling over the open sheet still pans it, and Ctrl/⌘+scroll zooms there.
- **Everything else is a floating overlay** — no layout pushing:
  - top-left: scenario picker (opens scenarios + **New scenario**) and the shape palette; in review mode a compact review pill with **Review** back and reset;
  - top-right: **Brief**, **Checks** (live count), **Result** (saved score), **History**, **Inspect**, primary **Check my work**, and fullscreen;
  - right slide-over panel for Brief / Scenarios / Inspector / Checks / Result / History (glass, closes with X or Esc);
  - bottom-centre **quick edit pill** when a shape or line is selected (edit label inline, Yes/No/Blank for edges, link, inspect, delete);
  - bottom-right zoom controls; bottom-left hint.
- **All existing behaviour kept:** pointer-driven BCS shapes (start/end pills, process, decision, input/output, document, database, connector), 4-side attachment ports, port-drag or **Link to…** connections, orthogonal rounded routing, decision exits auto-labelled Yes/No (no third exit), live checks, rubric scoring, attempt history, drafts auto-saved per scenario/review, generated scenarios, and **Review mode** (focus shapes highlighted, selected and centred).
- **Check my work** also auto-ticks the matching daily-plan task on a 6+ score and dispatches `atlas:progress-updated`.
- **Legacy sample review:** profiles that already contain the built-in `rev-u4-flowchart` review can open its 25-shape editable draft with highlighted focus shapes; fresh installations have no seeded reviews.

### Test Plan lab

Editable table (`Normal / Abnormal / Extreme`, purpose, test data, expected, actual, comments). The checker validates:

- 8+ filled tests and all three data types,
- each band with correct panel count and total (8→£5,060, 12→£5,840, 16→£8,520, 20→£9,300),
- abnormal length below 5 and above 15, width below 3 and above 5 (explicit `length …` / `width …` values only, so prices/areas don’t cause false positives),
- bad data-type test (`abc` etc.),
- boundary/extreme rows,
- specific purposes and expected results rather than “error”/“works”.

### Unit 3 workspaces

Four guided workspaces matching the mark allocations:

- **Project Initiation Document** (22 marks): business case, SMART objectives, scope in/out, concrete deliverables, constraints with justification, scenario-specific risks with matrix + contingency, stakeholders & communication plan.
- **Gantt, resource & cost plan** (14 marks): 8+ dated tasks, lifecycle ordering with testing before go-live, resource allocated on every task, milestones, labour costs with hours × rate, hardware/software/training/contingency, and arithmetic check that itemised costs add to the TOTAL line.
- **Project Checkpoint Report** (8 marks): progress vs plan, issues log using the Part B issues, action/owner/date/status, quality review, lifecycle review, transferable lessons.
- **Sponsor email** (22 marks): subject/greeting, progress vs objectives, evaluated success criteria with evidence, supported performance judgements, lifecycle links, forward-looking recommendations, professional close.

### Writing lab, costing, mocks and Beat the examiner

- **Writing lab** (Unit 4): pseudocode, testing evidence and evaluation, on past-paper scenarios. Drafts save as you type.
- **Costing** (Unit 3): a new made-up project each time. Work out hours, dates, costs and the total, with the working shown after each step.
- **Timed mock**: a whole paper in the real sittings (Unit 4: 3 × 2 h; Unit 3: 3 h + 2 h), or a short version at a third of the time. Answers save as you go, and the Tutor is locked while a sitting runs.
- **Beat the examiner**: guess the band a real student answer got, then see what the examiner said. Both units have it. Unit 4 answers are read from the examiner reports in your Library, so add those first. Unit 3 answers are pictures in the reports, so they only appear once they've been typed up into `data/marked_examples.json`. They are marked in parts, such as the risk table or the lessons in an email, and each part is its own round.

Written answers, including the four Unit 3 workspaces, are marked by your AI provider against paraphrased mark-scheme bands. Your answer, the brief and up to six marked answers are sent to it. With AI off, you mark mocks yourself, and Unit 3 workspaces only get a structure check worth at most 5 out of 10.

**How far to trust the marks:** the prompt was written using Unit 4 answers that Pearson examiners had marked, then checked on 44 it hadn't been adjusted to. On those, marks were out by about 16% of the marks available on average, and 38 of the examiner's marks fell inside the ranges Atlas now shows (the ranges were set using the same 44). Pseudocode, test plans and code are the most reliable. Evaluations are the least: weak ones often come out 2 or 3 marks too high, and one worth 3 got 9. Claude Opus made much the same mistakes as GPT, so a different model is unlikely to fix this. Unit 3 was checked on 38 extracts from five examiner reports: also about 16% out on average, with 32 inside the ranges, which were set using the same 38. Strong Unit 3 work tends to come out too low (emails by 4 or 5 marks on average) and weak work too high. Cost plans haven't been checked. The reports mostly print good and poor answers, so middling work is barely tested. Flowcharts are always marked by you. Use the feedback to find what to fix, not to predict a grade.

### Examiner traps & flashcards

- **12 traps** drawn directly from examiner-report warnings (6 Unit 4, 6 Unit 3), one at a time with instant explanations.
- **22 flashcards** (14 Unit 4, 8 Unit 3) with Again / Hard / Good / Easy spaced repetition.

---

## Post-exam review

Sidebar → **Post-exam review** (`/review`) is a calm, question-first workflow rather than a second dashboard.

### Landing grid → detail page with tabs

- **`/review`** is a grid per unit (Unit 4 · 31771H and Unit 3 · 31770H). Each review is a visual tile with a **PDF thumbnail rendered by PDF.js** (fallback icon for non-PDFs), title, `x/y fixed`, marks at stake and a progress line. A dashed tile lets you upload a paper/script for that unit. Below is a thumbnail grid of **Past papers, scripts & examiner reports** from your library.
- **`/review/:id`** is a focused detail page with three tabs:
  - **Mistakes** — status filter, clean collapsible cards written directly to you (“What you did → Why it cost marks → How to fix it”), with practice routes and relearn links.
  - **Your paper** — the PDF (or image/text fallback) opens **inline** in the PDF viewer, with download/new-tab actions.
  - **Add mistakes** — AI analysis card + the manual mistake form.
- Legacy `/review?review=rev-…` links redirect to the detail route.

### Upload your own past exams or marked scripts

**Upload paper or script** accepts PDF, DOCX, PPTX, images, TXT, ZIP and more. The file is copied into Library, confirmed under **Post-exam review**, attached to a new review and shown under **Post-exam review uploads**; duplicates are reused via SHA-256. Uploading from a unit opens that upload as a new review; removing an uploaded review keeps the file in Library. Existing Library files can be linked via `POST /api/review/link`. Unreadable or image-only files are stored gracefully — analysis asks for notes or a text-readable script, and manual mistakes always work.

### AI analysis + manual review

- **Add mistakes → Read my paper with AI**: with Online mode and a configured provider, Atlas sends the uploaded text + notes with your chosen model and effort and asks for up to 6 strict-JSON mistake cards **written in the second person**, quoting evidence. Routes/lesson IDs are sanitised server-side; failures fall back gracefully.
- **Offline mode** shows a clear note and an **AI settings** button; **Online without a key** explains how to add one. Manual mistake cards work either way.
- Each card shows **What you did → Why it cost marks → How to fix it** (collapsible; starts collapsed). Status buttons switch **Not fixed → Practising → Fixed**, updating `x of y fixed`, marks recovered, and your XP. Uploaded reviews have **Remove review**.
- **Manual mistake form**: what you did, topic, marks lost, severity, linked practice, exact evidence, why marks were lost and how to fix it.

### Existing profiles and the sample dataset

Older profiles created with the original personal dataset keep their seeded reviews, marks, submissions and library untouched. Fresh installations start with no reviews, no marks and no files; all of that comes from your own uploads and entries. `atlas/seed_assets/` remains in the repository for the legacy/demo regression fixture (`init_db(run_library_seed=True)` in tests) and is not copied into a new installation.

---

## Library & file ingestion

### Supported inputs

- **ZIP archives** (including nested ZIPs, max depth 4), **whole folders**, and individual files via the Upload modal or setup assistant.
- Or drop files/folders into the **bulk inbox**: `atlas/data/materials/` (its `inbox/` subfolder is scanned too), then press **Scan inbox**.
- Limits: **5 GB total uploaded material**, **1 GB per upload request**; extracted storage guard, 4,000 entries per ZIP, 300 MB per ZIP entry.
- Safety: path traversal (`../`), absolute paths and `__MACOSX` / `.DS_Store` / `._*` / `Thumbs.db` / `desktop.ini` / Microsoft Office `~$*` temp lock files are skipped; encrypted entries are skipped and reported. Original uploads are copied into the managed library — source files in your folders are never moved or modified.
- Duplicate content (SHA-256) is checked both client-side before upload (`POST /api/library/check-hashes`) and server-side on ingestion; duplicates are skipped and counted, and empty duplicate-only packs are automatically cleaned up.

### Readable formats

| Format | How it is read |
|---|---|
| PDF | Text extraction per page via `pypdf`. Scanned/image-only or corrupt PDFs are stored for download with a parse note (no OCR bundled). |
| DOCX | Paragraphs + tables via `python-docx`. |
| PPTX | Slide shapes, tables and speaker notes via `python-pptx`. |
| XLSX / XLSM | Sheet values via `openpyxl` (capped for very large workbooks). |
| RTF | Converted to clean text via `striprtf`. |
| TXT / MD / CSV / JSON / code | Decoded UTF-8/UTF-16/CP1252. |
| XML | MS Project XML parsed into a structured task/resource list; other XML stripped to text. |
| MPP | Best-effort readable extract of task/resource strings (Microsoft Project binary format has no simple cross-platform reader). Export as XML for full structure. |
| Images | Stored and previewable; no OCR. |
| ZIP | Archive kept as a downloadable record; contents recursively extracted and indexed. Invalid archives are kept as downloadable files with a note. |
| Other binaries | Inventoried, downloadable, no text preview. |

Text is cleaned, truncated to **1.2M characters**, chunked into ~1,300-character passages (**up to 750 chunks per file**) and indexed in SQLite for search and Tutor retrieval — with a one-click **Re-index text** button in Quick Look (`POST /api/library/files/{id}/reindex`) to upgrade older indices of large textbooks. Multi-unit textbooks and general IT references automatically stay in **Inbox (General)** so Tutor can retrieve them whether you filter by All, Unit 3 or Unit 4. Opening any ZIP in Quick Look shows the list of extracted files inside it (with clickable links and a **Filter Library to this ZIP** action). A top-level archive with no unit signal of its own inherits the dominant unit of the files extracted from it.

### Sorting — AI suggests, you confirm

Every uploaded file gets a suggested **Unit (Unit 3 / Unit 4 / Inbox) → Assignment → Topic → Document type → Confidence → Reason**.

- Heuristics run immediately (filename, folder path and first part of the content). A generic `Marks.pdf` is no longer assumed to belong to Unit 4: explicit unit IDs (`Unit 3`, `U3`, `31770`, `Unit 4`, `U4`, `31771`) and score scales (`/66`, `/68`) decide; with no signal it waits in **Needs confirmation**.
- **Setup assistant imports** use `kind=setup` packs. **Add to Unit 3 / Unit 4** forces that unit with full confidence. **Sort automatically** confirms only strong Unit 3/Unit 4 matches at **≥ 90% confidence**; uncertain files (including Inbox suggestions) stay pending and must be confirmed or sent to Inbox. Optional AI refinement of uncertain files runs only when the learner ticks the consent checkbox.
- Regular Library uploads keep the manual review flow: new files sit in **Needs confirmation** until you press **Confirm into Unit …**, **Confirm all**, or edit the fields. With Online AI configured, **Finalize** can refine pending/inbox files per pack (strict JSON, validated server-side) and falls back silently to heuristics on any error.
- **Folder view** groups the library by Unit → Assignment (collapsible); **List view** shows a sortable 6-column table; a bottom **Path Bar** mirrors the current location. Source packs act as filter chips, and pending files are never auto-confirmed.

### Marks extraction

`GET /api/setup/imports` returns confirmed setup files and suggested marks extracted locally from readable text:

- Recognises explicit scores with valid denominators (`24/68`, `39/66`, `20/36`, `9/10`, `4/6`, etc.) written as `n/max` or `n out of max`, ignoring targets/boundary examples and dates.
- Labels map to Unit 4 activities (flowchart, pseudocode, test plan, program, testing, evaluation) and Unit 3 parts (Part A, Part B).
- A complete breakdown can be suggested together with its sum; a reported total takes precedence over partial components. Ambiguous, contradictory or wrong-unit reports get a lower confidence and never auto-fill.
- Only a single suggestion at ≥ 90% confidence prefills an empty unit; every suggestion stays editable and manual input always wins. Scanned images and corrupt reports produce no suggestions and no errors.
- Saved totals and breakdowns are separate: a reported total takes priority over existing component marks until a changed breakdown is saved.

---

## Grades

Only Units 3 and 4 are modelled, starting blank on a fresh installation.

- **Unit 4** (68 marks): six activity rows (Flowchart 10, Pseudocode 10, Test plan 6, Program 24, Testing evidence 6, Evaluation 12) with sliders + numeric inputs, or a single **reported total**. Changing components previews a what-if total; **Save marks** persists the breakdown and replaces the reported total with the partial or complete sum. Saving a total keeps any old breakdown rows stored but gives the total priority; opening a breakdown and saving it unchanged never clears the recorded total (in both Grades and the setup assistant).
- **Unit 3** (66 marks): Part A (/36) and Part B (/30), or a single reported total. Drag/type to see your projected total and grade; **Save Unit 3 marks** persists the breakdown.
- Distinction targets use a safety buffer above recent boundaries: **55/68 Unit 4**, **46/66 Unit 3**. Grade badges use the latest June 2026 boundaries (Unit 4: D 55, M 41, P 27, N 13; Unit 3: D 41, M 30, P 20, N 10). Three recent series are shown in the boundary table. A partial Unit 4/3 breakdown shows a partial score and no grade until complete.
- “Where your marks are hiding” orders Unit 4 components by lost marks and links straight to the matching lab or lesson.

---

## Tutor

- The [Atlas Revision Guide](backend/app/skills/revision-guide/SKILL.md) tells the selected model to teach directly from uploaded PDFs, textbooks, lessons and examiner reports. Expect a concrete next step, a short practice example and one question at a time.
- Short follow-ups such as *“What do I write up?”* carry the topic and unit forward. Atlas expands common acronyms such as PID and OOP during search. Open **Sources** under the answer to see the specific references it cites.
- **Smart web fallback:** when **Web** is on, Atlas is in Online mode, and local sources are missing/weak (or you include an explicit URL / ask to search online), Atlas searches the web (DuckDuckGo HTML → Bing HTML → Wikipedia API fallback with BTEC acronym expansion; explicit URLs fetched directly; only public internet addresses are fetched, and each redirect is re-checked) and adds readable `[W1]…` title chips. Strong local matches skip unnecessary web calls.
- **Token budget scaling:** scales output token limits (`2200` default/low, `4096` high, `6144` max) so reasoning models do not truncate the visible teaching reply.
- In **Offline** mode it uses only your units and built-in lessons, tells you so, and makes no AI or web requests at all.
- With a configured provider, the model receives relevant excerpts and recent chat. If the reply starts with a file inventory, Atlas asks once for a teaching answer. Provider failures and repeated inventories trigger the local revision guide.
- The local guide uses relevant lesson steps, examiner tips and a practice check where available. Answer with a letter to get feedback. With no matching lesson it can show a short extract or ask for the relevant part of your brief.
- Tutor answers render GitHub-flavoured Markdown (via `remark-gfm`): compact tables render as real tables inside a horizontally scrollable, keyboard-focusable wrapper on phones, alongside task lists, strikethrough and autolinks.
- Responses are tuned for ADHD-friendly revision: short paragraphs, bullets, bold key terms, UK English and £; no audio.

---

## Data, backup & preview isolation

Everything for an installation lives in its data folder (default **`atlas/data/`**):

```
atlas/data/
  atlas.db          # SQLite: files, chunks, lessons, progress, attempts, grades, settings, chats
  library/          # managed copies of uploaded/extracted files
  materials/        # bulk inbox — drop ZIPs/folders here, then Scan inbox
    inbox/
```

Back up or move Atlas by copying that one folder. Override the location with `ATLAS_DATA_DIR`. Never share `atlas.db` or `.env` — they can contain API keys (stored plaintext in the local `settings` table).

**Preview mode** stores everything separately in `atlas/.atlas-preview/data` and builds the UI into `atlas/.atlas-preview/dist`, so it cannot read or modify `atlas/data/`. The production `frontend/dist` is untouched by preview launches.

### Docker / homeserver

A Dockerfile and `docker-compose.yml` are included:

```bash
cd atlas
docker compose up -d --build
```

- One container serves UI + API on port `8000`; `./data` is mounted at `/app/data`. A fresh volume opens the setup assistant.
- Secrets come from `.env` via `env_file` (optional — you can also enter everything in the UI).
- Compose publishes the port on **`127.0.0.1` only** and sets `ATLAS_ALLOW_CODE_RUN=1` for that reason. To open it to your LAN, change the mapping to `"8000:8000"` and decide whether to keep the Python runner on (see the comments in `docker-compose.yml`).
- To reach it from other devices on your home network without Docker:
  ```bash
  ATLAS_HOST=0.0.0.0 ./scripts/start.sh            # Python lab Run/Check are off in this mode
  ATLAS_HOST=0.0.0.0 ATLAS_ALLOW_CODE_RUN=1 ./scripts/start.sh   # only if every device on the network is yours
  ```
  Open it by IP address (`http://192.168.1.20:8000`). To use a host name — a reverse proxy or Tailscale MagicDNS — add it to `ATLAS_ALLOWED_HOSTS`.
- Phone and tablet access is through a browser connected to the running backend (responsive layouts down to 320 px). There is no standalone phone server, no multi-user accounts and no login — one profile per data directory. Do not expose port 8000 directly to the public internet; put it behind Tailscale or your homeserver's authenticated reverse proxy, and keep the Python practice runner on a trusted host.

---

## Architecture

```
atlas/
  backend/                FastAPI + SQLite (stdlib sqlite3)
    app/
      main.py             app, request guards, router registration, static SPA serving
      db.py               schema + helpers
      seed.py             first-run seeding (content, undated exam slots, offline default); legacy/demo opt-in
      seed_content.py     lessons, insights, scenarios, tasks, traps, flashcards, unit metadata
      ingestion.py        ZIP/folder parsing, chunking, heuristics, inbox scanner
      setup_imports.py    setup file listing, conservative mark extraction, starter sorting
      providers.py        provider presets, endpoint/template validation, request/response adapters
      graders.py          flowchart, test-plan and Unit 3 deterministic graders (scenario-parameterised)
      generators.py       solar scenario generator + structured exam briefs (Units 3 & 4)
      past_papers.py      Unit 4 past-paper bank, history/inbox detection, rubrics & Python scenarios
      review.py           post-exam review payload, papers, AI analysis, flowchart editor draft
      review_content.py   legacy seeded review cards and editable flowchart rebuild
      python_runner.py    Python lab execution (resource limits, capped output) + scenario grading
      sandbox_boot.py     audit-hook bootstrap that runs learner code (file/network/process guard)
      security.py         Host (DNS-rebinding) and Origin (cross-site request) guards
      routes/             one APIRouter per area: core, lessons, practice, library, tutor, review
      ai.py               AI runtime (DB settings/.env), Revision Guide skill loader, follow-up retrieval,
                          BTEC acronym expansion, smart web fallback, key scoping, provider requests
      study_policy.py     Shared Tutor topic helpers (the original refusal rules are off)
      skills/
        revision-guide/
          SKILL.md        Atlas Revision Guide active teaching skill loaded by Tutor
      progress.py         persistent progress summaries, flashcard stats & auto-ticking plan tasks
      planner.py          grades (totals or breakdowns), countdowns, daily plan
      flashcards.py       AI marking of typed answers, blended with the learner’s rating
      games.py            rules and odds of the chance games
      game.py             XP, coins, streaks, quests, focus blocks and badges replayed from the logs
      config.py           .env loading, paths, preview overrides, limits
    tests/                pytest suite (setup, providers, AI settings, AI/skill, library, past papers,
                          graders, generators, review, progress, API)
  frontend/               React 18 + TypeScript + Vite + Motion + CodeMirror 6 + PDF.js + lucide-react
    src/
      unitContext.tsx     Unit 3 / Unit 4 tab state, URL auto-sync & route-aware switching
      setup/              Setup, Appearance, Backdrop, StarterFiles, MarksStep, marks.ts, types, setup.css
      components/         Layout, unit-tabs.css, ProviderForm + provider.css, UploadModal, PdfViewer,
                          PdfThumb, PaperViewer, UploadReviewModal, ScenarioBrief, UI kit, toasts
      pages/              Dashboard, Library + library.css, Learn, Lesson, Practice, ReviewHome, ReviewDetail,
                          Tutor, Grades, Settings
      practice/           FlowchartLab (incl. review mode), TestPlanLab, PythonLab, Unit3Lab, ExamQuestionsLab,
                          TrapsLab, FlashcardsLab
      styles.css          design tokens + shell + dashboard + sidebar collapse + mode pill
      pages.css           page/lab/review/PDF/exam-question/settings styles + responsive rules
    e2e/                  Playwright specs (setup, unit-tabs, library, exam-bank, checklists, restore, undo, flowchart-scroll, game, focus, gambling, flashcards)
    playwright.config.ts  chromium desktop, webkit phone (dark), firefox compact (reduced motion)
  seed_assets/            bundled files used by the legacy/demo fixture (not copied on fresh installs)
  scripts/start.py        cross-platform launcher (+ --preview isolation)
  scripts/start.sh        macOS/Linux entry point (delegates to start.py)
  scripts/dev.sh          Vite + uvicorn dev mode (macOS/Linux)
  Dockerfile, docker-compose.yml, .env.example, QUICKSTART.md
```

- **Design:** Two Apple design skills are installed side by side in `.agents/skills/`: `apple-design` (from **dickwu/apple-design-skill** — HIG review/audit, Liquid Glass discipline, accessibility, contrast, typography, content rules) and `emil-apple-design` (from **emilkowalski/skills** — fluid interfaces, springs, interruptibility, momentum, direct manipulation). Both were used for the onboarding and provider forms: a centred rounded macOS-style window, small determinate progress bar, directional horizontal step transitions (opacity-only with reduced motion), macOS-style light/dark/system previews, SF Pro/system stack, opaque content surfaces with the alpine backdrop restricted to the window surround, 44 px touch targets on small layouts, visible keyboard focus rings, inline errors with `aria-invalid`/`aria-describedby`, and WCAG AA contrast-checked tokens (light secondary 7.3:1 on surface / 6.7:1 on surface-2, red 5.4:1, green 5.8:1, accent text 5.7:1; dark secondary 8.4:1, red 6.3:1, green 7.9:1, accent text 8.3:1; white on the action blue 5.6:1 light / 5.3:1 dark).
- **Sidebar & navigation:** the sidebar collapses to a 78 px icon rail via the button beside the breadcrumb (state persists in `localStorage`); the top bar shows a live **Offline / Online / Online · no key** pill and a one-click mode switch. On narrow screens the sidebar stays a drawer.
- **Single profile, local by design:** API keys are masked in every response. Intended for local use or a private network/reverse proxy.

### Network safety

Atlas has no login, so it limits who can talk to it instead (`backend/app/security.py`):

- **Host check.** Requests must use `localhost`, a loopback or other IP address, or a name in `ATLAS_ALLOWED_HOSTS`. This blocks DNS rebinding, where a website points its own domain at `127.0.0.1` to reach Atlas from your browser.
- **Origin check.** `POST`/`PUT`/`PATCH`/`DELETE` requests from a browser must come from Atlas's own origin, the Vite dev server (`:5173`) or `ATLAS_ALLOWED_ORIGINS`. Requests marked `Sec-Fetch-Site: cross-site` are refused. Scripts and `curl` without an `Origin` header still work.
- **No CORS.** The interface is served from the same origin (and proxied by Vite in development), so no other site can read Atlas's responses.
- **Python lab** runs code only when Atlas is bound to loopback or `ATLAS_ALLOW_CODE_RUN=1` is set (see [Python lab](#python-lab-mini-ide)).
- **Tutor fetching** refuses loopback, private, link-local and `.local` addresses, so a pasted link cannot make Atlas read your router or other local services.

### Tests

```bash
# From the repository root
cd backend
uv run --frozen python -m pytest -q

# Browser tests
cd ../frontend
npm ci
npx playwright install chromium webkit firefox
npm run test:setup          # builds into dist-test, then runs Playwright

# Full production build
npm run build
```

- **Backend** tests cover fresh installs, existing profiles, transactional saves, Library imports, ZIPs, report extraction and grade calculations. Provider tests check all seven presets, custom JSON against a local HTTP stub, key scoping and masking, error redaction and offline behaviour. The suite also exercises grading, practice generators, reviews, progress, lessons, flashcards and study plans.
- **Browser** tests run in desktop Chromium (1366×820), dark mobile WebKit (390×844) and compact Firefox with reduced motion (320×568). Each case starts an isolated server with a temporary database and cleared credentials. Tests cover the setup journey, file confirmation, PDF extraction, conflicting and partial reports, zero and blank marks, draft persistence, offline Tutor, custom JSON and connection results in Settings.
- Additional layout auditing was run during development against a fresh profile across 8 pages + reopened setup at 6 viewport/theme combinations (desktop/tablet/phone/320 px, light/dark): zero horizontal overflow and zero console/page errors.

---

## Known limits & notes

- **No OCR** for scanned PDFs or images; they are stored, viewable and downloadable, but scanned text is not extracted for Tutor/AI or marks detection. Corrupt or unreadable reports never block setup — they simply yield no suggestions.
- **Provider catalogues and live availability:** starter model IDs may change or require access on your account; type any model ID with **Other model…**. Only OpenCode was verified live here (Test connection → `OK` from DeepSeek V4.1 Flash 1214 at High effort on the Go endpoint). OpenAI/Codex, DeepSeek, Z.ai/GLM, Gemini and Ollama routing, payloads and error handling are tested with mocks; Custom JSON/Chat is additionally tested against a local stub server. No paid credentials for the other providers were used.
- **Platforms:** the macOS launcher (`scripts/start.sh --preview`), cross-platform `scripts/start.py`, production build and preview isolation were verified on this Mac. Windows and Linux code paths (venv paths, `npm.cmd`, Python runner environment, path handling) are implemented and covered by unit-level logic, but were not run on physical Windows or Linux machines or physical phones. Phone/tablet layouts were verified in WebKit/Chromium viewports.
- **Key storage:** keys are stored unencrypted in local SQLite (`settings` table) or `.env` for OpenCode; use full-disk protection and never commit `.env` or `data/`.
- **Offline vs online:** Offline mode blocks all AI and web requests in the backend (`chat_completion`, `web_search`, Tutor, AI sorting and review analysis all short-circuit). Online mode without a key still allows web search in Tutor (if `ATLAS_WEB_ENABLED=1`) and summarises local sources.
- **PDF viewer** is PDF.js 4.10 loaded locally with its worker bundled by Vite; no external CDN. Supports page navigation/jump, zoom 35–320%, fit-width, rotation, keyboard arrows/+/− and internal scrolling.
- **Infinite generator, now a general Unit 4 past-paper bank:** every Unit 3 and Unit 4 generated paper uses the same deterministic template/rubric format (no AI needed). Unit 4 rotates fairly across the solar variant and 14 real past-paper topics — Currency Exchange, Pizza Calculator, Property Agency Commission, Student Test Results, Lawn Work Calculator, Password Rating, Supercar Hire, Parcel Calculator, Computer Games Scores, Mobile Phone Price, Username Password Generator, Race Times, Primary Maths Quiz and Typing Speed. Each generated paper checks the Library and `materials/inbox` on every request; new past-paper PDFs/ZIPs are matched to a built-in topic or become an "Unseen past paper" scenario with extracted brief facts. Flowchart and test-plan labs grade topic-specific rubrics; Python lab scenarios cover every topic except Maths Quiz and Typing Speed (where random questions/timing make deterministic auto-tests unsuitable). Generated Unit 4 scenarios are generated exam sheets/tasks, not arbitrary open-domain free-text graders; generated Unit 3 scenarios are exam sheets linked to the Unit 3 workspaces (no automatic free-text grader for generated Unit 3 answers).
- **Legacy flowchart draft** is a faithful rebuild from extracted PDF text, not an original-file round-trip (25 shapes/27 connections); it exists only in profiles that already hold the original seeded review.
- **MPP** is a best-effort readable string extract; **Project XML** gets full task/resource parsing. `.pub` and legacy `.doc/.ppt` are inventoried/downloadable but not parsed.
- **Browser uploads** are sent one file at a time within a pack; for very large collections use the `materials/` inbox folder.
- **Single profile:** one learner profile per data directory; there is no multi-user authentication. Exam sessions are pre-filled with one centre's January 2027 timetable; change them in Settings if yours differs.
- **Sound effects only:** no spoken audio or recorded lessons, and effects can be switched off on the Gambling page. **Units 3 & 4 only** — other coursework units are parked in Inbox.
