# Project Changelog (`docs/CHANGELOG.md`)

All notable implementation milestones across OpenAI Codex and Google Antigravity sessions are recorded here.

---

## [2026-12-01] — QA Agent: evidence-driven, fail-closed verification (Ziad, branch `feature/qa-agent`)
- Added `agents/qa/validation.py` (deterministic criterion mapping, evidence/verdict rules, stale/version/extraction gates), rewrote `agents/qa/prompts.py`, wrapped `agents/qa/entrypoint.py` (public signatures unchanged).
- Added `tests/test_qa_validation.py`; full suite 57 passed, 7 skipped (DB tests need `RUN_DATABASE_TESTS=1`). Spec: [`QA_AGENT.md`](QA_AGENT.md). Graphify not refreshed (CLI not installed on this machine).
- Open shared-system items (orchestrator empty-findings pass, runner for direct submissions): see `QA_AGENT.md` section 9.

---

## [2026-11-29] — Phase 3: Shared Coding Agent Memory, Graphify MCP Verification & Handover Finalization (Antigravity)
- **Shared Agent Rules & Handover Protocol**:
  - Created [`AGENTS.md`](../AGENTS.md), [`.agents/rules/project_memory.md`](../.agents/rules/project_memory.md), and updated [`.agents/rules/graphify.md`](../.agents/rules/graphify.md).
  - Created persistent project memory files: [`docs/HANDOVER.md`](HANDOVER.md), [`docs/DECISIONS.md`](DECISIONS.md), and [`docs/CHANGELOG.md`](CHANGELOG.md), and updated [`docs/IMPLEMENTATION_STATUS.md`](IMPLEMENTATION_STATUS.md).
- **Graphify MCP & CLI Verification**:
  - Verified local Graphify `v0.9.123` CLI and JSON-RPC stdio MCP server (`graphify.serve`) against `graphify-out/graph.json` (**82 code files · 516 nodes · 1,570 edges · 34 communities · 0 import cycles**).
  - Verified all 13 MCP tools (`query_graph`, `affected`, `get_node`, `get_section`, `get_neighbors`, `get_community`, `god_nodes`, `graph_stats`, `shortest_path`, `import_cycles`, `list_prs`, `get_pr_impact`, `triage_prs`) and traced `submission_service.py` $\rightarrow$ `submission_graph()` $\rightarrow$ `workflow_agent()` $\rightarrow$ `agents/{qa,senior,pm}/entrypoint.py`.
- **Safe Git Tracking Strategy**:
  - Updated [`.gitignore`](../.gitignore) to protect credentials, weights, runtime artifacts, audio files, and Graphify caches while allowing `AGENTS.md`, `.agents/rules/`, `docs/`, and curated `graphify-out/{graph.json,GRAPH_REPORT.md,manifest.json}` to be tracked when the team initializes Git.

---

## [2026-11-29] — Phase 2: Direct Text/PDF Submission Migration & Live End-to-End Verification (Antigravity)
- **Database Migration `0002_direct_submissions.py`**:
  - Added direct submission columns (`user_id`, `session_id`, `submission_type`, `text_content`, `file_path`, `extracted_content`, `extraction_status`, `extraction_metadata`, `requirements_version`, `attempt_number`, `status`, `submitted_at`, `reviewed_at`) to `submissions`.
  - Made GitHub PR fields (`repository_id`, `repository`, `pr_number`, `url`, `base_sha`, `head_sha`), `users.github_login`, and `sessions.working_repository` nullable.
  - Added `uq_submissions_task_attempt` unique constraint and expanded `ck_tasks_status` check constraint on `tasks`.
- **Direct Submission Service ([`services/submission_service.py`](../services/submission_service.py))**:
  - Implemented PyMuPDF (`fitz`) PDF parsing (`extract_pdf_content`), file size/header/page validation, controlled storage under `artifacts/submissions/<session_id>/<task_id>/`, and full submission lifecycle functions (`create_text_submission`, `create_pdf_submission`, `get_submission`, `get_submission_content`, `list_task_submissions`, `process_submission`, `update_submission_status`, `create_revision`).
- **LangGraph Orchestrator & Contracts ([`core/orchestrator.py`](../core/orchestrator.py), [`core/contracts.py`](../core/contracts.py), [`core/policies.py`](../core/policies.py))**:
  - Extended `QAOutput` with `verdict`, `evaluation_methods`, and `findings` (`QAFinding` with `evaluation_method` and `evidence_type`).
  - Updated `submission_graph` so direct text and PDF submissions run through QA Agent $\rightarrow$ Senior Engineer Agent $\rightarrow$ Deterministic Transition & Evaluation $\rightarrow$ PM Agent.
  - Updated `AgentServices` (`services/agent_services.py`) to expose `submission_content()` and read local pinned repository snapshots before remote GitHub API fallback.
- **Evaluation Service ([`services/evaluation_service.py`](../services/evaluation_service.py))**:
  - Implemented 6-category weighted rubric scoring (`functional_correctness` 35%, `code_quality` 20%, `testing` 15%, `problem_solving` 15%, `communication` 10%, `workflow_discipline` 5%) with explicit `document_assessed_unexecuted` vs. `observed_suite_only` distinction and automatic `SkillProfile` updates.
- **FastAPI Endpoints ([`main.py`](../main.py), [`api/schemas.py`](../api/schemas.py))**:
  - Added `POST /tasks/{task_id}/submissions/text`, `POST /tasks/{task_id}/submissions/pdf`, `GET /submissions/{submission_id}`, and `GET /tasks/{task_id}/submissions`, and enriched `GET /submissions/{submission_id}/qa`, `GET /submissions/{submission_id}/review`, and `GET /tasks/{task_id}/evaluation`.
- **Live E2E & Voice Verification**:
  - Seeded `Company` (`Nile Software Systems (Virtual Workplace)`), verified all 3 GitHub projects and 3 TinyDB scenarios in PostgreSQL, executed the full direct text + PDF revision/approval workflow (`artifacts/live-agents.json`), verified Senior Agent voice streaming and GPU VoiceTut WAV synthesis (`artifacts/tts-verification.json`, `artifacts/senior-voice.wav`), and expanded the automated test suite to **38 passing tests** (`0` warnings/errors in `ruff`).

---

## [2026-11-29] — Phase 1: Initial Foundation Implementation (OpenAI Codex)
- Implemented initial modular monolith layout (`core/`, `database/`, `services/`, `agents/`, `api/`, `sandbox/`, `voice/`, `scripts/`, `tests/`, `docs/`).
- Configured PostgreSQL 17 Docker service on port `55432` and initial Alembic migration `0001_foundation.py`.
- Imported 3 real MIT-licensed GitHub repositories (`msiemens/tinydb`, `miguelgrinberg/microblog`, `fastapi/full-stack-fastapi-template`) and validated 3 TinyDB scenarios (`divide`, `multiply`, `setdefault`) in isolated Docker containers (`sha256:48159dcba5e4a8bf04c861d530baaf22e1b174a02e40bfed8fe32889c56608fc`).
- Integrated local `voice_agent/` and `models/voicetut_egyptian_tashkeel/` behind `voice/voice_engine.py` and verified initial 29 contract/security/database tests.

## [2026-11-29] — Phase 5: Production Frontend Finalization, Dynamic 4-Role LiveKit Voice Routing & Full Browser E2E Verification (Codex -> Antigravity)
- **Production React 19 + TypeScript + Tailwind v4 Frontend (`frontend/`)**:
  - Completed and verified all routes (`/`, `/projects`, `/chat`, `/voice`, `/performance`, `/profile`) plus registration/token onboarding, live SSE coworker streaming with `AbortController`, Text & PyMuPDF PDF submission forms with `XMLHttpRequest` upload progress, 5-stage review pipeline, 6-category rubric breakdown (`Assessment.tsx`), Recharts skill distribution chart (`PerformancePage.tsx`), and Rollup `manualChunks` code splitting (`frontend/vite.config.ts`).
- **Workflow Execution Concurrency Guard & Groq Transport Fix**:
  - Preserved Codex's PostgreSQL advisory transaction lock (`pg_try_advisory_xact_lock` in `services/event_service.py` & `tests/test_workflow_lock.py`) and explicit `Accept-Encoding: gzip, deflate` header in `services/llm_factory.py`.
- **Dynamic Four-Role LiveKit Voice Routing (`client`, `pm`, `senior`, `qa`)**:
  - Updated `api/schemas.py`, `main.py`, `voice/conversation_bridge.py`, `voice/voice_engine.py`, `voice/livekit_worker.py`, `frontend/src/components/voice/VoicePage.tsx`, and `tests/test_voice_streaming.py` so learners can dynamically join `workplace-<session_id>-<role>` for any of the 4 AI coworkers while sharing a single persistent GPU VoiceTut worker (`_SHARED_TTS_WORKER`).
- **Full Headless Chrome Browser E2E & Multi-Viewport Verification (`scripts/verify_frontend.py`)**:
  - Completed Attempt 1 Text rejection (`35.3%`) -> Attempt 2 2-page PDF approval (`92.0%`, `task.status = completed`) on session `377fea31-f16a-411a-aeca-f6fb2948fd22`, live LiveKit room connection (`voice-connected.png`, `1 remote participant connected`), and 20 responsive screenshots across `1920x1080`, `1440x900`, `768x1024`, and `390x844` with `0` horizontal overflow, `0` console errors, and `0` API errors.
- **Documentation & Graphify Refresh**:
  - Created `docs/FRONTEND_ARCHITECTURE.md`, `docs/DESIGN_SYSTEM.md`, `docs/FRONTEND_INTEGRATION.md`, `docs/UI_UX_AUDIT.md`, and `docs/SKILLS_USAGE.md`.
  - Refreshed `graphify-out/graph.json` (**169 files · 1,929 nodes · 4,336 edges · 125 communities**) and verified **40 passing `pytest` tests** and **0 `ruff` errors**.

## [2026-12-01] — Client Agent Role Pipeline (branch `feature/client-agent`, owner Mohamed Mahmoud)
- Replaced the Client's use of the generic `stream_agent` with a bounded role pipeline inside `agents/client/` (`pipeline.py`, `schemas.py`, `requirements.py`, `validation.py`, expanded `prompts.py`); `entrypoint.py` signatures unchanged.
- One LLM decision call (intent, answer status, requirement refs, reply, optional change proposal) + at most one repair call + deterministic guards: authorized requirement IDs only, kickoff covers every approved item, no code, no "requirement updated" claims, voice-safe spoken text.
- Change proposals and open questions are emitted as existing `ProposedEvent(type="clarification")` records; no shared contract, permission, orchestrator or schema changes.
- Added `tests/test_client_agent.py` (19 deterministic tests + 3 opt-in live LLM tests), `docs/agents/CLIENT_AGENT.md` rewrite and `docs/agents/CLIENT_AGENT_SHARED_PROPOSALS.md`.

## [2026-12-01] Frontend redesign steps 1-2 (branch `feature/frontend-redesign`, PR #3)
- **Step 1 (frontend only)**: Blueprint design tokens (light and dark by `data-theme`), app shell (left nav, top bar, team strip), basic components and placeholder pages. Old `frontend/src` visuals deleted; `lib/api.ts` and `types/api.ts` kept.
- **Step 2, backend**: GitHub App sign-in (`api/github_auth.py`: `GET /auth/github/status|login|callback`), tickets and per-ticket setup (`api/tickets.py`: `GET /tickets`, `GET /tickets/{id}`, `GET|POST /tickets/{id}/setup`), `services/github_app.py` (installation-token client: repo from template, collaborator invite and check). Alembic `0003_github_tickets` adds `users.github_id`, `scenarios.template_repository` and `learner_repositories`. New settings in `core/config.py` and `.env.example`; new dependency `PyJWT[crypto]`. Tests: `tests/test_github_tickets.py` (13, GitHub mocked, real PostgreSQL).
- **Step 2, frontend**: `/sign-in`, `/auth/complete`, `/tickets`, `/tickets/:id/setup`, real account data in the top bar and Profile.

## [2026-12-01] Frontend redesign pass 2 (branch `feature/frontend-redesign`, PR #3)
- Rebuilt the shell: the team moved into the sidebar with the account and sign-out; the top bar shows the current ticket; the full-width team strip is gone.
- New pages: landing (`/`), first-run onboarding (`/welcome`, once per account), My work (`/home`), real Performance (from `/users/me/evaluations`), Profile, Not found.
- Jira-style tickets: issue keys (`ticket_key` in `data/scenarios/*.json`, returned as `key` by `/tickets`), type icons, list and board views, a details sidebar and breadcrumb on the ticket page. Statuses stay icon plus text (DESIGN.md bans pills).
- New `TitleBlock` component (the drawing title block) for ticket facts.

## [2026-12-01] Landing rebuilt and agents de-personified (branch `feature/frontend-redesign`, PR #3)
- The product no longer names or shows the four role agents; it describes AI-powered help and review (`frontend/src/lib/capabilities.ts`). Agents page and sidebar list removed; `/team` redirects to `/home`. PRODUCT.md, DESIGN.md and the plan doc corrected: Mohamed Mahmoud, Salma, Ali and Ziad own the agents, they are not agent names.
- New landing (`/`): the hero is a learner's diff on TINY-1 marked up like a drawing, with numbered callouts for a failed hidden test, a level-2 hint and review on hold; then a scroll-linked walk through the five review gates, a struck-out list of what the AI never does, the three real projects, and a closing call to action.
