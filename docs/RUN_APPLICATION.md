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

## 6. Multi-Cloud Production Deployment Guide (Cloudflare Pages + Railway + Hugging Face + Modal)

Configure the settings below directly in each cloud dashboard (note: Railway legacy Config-as-Code `railway.toml` is deprecated, so enter build/start/health settings in the Railway UI alongside `Dockerfile`).

### 6.1 Cloudflare Pages — Frontend SPA (`frontend/`)
- **Root Directory**: `frontend`
- **Build Command**: `npm run build`
- **Output Directory**: `dist`
- **SPA Routing & Headers**: [frontend/public/_redirects](file:///frontend/public/_redirects) (`/* /index.html 200`) and `_headers` copy cleanly into `dist/`. Zero Vercel dependencies.
- **Required Env Variable**: `VITE_API_BASE_URL=https://<your-railway-backend-domain>`
*(Platform-independent container option: `frontend/Dockerfile` + `frontend/nginx.conf.template` also run standalone on Railway if preferred.)*

### 6.2 Railway — Backend API, Background Worker & Managed PostgreSQL (`main` branch)

| Service | Root Directory | Builder | Start Command | Notes |
|---|---|---|---|---|
| **PostgreSQL** | *(Managed DB)* | Railway Postgres 17 | Managed | Link `DATABASE_URL` into Backend API & Worker (`postgres://` / `postgresql://` auto-normalized to `postgresql+psycopg://`). |
| **Backend API** | `/` | `Dockerfile` (`python:3.12`) | `sh -c "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"` | **Replicas: 1**, Memory: 1 GB, Healthcheck `/ready` (`120s` timeout), Public Domain enabled. |
| **Workflow Worker** | `/` | `Dockerfile` (`python:3.12`) | `python -m scripts.worker` | Same repo/branch, no public domain, HTTP healthcheck disabled. |
| **LiveKit CPU Voice Worker** *(optional)* | `/` | CPU Python (`requirements-voice.txt`) | `python -m voice.livekit_worker start` | Optional separate worker calling Modal GPU TTS (`TTS_REMOTE_URL`); never required for Text/PDF MVP startup. |

Run migrations and idempotent seeding explicitly before serving traffic (never in Docker image build):
```bash
python -m alembic upgrade head
python -m scripts.seed_database
```
For durable PDF binary archival on **Backend API**: keep **Replicas = 1**, attach one **Railway Volume** at `/data/submissions`, and set `SUBMISSION_STORAGE_DIR=/data/submissions` plus `RAILWAY_RUN_UID=0`.

### 6.3 Hugging Face Hub & Modal GPU — Egyptian Arabic TTS (Optional Voice Phase)
- **Weights & Upstream Licenses (`scripts/download_model.py`, `TTS_MODEL_PATH`)**:
  - `masterofaudio2077/voicetut-egyptian-tashkeel` (Apache-2.0) — checkpoint & config.
  - `niobures/VoiceTut-TTS` (Apache-2.0) — 4 reference speakers (`Omar`, `Asmaa`, `Abdelrahman`, `Yasmin`).
  - `k2-fsa/OmniVoice` (code Apache-2.0; **pre-trained `audio_tokenizer` weights `CC-BY-NC` non-commercial**).
- **Modal GPU Service (`voice_agent/modal_tts.py`)**:
  - Persistent `modal.Volume` (`voicetut-egyptian-weights`) at `/weights` (`TTS_MODEL_PATH=/weights`) + L4 GPU (`min_containers=0`, `scaledown_window=120`).
  - Deploy separately from Railway (`modal deploy voice_agent/modal_tts.py`) with Modal secret `voicetut-tts-secrets` (`TTS_REMOTE_API_KEY`).
  - Point the LiveKit worker's `TTS_REMOTE_URL` + `TTS_REMOTE_API_KEY` at the Modal HTTPS endpoint; Railway API & workflow worker remain GPU-free.

### 6.4 Required & Optional Environment Variables (Names Only)
- **Cloudflare Pages (`frontend`)**: `VITE_API_BASE_URL`
- **Railway Backend API & Worker**: `DATABASE_URL`, `DB_POOL_SIZE` (`5`), `DB_MAX_OVERFLOW` (`10`), `DB_POOL_TIMEOUT` (`30`), `LLM_API_KEY` (or `GROQ_API_KEY`), `GITHUB_TOKEN`, `INTERACTIVE_REVIEW` (`true`)
- **Railway Backend API Only**: `CORS_ORIGINS=https://<your-pages-domain>`, `FRONTEND_URL=https://<your-pages-domain>`, `SUBMISSION_STORAGE_DIR=/data/submissions`, `RAILWAY_RUN_UID=0`
- **Optional GitHub OAuth / Voice**: `GITHUB_APP_*`, `GITHUB_OAUTH_REDIRECT_URI=https://<your-backend-domain>/auth/github/callback`, `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, `TTS_REMOTE_URL`, `TTS_REMOTE_API_KEY`
- **Modal (`voicetut-tts-secrets`)**: `TTS_REMOTE_API_KEY`, optional `HF_TOKEN`
