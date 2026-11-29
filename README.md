# Virtual Software Workplace Simulator — Nile Software Systems

**An Agentic AI Virtual Software Workplace Simulator where junior developers collaborate with four specialized AI coworkers in text and Egyptian Arabic voice on real open-source GitHub codebases.**

![React 19](https://img.shields.io/badge/React-19.0-61DAFB?style=flat-square&logo=react&logoColor=000000)
![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?style=flat-square&logo=typescript&logoColor=ffffff)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-v4-06B6D4?style=flat-square&logo=tailwindcss&logoColor=ffffff)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi&logoColor=ffffff)
![LangGraph](https://img.shields.io/badge/LangGraph-1.1+-1C3C3C?style=flat-square)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?style=flat-square&logo=postgresql&logoColor=ffffff)
![LiveKit](https://img.shields.io/badge/LiveKit-WebRTC-000000?style=flat-square)
![VoiceTut](https://img.shields.io/badge/VoiceTut-Egyptian_Arabic_TTS-22C55E?style=flat-square)

<p align="center">
  <img src="docs/screenshots/task-details.png" alt="Nile Software Systems — Virtual Engineering Workspace" width="100%" />
</p>

[Overview](#1-project-overview) • [Features](#2-main-features) • [Architecture](#3-system-architecture) • [Workflow](#4-multi-agent-workflow) • [Voice Engine](#5-egyptian-arabic-voice-architecture) • [Tech Stack](#6-technology-stack) • [Quick Start](#8-installation-and-quick-start) • [Screenshots](#10-application-screenshots) • [Test Results](#11-verified-test-results)

> **For AI Coding Agents (Codex, Antigravity)**: Read [`AGENTS.md`](AGENTS.md), [`docs/CODEX_HANDOVER.md`](docs/CODEX_HANDOVER.md), and [`docs/HANDOVER.md`](docs/HANDOVER.md) first, and navigate code dependencies via **Graphify** ([`graphify-out/graph.json`](graphify-out/graph.json)).

---

## 1. Project Overview

### The Problem
Junior developers struggle to bridge isolated coding exercises and real engineering teams. Traditional coding platforms test synthetic algorithms in isolation, while autonomous coding assistants write the code *for* the learner instead of developing architectural judgment, requirements analysis, and debugging discipline.

### The Virtual Software Company Solution
Built for the **AI Summit 2026 Hackathon**, the **Virtual Software Workplace Simulator** places a human developer inside **Nile Software Systems**—a simulated software engineering company staffed by four cooperating AI coworkers:

| AI Coworker | Role & Persona | Primary Responsibility | Strict Boundary |
| :--- | :--- | :--- | :--- |
| **Mohamed Mahmoud** (`client`) | Product Stakeholder & Client Representative | Clarifies business objectives, domain constraints, and acceptance expectations | Isolated from source code, submissions, and private tests |
| **Salma** (`pm`) | Engineering Project Manager | Converts requirements into tracked `Task` records, synthesizes reviews, and communicates decisions | Cannot alter QA/Senior verdicts or bypass completion gates |
| **Ali** (`senior`) | Principal / Senior Software Engineer | Mentors with repository-aware progressive hints (`tinydb/operations.py`) and performs technical code reviews | Never writes the complete assignment solution for the learner |
| **Ziad** (`qa`) | Lead QA & Verification Engineer | Audits submissions against every acceptance criterion using typed evidence (`static_analysis`, `document_evidence`, `executed_test`) | Never fabricates runtime test execution without actual sandbox execution |

### Why This Is an Agentic AI System (Not Four Disconnected Chatbots)
1. **Shared Durable State**: All four coworkers read and write to a single **PostgreSQL 17** state machine (`Session`, `Requirement`, `Task`, `Submission`, `TestRun`, `Review`, `Evaluation`, `SkillProfile`, `Event`) guarded by transaction advisory locks (`pg_try_advisory_xact_lock`).
2. **LangGraph Orchestration**: Multi-agent handoffs (`onboard` and `submission_graph`) execute deterministic state transitions, enforce `core/policies.completion_allowed()`, and strip unverified evidence citations.
3. **Educational Feedback & Revision Loop**: Incomplete solutions trigger `Changes Requested` with criterion-by-criterion findings; revised Text or PDF submissions re-enter the pipeline and update the learner's persistent 6-category skill profile.
4. **Unified Egyptian Arabic Voice & Text Brains**: Voice meetings connect directly to the exact same role agents and PostgreSQL conversation history—using **Groq Whisper STT** and **VoiceTut Egyptian Tashkeel** TTS.

---

## 2. Main Features

- **Developer Onboarding & Token Recovery**: Register in one step (`POST /users`) or sign in with an existing Bearer token (`GET /me`).
- **Real GitHub Project Catalog**: Browse MIT-licensed repositories (`msiemens/tinydb`, `miguelgrinberg/microblog`, `fastapi/full-stack-fastapi-template`) anchored to pinned commit SHAs and validated training scenarios.
- **Task Workspace & 5-Stage Review Pipeline**: Inspect business requirements and acceptance criteria alongside a live 5-stage verification pipeline (`Received` → `QA assessment` → `Senior review` → `PM decision` → `Evaluation`).
- **Streaming Coworker Channels (SSE + Markdown)**: Real-time Server-Sent Events chat with syntax-highlighted code blocks, `AbortController` cancellation, and server-verified Evidence UUIDs.
- **Direct Text & PyMuPDF PDF Submissions**: Submit solutions directly via rich text (`POST /tasks/{id}/submissions/text`) or multipart PDF upload (`POST /tasks/{id}/submissions/pdf` up to 10 MB / 100 pages, extracted page-by-page with **PyMuPDF**).
- **Dynamic 4-Role Egyptian Arabic Voice Meetings**: Switch between Client, PM, Senior, and QA voice rooms (`workplace-<session_id>-<role>`) over LiveKit WebRTC backed by a single shared GPU VoiceTut worker.
- **Developer Performance & Skill Profiles**: Track 6 weighted rubric dimensions (`functional_correctness`, `code_quality`, `testing`, `problem_solving`, `communication`, `workflow_discipline`) with Recharts telemetry and rule-based scenario recommendations.
- **Responsive Dark Engineering UI**: Verified with `0` horizontal overflow across `1920x1080`, `1440x900`, `768x1024`, and `390x844`.

---

## 3. System Architecture

```mermaid
flowchart TB
    subgraph ClientUI["Frontend (React 19 + TypeScript + Vite 6 + Tailwind v4)"]
        WebApp["Workspace, Catalog, SSE Chat, Performance (Recharts)"]
        WebRTC["LiveKit WebRTC Client (4-Role Voice Room)"]
    end

    subgraph Backend["FastAPI Backend & Orchestration (main.py, core/, services/)"]
        Auth["Bearer Auth & HMAC Worker Relay (api/auth.py)"]
        AgentSvc["AgentService Idempotency & SSE Stream"]
        SubSvc["SubmissionService + PyMuPDF PDF Extractor"]
        EventLock["EventService (pg_try_advisory_xact_lock)"]
        DirectGraph["LangGraph direct_graph (Chat & Voice)"]
        SubGraph["LangGraph submission_graph (QA -> Senior -> Gate -> PM)"]
        Registry["AgentRegistry (core/registry.py)"]
    end

    subgraph Agents["Modular AI Coworkers (Strict Public Entrypoints)"]
        Client["Client (agents/client/entrypoint.py)"]
        PM["PM (agents/pm/entrypoint.py)"]
        Senior["Senior (agents/senior/entrypoint.py)"]
        QA["QA (agents/qa/entrypoint.py)"]
    end

    subgraph Infra["Persistence, Capabilities & Voice Runtime"]
        Facade["Role-Scoped AgentServices & Evidence Provenance"]
        EvalSvc["EvaluationService (6-Category Rubric & SkillProfile)"]
        PG[("PostgreSQL 17 (:55432)\n15 Relational Tables")]
        GH["Read-Only GitHub API & Pinned Snapshots"]
        VoiceWorker["LiveKit Worker + Silero VAD + Groq Whisper STT\n+ Shared VoiceTut GPU Worker"]
    end

    WebApp --> Auth
    WebRTC <-->|WebRTC Audio + Transcripts| VoiceWorker
    VoiceWorker -->|HMAC SSE /voice/internal/stream| Auth
    Auth --> AgentSvc & SubSvc
    AgentSvc --> DirectGraph
    SubSvc --> EventLock --> SubGraph
    DirectGraph & SubGraph --> Registry
    Registry --> Client & PM & Senior & QA
    Client & PM & Senior & QA --> Facade
    Facade --> PG & GH
    SubGraph --> EvalSvc --> PG
```

---

## 4. Multi-Agent Workflow

```mermaid
sequenceDiagram
    actor Dev as Human Developer
    participant Client as Client Agent (Mohamed)
    participant PM as PM Agent (Salma)
    participant QA as QA Agent (Ziad)
    participant Senior as Senior Agent (Ali)
    participant DB as PostgreSQL + EvaluationService

    Dev->>PM: Start Scenario Session (POST /sessions -> /onboard)
    Client->>DB: Clarify business objectives & Requirement v1
    PM->>DB: Assign persisted Task (status = "assigned")
    Dev->>Senior: Ask for hints in Text Chat or Arabic Voice
    Senior-->>Dev: Progressive repository-aware hint (tinydb/operations.py)
    Dev->>DB: Submit Text or PDF solution (PyMuPDF page extraction)
    DB->>QA: Execute submission_graph (with advisory lock)
    QA->>Senior: Persist TestRun (typed criteria & evidence)
    Senior->>DB: Persist Review (approved / changes_requested)
    alt QA failed OR Senior requested changes
        DB->>PM: Transition Task -> "changes_requested" (revision_count + 1)
        PM-->>Dev: Actionable revision feedback
    else QA passed AND Senior approved
        DB->>DB: Compute 6-category Evaluation & update SkillProfile
        DB->>PM: Transition Task -> "completed"
        PM-->>Dev: Final approval & recommended next scenarios
    end
```

---

## 5. Egyptian Arabic Voice Architecture

```mermaid
flowchart LR
    Mic["Browser Microphone"] -->|WebRTC Audio| LK["LiveKit Room\nworkplace-<session_id>-<role>"]
    LK --> Worker["voice/livekit_worker.py\n(VoiceEngine.for_room)"]
    Worker --> VAD["Silero VAD + Groq Whisper STT\n(16 kHz PCM16)"]
    VAD --> Bridge["ConversationBridge\n(HMAC /voice/internal/stream)"]
    Bridge --> Agent["Selected Role Agent\n(client | pm | senior | qa)"]
    Agent -->|Validated Arabic Reply| Tok["Sentence Tokenizer\n(. ! ? ؟ \\n)"]
    Tok --> TTS["Shared VoiceTut GPU Worker\n(Abdelrahman · 32 steps · guidance 2.0)"]
    TTS -->|24 kHz Audio Stream| LK
    LK --> Speaker["Browser Audio Playback & Transcript"]
```

- **Dynamic 4-Role Room Routing**: Selecting **Mohamed Mahmoud** (`client`), **Salma** (`pm`), **Ali** (`senior`), or **Ziad** (`qa`) in `/voice` requests a role-scoped LiveKit JWT from `POST /voice/token` for `workplace-<session_id>-<role>`. `VoiceEngine.for_room()` dispatches the room to the requested coworker while sharing a single persistent `_SHARED_TTS_WORKER` CUDA instance.
- **Verification Scope**: Token issuance for all 4 roles, live LiveKit Cloud room connectivity (`1 remote participant connected`), SSE voice streaming, and local RTX 4060 VoiceTut WAV synthesis (`24 kHz`, `RTF = 0.228`) are verified automatically. Physical human microphone capture and subjective speaker listening remain operator-bound.

---

## 6. Technology Stack

| Layer | Technologies & Verified Versions |
| :--- | :--- |
| **Frontend** | React `19.0`, TypeScript `~5.7.2`, Vite `6.1+`, Tailwind CSS `v4.0.7`, React Router `7.2`, TanStack Query `5.66`, Recharts `2.15`, `livekit-client` `2.9`, `react-markdown` `10.0`, `lucide-react` |
| **Backend** | FastAPI `>=0.115`, Uvicorn `>=0.34`, Pydantic `>=2.12`, PyMuPDF (`fitz` `>=1.24`), `httpx`, `defusedxml` |
| **Agentic AI** | LangGraph `>=1.1`, `langchain-openai` `>=1.1`, Groq (`openai/gpt-oss-20b`) |
| **Database** | PostgreSQL `17` (Docker), SQLAlchemy `>=2.0.41`, Alembic `>=1.16`, `psycopg[binary]` `>=3.2` |
| **Voice AI** | LiveKit Agents & `livekit-api`, Silero VAD, Groq Whisper STT, `masterofaudio2077/voicetut-egyptian-tashkeel` (CUDA) |
| **Testing & Tooling** | `pytest` `>=8.4`, `ruff` `>=0.11`, Playwright (headless Chrome), Graphify `0.9.123` |

---

## 7. Repository Structure

```text
Multi-Agent-System/
├── agents/                 # Modular AI coworkers (client, pm, senior, qa) with strict entrypoint.py
├── api/                    # Bearer/HMAC auth (auth.py) & Pydantic schemas (schemas.py)
├── core/                   # Config, Pydantic contracts, LangGraph orchestrator, policies, registry
├── database/               # SQLAlchemy 2.0 models (15 tables), connection, Alembic migrations (0001, 0002)
├── services/               # AgentService, AgentServices facade, SubmissionService, EvaluationService, GitHub
├── sandbox/                # Restricted Docker QA runner for optional executable suites
├── voice/                  # VoiceEngine facade, LiveKit worker, HMAC ConversationBridge
├── voice_agent/            # Isolated VoiceTut Egyptian Tashkeel GPU worker & sentence tokenizer
├── frontend/               # React 19 + TypeScript + Vite 6 + Tailwind v4 SPA
├── scripts/                # start_all.ps1, stop_all.ps1, setup.ps1, seed_database.py, verify_frontend.py
├── data/                   # Read-only GitHub project manifests & validated scenario definitions
├── tests/                  # 40 automated unit, security, advisory-lock, voice & DB integration tests
├── docs/                   # Architecture, Setup, Run Guide, Screenshots, Design System & Handover memory
└── graphify-out/           # Local AST knowledge graph (graph.json, GRAPH_REPORT.md, manifest.json)
```

---

## 8. Installation and Quick Start

See **[`docs/SETUP.md`](docs/SETUP.md)** for full prerequisites, environment variable reference, and VoiceTut GPU setup.

```powershell
# 1. Clone the private repository (requires collaborator access)
git clone https://github.com/Ali-Developments/Multi-Agent-System.git
cd Multi-Agent-System

# 2. Setup Python backend virtual environment & .env
.\scripts\setup.ps1
# Add your LLM_API_KEY / GROQ_API_KEY in .env

# 3. Start PostgreSQL 17, apply migrations & seed real GitHub catalog
docker compose up -d postgres
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed_database

# 4. Install frontend dependencies
cd frontend
npm ci
cd ..
```

---

## 9. Running the Application

See **[`docs/RUN_APPLICATION.md`](docs/RUN_APPLICATION.md)** for terminal-by-terminal commands, Text-only mode, and Linux/macOS equivalents.

```powershell
# One-command startup (PostgreSQL, Migrations, FastAPI :8000, Worker, Vite :5173)
.\scripts\start_all.ps1

# Optional: include LiveKit + GPU Voice Worker
.\scripts\start_all.ps1 -WithVoice

# Safe shutdown (preserves PostgreSQL data)
.\scripts\stop_all.ps1
```

- **Frontend Web App**: `http://127.0.0.1:5173`
- **Backend API**: `http://127.0.0.1:8000`
- **Swagger / OpenAPI Docs**: `http://127.0.0.1:8000/docs`

---

## 10. Application Screenshots

Explore the complete visual walkthrough in **[`docs/SCREENSHOTS.md`](docs/SCREENSHOTS.md)**.

| Project Catalog & Scenarios | Coworker Streaming Chat |
| :---: | :---: |
| ![Project Catalog](docs/screenshots/project-catalog.png) | ![Agent Chat](docs/screenshots/agent-chat.png) |
| **Developer Performance & Telemetry** | **Dynamic 4-Role Voice Meeting Room** |
| ![Developer Performance](docs/screenshots/developer-performance.png) | ![Voice Meeting Room](docs/screenshots/voice-meeting.png) |

---

## 11. Verified Test Results

- **Backend Automated Tests (`pytest`)**: **40 passed, 0 failed, 0 skipped** (`$env:RUN_DATABASE_TESTS='1'; .\.venv\Scripts\python.exe -m pytest -q`).
- **Static Linter (`ruff`)**: **All checks passed (`0` errors)**.
- **Frontend Production Build**: `npm run build` (`tsc -b && vite build`) succeeded in `3.85s` with `manualChunks` (`livekit`, `recharts`, `markdown`) and `0` warnings.
- **Live Browser E2E (`scripts/verify_frontend.py`)**:
  - Attempt 1 (`TEXT`) rejected (`qa=failed`, `senior=changes_requested`, `Evaluation=35.3%`).
  - Attempt 2 (`PDF`, 2 pages parsed via PyMuPDF) approved (`qa=passed`, `senior=approved`, `Evaluation=92.0%`, `Task=completed`, `6` `SkillProfile` rows updated).
  - LiveKit Cloud room connected (`workplace-<session_id>-senior`, `1 remote participant connected`).
  - All **20 responsive screenshots** (`1920x1080`, `1440x900`, `768x1024`, `390x844`) passed with `0` horizontal overflow, `0` console errors, and `0` API errors.

---

## 12. Current Limitations

- **Physical Microphone & Subjective Listening**: Automated tests verify token issuance, WebRTC room connection, SSE streaming, and 24 kHz WAV synthesis (`RTF = 0.228`), while physical human microphone speech and speaker listening require a human operator.
- **PDF Image/Diagram OCR**: PyMuPDF extracts embedded text and flags image-only pages as `image_only_unverified` rather than guessing visual diagram contents.
- **Buffered Validated Streaming**: Agent replies are validated against strict Pydantic JSON schemas and server provenance before streaming to chat or TTS so internal reasoning tags never leak.

---

## 13. Documentation Index

- **Getting Started**: [Installation & Setup (`docs/SETUP.md`)](docs/SETUP.md) | [Running the App (`docs/RUN_APPLICATION.md`)](docs/RUN_APPLICATION.md) | [Screenshot Gallery (`docs/SCREENSHOTS.md`)](docs/SCREENSHOTS.md)
- **Frontend & Design**: [Frontend Architecture](docs/FRONTEND_ARCHITECTURE.md) | [Design System](docs/DESIGN_SYSTEM.md) | [Frontend Integration](docs/FRONTEND_INTEGRATION.md) | [UI/UX Audit](docs/UI_UX_AUDIT.md) | [Skills Usage](docs/SKILLS_USAGE.md)
- **Engineering Memory**: [AGENTS.md](AGENTS.md) | [Project Handover](docs/HANDOVER.md) | [Codex Handover](docs/CODEX_HANDOVER.md) | [Decisions (ADRs)](docs/DECISIONS.md) | [Changelog](docs/CHANGELOG.md) | [Implementation Status](docs/IMPLEMENTATION_STATUS.md)
- **Backend & Role Specs**: [Architecture](docs/ARCHITECTURE.md) | [Database Schema](docs/DATABASE_SCHEMA.md) | [Submission System](docs/SUBMISSION_SYSTEM.md) | [Voice Engine](docs/VOICE_ENGINE.md) | [Team Guide](docs/TEAM_GUIDE.md)

---

## 14. Team Integration & Graphify Knowledge Graph

- **Strict Agent Entrypoints**: Teammates independently develop `agents/client/`, `agents/pm/`, `agents/senior/`, and `agents/qa/` behind `entrypoint.py` (`run` and `stream`) without touching `core/orchestrator.py` or `main.py`.
- **Graphify-First Navigation**: Local AST knowledge graph at [`graphify-out/graph.json`](graphify-out/graph.json) (**169 files · 1,929 nodes · 4,336 edges · 125 communities · 0 import cycles**) powers `graphify query`, `graphify explain`, and `graphify path`. Refresh locally after code edits with `graphify update .`.
