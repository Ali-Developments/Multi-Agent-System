# Verification and Reproducibility

## 1. Automated Test Suite & Linting

```powershell
$env:RUN_DATABASE_TESTS='1'
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m ruff check core services agents database api sandbox scripts voice tests main.py
```

The test suite executes deterministic contract, security, voice streaming, and real PostgreSQL integration checks:
- **`tests/test_contracts.py`**: Verifies agent registration, runtime agent replacement, strict Pydantic contract rejection (`extra="forbid"`), QA direct-submission finding schemas (`evaluation_method` and `evidence_type`), role-based permissions (`client`, `pm`, `senior`, `qa`), hidden artifact denial, commit/attempt/requirement completion gates, validated task transitions, and sandbox exit-code classification.
- **`tests/test_security.py`**: Verifies tar archive path traversal and symlink rejection, JUnit all-skipped failure classification, API liveness/authentication, OpenAPI schema coverage for text and PDF submission endpoints, corrupted/non-PDF rejection, PyMuPDF valid and empty PDF extraction (`insufficient_extraction`), SQLite runtime rejection, and repository name validation.
- **`tests/test_database_integration.py`**: Verifies against live PostgreSQL 17 (`127.0.0.1:55432`) that Alembic migrations (`0001` and `0002`) match all SQLAlchemy models, real GitHub project manifests and validated scenarios are seeded, sessions are isolated per user, requirement versions and event keys are unique, and the direct text + PDF submission endpoints enforce ownership, reject corrupted and oversized (>10 MB) PDFs, increment `attempt_number` across revisions, and prevent stale submission approvals.
- **`tests/test_voice_streaming.py`**: Verifies the approved Egyptian Voice Engine profile (`Abdelrahman`, 32 steps, guidance 2.0, `masterofaudio2077/voicetut-egyptian-tashkeel`), role validation, SSE public text streaming, and truncated stream detection.

## 2. Live End-to-End Multi-Agent Verification

```powershell
.\.venv\Scripts\python.exe -m scripts.verify_agents
```

This script executes the complete direct submission lifecycle against live PostgreSQL, real pinned TinyDB source files (`msiemens/tinydb` at `811910ccf6eeb84a76bf5fdd8ce36800737edf22`), and the live configured LLM provider (`openai/gpt-oss-20b`):
1. Creates a controlled integration developer account and session.
2. Runs **Client Agent** and **PM Agent** onboarding to explain requirements and persist a `Task`.
3. Executes a **Client Agent** clarification turn and verifies idempotent request replay.
4. Executes a **Senior Engineer Agent** repository-aware mentoring turn (`read_file` on `tinydb/operations.py`).
5. Submits an intentionally incomplete **Text Submission** (Attempt 1) and runs `submission_graph` (QA -> Senior -> Transition -> PM), verifying revision feedback (`status = "changes_requested"`, `revision_count = 1`).
6. Generates and uploads a multi-page **PDF Submission** using PyMuPDF, verifies page-level text extraction (`extraction_status = "extracted"`), runs the multi-agent review workflow (`submission_graph`), and persists the rubric `Evaluation` and `SkillProfile` records.
7. Writes full evidence to `artifacts/live-agents.json`.
