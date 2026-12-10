# Project Handover & Shared Agent Memory (`docs/HANDOVER.md`)

**Last Updated**: 2026-11-29  
**Workspace Root**: `D:\Competitions\AOU\Multi-Agent-System`  
**Previous Agents**: OpenAI Codex (Initial Foundation) $\rightarrow$ Google Antigravity (Direct Text/PDF Submission Migration, End-to-End Live Verification, Voice Verification, Graphify & Shared Memory Handover)

---

## 1. Quick Orientation for the Next Agent

Before scanning the repository:
1. Read [`AGENTS.md`](../AGENTS.md), this file (`docs/HANDOVER.md`), [`docs/IMPLEMENTATION_STATUS.md`](IMPLEMENTATION_STATUS.md), and [`docs/DECISIONS.md`](DECISIONS.md).
2. Query the local Graphify knowledge graph (`graphify-out/graph.json`):
   - **Current Graphify Metrics**: **82 code files · 516 nodes · 1,570 edges · 34 communities** (`92% EXTRACTED`, `8% INFERRED`, `0% AMBIGUOUS`, `0` import cycles).
   - **Graphify CLI**: `graphify query "<question>"`, `graphify explain "<symbol>"`, `graphify path "<A>" "<B>"`.
   - **Graphify MCP**: Configured in `%USERPROFILE%\.gemini\antigravity\mcp_config.json` (`uv run --with graphifyy==0.9.123 --with mcp -m graphify.serve D:/Competitions/AOU/Multi-Agent-System/graphify-out/graph.json`), exposing 13 tools (`query_graph`, `affected`, `get_node`, `get_section`, `get_neighbors`, `get_community`, `god_nodes`, `graph_stats`, `shortest_path`, `import_cycles`, `list_prs`, `get_pr_impact`, `triage_prs`).
   - *Note*: The active Antigravity conversation started before `mcp_config.json` was written at 17:43, so `graphify` was verified directly over JSON-RPC stdio and CLI (`graphify 0.9.123`), and will auto-load in new Antigravity sessions.

---

## 2. Current Architecture & Completed Features

```mermaid
flowchart LR
    Dev[Developer / CLI / Swagger] --> API[FastAPI main.py]
    Voice[LiveKit + VoiceTut GPU Worker] --> API
    API --> AgentSvc[services/agent_service.py]
    AgentSvc --> DirectGraph[core/orchestrator.py::direct_graph]
    DirectGraph --> Registry[core/registry.py]
    Registry --> Roles["agents/{client,pm,senior,qa}/entrypoint.py"]
    Roles --> Runtime[services/agent_runtime.py]
    Runtime --> Facade[services/agent_services.py]
    Facade --> PG[(PostgreSQL 17 :55432)]
    Facade --> GH[Read-Only GitHub & Pinned Snapshots]
    API --> SubSvc[services/submission_service.py + PyMuPDF]
    SubSvc --> PG
    SubSvc --> SubGraph[core/orchestrator.py::submission_graph]
    SubGraph --> Roles
    SubGraph --> EvalSvc[services/evaluation_service.py]
```

### Completed & Verified Subsystem Inventory
1. **Modular Role Entrypoints (`agents/{client,pm,senior,qa}/entrypoint.py`)**:
   - Every role exposes `async def run(request: AgentRequest, services: AgentServices) -> AgentResult` and `def stream(request: AgentRequest, services: AgentServices) -> AsyncIterator[AgentStreamEvent]`.
   - Validated by `AgentRegistry.register()` in [core/registry.py](file:///d:/Competitions/AOU/Multi-Agent-System/core/registry.py).
2. **Direct Text & PyMuPDF PDF Submission System ([services/submission_service.py](file:///d:/Competitions/AOU/Multi-Agent-System/services/submission_service.py))**:
   - `create_text_submission()`, `create_pdf_submission()`, `extract_pdf_content()`, `get_submission()`, `get_submission_content()`, `list_task_submissions()`, `process_submission()`, `update_submission_status()`, `create_revision()`.
   - Real page-level text and image metadata extraction via **PyMuPDF (`fitz`)** with `%PDF-` header checks, 10 MB size limit (`413`), 100-page cap, NUL stripping, path traversal guard, and `insufficient_extraction` detection for blank/image-only PDFs.
   - Mandatory GitHub PRs and user-owned GitHub forks removed from the MVP path (`working_repository` and `github_login` are optional).
3. **PostgreSQL 17 Persistence & Alembic Migrations (`database/`)**:
   - Running in Docker container `multi-agent-system-postgres-1` on `127.0.0.1:55432`.
   - Migrations `0001` ([0001_foundation.py](file:///d:/Competitions/AOU/Multi-Agent-System/database/migrations/versions/0001_foundation.py)) and `0002` ([0002_direct_submissions.py](file:///d:/Competitions/AOU/Multi-Agent-System/database/migrations/versions/0002_direct_submissions.py)) applied (`alembic current` = `0002 (head)`).
4. **LangGraph Multi-Agent Review Workflow ([core/orchestrator.py](file:///d:/Competitions/AOU/Multi-Agent-System/core/orchestrator.py))**:
   - `submission_graph`: **QA Agent (`qa`) $\rightarrow$ Senior Engineer Agent (`senior`) $\rightarrow$ Deterministic Transition & Evaluation (`transition`) $\rightarrow$ Project Manager Agent (`pm`)**.
   - Enforces `completion_allowed()` ([core/policies.py](file:///d:/Competitions/AOU/Multi-Agent-System/core/policies.py)): task completes only when `qa_status == "passed"`, `senior.verdict == "approved"`, `extraction_status != "insufficient_extraction"`, `task.latest_submission_id == submission.id`, `reviewed_attempt == tested_attempt == current_attempt`, and `review.requirement_version == current_requirement.version`.
5. **Evidence-Based Rubric Evaluation ([services/evaluation_service.py](file:///d:/Competitions/AOU/Multi-Agent-System/services/evaluation_service.py))**:
   - Computes rubric scores across `functional_correctness` (35%), `code_quality` (20%), `testing` (15%), `problem_solving` (15%), `communication` (10%), and `workflow_discipline` (5%), distinguishing `document_assessed_unexecuted` from `observed_suite_only`, and updates `SkillProfile` rows.
6. **Independent Egyptian Arabic Voice Engine (`voice/` & `voice_agent/`)**:
   - Public facade [voice/voice_engine.py](file:///d:/Competitions/AOU/Multi-Agent-System/voice/voice_engine.py) + SSE bridge [voice/conversation_bridge.py](file:///d:/Competitions/AOU/Multi-Agent-System/voice/conversation_bridge.py) + LiveKit worker [voice/livekit_worker.py](file:///d:/Competitions/AOU/Multi-Agent-System/voice/livekit_worker.py).
   - Preserves `masterofaudio2077/voicetut-egyptian-tashkeel`, speaker `Abdelrahman`, `32` inference steps, guidance `2.0`, natural sentence segmentation, and isolated GPU interpreter `D:\Competitions\AOU\Simulation work\Egyptian-Voice-AI-Lab\models\.venv_omnivoice\Scripts\python.exe`.

---

## 3. Latest Git Status & Safe Tracking Strategy

- **Current Git Status**: `fatal: not a git repository (or any of the parent directories): .git`. The workspace directory `D:\Competitions\AOU\Multi-Agent-System` has not had `git init` executed yet, per strict restriction not to initialize or push without team confirmation.
- **Updated [`.gitignore`](../.gitignore)**:
  - Excludes `.env`, `.env.*` (except `!.env.example`), `.venv/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `models/`, `logs/`, `artifacts/`, `private/`, `*.wav`, and transient Graphify cache/backup directories (`graphify-out/cache/`, `graphify-out/20*/`, `graphify-out/.graphify_*`, `graphify-out/.cloud-cta-shown`).
  - Explicitly allows tracking of `AGENTS.md`, `.agents/rules/*.md`, `docs/*.md`, `docs/agents/*.md`, `graphify-out/GRAPH_REPORT.md`, `graphify-out/graph.json`, and `graphify-out/manifest.json`.

---

## 4. Verification Summary & Evidence Classification

| Verification Layer | Status | Exact Evidence |
|---|---|---|
| **Static Analysis & Linter (`ruff`)** | **Verified (0 errors)** | `python -m ruff check core services agents database api sandbox scripts voice tests main.py` $\rightarrow$ `All checks passed!` |
| **Static Knowledge Graph (`graphify`)** | **Verified** | `graphify-out/graph.json` & `graphify-out/GRAPH_REPORT.md`: 82 files, 516 nodes, 1,570 edges, 34 communities, 0 import cycles. |
| **Automated Unit, Security & DB Tests (`pytest`)** | **Verified (38 passed, 0 failed, 0 skipped)** | `$env:RUN_DATABASE_TESTS='1'; .\.venv\Scripts\python.exe -m pytest -v` (2.32s against live PostgreSQL 17 on `:55432`). |
| **Live End-to-End Multi-Agent & Submission Workflow** | **Verified** | `artifacts/live-agents.json` (Session `0984bafd-b8e5-4fbc-a0de-9ecc43b6f203`, Task `7a583b91-6adf-4527-a0b6-eaf13d603c5f`): Attempt 1 (`TEXT`) rejected (`changes_requested`, `revision_count=1`); Attempt 3 (`PDF`, 2 pages, 2,403 chars via PyMuPDF) passed QA (`06ea75de-0148-4d8c-b2b2-2a443b8c64db`) & approved by Senior (`3c288c19-e4c1-48f7-bde9-99d351638ac7`) $\rightarrow$ Task `completed`, Evaluation `81b8908b-2453-4cbe-84da-22672e8ec22f` (`aggregate = 94.2`), 6 `SkillProfile` rows updated. |
| **Live Senior Agent Voice Streaming & GPU TTS Synthesis** | **Verified** | `artifacts/tts-verification.json` & `artifacts/senior-voice.wav` (Request `9c1a6288-6860-4b81-8730-5569d3ff8b4e`, `role="senior"`, `channel="voice"`): 24 kHz mono WAV, `25.16 s` audio synthesized in `5.747 s` (`RTF = 0.228`, `2,294 MB` peak VRAM on RTX 4060). |
| **Human Microphone Capture & LiveKit Room Listening** | **Unverified (Requires Human Operator)** | Requires a human user with a physical microphone and speakers joining the LiveKit room `workplace-<SESSION_ID>`. Never claim human listening verification until performed by a human. |

---

## 5. Exact Local Startup & Verification Commands

```powershell
# 1. Start PostgreSQL 17 container (127.0.0.1:55432)
docker compose up -d postgres

# 2. Apply Alembic migrations (head = 0002)
.\.venv\Scripts\python.exe -m alembic upgrade head

# 3. Seed company, real GitHub project manifests, and validated scenarios
.\.venv\Scripts\python.exe -m scripts.seed_database

# 4. Create a developer user and copy the printed bearer token
.\.venv\Scripts\python.exe -m scripts.create_user --name "Developer"

# 5. Start FastAPI backend (http://127.0.0.1:8000 | Swagger: http://127.0.0.1:8000/docs)
.\scripts\start_backend.ps1

# 6. Start durable background workflow worker (in a second terminal)
.\.venv\Scripts\python.exe -m scripts.worker

# 7. Run automated test suite & linter
$env:RUN_DATABASE_TESTS='1'
.\.venv\Scripts\python.exe -m pytest -v
python -m ruff check core services agents database api sandbox scripts voice tests main.py

# 8. Refresh Graphify after code edits
graphify update .
```

---

## 6. Next Implementation Priorities for Incoming Agents

1. **Teammate Specialized Agent Replacements**:
   - **Mohamed Mahmoud (`agents/client/`)**, **Salma (`agents/pm/`)**, **Ali (`agents/senior/`)**, and **Ziad (`agents/qa/`)** can enrich their internal role packages (e.g., custom multi-step subgraphs or domain rubrics) while preserving `agents/<role>/entrypoint.py`.
2. **Frontend Integration**:
   - Connect the team's web frontend to the verified FastAPI endpoints (`/projects`, `/scenarios`, `/sessions`, `/agents/{role}/chat`, `/agents/{role}/stream`, `/tasks/{task_id}/submissions/text`, `/tasks/{task_id}/submissions/pdf`, `/submissions/{submission_id}/qa`, `/submissions/{submission_id}/review`, `/tasks/{task_id}/evaluation`, `/voice/token`).
3. **Human LiveKit Microphone & Playout Check**:
   - Run `.\scripts\start_voice.ps1` with a valid `VOICE_SESSION_ID` and `VOICE_USER_TOKEN` and perform a live microphone-to-LiveKit-to-VoiceTut listening check.
4. **Additional Scenario Authoring**:
   - Author and validate scenarios for `miguelgrinberg/microblog` and `fastapi/full-stack-fastapi-template` (already imported in PostgreSQL `projects`).



## 7. Phase 5 Frontend Finalization & Dynamic 4-Role Voice Routing Checkpoint (2026-11-29)

- **Frontend Production Build & Code Splitting (`frontend/`)**:
  - Preserved all Codex and Antigravity frontend components (`WorkspaceShell`, `OnboardingPage`, `ProfilePage`, `ProjectCatalogPage`, `TaskWorkspace`, `ChatPage`, `Markdown`, `VoicePage`, `PerformancePage`, `Assessment`).
  - Configured Rollup `manualChunks` (`livekit`, `recharts`, `markdown`) in `frontend/vite.config.ts` so `npm run build` succeeds in `3.75s` with `0` chunk warnings.
- **Dynamic Four-Role LiveKit Voice Routing (`client`, `pm`, `senior`, `qa`)**:
  - `POST /voice/token` (`main.py`, `api/schemas.py`) accepts `role: Literal["client", "pm", "senior", "qa"] = "senior"` and issues a room token for `workplace-<session_id>-<role>` with deterministic `conversation_id`.
  - `VoiceEngine.for_room(room_name)` (`voice/voice_engine.py`, `voice/livekit_worker.py`) parses the target role from the room name and shares a single persistent GPU `VoiceTutWorkerClient` instance (`_SHARED_TTS_WORKER`) across all 4 roles.
  - Added HMAC-authenticated worker relay endpoints `POST /voice/internal/stream` and `POST /voice/internal/delivery/{request_id}` (`ConversationBridge.for_worker_secret()`), eliminating the need to restart the voice worker with a static per-session `VOICE_ROLE` or `VOICE_USER_TOKEN`.
- **End-to-End Live Browser Verification (`scripts/verify_frontend.py` & `artifacts/frontend/`)**:
  - Session `377fea31-f16a-411a-aeca-f6fb2948fd22`, Task `cc7d2133-7fca-4cf9-b8bb-1c4ea23607e7` (*Add a non-destructive default update operation*):
    - Attempt 1 (`TEXT`, `2dd5871e-e84b-4052-a41b-17757dd29f4c`) -> `qa = failed`, `senior = changes_requested`, `task.status = changes_requested`, `Evaluation` `35.3%` (`text-review.png`).
    - Attempt 2 (`PDF`, `39a19bda-b84e-4222-8c03-893df9ad23fb`, 2 pages parsed via PyMuPDF) -> `qa = passed`, `senior = approved`, `task.status = completed`, `Evaluation` `38da1d1b-2174-417e-944c-6e17d9e5573f` (`92.0%`, `critical_gate_passed = true`), 6 `SkillProfile` rows updated (`pdf-review.png`, `performance-1440.png`).
    - LiveKit Voice Room (`--phase voice`): Connected to `workplace-377fea31-f16a-411a-aeca-f6fb2948fd22-senior` on `wss://<livekit-project>.livekit.cloud` (`1 remote participant connected`, `Mode: dynamic_room_routing:senior`, `voice-connected.png`).
    - Responsive Multi-Viewport Audit (`--phase screens`): All 20 screenshots across `1920x1080`, `1440x900`, `768x1024`, and `390x844` passed with `0` horizontal overflow, `0` console errors, and `0` API errors.
- **Automated Tests, Linter & Graphify Refresh**:
  - `pytest` (`RUN_DATABASE_TESTS=1`): **40 passed, 0 failed, 0 skipped**.
  - `ruff`: **All checks passed (0 errors)**.
  - Local Graphify (`graphify update .`): **169 files · 1,929 nodes · 4,336 edges · 125 communities** (`graphify-out/graph.json`, `graphify-out/GRAPH_REPORT.md`).

## 8. Client Agent Checkpoint (2026-12-01, branch `feature/client-agent`)

- `agents/client/` now runs its own bounded pipeline (see `docs/agents/CLIENT_AGENT.md`); public entrypoints, `ClientOutput`, permissions and orchestration are unchanged.
- Verified in a cloud workspace without project dependencies: `tests/test_client_agent.py` 17 passed, 5 skipped (2 need SQLAlchemy, 3 need a live LLM key); entrypoint run checked with stubbed shared modules; ruff E/F/W clean on the new files.
- Re-verified on Mohamed's Windows machine with PostgreSQL 17 (Docker): 57 passed, 3 skipped (live LLM; later run separately: `tests/test_client_agent.py` 22/22 passed with a real Groq key), 2 failed (`test_real_github_projects_and_scenarios_seeded`, `test_direct_text_and_pdf_submissions_and_security_controls`) because a fresh clone has no `artifacts/scenario-*.json`, so no scenario is `available`. Not related to the Client Agent.
- **Still to run on the team machine**: `$env:RUN_DATABASE_TESTS='1'; .\.venv\Scripts\python.exe -m pytest -v`, `ruff check …`, `$env:RUN_LLM_TESTS='1'` live client tests, `python -m scripts.verify_agents`, and `graphify update .` (Graphify CLI was not available).
- Shared follow-ups for Ali & Ziad: `docs/agents/CLIENT_AGENT_SHARED_PROPOSALS.md` (P1 requirement-change approval workflow, P2 persist kickoff briefing, P3 scenario-authored changes, P4 export shared policy, P5 item-level requirement IDs).

## QA Agent evidence-driven verification (2026-12-01, branch `feature/qa-agent`)
- `agents/qa/validation.py` deterministically validates every official QA review: one finding per approved criterion, no `executed_test`/`automated_execution` without a runner report, `user_reported`/`llm_assessment` cannot support `met`, stale attempt / requirement mismatch / insufficient or partial extraction cannot pass, empty-findings `passed` is impossible. `entrypoint.py` wraps the shared tool loop; signatures unchanged. Spec: [`QA_AGENT.md`](QA_AGENT.md).
- Verified: `pytest` 57 passed, 7 skipped (DB tests need `RUN_DATABASE_TESTS=1`, not run here); `ruff` clean on `agents/qa` and the new test file. Not verified: live LLM behavior, prompt-injection resistance, voice output.
- Graphify 0.9.123 (`graphifyy` on PyPI) refreshed: 3,711 nodes · 6,402 edges · 296 communities (scan now includes `.agents/skills` and `frontend/`; earlier counts above are historical).
- Open shared items for the architecture leads: remove the orchestrator's empty-findings `passed` branch; define artifact format, isolation model and runner-report plumbing before executing direct submissions. See `QA_AGENT.md` section 9.

## Frontend redesign handover (2026-12-01)
Branch `feature/frontend-redesign`, nothing committed. Read `PRODUCT.md`, `DESIGN.md` and the Claude Doc plan first. Done: step 1 (tokens, shell, components) and step 2 (GitHub App sign-in, Tickets, Setup, with backend in `api/github_auth.py`, `api/tickets.py`, `services/github_app.py`, migration `0003`). Next: step 3 (Ticket page and Team chat). It must fix `POST /sessions`, which requires the repo owner to equal the learner's login, and decide where onboarding starts. To go live, create the GitHub App (user authorization on, callback `http://localhost:5173/api/auth/github/callback`, Administration, Contents and Metadata permissions), install it on the learner org, mark each template repo as a template, and set the `GITHUB_*` values in `.env` plus `template_repository` in each `data/scenarios/*.json`.

## 9. Project Manager Agent Role Pipeline (2026-12-03 → 2026-12-06, branch `feature/pm-agent`)

- **Implemented**: Bounded LangGraph `StateGraph` inside `agents/pm/` (`graph.py`, `planning.py`, `schemas.py`, `validation.py`, `prompts.py`, with helper deduplication in `d0b2f81`) preserving `entrypoint.py` signatures, `PMOutput`, and `PERMISSIONS["pm"]`, plus shared integration in `core/orchestrator.py`, `core/state.py`, `main.py`, and `services/agent_services.py` for F-01 partial-onboarding recovery, F-03 one-initial-task-per-session idempotency, P5 PM kickoff/debrief persistence, P2 primary-task auto-resolution + pre-SSE `owned_task` `403`, P1 persisted `Task.priority`/`requirement_id` + chronological ordering in `context()`, P6 bounded (`<= 10`) task-scoped `attempt_history` + QA `attempt_number`/`requirement_version` propagation in `reports()`, fail-closed empty-findings/malformed-count QA pass gating, `{}`/non-dict Senior review normalization, QA-fail/Senior-approve `"qa"` coworker routing, post-repair `validate_decision` recheck (<=1 repair call), uniform Markdown-normalized overclaim & fabricated `"QA passed"`/`"Senior approved"` reply guards, and Egyptian Arabic voice-channel fallback. Spec: [`docs/agents/PM_AGENT.md`](agents/PM_AGENT.md).
- **Deferred**: Student submission transport method (GitHub PR vs repo link vs direct upload) remains undecided and untouched (onboarding prompt text uses neutral workspace submission phrasing); `VoiceRelayChatInput.task_id`, session-level `submission()` fallback, P3 (`0004`), P4, Client P2 kickoff persistence, and P7 remain deferred ([`docs/agents/PM_AGENT_SHARED_PROPOSALS.md`](agents/PM_AGENT_SHARED_PROPOSALS.md)).
- **Verified (2026-12-06)**: `ruff check` clean (`0` errors) across PM, `services/agent_services.py`, `core/state.py`, and PM tests; **217 passed, 3 skipped** in PM+voice suites (`188` in `test_pm_agent.py`, `8` onboarding, `7` submission handoff, `10` task resolution, `4` voice); **14 passed** in `tests/test_security.py`; Alembic `0003 (head)` and all **20 PostgreSQL integration tests** (`test_database_integration.py` [6], `test_github_tickets.py` [13], `test_workflow_lock.py` [1]) passed against local **PostgreSQL 19.0** (`127.0.0.1:55432/workplace`, with seeded scenarios activated in the disposable test DB), bringing the full repository `pytest` suite (`RUN_DATABASE_TESTS=1`) to **309 passed, 6 skipped** (`0` failed, `0` collection errors).
- **Unverified Locally**: Live LLM (`RUN_LLM_TESTS=1` — `6` skipped across `test_pm_agent.py` [3] and `test_client_agent.py` [3]) and live VoiceTut / LiveKit / Groq STT playback (`models/voicetut_egyptian_tashkeel/` & `.env` absent) remain **unverified locally**. `graphify-out/` remains at its pre-existing working-tree snapshot.

## 10. Phase 1 — Backend Cloud Readiness Foundation (2026-12-10, `feature/pm-agent`)

- **Implemented**:
  - `core/config.py`: `normalize_database_url()` converts `postgres://` and `postgresql://` scheme prefixes to `postgresql+psycopg://` without touching credentials or query params, `SettingsConfigDict(..., hide_input_in_errors=True)` prevents secret leaks in validation errors, and `CORS_ORIGINS` (`parse_cors_origins()`) supports comma-separated HTTP(S) origins with localhost defaults while rejecting empty/malformed/wildcard values.
  - `main.py` & `.env.example`: `apply_cors()` wires `settings().cors_origin_list`; `load_dotenv()` populates optional local `.env` vars without requiring `.env` in production.
  - `pyproject.toml`, `requirements.txt`, `uv.lock`: Added `defusedxml>=0.7,<1` and `livekit-api>=1,<2` to primary `dependencies`, added optional `voice-worker` extra (`livekit-agents`, `livekit-plugins-silero`, `groq`, `numpy`, `soundfile`, `psutil`) without GPU/Torch packages in `.venv`, aligned `requirements.txt` (`-e .[test]`), and regenerated `uv.lock`.
  - `scripts/seed_database.py` & `scripts/import_github_projects.py`: Fresh DB seeding activates scenarios whose project manifest has `baseline_validation_status == "passed"` (or explicit `"status"`) without depending on gitignored `artifacts/scenario-*.json`, and preserves existing customized DB `Company`/`Project`/`Scenario` rows on repeated runs (`--overwrite` opt-in).
  - `docs/RUN_APPLICATION.md` & `docs/SETUP.md`: Documented Railway backend, worker, Alembic migration, and seeding commands.
- **Verified**: `tests/test_cloud_readiness.py` (`34 passed`), default `pytest` (`322 passed, 27 skipped`), full `RUN_DATABASE_TESTS=1 pytest` against PostgreSQL 19.0 (`343 passed, 6 skipped`), `ruff check --select E4,E7,E9,F`, `uv lock --check`, `uv pip check`, and offline `alembic upgrade head --sql` with `postgres://` URL. `graphify-out/` pre-existing local modifications preserved untouched.

## 11. Phase 2 — Frontend MVP Completion (2026-12-10, `feature/pm-agent`)

- **Implemented**:
  - `frontend/src/pages/TicketWorkspacePage.tsx` (`/tickets/:ticketId`) & `frontend/src/pages/SessionWorkspacePage.tsx` (`/sessions/:sessionId`): Full direct Text/PDF learner flow (ticket details, requirements & acceptance criteria from `/scenarios` + `/sessions/:id`, setup link, duplicate-guarded `POST /sessions`, explicit onboarding with `409` polling via `/sessions/:id/events`, URL refresh recovery).
  - `frontend/src/pages/SignInPage.tsx`, `frontend/src/lib/api.ts`, `frontend/src/components/shell/RequireAuth.tsx`: Preserved GitHub App OAuth while adding workspace account registration (`POST /auth/register`), bearer token login (`GET /users/me`), `401` token cleanup + redirect, and `processSubmission`/SSE stream hardening.
  - `frontend/src/components/workspace/AgentChatPanel.tsx`, `frontend/src/components/workspace/SubmissionPanel.tsx`, `frontend/src/lib/workplace.ts`, `frontend/src/index.css`: 4-role SSE chat with cancellation, retry, and assistant-only `<EvidenceRef>` citations; Text/PDF upload validation & XHR progress, automatic `/submissions/:id/process` + `409` polling, attempt selector, QA findings, Senior review, PM debrief, and Rubric Evaluation rendering.
  - `frontend/vitest.config.ts`, `frontend/src/test/{setup.ts,mvp_workspace.test.tsx}`: Added 10 Vitest + React Testing Library tests covering the MVP learner flows.
- **Deferred (Out of Phase 2 Scope)**: GitHub PR submission execution, LiveKit voice UI, and VoiceTut GPU audio synthesis remain outside Phase 2 MVP scope; backend files and DB schemas were not modified.
- **Verified**: `npm run typecheck` (`tsc -b`), `npm test` (`10 passed` in `src/test/mvp_workspace.test.tsx`), `npm run build` (`vite build`), and live headless browser checks against FastAPI + local PostgreSQL (`/sign-in`, `/tickets`, `/tickets/:id`, `POST /sessions`, `/sessions/:id` direct reload). Live LLM onboarding, SSE streaming replies, and LLM submission reviews were verified with frontend mocks only locally because `.env` / `LLM_API_KEY` is unset.

## 12. Phase 3.2 — MVP Deployment Infrastructure Preparation (2026-12-10, `feature/pm-agent`)

- **Implemented**:
  - `Dockerfile`, `.dockerignore`, `railway.toml`, `frontend/vercel.json`: Production Python 3.11 container (`uv sync --locked --no-dev --no-editable`, non-root `appuser`, `${PORT:-8000}`), Railway `DOCKERFILE` + `/ready` config, and Vercel SPA rewrite preserving `/assets/*`.
  - `main.py`, `scripts/worker.py`, `core/config.py`, `database/connection.py`, `services/submission_service.py`: SSE proxy headers + safe non-cancelling comment heartbeats, structured worker exception/lifecycle logging (`process_once`), validated `DB_POOL_SIZE`/`DB_MAX_OVERFLOW`/`DB_POOL_TIMEOUT`, and `ensure_submission_storage_dir()` + `.env.example` / `docs/RUN_APPLICATION.md` Volume (`RAILWAY_RUN_UID=0`, 1 API replica) instructions.
- **Deferred (Intentionally Excluded from Phase 3.2)**: No cloud provisioning/deployments performed (`Phase 3.3`); LiveKit, Modal VoiceTut, Docker PR runner, and S3/R2 remain deferred. Local container image build could not run because Docker CLI is not installed on the Windows host.
