# Comprehensive Coding Agent Handover (`docs/CODEX_HANDOVER.md`)

**Target Audience**: OpenAI Codex, Google Antigravity, and collaborating AI coding agents  
**Repository**: `Ali-Developments/Multi-Agent-System` (Private)  
**Local Workspace**: `D:\Competitions\AOU\Multi-Agent-System`  
**Last Updated**: 2026-12-09 (voice and demo section 10 of `docs/HANDOVER.md` is the newest state)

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
  - Independent **Egyptian Arabic Voice Engine** (`voice/voice_engine.py`) connecting LiveKit Agents, Silero VAD, Groq Whisper STT (16 kHz PCM16), and the local persistent GPU worker (`masterofaudio2077/voicetut-egyptian-tashkeel`, speakers per role: Client `Omar`, PM `Asmaa`, Senior `Abdelrahman`, QA `Yasmin`; 32 inference steps, guidance 2.0) to the selected workplace agent over authenticated SSE.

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
- All **40 `pytest` unit, security, workflow concurrency lock, dynamic voice routing, and live PostgreSQL integration tests** (`$env:RUN_DATABASE_TESTS='1'; .\.venv\Scripts\python.exe -m pytest -v`).
- Ruff static analysis (`python -m ruff check core services agents database api sandbox scripts voice tests main.py` $\rightarrow$ `0` errors).
- All 4 real LLM role agents (`client`, `pm`, `senior`, `qa`) with tool loops, gzip/deflate Groq transport fix (`services/llm_factory.py`), and JSON schema validation.
- PostgreSQL transaction advisory lock (`pg_try_advisory_xact_lock` in `services/event_service.py::execute_event` & `tests/test_workflow_lock.py`) preventing concurrent duplicate execution between inline API routes and `scripts/worker.py`.
- Direct text and PyMuPDF PDF submissions, page-level extraction metadata, attempt locking, revision loop, deterministic task completion gate, rubric evaluation, and skill profile updates.
- **Dynamic Four-Role LiveKit Voice Routing (`client`, `pm`, `senior`, `qa`)**: `POST /voice/token` issues role-scoped LiveKit room tokens (`workplace-<session_id>-<role>`), `VoiceEngine.for_room(room_name)` dynamically routes each room to the requested AI coworker while sharing a single persistent GPU `VoiceTutWorkerClient` instance (`_SHARED_TTS_WORKER`), and HMAC-authenticated worker relay endpoints (`POST /voice/internal/stream`, `POST /voice/internal/delivery/{request_id}`) allow a single multi-session worker to stream any authorized session/role.
- **Production React 19 + TypeScript + Vite 6 + Tailwind v4 Frontend (`frontend/`)**:
  - Verified production build (`npm run build` in `3.75s`, clean `manualChunks` splitting for `livekit`, `recharts`, and `markdown`).
  - Verified full end-to-end browser workflow in headless Chrome via `scripts/verify_frontend.py` on session `377fea31-f16a-411a-aeca-f6fb2948fd22` / task `cc7d2133-7fca-4cf9-b8bb-1c4ea23607e7`: onboarding (`onboarding-*.png`), catalog selection (`catalog-1440.png`), SSE streaming chat with PM & Senior (`chat-Project-Manager.png`, `chat-Senior-Engineer.png`), Attempt 1 Text submission rejection (`2dd5871e-e84b-4052-a41b-17757dd29f4c`, `35.3%`, `text-review.png`), Attempt 2 2-page PDF submission approval (`39a19bda-b84e-4222-8c03-893df9ad23fb`, `92.0%`, `task.status = completed`, `pdf-review.png`), live LiveKit Cloud room connection (`workplace-377fea31-f16a-411a-aeca-f6fb2948fd22-senior`, `1 remote participant connected`, `voice-connected.png`), and 20 responsive screenshots across `1920x1080`, `1440x900`, `768x1024`, and `390x844` with zero horizontal overflow, zero console errors, and zero failed API responses.
- Local Graphify CLI and MCP stdio server (`graphify-out/graph.json`: **169 files · 1,929 nodes · 4,336 edges · 125 communities** including frontend TypeScript/React components and installed skills).

### Unverified / Pending External Action
- **Physical Human Microphone Capture & Subjective LiveKit Speaker Playout**: WebRTC room join (`Connected`, `1 remote participant connected`) and GPU WAV synthesis (`RTF = 0.228`) are verified automatically, but physical human microphone speech and subjective speaker listening require a human operator.
- **Visual Diagram OCR in PDFs**: Image-only pages in PDFs are detected by PyMuPDF and flagged as `image_only_unverified` (`partial_extraction` or `insufficient_extraction`); no vision OCR model is called on embedded PDF images yet.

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

## 9. Phase 5 Frontend Finalization & Dynamic 4-Role Voice Routing Milestone (2026-11-29)

- **Preserved & Completed Codex Frontend Implementation**:
  - Completed the interrupted browser E2E verification on session `377fea31-f16a-411a-aeca-f6fb2948fd22` / task `cc7d2133-7fca-4cf9-b8bb-1c4ea23607e7`:
    - Attempt 1 (`TEXT`, `2dd5871e-e84b-4052-a41b-17757dd29f4c`) -> `qa = failed`, `senior = changes_requested`, `task.status = changes_requested`, `Evaluation` `f076e3dd-481b-4ef7-a7a0-06dc4d549637` (`aggregate = 35.3%`).
    - Attempt 2 (`PDF`, `39a19bda-b84e-4222-8c03-893df9ad23fb`, 2 pages parsed via PyMuPDF) -> `qa = passed` (`TestRun` `0b02c908-6858-4388-b6d9-ec4ae5b16cb6`), `senior = approved` (`Review` `a9492d0d-e3f2-4475-8866-1795815bafa7`), `task.status = completed`, `Evaluation` `38da1d1b-2174-417e-944c-6e17d9e5573f` (`aggregate = 92.0%`, `critical_gate_passed = true`), and 6 `SkillProfile` rows updated.
  - Implemented dynamic 4-coworker LiveKit room routing (`workplace-<session_id>-<role>`) across `api/schemas.py`, `main.py`, `voice/conversation_bridge.py`, `voice/voice_engine.py`, `voice/livekit_worker.py`, and `frontend/src/components/voice/VoicePage.tsx`, verified live against `wss://<livekit-project>.livekit.cloud` (`voice-connected.png`, `1 remote participant connected`).
  - Added Recharts `BarChart` telemetry in `PerformancePage.tsx`, progress bar visualizations in `Assessment.tsx`, `manualChunks` in `frontend/vite.config.ts`, and fixed `768px` tablet grid/header responsiveness (`0` overflow across `1920`, `1440`, `768`, `390`).
  - Created `docs/FRONTEND_ARCHITECTURE.md`, `docs/DESIGN_SYSTEM.md`, `docs/FRONTEND_INTEGRATION.md`, `docs/UI_UX_AUDIT.md`, and `docs/SKILLS_USAGE.md`.

## 10. Client Agent Milestone (2026-12-01, branch `feature/client-agent`)

- Client Agent now uses `agents/client/pipeline.py` instead of `services.agent_runtime.stream_agent`; read `docs/agents/CLIENT_AGENT.md` before editing it.
- `ProposedEvent(type="clarification")` from the client may carry `data.kind` = `open_question` or `requirement_change_proposal` (`status="proposed_pending_approval"`). They are not consumed yet; do not treat them as approved requirements.
- Shared next steps are listed in `docs/agents/CLIENT_AGENT_SHARED_PROPOSALS.md`.

## QA Agent evidence-driven verification (2026-12-01, branch `feature/qa-agent`)
- `agents/qa/validation.py` deterministically validates every official QA review: one finding per approved criterion, no `executed_test`/`automated_execution` without a runner report, `user_reported`/`llm_assessment` cannot support `met`, stale attempt / requirement mismatch / insufficient or partial extraction cannot pass, empty-findings `passed` is impossible. `entrypoint.py` wraps the shared tool loop; signatures unchanged. Spec: [`QA_AGENT.md`](QA_AGENT.md).
- Verified: `pytest` 57 passed, 7 skipped (DB tests need `RUN_DATABASE_TESTS=1`, not run here); `ruff` clean on `agents/qa` and the new test file. Not verified: live LLM behavior, prompt-injection resistance, voice output.
- Graphify 0.9.123 (`graphifyy` on PyPI) refreshed: 3,711 nodes · 6,402 edges · 296 communities (scan now includes `.agents/skills` and `frontend/`; earlier counts above are historical).
- Open shared items for the architecture leads: remove the orchestrator's empty-findings `passed` branch; define artifact format, isolation model and runner-report plumbing before executing direct submissions. See `QA_AGENT.md` section 9.

## Frontend redesign handover (2026-12-01)
Branch `feature/frontend-redesign`, nothing committed. Read `PRODUCT.md`, `DESIGN.md` and the Claude Doc plan first. Done: step 1 (tokens, shell, components) and step 2 (GitHub App sign-in, Tickets, Setup, with backend in `api/github_auth.py`, `api/tickets.py`, `services/github_app.py`, migration `0003`). Next: step 3 (Ticket page and Team chat). It must fix `POST /sessions`, which requires the repo owner to equal the learner's login, and decide where onboarding starts. To go live, create the GitHub App (user authorization on, callback `http://localhost:5173/api/auth/github/callback`, Administration, Contents and Metadata permissions), install it on the learner org, mark each template repo as a template, and set the `GITHUB_*` values in `.env` plus `template_repository` in each `data/scenarios/*.json`.

## 11. Project Manager Agent Milestone (2026-12-03 → 2026-12-05, uncommitted on branch `feature/pm-agent`)

- **Implemented**: `agents/pm/` runs an internal LangGraph `StateGraph` (`graph.py`, `planning.py`, `schemas.py`, `validation.py`, `prompts.py`) with `entrypoint.py` signatures, `PMOutput`, and `PERMISSIONS["pm"]` preserved. Shared wiring in `core/orchestrator.py`, `core/state.py`, `main.py`, and `services/agent_services.py` adds F-01 partial-onboarding recovery, F-03 one-initial-task-per-session idempotency, P5 PM kickoff/debrief persistence, P2 primary-task auto-resolution (`_resolve_primary_task_id` + pre-SSE `owned_task` `403`), P1 persisted `priority`/`requirement_id` + chronological `Task` ordering in `context()`, P6 bounded (`<= 10`) task-scoped `attempt_history` in `reports()`, post-repair `validate_decision` recheck (<=1 repair call), uniform Markdown-normalized safety regexes, and Egyptian Arabic voice-channel fallback. Spec: [`docs/agents/PM_AGENT.md`](agents/PM_AGENT.md).
- **Deferred**: Student submission method (GitHub PR vs repo link vs direct upload) is undecided and untouched; `VoiceRelayChatInput.task_id`, session-level `submission()` fallback, P3 (`0004`), P4, Client P2 kickoff persistence, and P7 remain deferred in [`docs/agents/PM_AGENT_SHARED_PROPOSALS.md`](agents/PM_AGENT_SHARED_PROPOSALS.md).
- **Unit / Mock Verified**: `ruff` clean (`0` errors) across PM & `services/agent_services.py`; **172 passed, 3 skipped** in PM+voice suites (`175` collected); **230 passed, 7 skipped** across all 9 collectible `.venv` test suites (`test_pm_agent.py`, `test_pm_onboarding_handoff.py`, `test_pm_submission_handoff.py`, `test_task_resolution.py`, `test_voice_streaming.py`, `test_client_agent.py`, `test_contracts.py`, `test_qa_validation.py`, `test_workflow_lock.py`).
- **Blocked / Not Verified Locally**: `test_database_integration.py`, `test_github_tickets.py`, and `test_security.py` failed collection (missing `defusedxml`/`cryptography` in `.venv`); live PostgreSQL 17 (`RUN_DATABASE_TESTS=1`, port `55432` closed, no `.env`), live LLM (`RUN_LLM_TESTS=1`), and live LiveKit/Groq STT/VoiceTut GPU playback (`models/voicetut_egyptian_tashkeel/` and voice packages absent). Graphify `graphify-out/` was not regenerated on 2026-12-05 (last refreshed 2026-12-03: 4,189 nodes · 7,820 edges · 304 communities).
