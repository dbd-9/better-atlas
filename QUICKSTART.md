# Atlas quick setup

Atlas is a local-first revision hub for **Pearson BTEC Level 3 National in Computing** (Unit 3 · 31770H and Unit 4 · 31771H). It runs on your computer, stores everything in one local `data/` folder, and starts in **Offline** mode until you choose a provider.

- **Current stable release:** [Atlas v1.2.1](https://github.com/danisyntax/atlas/releases/tag/v1.2.1) ([source ZIP](https://github.com/danisyntax/atlas/releases/download/v1.2.1/atlas-v1.2.1-source.zip), [checksums](https://github.com/danisyntax/atlas/releases/download/v1.2.1/SHA256SUMS.txt))
- **⚠️ Pre-release (testing only, seriously unstable and buggy — not a release):** [Atlas v1.3.0-unstable](https://github.com/danisyntax/atlas/releases/tag/v1.3.0-unstable) on `devbranch`
- **Branches:** [`devbranch`](https://github.com/danisyntax/atlas/tree/devbranch) contains the v1.3.0-unstable pre-release (testing only — not a release); [`main`](https://github.com/danisyntax/atlas/tree/main) remains at v1.1.0.
- **Full documentation:** [README](https://github.com/danisyntax/atlas/blob/v1.2.1/README.md)

## 1. Run from the source ZIP (recommended for a new install)

**You need:** Python 3.12 with [uv](https://docs.astral.sh/uv/), plus Node.js 20+ and npm (used to build the interface).

1. Download the [source ZIP](https://github.com/danisyntax/atlas/releases/download/v1.2.1/atlas-v1.2.1-source.zip) and extract it.
2. Open a terminal in the extracted `atlas` folder and run the launcher:

```bash
# macOS / Linux
./scripts/start.sh

# macOS / Linux / Windows (cross-platform)
uv run --no-project --python 3.12 scripts/start.py
```

3. Open **http://127.0.0.1:8000**.

The launcher creates `backend/.venv`, installs the locked Python dependencies, installs the frontend dependencies when needed, builds the UI and starts the server. On a brand-new data folder Atlas opens the **four-step setup assistant** (your name/appearance, Offline or Online provider, starter files or ZIPs, and marks).

- **Windows:** use the cross-platform launcher above from PowerShell or Command Prompt. If `uv` is not on `PATH`, install it from [docs.astral.sh/uv](https://docs.astral.sh/uv/).
- **Different port:** `./scripts/start.sh --port 8010` or `uv run --no-project --python 3.12 scripts/start.py --port 8010`.
- **Reuse an existing build:** add `--no-build` after the first run.

## 2. Install from a git checkout

```bash
git clone --branch main https://github.com/danisyntax/atlas.git
cd atlas
./scripts/start.sh
```

Use `--branch devbranch` instead if you want the development branch, which contains the unstable v1.3.0-unstable pre-release (not a release).

### Upgrading an existing checkout

```bash
git pull
cd frontend && npm ci && cd ..
uv sync --frozen --no-install-project --directory backend
./scripts/start.sh
```

Your `atlas/data/` folder (database, managed library and materials inbox) is kept. Stop the old server before restarting so the new backend code is loaded.

## 3. Try it without touching your real data (safe preview)

```bash
./scripts/start.sh --preview
# or on any platform:
uv run --no-project --python 3.12 scripts/start.py --preview
```

Open **http://127.0.0.1:8001**. Preview mode uses `.atlas-preview/data` and `.atlas-preview/dist`, clears `OPENCODE_API_KEY`, and never touches `atlas/data/` or the production build. Use `--port 8002` if 8001 is already in use.

## 4. Docker / homeserver

```bash
docker compose up -d --build
```

Open **http://127.0.0.1:8000**. The container mounts `./data` at `/app/data`; copy `.env.example` to `.env` if you want file-based secrets. Compose publishes the port on `127.0.0.1` only. For LAN access change the mapping in `docker-compose.yml` to `"8000:8000"` (or run without Docker using `ATLAS_HOST=0.0.0.0`) — only do this on a trusted network or behind Tailscale / an authenticated reverse proxy (there is no login). On a LAN the Python lab's Run/Check stay off unless you set `ATLAS_ALLOW_CODE_RUN=1`; host names other than IP addresses need `ATLAS_ALLOWED_HOSTS`.

## 5. Connect an AI provider (optional)

Everything except live AI answers and optional web search works fully offline. To use AI, open **Settings → AI & mode** or the setup assistant, choose a provider preset (OpenCode, OpenAI/Codex, DeepSeek, Z.ai/GLM, Google Gemini, Ollama or a custom endpoint), paste your own API key and press **Save and test**. Keys are stored only in your local SQLite database (or `.env` for OpenCode) and are masked in the UI. Check the [provider documentation](https://github.com/danisyntax/atlas/blob/v1.2.1/README.md#offline--online-mode-providers--credentials) for endpoints and custom JSON.

## 6. ⚠️ Unstable pre-release — v1.3.0-unstable (not a release)

> **Warning:** v1.3.0-unstable on `devbranch` is a **pre-release**, **seriously unstable and buggy**. It is not a release — v1.2.1 remains the current stable release.

- **Apple.com redesign of the whole site:** SF typography, flat surfaces, hairline borders, pill buttons, floating glass sidebar and top bar, redesigned Dashboard hero, Learn, Practice, Grades, Review, Tutor, Library, Settings, HoldMyHand and Gantt chrome (light and dark).
- **Pseudocode teacher panel:** Watch mode now explains each block in plain English beside the pseudocode — What this part does → code snippet → line by line → your turn → worked example.
- **Pearson-style practice papers:** practice booklets look like real exam papers (Myriad Pro, page frames, boxed headings, marks headers, worked examples) and stay clearly labelled as Atlas-authored practice.
- **Gantt Watch builds from blank:** an empty chart becomes a schedule step by step (calendar, first task, effort, resource, duration, cost, dependency, remaining work packages, milestone, forecast/conflict, export).
- **Teacher and redesign skills installed:** `teacher-skill` (English) and `redesign-existing-projects`; the Tutor follows the Teacher Skill loop.

## What’s new in v1.2.1

- **Undo/redo fixed:** Cmd/Ctrl+Z, Shift+Cmd/Ctrl+Z and Ctrl+Y work on the flowchart canvas and in the pseudocode editor (with visible Undo/Redo buttons), and in test plan, PID, evaluation and annotation text fields.
- **Four connection dots back:** drag from any of the four dots on a flowchart shape to another shape to add an arrow (click-to-connect fallback for touch). New shapes avoid overlaps and the inspector.
- **Practice papers show their own scenario:** Car rental, Cinema bookings, Hotel reservations, Parcel collection, Sports competition and the Unit 3 practice projects each render their own booklet instead of typing-speed text; Choose labels them as Atlas practice families.
- **Better teaching, less clutter:** each Unit 4 typing step has its own reason, two progressive hints, a check and the matched paper quote (new Hint button in Guided). Review now shows your submitted answer beside the worked answer. Offline Tutor answers greetings such as “hi” and “teach me” with a topic menu instead of the refusal.
- **Small screens:** Guided flowchart and Gantt scroll and keep a usable working height instead of collapsing.

### Also in v1.2.0

- **HoldMyHand standalone learning app (`/holdmyhand`):** Choose/Resume → Work → Review with a compact app bar, optional Paper reading, explicit Watch teaching frames and **Where to look while coding** guidance in Guided Python.
- **Roomier flowcharts with straight arrows:** nodes have generous spacing, arrows stay straight and only turn when needed, retries and loop-backs use clean lanes, and Watch frames the active branch with its destination.
- **More practice families:** Unit 4 Parcel collection, Cinema bookings, Hotel reservations, Car rental and Sports competition; Unit 3 School network upgrade, Cinema booking platform, Hospital appointments system and Retail stock-management rollout — each with reviewed code, tests, test plan, evaluation and rubric feedback.
- **Unit 3 Gantt Studio & Settings:** full-width Microsoft Project-style Gantt workspace with budget suggestions and Undo; searchable 10-section Settings centre; optional reminder-only timer.
- **Interactive Python, offline packs & sync:** bounded genuine interactive runs, offline Pyodide, queued sync with conflicts, and fixes for Exam gating, popup dismissal, translucent highlights and paper annotation alignment.

## 7. Past-paper exam scenarios

Open **Practice → Exam questions** and press **Generate new exam paper**. Atlas rotates through real Unit 4 past-paper topics (Currency Exchange, Pizza Calculator, Property Commission, Student Test Results, Lawn Work, Password Rating, Supercar Hire, Parcel Calculator, Computer Games Scores, Mobile Phone Price, Username Password Generator, Race Times, Primary Maths Quiz and Typing Speed) plus the fresh solar-quotation variant. The panel above the papers shows how many Unit 4 papers are detected.

**Upload new papers at any time:** Library → Upload (or drop files into `data/materials/inbox/`) and press **Check papers** or simply generate a paper. The exam API checks the Library and materials inbox on every request, so new ZIPs/PDFs are picked up without restarting. Known past papers map to their built-in topic; an unseen paper becomes a new "Unseen past paper" scenario.

## 8. Backups and important notes

- Back up the whole **`data/`** folder (`atlas.db`, `library/`, `materials/`). It contains your profile, marks, attempts, library files and — in plaintext — any API key saved in Settings. Never commit `data/`, `.env` or `backend/.venv/`.
- Only **one profile per data folder** is supported; there is no login.
- No OCR is bundled for scanned/image-only PDFs.
- Tests: `cd backend && uv run --frozen python -m pytest -q` and `cd frontend && npm run test:setup`.
