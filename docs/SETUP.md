# Local Setup and Exact Runtime Commands

Run all commands from the project root: `D:\Competitions\AOU\Multi-Agent-System`.
Python 3.11+ is required (verified with Python 3.13.5 in `.venv`). Keep the existing GPU voice Python environment (`D:\Competitions\AOU\Simulation work\Egyptian-Voice-AI-Lab\models\.venv_omnivoice\Scripts\python.exe`) separate.

## 1. Environment Configuration (`.env`)

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | `postgresql+psycopg://workplace:workplace@127.0.0.1:55432/workplace` |
| `LLM_API_KEY` | OpenAI-compatible provider key (or set `GROQ_API_KEY`; automatically resolved) |
| `LLM_BASE_URL` | `https://api.groq.com/openai/v1` |
| `LLM_MODEL` | `openai/gpt-oss-20b` (low reasoning effort) |
| `GITHUB_TOKEN` | Optional read-only token for importing additional GitHub repositories |
| `SUBMISSION_STORAGE_DIR` | Controlled local directory for uploaded PDFs (`artifacts/submissions`) |
| `MAX_PDF_SIZE_BYTES` | Maximum PDF upload size in bytes (`10485760` = 10 MB) |
| `TTS_PYTHON_EXE` | `D:\Competitions\AOU\Simulation work\Egyptian-Voice-AI-Lab\models\.venv_omnivoice\Scripts\python.exe` |
| `VOICE_BACKEND_URL` | `http://127.0.0.1:8000` |
| `VOICE_USER_TOKEN` / `VOICE_SESSION_ID` / `VOICE_CONVERSATION_ID` | Session credentials for the LiveKit voice worker |
| `VOICE_ROLE` | Target agent role for voice (`senior` by default) |

## 2. Database Startup, Migrations & Seeding

```powershell
# 1. Start PostgreSQL 17 on port 55432
docker compose up -d postgres

# 2. Apply Alembic migrations (0001_foundation -> 0002_direct_submissions)
.\.venv\Scripts\python.exe -m alembic upgrade head

# 3. Seed company, real GitHub project manifests, and validated scenarios
.\.venv\Scripts\python.exe -m scripts.seed_database

# 4. Create a developer account and receive a bearer token (no GitHub token required)
.\.venv\Scripts\python.exe -m scripts.create_user --name "Junior Developer"
```

## 3. Starting the Backend, Worker, and Voice Engine

```powershell
# Terminal 1: Start FastAPI backend on http://127.0.0.1:8000 (Swagger UI at http://127.0.0.1:8000/docs)
.\scripts\start_backend.ps1

# Terminal 2: Start durable background workflow worker (processes onboarding and TASK_SUBMITTED events)
.\.venv\Scripts\python.exe -m scripts.worker

# Terminal 3 (Optional): Start LiveKit + VoiceTut Egyptian Arabic Voice Worker
$env:TTS_PYTHON_EXE='D:\Competitions\AOU\Simulation work\Egyptian-Voice-AI-Lab\models\.venv_omnivoice\Scripts\python.exe'
$env:HF_HUB_OFFLINE='1'
.\scripts\start_voice.ps1
```

## 4. Interacting with Agents and Submitting Solutions

```powershell
$env:WORKPLACE_TOKEN='YOUR_BEARER_TOKEN'

# Chat with any agent via CLI
.\.venv\Scripts\python.exe -m scripts.cli client SESSION_UUID CONVERSATION_UUID "Explain my scenario requirements"
.\.venv\Scripts\python.exe -m scripts.cli pm SESSION_UUID CONVERSATION_UUID "What is my assigned task?"
.\.venv\Scripts\python.exe -m scripts.cli senior SESSION_UUID CONVERSATION_UUID "Give me a hint on tinydb/operations.py"
.\.venv\Scripts\python.exe -m scripts.cli qa SESSION_UUID CONVERSATION_UUID "Explain the acceptance criteria"

# Submit a direct text solution via curl.exe
curl.exe -X POST "http://127.0.0.1:8000/tasks/TASK_UUID/submissions/text" `
  -H "Authorization: Bearer $env:WORKPLACE_TOKEN" `
  -H "Content-Type: application/json" `
  -d "{\"text_content\": \"def setdefault(field, value): ...\"}"

# Submit a PDF solution via curl.exe
curl.exe -X POST "http://127.0.0.1:8000/tasks/TASK_UUID/submissions/pdf" `
  -H "Authorization: Bearer $env:WORKPLACE_TOKEN" `
  -F "file=@solution.pdf;type=application/pdf"
```
