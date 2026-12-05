# Linux Setup (Fedora / any systemd Linux)

The Windows PowerShell scripts in `scripts/*.ps1` still work on Windows. This page covers the bash equivalents. They were verified on Fedora with Docker, `uv`, and Node 22.

## Prerequisites
- **uv** (Python manager): `curl -LsSf https://astral.sh/uv/install.sh | sh`. The repo pins **Python 3.12** in `.python-version`. Don't use a newer system Python (3.14/3.15), because some wheels (psycopg-binary, PyMuPDF) may not exist for it yet; uv downloads 3.12 for you.
- **Docker** with the compose plugin (or **Podman** with `podman compose`) for PostgreSQL 17.
- **Node.js 20+** and npm for the frontend.
- Optional: `psql`.

## First-time setup
```bash
scripts/dev_setup.sh
```
This creates `.venv` (Python 3.12), installs the backend with `test` and `voice-api` extras, creates `.env` from `.env.example` if it's missing, and runs `npm ci` in `frontend/`.

Then edit `.env` and set at least `LLM_API_KEY` (or `GROQ_API_KEY`). Without it, every agent call fails. Set `GITHUB_TOKEN` (a read-only token is enough) to avoid GitHub's 60-requests/hour anonymous limit when agents read repository files.

## Daily use
| Command | What it does |
|---|---|
| `scripts/dev_up.sh` | PostgreSQL 17 on `127.0.0.1:55432` → `alembic upgrade head` → seed → API `:8000` → worker → Vite `:5173`. Options: `--no-frontend`, `--no-worker`, `--skip-seed`. |
| `scripts/dev_down.sh` | Stops the API, worker and Vite started by `dev_up.sh`. Add `--db` to stop the PostgreSQL container too (data is kept). |
| `scripts/run_tests.sh` | ruff + pytest. Enables DB tests automatically when PostgreSQL is reachable. Extra args go to pytest. |
| `scripts/db_reset.sh --yes` | **Deletes all local data**: drops the schema, migrates to head, seeds. |

Logs go to `logs/api.log`, `logs/worker.log` and `logs/frontend.log`; PIDs to `logs/pids/` (gitignored).

URLs: API docs at http://127.0.0.1:8000/docs, UI at http://127.0.0.1:5173. The UI proxies `/api` to the API.

## Getting a bearer token
Either `POST /auth/register` with `{"name": "Dev"}` (returns `token`), or:
```bash
.venv/bin/python -m scripts.create_user --name "Dev"
```

## Known limitation: empty ticket list on a fresh database
Seeding leaves every scenario as `draft` unless `artifacts/scenario-<id>.json` exists. That file is produced by `scripts/validate_scenario.py`, which needs private tests that are not in the repo. Until roadmap decision D-04 / Stage 2 lands, you can make one scenario visible **in your local database only**:
```bash
docker compose exec -T postgres psql -U workplace -d workplace -c "update scenarios set status='available' where id='344c3c04-b91e-57bd-b2fd-cbd530f6467f'"
```
(That ID is TINY-3, `setdefault`. Re-seeding does not undo it; `scripts/db_reset.sh` does.)

## Voice (optional)
Voice needs LiveKit credentials and the VoiceTut GPU model in its own Python environment. Point `TTS_PYTHON_EXE` at that interpreter; `voice_agent/config.py` also finds `.venv/bin/python` inside the VoiceTut directory on Linux. Start the worker with:
```bash
.venv/bin/python -m voice.livekit_worker dev
```
See `docs/VOICE_ENGINE.md`.

## Troubleshooting
- **`ruff` reports ~119 errors.** You have a ruff version older than this config. `pyproject.toml` now pins the rule set (`E4, E7, E9, F`); reinstall with `scripts/dev_setup.sh`.
- **Port already in use.** `dev_up.sh` skips starting the API or Vite if `:8000`/`:5173` is taken; stop the other process first.
- **SELinux denials on container bind mounts** (only relevant to the QA sandbox later): add `:Z` to the mount or run that container with `--security-opt label=disable`.
