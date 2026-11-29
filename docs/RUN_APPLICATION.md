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
