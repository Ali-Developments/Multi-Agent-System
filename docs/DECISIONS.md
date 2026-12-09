# Architectural Decision Records (`docs/DECISIONS.md`)

This document records the authoritative architectural decisions for the **Agentic AI Virtual Software Workplace Simulator** so coding agents (Codex, Antigravity) and human teammates do not revert intentional design choices.

---

## ADR-001: Direct Text and PDF Task Submissions Replace Mandatory GitHub Pull Requests
- **Status**: Accepted & Implemented (2026-11-29)
- **Context**: The initial foundation required every learner to connect a GitHub account, maintain a user-owned training repository fork, and submit work exclusively via GitHub Pull Requests and webhooks, which blocked local MVP demonstrations and added unnecessary friction.
- **Decision**:
  1. Support two direct task submission channels:
     - **Text Submission**: `POST /tasks/{task_id}/submissions/text` (validated JSON up to 200,000 characters).
     - **PDF Submission**: `POST /tasks/{task_id}/submissions/pdf` (`multipart/form-data` up to 10 MB / 100 pages, extracted page-by-page using **PyMuPDF / `fitz`**).
  2. Normalize both submission types into a common structure (`services.submission_content()`) so QA, Senior, and PM agents inspect uniform content and extraction metadata.
  3. Make `users.github_login`, `sessions.working_repository`, `sessions.repository_id`, and PR-specific columns on `submissions` nullable (Migration `0002_direct_submissions.py`), preserving the legacy PR flow only as an optional isolated adapter.
- **Consequences**: Learners can complete the entire onboarding, mentoring, submission, revision, approval, and rubric evaluation lifecycle locally without a GitHub account or PR URL.

---

## ADR-002: GitHub Remains an Authoritative Read-Only Project Knowledge Source
- **Status**: Accepted & Implemented (2026-11-29)
- **Context**: Removing mandatory PR submissions must not turn the simulator into a toy system with fabricated projects.
- **Decision**:
  - Retain [services/github_service.py](file:///d:/Competitions/AOU/Multi-Agent-System/services/github_service.py) and [scripts/import_github_projects.py](file:///d:/Competitions/AOU/Multi-Agent-System/scripts/import_github_projects.py) to import real, licensed open-source repositories (`msiemens/tinydb`, `miguelgrinberg/microblog`, `fastapi/full-stack-fastapi-template`) with pinned commit SHAs, file trees, and documentation snapshots.
  - `AgentServices.tree()` and `AgentServices.read_file()` serve pinned local snapshots (`artifacts/qa-build/snapshot/` and `artifacts/imports/<project_id>/`) first and fall back to the read-only GitHub REST API at the exact `base_sha`.
- **Consequences**: Senior and QA agents cite real repository files at exact commit SHAs without executing arbitrary downloaded code on the host or hitting GitHub unauthenticated rate limits.

---

## ADR-003: Modular Agent Entrypoints & Single-Execution Buffered Streaming
- **Status**: Accepted & Implemented (2026-11-29)
- **Context**: Four teammates own the four AI coworkers (`client`, `pm`, `senior`, `qa`) and need to iterate on internal prompts, tools, and subgraphs independently while supporting both text chat and Egyptian Arabic voice synthesis.
- **Decision**:
  - Enforce `agents/<role>/entrypoint.py` (`run(request, services)` and `stream(request, services)`) as the sole public integration boundary via `AgentRegistry`.
  - `run()` consumes `stream()` once, and `AgentService` caches completed requests by `chat:<request_id>` + SHA-256 request fingerprint in PostgreSQL.
  - Validate the final LLM JSON output against role-specific Pydantic schemas (`ClientOutput`, `PMOutput`, `SeniorOutput`, `QAOutput`), strip any unretrieved citations against server-owned `services.evidence`, and emit the validated reply as a single `text_delta` before `final`.
- **Consequences**: Zero duplicate LLM invocations; internal reasoning tags (`<think>`) or malformed JSON never leak into public chat or VoiceTut TTS.

---

## ADR-004: Evidence-Typed QA Evaluation & Deterministic Completion Gate
- **Status**: Accepted & Implemented (2026-11-29)
- **Context**: Direct text and PDF submissions contain code, explanations, and unit test plans that are not automatically executed in a Docker container on every upload. Agents must never fabricate test execution results.
- **Decision**:
  - Require `QAOutput` findings (`QAFinding`) to specify both `evaluation_method` (`document_review`, `requirements_validation`, `static_code_review`, `test_plan_review`, `automated_execution`) and `evidence_type` (`executed_test`, `static_analysis`, `document_evidence`, `llm_assessment`, `user_reported`, `insufficient_evidence`, `not_verified`).
  - Strip `automated_execution` and `executed_test` in the orchestrator whenever a submission was not run through the Docker sandbox runner.
  - Enforce `core/policies.completion_allowed()` in the `transition` node: a task can transition to `completed` only when `qa_status == "passed"`, `senior.verdict == "approved"`, `extraction_status != "insufficient_extraction"`, `task.latest_submission_id == submission.id`, and the reviewed/tested attempt numbers and requirement versions match.
- **Consequences**: Stale reviews on old attempts cannot approve newer submissions, blank/unextractable PDFs cannot pass, and `EvaluationService` explicitly distinguishes `document_assessed_unexecuted` from `observed_suite_only`.

---

## ADR-005: Independent Egyptian Arabic Voice Engine Facade
- **Status**: Accepted & Implemented (2026-11-29)
- **Context**: The manually approved local Egyptian VoiceTut setup (`masterofaudio2077/voicetut-egyptian-tashkeel`, speaker `Abdelrahman`, 32 steps, guidance 2.0) runs in a separate CUDA Python environment and must not couple role agents to audio dependencies.
- **Decision**:
  - Keep all voice/LiveKit/TTS imports behind [voice/voice_engine.py](file:///d:/Competitions/AOU/Multi-Agent-System/voice/voice_engine.py) and `voice_agent/`.
  - Connect the voice process to the backend via `ConversationBridge` over `POST /agents/{role}/stream` (SSE) with `channel="voice"`, sharing a single persistent GPU worker (`VoiceTutWorkerClient`).
- **Consequences**: Text and voice share the same role agent and PostgreSQL conversation history without loading duplicate GPU models or adding a generic intermediary voice LLM.

---

## ADR-006: Graphify Code Knowledge Graph & Shared Markdown Memory
- **Status**: Accepted & Implemented (2026-11-29)
- **Context**: Multiple coding agents (Codex, Antigravity) collaborate on this workspace under session and token limits.
- **Decision**:
  - Maintain an AST-extracted knowledge graph in `graphify-out/graph.json` (`graphify update .` after code edits) and shared Markdown memory in `AGENTS.md`, `docs/HANDOVER.md`, `docs/IMPLEMENTATION_STATUS.md`, `docs/DECISIONS.md`, and `docs/CHANGELOG.md`.
- **Consequences**: Agents navigate symbol dependencies in 1–2 graph queries instead of re-scanning 82+ files, and handovers survive session interruptions without context loss.

## ADR-007: PostgreSQL Advisory Lock Workflow Guard & Dynamic Four-Role LiveKit Room Routing
- **Status**: Accepted & Implemented (2026-11-29)
- **Context**:
  1. Both inline frontend-triggered endpoints (`POST /sessions/{id}/onboard`, `POST /submissions/{id}/process`) and the background event worker (`scripts/worker.py`) execute pending `Event` records, risking concurrent duplicate execution.
  2. The Voice Meeting Room UI needs to let learners speak with any of the four AI coworkers (`client`, `pm`, `senior`, `qa`) dynamically without loading four duplicate GPU TTS models into VRAM or restarting the LiveKit worker per role.
- **Decision**:
  1. Acquire a transaction-level PostgreSQL advisory lock (`pg_try_advisory_xact_lock(:key)` in `services/event_service.py::execute_event`) hashed from `event_key` before claiming any `Event` row.
  2. Route LiveKit voice rooms by `workplace-<session_uuid>-<role>` (`POST /voice/token` with `role: Literal["client", "pm", "senior", "qa"]`), parse the room name in `VoiceEngine.for_room(room_name)` (`voice/voice_engine.py`), share a single process-wide `_SHARED_TTS_WORKER` GPU singleton across all roles, and authenticate internal worker-to-API SSE calls using HMAC-SHA256 (`LIVEKIT_API_SECRET`) via `POST /voice/internal/stream` and `POST /voice/internal/delivery/{request_id}`.
- **Consequences**: Zero duplicate workflow runs under concurrent API/worker polling, and instant browser switching across all four Arabic-speaking AI coworkers over a single persistent RTX 4060 VoiceTut worker.

## ADR-008: Client Agent Bounded Role Pipeline and Proposal-Only Requirement Changes
- **Status**: Proposed on `feature/client-agent` (2026-12-01), pending review by architecture leads
- **Context**: The Client used the shared tool loop with a one-line prompt; it has no tools, so it was a single unvalidated JSON call. Requirement IDs were not checked and no requirement-change workflow exists.
- **Decision**: Keep `entrypoint.py` and `ClientOutput` unchanged; run a client-private pipeline (context → one LLM `ClientDecision` → validation → ≤1 repair → deterministic fixes). Requirement items get positional labels (`R1`, `AC1`) for the latest version; only real `Requirement` row UUIDs cited by `services.context()` are emitted. Change requests become `ProposedEvent(type="clarification", data.kind="requirement_change_proposal", status="proposed_pending_approval")` and are never applied by the agent.
- **Consequences**: Same LLM cost as before in the normal case (one call). The shared policy text is duplicated in `agents/client/prompts.py` until exported (proposal P4). The approval workflow (P1) and kickoff persistence (P2) remain shared work, see `docs/agents/CLIENT_AGENT_SHARED_PROPOSALS.md`.

## QA validation is deterministic and fail-closed (2026-12-01)
Decision: QA output is post-validated in `agents/qa/validation.py` (inside role ownership) rather than trusting the model or editing the shared orchestrator. Validation may only lower a verdict, status or evidence type. Rationale and rules: `docs/QA_AGENT.md`.

## ADR-008: GitHub App sign-in, verified identity and per-ticket learner repositories (2026-12-01)
- **Decision**: One GitHub App handles learner sign-in (OAuth web flow, state bound to a browser cookie) and repository work (short-lived installation tokens signed with the App key; no learner token is stored). The callback mints our existing bearer token and returns it in the URL fragment to `/auth/complete`. `users.github_id` is set only by GitHub sign-in, and repo setup requires it (`github_login` alone can be self-declared). Each (learner, ticket) gets one private repo in `GITHUB_LEARNER_ORG`, generated from `scenarios.template_repository`, with the learner invited as a collaborator (`learner_repositories`, unique per user and scenario). Everything fails closed when a setting is missing.
- **Consequences**: A tickets-list row is a validated `available` scenario. A scenario without `template_repository` shows "no template" and cannot be set up. Signing in again rotates the learner's token (one token per user today). `POST /sessions` still requires the working repository to be owned by the learner's login, which does not match org-owned learner repos: step 3 (Ticket page) must change that check. The Free-plan limits and the generate-from-template permissions (Administration write on the App) are unchecked against real GitHub.

## ADR-009: Project Manager Agent LangGraph Planning, Shared Handoffs & Deferred Submission Method (2026-12-05)
- **Status**: In Progress (uncommitted on `feature/pm-agent`)
- **Context**: Baseline `stream_agent` lacked operating-mode separation (`session_created` vs `user_message` vs `submission_review`), exposed raw `suite` names, risked premature completion claims or Markdown leaks on voice, lost PM kickoff/debrief context across retries (F-01 / P5), risked task duplication across requirement versions (F-03), omitted `Task.priority`/`requirement_id`/`attempt_history` from PM context (P1 / P6), skipped post-repair `find_problems()` revalidation (Gap A), and applied Markdown normalization inconsistently across non-completion regexes (Gap B).
- **Decision**:
  1. Keep `agents/pm/entrypoint.py` signatures, `PMOutput`, and `PERMISSIONS["pm"]` unchanged around the private LangGraph pipeline (`gather_context -> route -> plan_and_reason -> validate_decision -> [<=1 repair -> validate_decision] -> finalize_output`).
  2. Enforce F-01 partial-onboarding recovery and P5 PM kickoff/debrief persistence in `core/orchestrator.py` and `main.py`, F-03 one-initial-task-per-session idempotency in `agents/pm/planning.py`, P2 primary-task auto-resolution (`_resolve_primary_task_id`) in `main.py`, P1 (`priority`, `requirement_id`) in `services/agent_services.py::context()`, and P6 bounded (`<= 10`) task-scoped `attempt_history` in `services/agent_services.py::reports()`.
  3. Apply uniform inline-Markdown normalization + clause-level negation across all deterministic safety checks and add an Egyptian Arabic plain-speech fallback for `channel="voice"` when repaired output lacks Arabic.
  4. **Defer student submission transport decision**: Do not assume GitHub PRs, repo URLs, or direct uploads; keep existing `Submission` APIs, schemas, and `services/submission_service.py` unchanged.
- **Consequences**: Normal path consumes 1 LLM call (0 on missing onboarding requirements, <=2 with post-repair revalidation). Deferred items (`VoiceRelayChatInput.task_id`, session-level `submission()` fallback, P3/P4/Client P2/P7) are tracked in [`docs/agents/PM_AGENT_SHARED_PROPOSALS.md`](agents/PM_AGENT_SHARED_PROPOSALS.md). Live PostgreSQL 17, live LLM, and live VoiceTut audio remain unverified on this machine.

## ADR-010: Per-agent voices and spoken QA interview handled in a service layer (2026-12-08)
- **Status**: Accepted & Implemented on `feature/demo-finalize` (merged to `main`).
- **Context**: The demo needs voice as the main interaction: four distinguishable coworkers, and QA calling the learner after a submission to ask the interview questions aloud. Agent folders must not change and must not import voice libraries.
- **Decision**:
  1. One reference speaker per role (Client `Omar`, PM `Asmaa`, Senior `Abdelrahman`, QA `Yasmin`) in `voice/profiles.py`, set on the shared TTS worker per call. `num_step=32` and `guidance=2.0` are unchanged. This supersedes the earlier "Abdelrahman for every agent" wording in `AGENTS.md`, which still needs updating by its owner.
  2. Scripted interview turns live in `services/voice_interview.py` and are returned by `/voice/internal/stream` as SSE before the agent path; grading reuses `services/interview.py::submit_answers`. Agents stay unchanged. Spoken turns are saved to the same chat history as typed ones.
  3. `models/voicetut_egyptian_tashkeel/inference.py` (code only; weights stay ignored) is tracked, an exception to the `AGENTS.md` rule about `models/`.
- **Consequences**: Voice interview behaviour is testable without the GPU. The "No Mock Runtime Agents" invariant holds for agent replies, but interview questions and the pass/fail sentence are scripted. The classifier and the spoken translation cost extra LLM calls per turn.
