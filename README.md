# Virtual Software Workplace Simulator

An **Agentic AI Virtual Software Workplace Simulator** built for the **AI Summit 2026 Hackathon**. A human software developer joins a simulated software company (**Nile Software Systems**) staffed by four collaborating AI coworkers—**Client**, **Project Manager (PM)**, **Senior Software Engineer**, and **QA Engineer**—to practice real-world software engineering on authentic open-source codebases.

> **For OpenAI Codex, Google Antigravity & AI Coding Agents**: Start by reading **[`AGENTS.md`](AGENTS.md)**, **[`docs/CODEX_HANDOVER.md`](docs/CODEX_HANDOVER.md)**, and **[`docs/HANDOVER.md`](docs/HANDOVER.md)**, and use **Graphify** (`graphify-out/graph.json` or Graphify MCP) for dependency navigation instead of scanning the full repository.

---

## 1. Problem Statement & Product Vision

### Problem Statement
Junior software developers often struggle to bridge the gap between isolated coding tutorials and real engineering teams. Traditional coding platforms test isolated algorithms with synthetic autograders, while autonomous AI coding assistants write the code *for* the learner rather than building their engineering judgment.

### Product Vision
The **Virtual Software Workplace Simulator** places the human developer inside a realistic multi-agent software company where:
1. The **human developer remains responsible** for designing, writing, testing, and explaining the engineering solution.
2. **Four specialized AI coworkers** collaborate through shared PostgreSQL state, structured LangGraph workflows, typed Pydantic contracts, and role-scoped tools—never acting as four disconnected chatbots or solving the task for the learner.
3. **Real open-source GitHub repositories** provide authentic codebases, commit provenance, and technical constraints.
4. **Direct Text and PDF Task Submissions** (parsed with **PyMuPDF**) allow developers to submit code, technical explanations, and unit test suites directly for multi-agent QA and Senior Engineer review.
5. An independent **Egyptian Arabic Voice Engine** (**VoiceTut Egyptian Tashkeel** + **LiveKit Agents** + **Groq Whisper STT**) lets developers speak naturally in Egyptian Arabic (Masri) with their AI coworkers using the exact same agent brains and conversation memory as text chat.

---

## 2. System Architecture & End-to-End Workflow

```mermaid
flowchart TB
    subgraph Interfaces["Developer Interfaces"]
        UI["FastAPI REST / Swagger UI / CLI"]
        Voice["Independent Egyptian Arabic Voice Engine\n(LiveKit + Whisper STT + VoiceTut CUDA Worker)"]
    end

    subgraph Core["FastAPI & LangGraph Orchestration (main.py, core/)"]
        Auth["SHA-256 Bearer Auth & Session Ownership (api/auth.py)"]
        AgentSvc["AgentService Idempotency & History (services/agent_service.py)"]
        SubSvc["SubmissionService + PyMuPDF Extraction (services/submission_service.py)"]
        DirectGraph["LangGraph direct_graph (Chat & Voice)"]
        SubGraph["LangGraph submission_graph (QA -> Senior -> Gate -> PM)"]
        Registry["AgentRegistry (core/registry.py)"]
    end

    subgraph Agents["Modular AI Coworkers (Strict Public Entrypoints)"]
        Client["Client Agent\nagents/client/entrypoint.py"]
        PM["Project Manager Agent\nagents/pm/entrypoint.py"]
        Senior["Senior Engineer Agent\nagents/senior/entrypoint.py"]
        QA["QA Engineer Agent\nagents/qa/entrypoint.py"]
    end

    subgraph Capabilities["Authorized Shared Services & Persistence"]
        Facade["Role-Scoped AgentServices & Evidence Provenance"]
        EvalSvc["EvaluationService (6-Category Educational Rubric)"]
        PG[("PostgreSQL 17 (:55432)\n15 Relational Tables")]
        GH["Read-Only GitHub API & Pinned Snapshots"]
        Runner["Restricted Docker Sandbox Runner\n(Optional Executable Suites)"]
    end

    UI --> Auth
    Voice -->|Authenticated SSE Stream| Auth
    Auth --> AgentSvc
    Auth --> SubSvc
    AgentSvc --> DirectGraph
    SubSvc --> PG
    SubSvc -->|TASK_SUBMITTED Event| SubGraph
    DirectGraph --> Registry
    SubGraph --> Registry
    Registry --> Client & PM & Senior & QA
    Client & PM & Senior & QA --> Facade
    Facade --> PG
    Facade --> GH
    SubGraph --> EvalSvc
    EvalSvc --> PG
    SubGraph -.->|Optional PR execution| Runner
```

### Real Learner Workflow
1. **Select Scenario & Create Session (`POST /sessions`)**: The learner selects a validated training scenario linked to a real GitHub repository snapshot. The backend creates an isolated session, persists `Requirement` version 1, and triggers onboarding.
2. **Onboarding (`Client Agent -> PM Agent`)**: The Client Agent presents the business objectives and requirements; the PM Agent converts them into a persisted `Task` (`status = "assigned"`).
3. **Repository-Aware Mentoring (`POST /agents/{role}/chat` or `/stream` or Voice)**: The learner asks the Client Agent for requirement clarifications or the Senior Engineer Agent for codebase navigation (`read_file`, `repository_tree`) and progressive hints.
4. **Direct Task Submission (`POST /tasks/{task_id}/submissions/text` or `/pdf`)**:
   - **Text Submission**: Direct submission of code, technical analysis, and test cases.
   - **PDF Submission**: Multipart PDF upload validated and extracted page-by-page (`--- [Page N] ---`) with **PyMuPDF (`fitz`)**.
5. **Multi-Agent Review & Revision Loop (`submission_graph`)**:
   - **QA Engineer Agent** evaluates the submission against acceptance criteria and baseline repository conventions using explicit evaluation methods (`document_review`, `requirements_validation`, `static_code_review`, `test_plan_review`) and tags each finding with its `evidence_type` (`static_analysis`, `document_evidence`, `llm_assessment`, etc.).
   - **Senior Engineer Agent** reviews code quality, edge-case coverage, PDF page references, and QA findings, returning `approved` or `changes_requested`.
   - **Deterministic Completion Gate & PM Agent**: `core/policies.completion_allowed()` checks that QA passed, Senior approved, `extraction_status != "insufficient_extraction"`, and attempt/requirement versions match. If incomplete, the task transitions to `changes_requested` (`revision_count += 1`); if approved, it transitions to `completed`.
6. **Evidence-Based Rubric Evaluation & Skill Profile Update**: `EvaluationService` scores 6 weighted rubric categories, cites concrete strengths/weaknesses/record UUIDs, updates `SkillProfile`, and recommends the next scenario (`/users/me/recommendations`).

---

## 3. Four Modular AI Coworkers & Team Ownership

Every agent lives in `agents/<role>/` and exposes **only** `agents/<role>/entrypoint.py` (`async def run(request: AgentRequest, services: AgentServices) -> AgentResult` and `def stream(request: AgentRequest, services: AgentServices) -> AsyncIterator[AgentStreamEvent]`). Teammates can replace internal graphs, prompts, and tools without touching core orchestration or other roles.

| Role | Owner | Public Entrypoint | Output Schema | Authorized `AgentServices` Capabilities |
|---|---|---|---|---|
| **Client Agent** | Mohamed Mahmoud | `agents/client/entrypoint.py` | `ClientOutput` (`reply`, `evidence`, `requirement_ids`, `clarification`) | `context`, `history` (strictly isolated from source code, submissions, and private tests) |
| **Project Manager Agent** | Salma | `agents/pm/entrypoint.py` | `PMOutput` (`reply`, `evidence`, `task_title`, `priority`) | `context`, `history`, `reports`, `submission_content`, `create_task` (onboarding only) |
| **Senior Engineer Agent** | Ali (Joint Architecture Lead) | `agents/senior/entrypoint.py` | `SeniorOutput` (`reply`, `evidence`, `verdict`, `findings`) | `context`, `history`, `reports`, `tree`, `read_file`, `submission_content`, `diff` |
| **QA Engineer Agent** | Ziad (Joint Architecture Lead) | `agents/qa/entrypoint.py` | `QAOutput` (`reply`, `evidence`, `explanation`, `verdict`, `evaluation_methods`, `findings`) | `context`, `history`, `reports`, `tree`, `read_file`, `submission_content`, `diff` |

*Full-Stack & Frontend Integration*: Previously assigned to Salah; backend routes (`main.py`, `api/`) and database migrations (`database/`) are complete and ready for frontend integration.

---

## 4. Data Strategy, Real GitHub Project Catalog & PostgreSQL Schema

### Read-Only GitHub Project Catalog (`data/manifests/`)
GitHub is an authoritative **read-only project knowledge source** (`services/github_service.py`, `scripts/import_github_projects.py`). Learners never need to connect a GitHub account or open a Pull Request.

| Project UUID | Repository | Pinned Base Commit SHA | License | Status & Validated Scenarios |
|---|---|---|---|---|
| `5c266f38-f9d3-532a-8cdf-ef459dce4c76` | `msiemens/tinydb` | `811910ccf6eeb84a76bf5fdd8ce36800737edf22` | MIT | **Validated** (233 upstream tests passing in Docker; 3 active scenarios: `setdefault`, `divide`, `multiply`) |
| `f5eced0a-df1c-5e6e-9df4-4e16e72676e0` | `miguelgrinberg/microblog` | `a975ef64864354867c88e0ed3a17ba7d17dca752` | MIT | Imported catalog candidate |
| `097359ed-6272-51f1-a87a-221836488325` | `fastapi/full-stack-fastapi-template` | `f8c6c147b12bb1c4d3253cc1b06f8b5ef81b10dd` | MIT | Imported catalog candidate |

### PostgreSQL 17 Architecture (`database/models.py`)
PostgreSQL 17 runs on `127.0.0.1:55432` (SQLite is rejected at startup). Migrations `0001_foundation.py` and `0002_direct_submissions.py` define 15 tables:
- **Catalog & Context**: `companies`, `projects`, `scenarios`, `scenario_private_artifacts`
- **Session & Lifecycle**: `users`, `sessions`, `requirements` (versioned per session), `tasks` (`ck_tasks_status` check constraint), `messages`, `agent_events` (`FOR UPDATE SKIP LOCKED` job lease queue)
- **Submissions & Assessment**: `submissions` (`TEXT`, `PDF`, or optional `GITHUB_PR`, unique `(task_id, attempt_number)`), `test_runs` (QA findings & evidence types), `reviews` (Senior verdict & findings), `evaluations` (6-category rubric assessment), `skill_profiles`

---

## 5. Independent Egyptian Arabic Voice Engine (`voice/`)

`voice/voice_engine.py` is the single public voice integration facade. Role agents never import LiveKit, STT, or TTS modules.

- **Pipeline**: `Microphone -> LiveKit Room -> Silero VAD -> Groq Whisper STT (16 kHz PCM16) -> ConversationBridge -> POST /agents/{role}/stream (SSE) -> Selected Agent -> ArabicEnglishSentenceTokenizer -> Persistent VoiceTut CUDA Worker -> 24 kHz Audio Playback`.
- **Approved VoiceTut Configuration**: Model `masterofaudio2077/voicetut-egyptian-tashkeel`, reference speaker `Abdelrahman`, `32` inference steps, guidance scale `2.0`, cached `VoiceClonePrompt`, natural sentence-only segmentation (`. ! ? ؟ \n`), and isolated GPU Python environment.

---

## 6. Installation, Local Startup & Testing Commands

```powershell
# 1. Create virtual environment and install dependencies
.\scripts\setup.ps1

# 2. Configure .env (copy from .env.example and set LLM_API_KEY or GROQ_API_KEY)
docker compose up -d postgres
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed_database
.\.venv\Scripts\python.exe -m scripts.create_user --name "Developer"

# 3. Start FastAPI backend (http://127.0.0.1:8000 | Swagger UI: http://127.0.0.1:8000/docs)
.\scripts\start_backend.ps1

# 4. In a second terminal, run the background workflow worker
.\.venv\Scripts\python.exe -m scripts.worker

# 5. Run the 38 automated tests (unit, security, voice streaming & live PostgreSQL integration) and Ruff linter
$env:RUN_DATABASE_TESTS='1'
.\.venv\Scripts\python.exe -m pytest -v
python -m ruff check core services agents database api sandbox scripts voice tests main.py

# 6. Run live end-to-end multi-agent & direct Text/PDF submission verification
.\.venv\Scripts\python.exe -m scripts.verify_agents
```

---

## 7. Actual Verified Results & Current Limitations

### Verified Capabilities
- **38 / 38 automated tests passing** (`0` failures, `0` skipped) and **0 Ruff lint errors**.
- **Live End-to-End Multi-Agent Workflow**: Verified onboarding task creation, Client clarification, Senior repository-aware mentoring (`tinydb/operations.py`), incomplete Text submission rejection (`qa=failed`, `senior=changes_requested`, `task.status=changes_requested`, `revision_count=1`), 2-page PyMuPDF PDF revision extraction (2,403 chars) and approval (`qa=passed`, `senior=approved`, `task.status=completed`), rubric evaluation (`aggregate=94.2`, `critical_gate_passed=true`), and 6 `SkillProfile` database updates.
- **Live Senior Agent Voice Synthesis**: Verified Egyptian Arabic Senior Agent streaming response (`channel="voice"`) synthesized via the persistent VoiceTut CUDA worker (`24,000 Hz`, `25.16 s` audio in `5.747 s`, `RTF=0.228`, `2,294 MB` peak VRAM on RTX 4060).

### Current Limitations
- **Physical Microphone & LiveKit Room Listening**: Automated tests and GPU synthesis verify the backend-to-VoiceTut WAV pipeline; live human microphone capture and WebRTC room listening require a human operator in a LiveKit client.
- **PDF Image/Diagram OCR**: PyMuPDF extracts text and flags image-only pages as `image_only_unverified` (`partial_extraction` or `insufficient_extraction`) rather than guessing visual diagram contents.
- **Buffered Validated Streaming**: Public replies are emitted after JSON schema and provenance validation so internal `<think>` tags or raw tool payloads never enter TTS.

---

## 8. Graphify Knowledge Graph & Coding Agent Instructions

This repository includes a code-only AST knowledge graph in [`graphify-out/graph.json`](graphify-out/graph.json) and [`graphify-out/GRAPH_REPORT.md`](graphify-out/GRAPH_REPORT.md) (**82 code files · 516 nodes · 1,570 edges · 34 communities · 0 import cycles**).

1. **Before Exploring Code**: Read [`AGENTS.md`](AGENTS.md), [`docs/CODEX_HANDOVER.md`](docs/CODEX_HANDOVER.md), and [`docs/HANDOVER.md`](docs/HANDOVER.md).
2. **Use Graphify First**: Run `graphify query "<question>"`, `graphify explain "<symbol>"`, `graphify path "<A>" "<B>"` (or use the Graphify MCP server tools `query_graph`, `get_node`, `shortest_path`, `graph_stats`, `recall`, `remember`) to locate symbols and inspect blast radius before modifying shared contracts, models, orchestration, or the Voice Engine.
3. **After Modifying Code**: Run test suites, run `graphify update .`, and update `docs/HANDOVER.md`, `docs/IMPLEMENTATION_STATUS.md`, `docs/DECISIONS.md`, and `docs/CHANGELOG.md`.

---

## 9. Documentation Index

- **Agent Handover & Memory**: [AGENTS.md](AGENTS.md) | [Codex Handover](docs/CODEX_HANDOVER.md) | [Project Handover](docs/HANDOVER.md) | [Decisions (ADRs)](docs/DECISIONS.md) | [Changelog](docs/CHANGELOG.md) | [Implementation Status](docs/IMPLEMENTATION_STATUS.md)
- **Architecture & Data**: [Project Overview](docs/PROJECT_OVERVIEW.md) | [Architecture](docs/ARCHITECTURE.md) | [Database Schema & ERD](docs/DATABASE_SCHEMA.md) | [Data Strategy](docs/DATA_STRATEGY.md) | [GitHub Integration](docs/GITHUB_INTEGRATION.md)
- **Workflows & Services**: [Submission System (Text & PDF)](docs/SUBMISSION_SYSTEM.md) | [Orchestration](docs/ORCHESTRATION.md) | [Evaluation Rubric](docs/EVALUATION.md) | [Workflow Lifecycle](docs/WORKFLOW.md) | [API Contracts](docs/API_CONTRACTS.md) | [Voice Engine](docs/VOICE_ENGINE.md)
- **Operations & Team**: [Agent Contracts](docs/AGENT_CONTRACTS.md) | [Agent Integration](docs/AGENT_INTEGRATION.md) | [Team Guide](docs/TEAM_GUIDE.md) | [Security](docs/SECURITY.md) | [Setup](docs/SETUP.md) | [Testing](docs/TESTING.md)
- **Role Guides**: [Client Agent](docs/agents/CLIENT_AGENT.md) | [PM Agent](docs/agents/PM_AGENT.md) | [Senior Agent](docs/agents/SENIOR_AGENT.md) | [QA Agent](docs/agents/QA_AGENT.md)
