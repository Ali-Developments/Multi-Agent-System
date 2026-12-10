# Complete Installation & Setup Guide (`docs/SETUP.md`)

This guide walks a new developer through cloning, configuring, and installing the complete **Agentic AI Virtual Software Workplace Simulator** stack—backend, PostgreSQL 17 database, React 19 frontend, and the optional Egyptian Arabic Voice Engine.

---

## 1. Prerequisites & Supported Versions

| Component | Supported Version | Purpose |
| :--- | :--- | :--- |
| **Git** | `2.40+` | Cloning the repository |
| **Python** | `3.11+` (verified on `3.13.5`) | FastAPI backend, LangGraph agents, PyMuPDF, Alembic |
| **Node.js & npm** | Node `20+` (`npm 10+`) | React 19 + TypeScript + Vite 6 frontend |
| **Docker Desktop** | Latest stable | PostgreSQL 17 container (`127.0.0.1:55432`) & optional QA sandbox |
| **PostgreSQL** | `17` (via `docker-compose.yml`) | Primary relational store (SQLite is rejected by `core/config.py`) |
| **uv** *(optional)* | Latest | Running local Graphify MCP server (`uv run --with graphifyy==0.9.123`) |
| **NVIDIA GPU + CUDA** *(optional, Voice TTS only)* | CUDA 12.x, >= 6 GB VRAM (verified on RTX 4060, ~2.3 GB peak VRAM) | Local `masterofaudio2077/voicetut-egyptian-tashkeel` GPU synthesis |

---

## 2. Clone the Private Repository

> **Access Requirement**: `Ali-Developments/Multi-Agent-System` is a **private** repository. Ensure your GitHub account has been granted collaborator access and you are authenticated via `gh auth login` or SSH/HTTPS credentials.

```powershell
git clone https://github.com/Ali-Developments/Multi-Agent-System.git
cd Multi-Agent-System
```

---

## 3. Backend Setup (FastAPI + PostgreSQL + Agents)

### Step 3.1 — Create Virtual Environment & Install Dependencies
```powershell
# Creates .venv, installs requirements.txt (-e .[test] + defusedxml), and copies .env.example -> .env
.\scripts\setup.ps1
```

If you are running only the FastAPI backend + workflow worker in production, install the default package dependencies (`defusedxml` and `livekit-api` are now included in primary runtime dependencies). To install the CPU LiveKit voice worker dependencies separately without GPU/PyTorch packages:
```powershell
uv sync --extra voice-worker
```

### Step 3.2 — Configure `.env` (Local Only; Production Uses Process Environment)
Open `.env` at the repository root and set at minimum your `LLM_API_KEY` (or `GROQ_API_KEY`):
```ini
DATABASE_URL=postgresql+psycopg://workplace:workplace@127.0.0.1:55432/workplace
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173
LLM_API_KEY=your_groq_or_openai_compatible_api_key
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=openai/gpt-oss-20b
```
*(In production, `.env` is not required; standard `postgres://` and `postgresql://` `DATABASE_URL` strings are normalized automatically to `postgresql+psycopg://`, and `CORS_ORIGINS` must list explicit comma-separated `http(s)://` origins without wildcards.)*

### Step 3.3 — Start PostgreSQL 17, Run Migrations & Seed Catalog
Ensure **Docker Desktop** is running, then run:
```powershell
# 1. Start PostgreSQL 17 on 127.0.0.1:55432
docker compose up -d postgres

# 2. Apply Alembic migrations (0001_foundation -> 0002_direct_submissions)
.\.venv\Scripts\python.exe -m alembic upgrade head

# 3. Seed company ("Nile Software Systems"), real GitHub project manifests, and validated TinyDB scenarios
.\.venv\Scripts\python.exe -m scripts.seed_database

# 4. Optional: create a CLI/Swagger developer account and print its bearer token
.\.venv\Scripts\python.exe -m scripts.create_user --name "Junior Developer"
```
> **Note**: When using the React web frontend (`http://127.0.0.1:5173`), you can register directly in the UI onboarding screen (`POST /users`)—no manual token creation is required.

### Step 3.4 — Verify Backend Health & Tests
```powershell
$env:RUN_DATABASE_TESTS='1'
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m ruff check core services agents database api sandbox scripts voice tests main.py
```

---

## 4. Frontend Setup (React 19 + TypeScript + Vite 6)

```powershell
cd frontend

# 1. Install exact pinned dependencies from package-lock.json
npm ci

# 2. Optional: override backend proxy target if FastAPI is not on 127.0.0.1:8000
# By default, vite.config.ts proxies /api -> http://127.0.0.1:8000
# To override: $env:VITE_API_BASE_URL='http://127.0.0.1:8000'

# 3. Verify TypeScript + production bundle build
npm run build

# 4. Start Vite development server (http://127.0.0.1:5173)
npm run dev
```

---

## 5. Egyptian Arabic Voice Engine Setup (Optional)

The simulator runs completely in **Text & PDF mode** without Voice AI. To enable live Egyptian Arabic WebRTC voice meetings across all four AI coworkers (`client`, `pm`, `senior`, `qa`):

### Step 5.1 — LiveKit Cloud / Server Credentials
1. Create a free LiveKit Cloud project (or self-hosted LiveKit server).
2. Add `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` to `.env`.
3. Add `GROQ_API_KEY` to `.env` for Groq Whisper STT (`16 kHz PCM16`).

### Step 5.2 — VoiceTut Egyptian Tashkeel Model & Speaker Assets
> **Important**: Model weights (`models/`) and reference speaker audio are **excluded from Git** via `.gitignore`. Cloning the repository does not download multi-gigabyte checkpoints.

1. Set up a dedicated CUDA Python environment (kept separate from `.venv` to isolate PyTorch/OmniVoice dependencies) with `livekit-agents`, `silero` VAD, and the VoiceTut/OmniVoice runtime, and point `TTS_PYTHON_EXE` in `.env` to that Python executable.
2. Download the approved Egyptian Arabic TTS checkpoint from Hugging Face:
   - **Model ID**: `masterofaudio2077/voicetut-egyptian-tashkeel`
   - **Approved Inference Profile**:
     - Reference speaker: `Abdelrahman`
     - Inference steps (`num_step`): `32`
     - Guidance scale: `2.0`
     - Cached `VoiceClonePrompt`
     - Natural sentence-only segmentation (`. ! ? ؟ \n`)
3. Place the reference speaker audio/prompt asset where `voice_agent/` expects it (or configure the model cache under `models/`), and set `HF_HUB_OFFLINE=1` once cached if running offline.

### Step 5.3 — Start & Verify Dynamic Voice Worker
```powershell
# Start FastAPI with livekit-api installed, then start the LiveKit worker:
.\scripts\start_voice.ps1
```
In the browser (`http://127.0.0.1:5173/voice`), select any coworker (**Mohamed Mahmoud**, **Salma**, **Ali**, or **Ziad**) and click **Join <Name>'s voice room**. The backend mints a JWT for `workplace-<session_id>-<role>` and `VoiceEngine.for_room()` routes the room dynamically while sharing a single persistent GPU `VoiceTutWorkerClient`.

---

## 6. Environment Variables Reference

Never commit `.env` or expose server secrets in `frontend/` (`VITE_*` variables are public in browser bundles).

| Variable | Owner | Required | Purpose | Safe Example | Where to Obtain |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `DATABASE_URL` | Database / Backend | **Yes** | PostgreSQL SQLAlchemy connection string (`postgres://` and `postgresql://` normalize to `postgresql+psycopg://`) | `postgresql+psycopg://workplace:workplace@127.0.0.1:55432/workplace` | `docker-compose.yml` / Railway PostgreSQL |
| `CORS_ORIGINS` | Backend API | Optional (Prod: **Yes**) | Comma-separated allowed HTTP(S) CORS origins (no wildcards) | `http://localhost:5173,http://127.0.0.1:5173` | Frontend deployment URL |
| `LLM_API_KEY` | Backend Agents | **Yes** | OpenAI-compatible API key (falls back to `GROQ_API_KEY`) | `gsk_...` | Groq Console / OpenAI |
| `GROQ_API_KEY` | Backend & Voice STT | **Yes** (if using Groq) | Groq LLM fallback & Whisper Arabic STT key | `gsk_...` | [console.groq.com](https://console.groq.com) |
| `LLM_BASE_URL` | Backend Agents | Optional | OpenAI-compatible base endpoint | `https://api.groq.com/openai/v1` | Provider docs |
| `LLM_MODEL` | Backend Agents | Optional | Chat/tool model identifier | `openai/gpt-oss-20b` | Provider model catalog |
| `GITHUB_TOKEN` | Catalog Scripts | Optional | Read-only GitHub PAT for importing new repos | `github_pat_...` | GitHub Developer Settings |
| `SUBMISSION_STORAGE_DIR` | Submission Service | Optional | Local directory for uploaded PDFs | `artifacts/submissions` | Local workspace path |
| `MAX_PDF_SIZE_BYTES` | Submission Service | Optional | Max PDF upload size in bytes | `10485760` (10 MB) | Policy setting |
| `LIVEKIT_URL` | Voice & Backend | Voice only | LiveKit WebSocket URL | `wss://your-project.livekit.cloud` | LiveKit Cloud Dashboard |
| `LIVEKIT_API_KEY` | Voice & Backend | Voice only | LiveKit server API key | `APIxxxxxxxx` | LiveKit Cloud Dashboard |
| `LIVEKIT_API_SECRET` | Voice & Backend | Voice only | LiveKit server secret & internal worker HMAC key | `your_livekit_secret` | LiveKit Cloud Dashboard |
| `VOICE_BACKEND_URL` | Voice Worker | Voice only | FastAPI base URL for SSE relay | `http://127.0.0.1:8000` | Local backend URL |
| `TTS_PYTHON_EXE` | Voice Worker | Voice only | Path to isolated CUDA Python interpreter for VoiceTut | `C:\path\to\.venv_omnivoice\Scripts\python.exe` | Local GPU environment |
| `QA_IMAGE` | Sandbox Runner | Optional | Docker image for optional PR test execution | `workplace-qa:latest` | `scripts/build_qa_image.py` |
| `VITE_API_BASE_URL` | Frontend | Optional | Override `/api` dev proxy base URL | `/api` | `frontend/.env` |
