# Comprehensive Coding Agent Handover (`docs/CODEX_HANDOVER.md`)

**Target Audience**: OpenAI Codex, Google Antigravity, and collaborating AI coding agents  
**Repository**: `Ali-Developments/Multi-Agent-System` (Private)  
**Local Workspace**: `D:\Competitions\AOU\Multi-Agent-System`  
**Last Updated**: 2026-11-29

This document allows **Codex** to immediately resume development without scanning the entire repository. Read this file together with [`AGENTS.md`](../AGENTS.md) and [`docs/HANDOVER.md`](HANDOVER.md), then use Graphify (`graphify query`, `graphify explain`, `graphify path`, or Graphify MCP) to inspect only the specific modules you are modifying.

---

## 1. Project Summary

The **Agentic AI Virtual Software Workplace Simulator** (built for the **AI Summit 2026 Hackathon**) trains junior human software engineers inside a simulated engineering company (**Nile Software Systems**).

- **Educational Objective**: A human developer joins a virtual engineering team staffed by four collaborating AI coworkers (**Client**, **Project Manager**, **Senior Software Engineer**, **QA Engineer**). The human developer remains responsible for writing code, explanations, and tests; the AI coworkers clarify business requirements, assign tasks, mentor with progressive repository-aware hints, and perform evidence-based reviews and rubric assessments.
- **Not Autonomous Code Generation**: The platform is strictly forbidden from solving assignments for the learner or substituting fake/mock agent outputs.
- **Current MVP Scope**:
  - Four real Groq-backed LLM coworkers (`openai/gpt-oss-20b` with `reasoning_effort="low"` and strict Pydantic JSON schema validation).
  - Real PostgreSQL 17 persistence (`127.0.0.1:55432`) with Alembic migrations (`0001_foundation` $\rightarrow$ `0002_direct_submissions`).
  - Read-only GitHub project catalog with 3 real MIT-licensed repositories (`msiemens/tinydb`, `miguelgrinberg/microblog`, `fastapi/full-stack-fastapi-template`) and 3 validated TinyDB training scenarios (`setdefault`, `divide`, `multiply`).
  - **Direct Text and PDF Task Submissions**: Learners submit solutions via `POST /tasks/{task_id}/submissions/text` or `POST /tasks/{task_id}/submissions/pdf` (parsed page-by-page with **PyMuPDF / `fitz`**) without requiring a GitHub Pull Request or user-owned GitHub fork.
  - Multi-agent review pipeline (`submission_graph` in LangGraph): **QA Agent $\rightarrow$ Senior Engineer Agent $\rightarrow$ Deterministic Completion Gate & Rubric Evaluation $\rightarrow$ PM Agent**.
  - Independent **Egyptian Arabic Voice Engine** (`voice/voice_engine.py`) connecting LiveKit Agents, Silero VAD, Groq Whisper STT (16 kHz PCM16), and the local persistent GPU worker (`masterofaudio2077/voicetut-egyptian-tashkeel`, speaker `Abdelrahman`, 32 inference steps, guidance 2.0) to the selected workplace agent over authenticated SSE.

---

## 2. Architecture Map & Component Responsibilities

| Component / Role | Owner | Entrypoint / Module | Core Responsibilities & Capabilities |
|---|---|---|---|
| **Client Agent** (`client`) | Mohamed Mahmoud | `agents/client/entrypoint.py` | Presents scenario business objectives and customer constraints; answers clarifications; cites `Scenario` and `Requirement` UUIDs. Capabilities: `context`, `history`. Cannot read code or submissions. |
| **Project Manager Agent** (`pm`) | Salma | `agents/pm/entrypoint.py` | Converts approved requirements into a persisted `Task` during `session_created`; synthesizes QA and Senior review reports during `submission_review`; communicates deterministic task transitions (`changes_requested`, `completed`, `blocked`). Capabilities: `context`, `history`, `reports`, `submission_content`, `create_task`. |
| **Senior Engineer Agent** (`senior`) | Ali | `agents/senior/entrypoint.py` | Provides repository-aware mentoring (`user_message`) with progressive hints; reviews submitted Text/PDF solutions (`submission_review`) against requirements, baseline repository files, PDF page markers (`[Page N]`), and QA findings. Capabilities: `context`, `history`, `reports`, `tree`, `read_file`, `submission_content`, `diff`. |
| **QA Engineer Agent** (`qa`) | Ziad | `agents/qa/entrypoint.py` | Evaluates submitted Text/PDF solutions against every acceptance criterion using explicit `evaluation_methods` (`document_review`, `requirements_validation`, `static_code_review`, `test_plan_review`, `automated_execution`) and tags each `QAFinding` with its `evidence_type` (`executed_test`, `static_analysis`, `document_evidence`, `llm_assessment`, `user_reported`, `insufficient_evidence`, `not_verified`). Capabilities: `context`, `history`, `reports`, `tree`, `read_file`, `submission_content`, `diff`. |
| **LangGraph Orchestrator** | Ali & Ziad | `core/orchestrator.py` | Defines `direct_graph` (single-role chat/voice dispatch), `onboard` (Client $\rightarrow$ PM task creation), and `submission_graph` (`qa` $\rightarrow$ `senior` $\rightarrow$ `transition` + `assess` + `SkillProfile` update $\rightarrow$ `pm`). |
| **Shared Agent Service** | Ali & Ziad | `services/agent_service.py` | Locks session row, deduplicates chat requests by `chat:<request_id>` + SHA-256 request fingerprint, runs `direct_graph` once, persists `Message` history, and streams `AgentStreamEvent` (`text_delta`, `final`, `error`). |
| **Agent Capability Facade** | Ali & Ziad | `services/agent_services.py` | Enforces session/project/task ownership (`owned_session`) and role permission checks (`core/permissions.py`); provides server-owned provenance tracking (`services.evidence`) and methods `.context()`, `.history()`, `.reports()`, `.submission_content()`, `.tree()`, `.read_file()`, `.diff()`, `.create_task()`. |
| **Agent Registry** | Ali & Ziad | `core/registry.py` | Validates that every registered role module exposes `async def run(request, services)` and `def stream(request, services)`; supports runtime replacement via `registry.register(role, entrypoint, replace=True)`. |
| **Database Layer** | Full-Stack / Core | `database/models.py`, `database/connection.py` | SQLAlchemy 2.0 PostgreSQL models (`User`, `Company`, `Project`, `Scenario`, `PrivateArtifact`, `Session`, `Requirement`, `Task`, `Message`, `Submission`, `TestRun`, `Review`, `Evaluation`, `SkillProfile`, `Event`) and Alembic migrations (`0001_foundation.py`, `0002_direct_submissions.py`). |
| **Submission Service** | Ali & Ziad | `services/submission_service.py` | Handles `create_text_submission`, `create_pdf_submission`, PyMuPDF page-by-page extraction (`extract_pdf_content`), controlled PDF file storage (`artifacts/submissions/<session>/<task>/`), `get_submission`, `get_submission_content`, `list_task_submissions`, `process_submission`, `update_submission_status`, and `create_revision`. |
| **GitHub Read-Only Service** | Ziad | `services/github_service.py` | Validates `owner/repository` and 40-char commit SHAs; fetches metadata, trees, files, and diffs from `https://api.github.com` with no redirects and 100 KB file caps. |
| **Voice Engine** | Ali | `voice/voice_engine.py`, `voice_agent/` | Public facade isolating LiveKit Agents 1.9.0, Silero VAD, Groq Whisper STT, `ConversationBridge` (SSE client), and `VoiceTutWorkerClient` (persistent CUDA IPC worker) from role agents. |

---

## 3. Implementation History

1. **Phase 1 — Original Codex Foundation**:
   - Built the modular monolith structure (`core/`, `database/`, `services/`, `agents/`, `api/`, `sandbox/`, `voice/`, `scripts/`, `tests/`, `docs/`).
   - Configured PostgreSQL 17 on port `55432`, initial migration `0001_foundation.py`, opaque SHA-256 bearer auth, and the shared LangGraph tool loop (`services/agent_runtime.py`).
   - Imported 3 real MIT-licensed GitHub repositories (`msiemens/tinydb`, `miguelgrinberg/microblog`, `fastapi/full-stack-fastapi-template`) and validated 3 TinyDB scenarios (`setdefault`, `divide`, `multiply`) in a restricted Docker image (`sha256:48159dcba5e4a8bf04c861d530baaf22e1b174a02e40bfed8fe32889c56608fc`).
   - Integrated local `voice_agent/` and `models/voicetut_egyptian_tashkeel/` behind `voice/voice_engine.py` and verified 29 initial tests.
2. **Phase 2 — Antigravity Implementation & Direct Submission Migration**:
   - Implemented Alembic migration `0002_direct_submissions.py` adding direct submission fields (`user_id`, `session_id`, `submission_type`, `text_content`, `file_path`, `extracted_content`, `extraction_status`, `extraction_metadata`, `requirements_version`, `attempt_number`, `status`, `submitted_at`, `reviewed_at`) and making GitHub PR fields optional.
   - Implemented PyMuPDF (`fitz`) PDF parsing and the full `submission_service.py` API.
   - Updated `core/contracts.py`, `core/permissions.py`, `core/policies.py`, `core/orchestrator.py`, `services/agent_services.py`, `services/agent_runtime.py`, and `services/evaluation_service.py` so direct Text and PDF submissions execute the full **QA $\rightarrow$ Senior $\rightarrow$ Deterministic Gate & Evaluation $\rightarrow$ PM** workflow.
   - Extended `main.py` with `POST /tasks/{task_id}/submissions/text`, `POST /tasks/{task_id}/submissions/pdf`, `GET /submissions/{submission_id}`, and `GET /tasks/{task_id}/submissions`.
3. **Phase 3 — Live End-to-End & Voice Verification**:
   - Seeded `Company` (`Nile Software Systems (Virtual Workplace)`) and executed the complete live multi-agent lifecycle on `msiemens/tinydb` scenario `setdefault`:
     - Onboarding created Task `7a583b91-6adf-4527-a0b6-eaf13d603c5f`.
     - Attempt 1 (`TEXT`, `c18c379e-e9dc-4ec2-a3b5-8d499732cdbd`) with buggy `if not doc.get(field):` was rejected (`qa=failed`, `senior=changes_requested`, `task.status=changes_requested`, `revision_count=1`).
     - Attempt 3 (`PDF`, `71ac572e-6f02-4447-a7bd-5a6abe9f6be2`, 2 pages, 2,403 chars extracted via PyMuPDF) passed QA (`06ea75de-0148-4d8c-b2b2-2a443b8c64db`) and Senior review (`3c288c19-e4c1-48f7-bde9-99d351638ac7`) $\rightarrow$ `task.status=completed`, Evaluation `81b8908b-2453-4cbe-84da-22672e8ec22f` (`aggregate=94.2`, `critical_gate_passed=true`), and 6 `SkillProfile` rows persisted.
   - Verified Senior Agent voice streaming (`channel="voice"`, Request `9c1a6288-6860-4b81-8730-5569d3ff8b4e`) and local RTX 4060 CUDA VoiceTut synthesis (`24,000 Hz`, `25.16 s` audio in `5.747 s`, `RTF=0.228`).
   - Expanded automated test suite to **38 passing tests** and verified `0` Ruff errors.
4. **Phase 4 — Graphify Integration, Shared Memory & GitHub Publication**:
   - Verified Graphify `v0.9.123` CLI and JSON-RPC stdio MCP server (**82 code files · 516 nodes · 1,570 edges · 34 communities · 0 import cycles**).
   - Created `AGENTS.md`, `.agents/rules/graphify.md`, `.agents/rules/project_memory.md`, `docs/HANDOVER.md`, `docs/CODEX_HANDOVER.md`, `docs/DECISIONS.md`, `docs/CHANGELOG.md`, and `docs/IMPLEMENTATION_STATUS.md`.
   - Published the audited repository to `Ali-Developments/Multi-Agent-System` (Private) on GitHub.

---

## 4. Important Code Locations & Graphify Hub Nodes

Use `graphify explain "<symbol>"` or `graphify path "<A>" "<B>"` to inspect dependencies before editing:

- **Top Connected God Nodes in `graphify-out/graph.json`**:
  1. `transaction()` (`database/connection.py:L12`, degree 61) — Context-managed SQLAlchemy session transaction used across API, orchestrator, services, and scripts.
  2. `AgentServices` (`services/agent_services.py:L31`, degree 43) — Request-scoped capability facade and server-owned provenance tracker (`self.evidence`).
  3. `database/models.py` (`database/models.py:L1`, degree 36) — All 15 PostgreSQL tables.
  4. `core/contracts.py` (`core/contracts.py:L1`, degree 30) — `AgentRequest`, `AgentResult`, `AgentStreamEvent`, `Evidence`, `QAFinding`, `ClientOutput`, `PMOutput`, `SeniorOutput`, `QAOutput`.
  5. `GitHub` (`services/github_service.py:L10`, degree 26) — Read-only GitHub REST client.
  6. `settings()` (`core/config.py:L39`, degree 26) — Cached Pydantic `Settings` with automatic `GROQ_API_KEY` fallback.
  7. `submission_graph()` (`core/orchestrator.py:L84`, degree 21) — Compiled LangGraph state machine (`qa -> senior -> transition`).
  8. `VoiceEngine` (`voice/voice_engine.py:L7`, degree 13) — Isolated voice facade in Community 10 (`VoiceEngine`).

---

## 5. Current Development Status (Verified vs. Unverified)

### Verified & Working
- PostgreSQL 17 container (`127.0.0.1:55432`) and Alembic migrations `0001` & `0002`.
- All 38 `pytest` unit, security, voice streaming, and live PostgreSQL integration tests (`$env:RUN_DATABASE_TESTS='1'; .\.venv\Scripts\python.exe -m pytest -v`).
- Ruff static analysis (`python -m ruff check core services agents database api sandbox scripts voice tests main.py`).
- All 4 real LLM role agents (`client`, `pm`, `senior`, `qa`) with tool loops and JSON schema validation.
- Direct text and PyMuPDF PDF submissions, page-level extraction metadata, attempt locking, revision loop, deterministic task completion gate, rubric evaluation, and skill profile updates.
- Senior Agent SSE voice streaming and local GPU VoiceTut 24 kHz audio synthesis.
- Local Graphify CLI and MCP stdio server (`graphify-out/graph.json`).

### Unverified / Pending External Action
- **Physical Human Microphone Capture & LiveKit Room Playout**: Requires a human operator speaking into a microphone in a LiveKit client connected to `workplace-<SESSION_ID>`.
- **Visual Diagram OCR in PDFs**: Image-only pages in PDFs are detected by PyMuPDF and flagged as `image_only_unverified` (`partial_extraction` or `insufficient_extraction`); no vision OCR model is called on embedded PDF images yet.
- **Standalone Frontend UI**: Owned by the full-stack teammate; Swagger UI (`http://127.0.0.1:8000/docs`) and `scripts/cli.py` provide interactive testing.

---

## 6. Ordered Next Tasks for Codex

1. **Role-Specific Internal Graph Enhancements**:
   - Collaborate with each role owner (`agents/client/`, `agents/pm/`, `agents/senior/`, `agents/qa/`) to add specialized internal LangGraph nodes or domain tools while keeping `entrypoint.py` signatures unchanged.
2. **Requirement Change Approval Workflow**:
   - Implement an explicit endpoint and orchestrator event (`requirement_change_approved`) to increment `Requirement.version` mid-session and trigger PM task replanning.
3. **Additional Validated Scenarios for Microblog & FastAPI Template**:
   - Author and validate scenarios in `data/scenarios/` for `miguelgrinberg/microblog` (`f5eced0a-df1c-5e6e-9df4-4e16e72676e0`) and `fastapi/full-stack-fastapi-template` (`097359ed-6272-51f1-a87a-221836488325`).
4. **Optional Vision/Diagram Inspection for PDF Submissions**:
   - If a scenario requires architecture diagram evaluation, add an authorized multimodal document-inspection tool for pages flagged with `image_count > 0` by PyMuPDF.
5. **Frontend & LiveKit Room Integration Testing**:
   - Connect the web frontend to the FastAPI routes and run a human-in-the-loop LiveKit microphone and speaker session.

---

## 7. Architectural Invariants & Restrictions (Must Preserve)

1. **Never bypass `agents/<role>/entrypoint.py`**: Core modules must never import private agent files.
2. **Never introduce mock runtime agents or fake test scores**: Every runtime agent must call the configured LLM provider and cite only server-verified evidence (`services.evidence`).
3. **Never re-introduce mandatory GitHub PRs**: Keep direct Text and PDF submissions as the primary MVP submission mechanism.
4. **Never edit frozen migration `0001_foundation.py`**: Add a new Alembic migration (`0003_...`) if schema changes are needed.
5. **Never alter the approved Egyptian VoiceTut quality profile**: Keep `masterofaudio2077/voicetut-egyptian-tashkeel`, speaker `Abdelrahman`, `32` inference steps, guidance `2.0`, natural sentence segmentation, and the isolated GPU Python environment.
- **Latest Published Commit**: `de8f1f064008999930cfbd9170fb8e9045a2726a` (`main` branch on `https://github.com/Ali-Developments/Multi-Agent-System`).

---

## 8. Graphify Cloud Memory Records (10 Ready-to-Store Records for `remember`)

When connected to Graphify Cloud MCP (`https://api.graphify.com/mcp`) for `Ali-Developments/Multi-Agent-System`, execute `remember` with the following 10 focused, evidence-grounded records (and verify with `recall`):

1. **`project_objective`** (`docs/PROJECT_OVERVIEW.md`, `README.md`):
   > Virtual Software Workplace Simulator (AI Summit 2026 Hackathon) trains a human junior developer inside a simulated company (Nile Software Systems) with four collaborating AI coworkers (Client, PM, Senior, QA). The human developer remains responsible for writing the engineering solution; agents never autonomously solve assignments or use mock/fake runtime responses.
2. **`modular_agent_architecture`** (`core/registry.py`, `core/contracts.py`, `agents/*/entrypoint.py`):
   > Each AI coworker exposes an independent public entrypoint (`agents/{client,pm,senior,qa}/entrypoint.py`) implementing `async def run(request: AgentRequest, services: AgentServices) -> AgentResult` and `def stream(request: AgentRequest, services: AgentServices) -> AsyncIterator[AgentStreamEvent]`. Core orchestration (`core/orchestrator.py`) and FastAPI (`main.py`) interact strictly with these entrypoints and never import private agent modules.
3. **`team_ownership`** (`docs/TEAM_GUIDE.md`, `docs/AGENT_INTEGRATION.md`):
   > Ali and Ziad jointly lead the multi-agent architecture. Ali owns the Senior Engineer Agent (`agents/senior/`) and Egyptian Arabic Voice Engine (`voice/`). Ziad owns the QA Engineer Agent (`agents/qa/`), execution/evaluation tools (`sandbox/`, `services/evaluation_service.py`), and system-wide integration. Salma owns the Project Manager Agent (`agents/pm/`). Mohamed Mahmoud owns the Client Agent (`agents/client/`).
4. **`direct_submission_architecture`** (`services/submission_service.py`, `main.py`, `database/migrations/versions/0002_direct_submissions.py`):
   > Mandatory GitHub Pull Requests were removed from the MVP workflow. Developers submit solutions directly via `POST /tasks/{task_id}/submissions/text` or `POST /tasks/{task_id}/submissions/pdf` (parsed page-by-page with PyMuPDF / `fitz`). Both methods normalize into `services.submission_content()` and enqueue a `TASK_SUBMITTED` event that executes `submission_graph` (QA -> Senior -> Deterministic Gate & Rubric Evaluation -> PM).
5. **`github_read_only_data_strategy`** (`services/github_service.py`, `scripts/import_github_projects.py`, `data/manifests/`):
   > GitHub is an authoritative read-only project knowledge source. Three real MIT-licensed repositories are imported and persisted in PostgreSQL (`projects`): `msiemens/tinydb` (commit `811910ccf6eeb84a76bf5fdd8ce36800737edf22`, validated with 233 passing upstream tests and 3 active scenarios: `setdefault`, `divide`, `multiply`), `miguelgrinberg/microblog` (`a975ef64864354867c88e0ed3a17ba7d17dca752`), and `fastapi/full-stack-fastapi-template` (`f8c6c147b12bb1c4d3253cc1b06f8b5ef81b10dd`).
6. **`database_and_orchestration_state`** (`database/models.py`, `database/connection.py`, `core/orchestrator.py`):
   > PostgreSQL 17 (`127.0.0.1:55432`, SQLite rejected) owns durable business state across 15 tables managed by Alembic migrations `0001_foundation.py` and `0002_direct_submissions.py`. LangGraph owns short-lived execution graphs (`direct_graph` and `submission_graph`). Never edit frozen migration `0001_foundation.py`; create a new Alembic revision for schema changes.
7. **`independent_egyptian_voice_engine`** (`voice/voice_engine.py`, `voice/conversation_bridge.py`, `voice/livekit_worker.py`, `voice_agent/`):
   > `voice/voice_engine.py` is the single public voice facade. Role agents never import LiveKit, STT, or TTS modules. Preserves `masterofaudio2077/voicetut-egyptian-tashkeel`, reference speaker `Abdelrahman`, `32` inference steps, guidance scale `2.0`, cached `VoiceClonePrompt`, natural sentence segmentation (`. ! ? ؟ \n`), Groq Whisper 16 kHz PCM16 STT, Silero VAD, and the persistent RTX 4060 CUDA worker. Text and voice use the same role agents and PostgreSQL history over `POST /agents/{role}/stream`.
8. **`qa_evidence_and_evaluation_integrity`** (`core/contracts.py`, `core/policies.py`, `services/evaluation_service.py`):
   > `QAOutput` findings require explicit `evaluation_method` (`document_review`, `requirements_validation`, `static_code_review`, `test_plan_review`, `automated_execution`) and `evidence_type` (`executed_test`, `static_analysis`, `document_evidence`, `llm_assessment`, `user_reported`, `insufficient_evidence`, `not_verified`). `automated_execution` and `executed_test` are stripped unless the Docker sandbox runner actually executed tests. `completion_allowed()` requires `qa_status == "passed"`, `senior.verdict == "approved"`, `extraction_status != "insufficient_extraction"`, and matching latest attempt and requirement version.
9. **`implementation_history`** (`docs/CHANGELOG.md`, `docs/HANDOVER.md`):
   > Codex built the Phase 1 foundation (core contracts, registry, PostgreSQL 17 migration 0001, 3 GitHub project imports, 3 TinyDB scenarios, Docker QA runner, VoiceEngine facade, and 29 initial tests). Antigravity completed Phase 2–4 (migration 0002, PyMuPDF PDF & text submission service, updated LangGraph `submission_graph`, 6-category `EvaluationService`, FastAPI submission endpoints, live E2E verification, Senior Agent CUDA VoiceTut synthesis verification, 38 passing tests, Graphify v0.9.123 verification, shared agent memory, and publication to `Ali-Developments/Multi-Agent-System`).
10. **`current_status_and_next_tasks`** (`docs/IMPLEMENTATION_STATUS.md`, `docs/CODEX_HANDOVER.md`):
    > Verified: 38/38 pytest tests (`RUN_DATABASE_TESTS=1`), 0 Ruff errors, live 4-agent LLM workflow with text rejection -> PDF revision approval -> rubric evaluation (`aggregate=94.2`) -> 6 `SkillProfile` updates, Senior voice GPU synthesis (`RTF=0.228`), and local Graphify graph (82 files, 516 nodes, 1,570 edges, 34 communities). Unverified/Next: physical human microphone & LiveKit room listening check, requirement-change approval endpoint (`requirement_change_approved`), scenarios for Microblog/FastAPI Template, and frontend UI integration.

