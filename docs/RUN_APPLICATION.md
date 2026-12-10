# Application Startup & Operations Guide (`docs/RUN_APPLICATION.md`)

Follow this guide to run the complete **Agentic AI Virtual Software Workplace Simulator** locally after completing [`docs/SETUP.md`](SETUP.md).

---

## 1. Quick One-Command Startup (Windows PowerShell)

From the repository root (`D:\Competitions\AOU\Multi-Agent-System`):
```powershell
# Starts PostgreSQL 17, runs Alembic migrations, starts FastAPI (:8000),
# starts the background workflow worker, starts Vite frontend (:5173),
# and optionally starts the LiveKit Voice Worker if LiveKit credentials are configured.
.\scripts\start_all.ps1
```

To safely stop only the processes started by `start_all.ps1` (preserving your PostgreSQL database volume):
```powershell
.\scripts\stop_all.ps1
```

---

## 2. Manual Multi-Terminal Startup (Windows PowerShell)

Start services in the exact order below. Open each command in a separate PowerShell terminal from the repository root.

### Terminal 1 — Database (PostgreSQL 17)
```powershell
docker compose up -d postgres
docker compose ps postgres
```
- **Expected Output**: Container `multi-agent-system-postgres-1` shows `Up (healthy)` on `127.0.0.1:55432`.
- **First-Time Migrations & Seed** (only needed once per fresh volume):
  ```powershell
  .\.venv\Scripts\python.exe -m alembic upgrade head
  .\.venv\Scripts\python.exe -m scripts.seed_database
  ```

### Terminal 2 — Backend (FastAPI API Server)
```powershell
.\scripts\start_backend.ps1
```
- **URLs**:
  - API Base: `http://127.0.0.1:8000`
  - Swagger UI: `http://127.0.0.1:8000/docs`
  - Health Check: `http://127.0.0.1:8000/health` (returns `{"status": "ok"}`)
- **Expected Log**: `Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)`

### Terminal 3 — Workflow Worker (Background Event Processor)
```powershell
.\.venv\Scripts\python.exe -m scripts.worker
```
- **Purpose**: Processes durable `Event` queue jobs (`onboarding`, `submission`) using `FOR UPDATE SKIP LOCKED` and PostgreSQL transaction advisory locks (`pg_try_advisory_xact_lock`).
- *Note*: The frontend also triggers inline execution via `POST /sessions/{id}/onboard` and `POST /submissions/{id}/process`; running `scripts.worker` ensures interrupted jobs automatically resume.

### Terminal 4 — Voice Engine (Optional: LiveKit + GPU VoiceTut)
*(Skip this terminal if running in **Text & PDF-only mode**.)*
```powershell
$env:HF_HUB_OFFLINE='1'
.\scripts\start_voice.ps1
```
- **Expected Log**: `INFO livekit.agents - registered worker {"id": "AW_...", "url": "wss://..."}`
- Uses dynamic room routing (`workplace-<session_id>-<role>`) across all 4 AI coworkers while sharing a single persistent GPU `VoiceTutWorkerClient`.

### Terminal 5 — Frontend (React 19 + Vite 6)
```powershell
cd frontend
npm run dev
```
- **Application URL**: `http://127.0.0.1:5173`
- **Expected Output**: `VITE v6.x.x ready in ... ms -> Local: http://127.0.0.1:5173/`

---

## 3. Text & PDF-Only Mode (No GPU / No LiveKit)

If you do not have an NVIDIA GPU or LiveKit credentials:
1. Run **Terminal 1 (PostgreSQL)**, **Terminal 2 (FastAPI Backend)**, **Terminal 3 (Optional Worker)**, and **Terminal 5 (Frontend)**.
2. All core workflows—Developer Onboarding, Project Catalog, Streaming Chat with all 4 coworkers, Direct Text Submission, PyMuPDF PDF Upload, QA + Senior Multi-Agent Review, Rubric Evaluation, and Skill Profiles—work normally.
3. On the `/voice` page, clicking Join will clearly report `LiveKit is not configured` (`503`) without breaking the rest of the application.

---

## 4. Linux / macOS Equivalent Commands

```bash
# Terminal 1 — PostgreSQL
docker compose up -d postgres
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m scripts.seed_database

# Terminal 2 — Backend
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000

# Terminal 3 — Workflow Worker
.venv/bin/python -m scripts.worker

# Terminal 5 — Frontend
cd frontend && npm run dev
```

---

## 5. Stopping Services & Common Troubleshooting

- **Stop Manual Terminals**: Press `Ctrl+C` in each PowerShell window. Stop PostgreSQL without deleting data via `docker compose stop postgres`.
- **Port `8000` or `5173` Already in Use**: Check owning process via `Get-NetTCPConnection -LocalPort 8000,5173`.
- **PostgreSQL Connection Refused (`55432`)**: Ensure Docker Desktop is running and `docker compose ps` shows `postgres` healthy.
- **`503 Install the voice-api optional dependency` on `/voice/token`**: Install `livekit-api` (`pip install -e ".[test,voice-api]"`) or run the backend with the voice virtual environment on `PYTHONPATH`.
- **Groq Zstd Decoding Error on Windows**: Already handled automatically in `services/llm_factory.py` (`Accept-Encoding: gzip, deflate`).

---

## 6. Production Deployment Guide (Vercel + Railway MVP — Direct Text & PDF)

Phase 3.2 prepares code and configuration artifacts for cloud deployment **only**; cloud provisioning and secret configuration happen separately in Phase 3.3. No `.env` file is required in production (`core/config.py` and `main.py` read process environment variables directly).

### 6.1 Vercel — Frontend Static SPA
- **Framework Preset**: Vite
- **Root Directory**: `frontend`
- **Build Command**: `npm run build` (`tsc -b && vite build`)
- **Output Directory**: `dist`
- **SPA Routing (`frontend/vercel.json`)**: Rewrites non-asset application routes (`/sign-in`, `/auth/complete`, `/tickets/*`, `/sessions/*`, `/home`, `/performance`, `/profile`, and unknown routes) to `/index.html` while keeping `/assets/*` and `/favicon.ico` untouched.
- **Required Env Variable**:
  - `VITE_API_BASE_URL=https://<your-railway-backend-domain>` (point directly at Railway HTTPS rather than Vercel rewrites so SSE agent streams bypass proxy timeouts).

### 6.2 Railway — Backend Image, Commands & Persistent PDF Volume
Both the **FastAPI Web Service** and the **Background Workflow Worker** build from the root `Dockerfile` (`railway.toml` configures `DOCKERFILE` build, `/ready` healthcheck with `120s` timeout, and `ON_FAILURE` restart policy; migrations and seeding are kept out of Docker build steps).

| Role | Exact Command | Notes |
|---|---|---|
| **Pre-Deploy Migration** | `python -m alembic upgrade head` | Run explicitly before starting new backend/worker revisions (`0001` → `0003 (head)`). Supports Railway `postgres://` and `postgresql://` `DATABASE_URL` values via automatic `postgresql+psycopg://` normalization. |
| **Idempotent Catalog Seed** | `python -m scripts.seed_database` | Safe to re-run; seeds validated Git-tracked scenarios as `available` without requiring local `artifacts/scenario-*.json` and without overwriting customized DB rows (use `--overwrite` only when syncing canonical JSON). |
| **FastAPI Web Service** | `uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}` | Default `Dockerfile` CMD. Health probes: `GET /health` and `GET /ready`. **Must run with 1 API replica** while using Railway Volume storage (volumes cannot attach across multiple replicas). |
| **Background Workflow Worker** | `python -m scripts.worker` | Separate Railway service using the same Docker image with overridden Start Command (no HTTP port / no HTTP healthcheck). Polls `agent_events` via `FOR UPDATE SKIP LOCKED` + PostgreSQL advisory locks, with structured exception logging. |
| **CPU LiveKit Voice Worker** *(deferred)* | `python -m voice.livekit_worker start` | **Deferred outside Direct Text/PDF MVP.** Requires `uv sync --extra voice-worker`, LiveKit Cloud, Groq STT, and Modal GPU TTS integration. |

### 6.3 Required & Optional Production Environment Variables (Names Only)
- **Database & Connection Pool** *(API + Worker)*:
  - `DATABASE_URL`: Railway Managed PostgreSQL connection string (`postgres://...` or `postgresql://...`).
  - `DB_POOL_SIZE` (default `5`), `DB_MAX_OVERFLOW` (default `10`), `DB_POOL_TIMEOUT` (default `30`): tune conservatively so `API + Worker` stay below Managed Postgres `max_connections`.
- **PDF Persistent Storage & Single-Replica Rule** *(API Web Service)*:
  - Attach one **Railway Volume** mounted at `/data/submissions`.
  - Set `SUBMISSION_STORAGE_DIR=/data/submissions` (single-replica API only; Railway Volumes are single-service / single-replica).
  - Set `RAILWAY_RUN_UID=0` (required by Railway when a non-root `Dockerfile` user writes to a root-mounted volume).
- **LLM & GitHub API Access** *(API + Worker)*:
  - `LLM_API_KEY` (or `GROQ_API_KEY`): required by `services/llm_factory.py` (Groq default: `LLM_BASE_URL=https://api.groq.com/openai/v1`, `LLM_MODEL=openai/gpt-oss-20b`).
  - `GITHUB_TOKEN`: classic read-only GitHub token to prevent shared cloud IP `60 req/hr` rate-limiting when agents read repository trees/files.
- **Cross-Origin Frontend, OAuth & Optional GitHub App** *(API Web Service)*:
  - `CORS_ORIGINS`: exact comma-separated HTTPS Vercel origin(s), e.g. `https://<your-vercel-domain>` (no wildcards `*`).
  - `FRONTEND_URL`: `https://<your-vercel-domain>` (redirect target after GitHub OAuth).
  - *Optional GitHub Sign-In / PR Setup (keep direct workspace registration enabled when unset)*: `GITHUB_APP_CLIENT_ID`, `GITHUB_APP_CLIENT_SECRET`, `GITHUB_OAUTH_REDIRECT_URI=https://<your-railway-backend-domain>/auth/github/callback`, `GITHUB_APP_ID`, `GITHUB_APP_PRIVATE_KEY`, `GITHUB_APP_INSTALLATION_ID`, `GITHUB_LEARNER_ORG`, `GITHUB_WEBHOOK_SECRET`.
