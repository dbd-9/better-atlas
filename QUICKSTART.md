# Atlas quick setup

Atlas is a local-first revision hub for **Pearson BTEC Level 3 National in Computing** (Unit 3 · 31770H and Unit 4 · 31771H). It runs on your computer, stores everything in one local `data/` folder, and starts in **Offline** mode until you choose a provider.

- **Current release:** [Atlas v1.1.0](https://github.com/danisyntax/atlas/releases/tag/v1.1.0) ([source ZIP](https://github.com/danisyntax/atlas/releases/download/v1.1.0/atlas-v1.1.0-source.zip), [checksums](https://github.com/danisyntax/atlas/releases/download/v1.1.0/SHA256SUMS.txt))
- **Branches:** [`main`](https://github.com/danisyntax/atlas/tree/main) and [`devbranch`](https://github.com/danisyntax/atlas/tree/devbranch) both contain the v1.1.0 updates.
- **Full documentation:** [README](https://github.com/danisyntax/atlas/blob/v1.1.0/README.md)

## 1. Run from the source ZIP (recommended for a new install)

**You need:** Python 3.12 with [uv](https://docs.astral.sh/uv/), plus Node.js 20+ and npm (used to build the interface).

1. Download the [source ZIP](https://github.com/danisyntax/atlas/releases/download/v1.1.0/atlas-v1.1.0-source.zip) and extract it.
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

Use `--branch devbranch` instead if you want the development branch. Both branches include the v1.1.0 updates.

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

Everything except live AI answers and optional web search works fully offline. To use AI, open **Settings → AI & mode** or the setup assistant, choose a provider preset (OpenCode, OpenAI/Codex, DeepSeek, Z.ai/GLM, Google Gemini, Ollama or a custom endpoint), paste your own API key and press **Save and test**. Keys are stored only in your local SQLite database (or `.env` for OpenCode) and are masked in the UI. Check the [provider documentation](https://github.com/danisyntax/atlas/blob/v1.1.0/README.md#offline--online-mode-providers--credentials) for endpoints and custom JSON.

## 6. What’s new in v1.1.0

- **Unit 3 & Unit 4 sidebar tabs:** switch between purple **Unit 3** and blue **Unit 4** tabs (plus a mobile `U3 | U4` top-bar toggle) to declutter Overview, Learn, Practice, Post-exam review and Grades. **Library** and **Tutor** sit in a shared section underneath.
- **Finder-style Library:** color-coded sidebar, Folder + sortable 6-column List views, Path Bar, client + server SHA-256 duplicate protection, ZIP archive contents explorer, and universal **Inbox** textbooks indexed up to 1.2M characters / 750 chunks (with **Re-index text** in Quick Look and automatic skipping of Office `~$*` temp lock files).
- **Atlas Revision Guide Tutor:** active teaching skill that teaches directly from your PDFs and textbooks with worked examples and one-question-at-a-time checks, context-aware follow-up retrieval, BTEC acronym expansion, smart web fallback when local sources are insufficient, and scaled token budgets for reasoning models.

## 7. Past-paper exam scenarios

Open **Practice → Exam questions** and press **Generate new exam paper**. Atlas rotates through real Unit 4 past-paper topics (Currency Exchange, Pizza Calculator, Property Commission, Student Test Results, Lawn Work, Password Rating, Supercar Hire, Parcel Calculator, Computer Games Scores, Mobile Phone Price, Username Password Generator, Race Times, Primary Maths Quiz and Typing Speed) plus the fresh solar-quotation variant. The panel above the papers shows how many Unit 4 papers are detected.

**Upload new papers at any time:** Library → Upload (or drop files into `data/materials/inbox/`) and press **Check papers** or simply generate a paper. The exam API checks the Library and materials inbox on every request, so new ZIPs/PDFs are picked up without restarting. Known past papers map to their built-in topic; an unseen paper becomes a new "Unseen past paper" scenario.

## 8. Backups and important notes

- Back up the whole **`data/`** folder (`atlas.db`, `library/`, `materials/`). It contains your profile, marks, attempts, library files and — in plaintext — any API key saved in Settings. Never commit `data/`, `.env` or `backend/.venv/`.
- Only **one profile per data folder** is supported; there is no login.
- No OCR is bundled for scanned/image-only PDFs.
- Tests: `cd backend && uv run --frozen python -m pytest -q` and `cd frontend && npm run test:setup`.
