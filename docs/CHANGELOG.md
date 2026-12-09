# Project Changelog (`docs/CHANGELOG.md`)

All notable implementation milestones across OpenAI Codex and Google Antigravity sessions are recorded here.

---

## Minimal UI redesign (2026-12-09, branch `feature/frontend-minimal-ui`)
- Frontend restyled as a modern minimalist product UI: neutral surfaces, one ink colour, hairline borders, pill buttons, Inter (variable) with IBM Plex Sans Arabic and Plex Mono kept for Arabic and code. Light and dark share the same tokens in `frontend/src/index.css`. This replaces the "Blueprint" look in `DESIGN.md`.
- Shell: collapsible sidebar (icon rail on desktop, drawer below 1024px), current-ticket card, account menu with theme, sound and sign-out. The top bar now exists only on mobile.
- Workspace chat redesigned like ChatGPT/Claude: centered message column, plain assistant text with a role avatar, soft user bubbles, typing indicator, suggestion chips, floating autosizing composer (Enter sends), role tabs with unread dots. Task, acceptance criteria, submit and review results moved into a task panel (inline at 1200px+, a sheet below).
- Libraries instead of hand-rolled widgets: Radix UI (dialog, dropdown menu, tooltip, tabs, progress), Sonner (toasts), react-textarea-autosize, Inter variable font.
- Sound effects (`lib/sound.ts`, Web Audio, no audio files): send, reply, notification, incoming-call ring, call start/end, success, warning, error, ticket complete. On by default; toggle in the account menu and Profile; saved per browser. `lib/notify.ts` pairs each toast with its sound.
- Replies that arrive while you are in the chat are revealed progressively (client-side only: the backend buffers and validates each reply before sending it, so there are no real token deltas). History shows at once; reduced motion and hidden tabs skip the animation.
- Code blocks in replies have syntax highlighting (rehype-highlight) and a copy button. `/design` has samples for toasts, sounds and a code reply.
- Home: removed the empty gray fact cell and the pull-request wording from the review hint.
- First-run walkthrough (`lib/tour.ts`, driver.js): an app tour on My work and a workspace tour on the first ticket, both starting automatically once per account on this browser. Steps point at `data-tour` elements and skip any that are hidden, so one tour covers desktop, mobile and a closed task panel. Replay from the account menu ("Take the tour") or Profile.
- Polish: Performance radar chart (lazy-loaded recharts), mark splash and page fade instead of "Loading…" text, icons and step animation on Welcome, gradient and mark on sign-in.
- No backend, API or agent changes.

## Voice model files (2026-12-08)
- Added `models/voicetut_egyptian_tashkeel/inference.py` and `scripts/download_model.py` from `Ali-Developments/Arabic-Voice-Agent` (78bf99e), with its pinned requirements (`requirements-voice.txt`, `requirements-tts.txt`).
- `.gitignore` now tracks only the model code; weights, venv and outputs stay ignored.
- Ticket page has a "Voice call" button (`components/VoiceCall.tsx`) to call any of the four agents through LiveKit.
- Each agent has its own voice: Client Omar, PM Asmaa, Senior Abdelrahman, QA Yasmin.
- Worker fixes: the reply was skipped because the session had no LLM; the agent now leaves the room on hang-up.
- After a submission QA "calls": it asks the questions aloud and grades the spoken answers (`services/voice_interview.py`); the senior calls once the discussion opens.
- Chat replies answer what was said instead of reciting review reports (`services/agent_runtime.py`, senior and QA).
- `/voice/token` reads the LiveKit keys from `.env`; voice turns share the text chat history.
- Added `scripts/voice_setup.sh` (Linux GPU setup + one test sentence). Verified on a Tesla T4 (one test sentence). The full call has not been tested yet.

## Demo workspace (2026-12-08, branch `feature/demo-finalize`, merges `feature/pm-agent`)
- Frontend: when no GitHub App is configured, sign in with a name and work a ticket in the app (team chat, text/PDF submission, QA report, senior review, PM summary, score). The GitHub setup page is unchanged when GitHub is configured. This does not settle decision D-01.
- QA now fails closed when it returns "passed" with no findings.
- Completed tasks reject new submissions.
- Interactive review (`INTERACTIVE_REVIEW`, on by default): after QA passes the code it asks 2-3 questions; failing them means resubmitting; passing opens a senior discussion, and the verdict follows when the learner finishes it. The answers count toward the score. Logic is in `services/interview.py` and `api/interview.py`; agent folders are unchanged.
- Coworkers now see each other's messages within a ticket's conversation.
- Seeding offers all curated scenarios.
- QA questions are answered in the QA chat, and the senior discussion is finished from the senior chat.
- Workspace chat shows an unread dot per coworker and a "new message" pop-up.

## [2026-12-06] — Project Manager Agent Helper Deduplication & PostgreSQL Integration Verification (branch `feature/pm-agent`)
- **Behavior-Preserving Clean-Code Refactor (`d0b2f81` in `agents/pm/planning.py`, `agents/pm/validation.py`)**:
  - Removed dead unused `NEGATION_RE`, consolidated review-claim eligibility and evidence extraction helpers (`_review_claims_eligible`, `_completed_chat_without_report`, `_senior_review_approved`, `_evidence_from_frame`), and decomposed `finalize()` and `build_pm_frame()` into focused helpers (`_finalize_reply_fallbacks`, `_finalize_task_title`, `_build_proposed_events`, `_indexed_requirement_items`, `_task_requirement_context`, `_merge_submission_snapshot`, `_trim_submission_for_prompt`) without changing any runtime behavior, invariants, or public/test APIs.
- **PostgreSQL Integration & Full-Suite Verification**:
  - Verified Alembic `0003 (head)` (`alembic upgrade head` exit `0`) and all `20` PostgreSQL integration tests (`tests/test_database_integration.py` [6], `tests/test_github_tickets.py` [13], `tests/test_workflow_lock.py` [1]) against local **PostgreSQL 19.0** (`127.0.0.1:55432/workplace`, seeded scenarios activated in the disposable test DB).
  - Full repository `pytest` (`RUN_DATABASE_TESTS=1`): **`309 passed, 6 skipped`** (`0` failed, `0` collection errors); `ruff` clean (`0` errors); PM+voice `217 passed, 3 skipped`.
  - **Remaining Unverified Locally**: Live LLM (`RUN_LLM_TESTS=1`: `6` skipped across `test_pm_agent.py` [3] and `test_client_agent.py` [3]) and Live VoiceTut playback.

---

## [2026-12-06] — Project Manager Agent Fail-Closed QA/Senior Hardening & Doc Reconciliation (branch `feature/pm-agent`)
- **QA/Senior -> PM Fail-Closed Hardening (`services/agent_services.py`, `agents/pm/planning.py`, `agents/pm/validation.py`)**:
  - Propagated `TestRun.result` `"attempt_number"` and `"requirement_version"` (when present) into `AgentServices.reports()["qa"]`, and validated QA attempt/version mismatches in `_classify_review_state` (including `attempt_number=0`) while preserving compatibility with legacy fixtures omitting those fields.
  - Added strict `qa_pass_has_evidence()` gating across `_classify_review_state` and `_completion_forbidden`: fails closed (`insufficient_evidence`) on non-automated/criterion `"passed"` reports lacking findings/positive criteria or containing malformed/partial counts, non-list findings, or non-`met` findings, while preserving genuine automated sandbox test runs (`tests - skipped > 0`, `failures == 0`, `errors == 0`).
  - Normalized `{}` and non-dict `qa_report`/`senior_review` payloads in `build_pm_frame()` and `_classify_review_state` so missing/empty Senior reviews fail closed (`review_pending` / `insufficient_evidence`) instead of misclassifying as `stale_submission`; routed `suggested_coworker` to `"qa"` when QA failed and Senior approved.
  - Added EN/AR deterministic guards (`QA_PASS_CLAIM_RE`, `SENIOR_APPROVAL_CLAIM_RE`) using `_normalize_inline_markdown()` and clause-scoped `_has_clause_match()` to reject fabricated `"QA passed"` / `"Senior approved"` claims (including Markdown, possessive, arrow/quoted, and trailing-negation tricks) while preserving legitimate negative and conditional/instructional phrasing.
- **Drift Cleanup (`agents/pm/graph.py`, `agents/pm/prompts.py`, PM docs)**:
  - Fixed stale topology docstring in `agents/pm/graph.py` (`repair_decision -> validate_decision -> finalize_output -> END`) and made `agents/pm/prompts.py` onboarding submission wording transport-neutral.
- **Verified**: `tests/test_security.py` unblocked in `.venv` (`14 passed` via `defusedxml` & `PyJWT[crypto]`); PM+voice `217 passed, 3 skipped`; full repo `289 passed, 26 skipped` (`0` collection errors); `ruff` clean (`0` errors). **Blocked / Not Verified**: PostgreSQL 17 (`RUN_DATABASE_TESTS=1`), Live LLM (`RUN_LLM_TESTS=1`), and Live VoiceTut playback.

---

## [2026-12-05] — Project Manager Agent Continuation: P1/P6 Context, Post-Repair Revalidation & F-01/F-03 Integration (uncommitted on branch `feature/pm-agent`)
- **Shared PM/Orchestration Fixes**:
  - Updated `core/orchestrator.py`, `core/state.py`, and `main.py` for F-01 partial onboarding recovery (`Event.status == "done"` gate + kickoff recovery), F-03 one-initial-task-per-session onboarding idempotency, P5 idempotent PM kickoff & submission debrief `Message` persistence, and P2 primary-task auto-resolution (`_resolve_primary_task_id`) with eager pre-SSE `owned_task` authorization (`403`).
  - Implemented **P1** (`services/agent_services.py::context`, `agents/pm/planning.py`, `agents/pm/schemas.py`): chronological `Task` ordering and exposure of persisted `priority` and `requirement_id` into `PMFrame` (`persisted_priority`, `persisted_requirement_id`, `persisted_requirement_version`).
  - Implemented **P6** (`services/agent_services.py::reports`, `agents/pm/planning.py`, `agents/pm/schemas.py`): bounded (`<= 10`), task-scoped `"attempt_history"` summary in `reports()` and `PMFrame`.
- **PM Guardrail & Repair Hardening (`agents/pm/graph.py`, `agents/pm/validation.py`)**:
  - Fixed Gap A: routed `repair_decision -> validate_decision -> finalize_output` so repaired outputs are deterministically revalidated while preserving a strict maximum of 1 repair LLM call and deterministic safe fallbacks.
  - Fixed Gap B: applied `_normalize_inline_markdown` uniformly across deadline/reminder, progress %, persisted-mutation, and fabricated-handoff checks using clause-level negation bounds, plus added a deterministic Egyptian Arabic voice fallback when repaired voice output contains no Arabic.
- **Deferred Scope**: Student submission transport (GitHub PR vs repo link vs direct upload) remains **deferred and undecided**; `VoiceRelayChatInput.task_id`, session-level `submission()` fallback, P3 (`0004`), P4, P5 Client kickoff, and P7 remain deferred.
- **Verified (Unit/Mock Only)**: `ruff` clean on all PM & `services/agent_services.py` files; `172 passed, 3 skipped` across PM+voice suites; `230 passed, 7 skipped` across 9 collectible `.venv` test suites. **Blocked / Not Verified**: `test_database_integration.py`, `test_github_tickets.py`, `test_security.py` (missing `defusedxml`/`cryptography` in `.venv`), live PostgreSQL 17 (`RUN_DATABASE_TESTS=1`), live LLM (`RUN_LLM_TESTS=1`), and live VoiceTut/LiveKit audio.

---

## [2026-12-03] — Project Manager Agent: LangGraph planning, review synthesis & gate-enforced coordination (branch `feature/pm-agent`)
- Replaced baseline `stream_agent` delegation in `agents/pm/` with a dedicated LangGraph `StateGraph` (`graph.py`, `planning.py`, `schemas.py`, `validation.py`, expanded `prompts.py`) while keeping `agents/pm/entrypoint.py` signatures, `PMOutput`, `PERMISSIONS["pm"]`, and shared files untouched.
- Implemented deterministic `PMFrame` analysis (`build_pm_frame`), operating-mode routing (`onboarding_planning`, `review_synthesis`, `progress_consultation`), priority signal analysis, versioned requirement diffing, blocker classification (`client`/`senior`/`qa`), idempotent task assignment, and fail-closed deterministic guards preventing false completion claims, code leaks, fabricated deadlines/reminders/progress percentages, unauthorized task creation, and Markdown leakage on Egyptian Arabic voice.
- Added comprehensive deterministic & opt-in live test suite `tests/test_pm_agent.py` (22 unit tests + 3 opt-in live LLM tests; full non-DB suite 84 passed, 6 skipped; `ruff` clean on `agents/pm` and `tests/test_pm_agent.py`).
- Updated [`docs/agents/PM_AGENT.md`](agents/PM_AGENT.md), [`docs/agents/PM_AGENT_SHARED_PROPOSALS.md`](agents/PM_AGENT_SHARED_PROPOSALS.md), [`docs/DECISIONS.md`](DECISIONS.md), [`docs/IMPLEMENTATION_STATUS.md`](IMPLEMENTATION_STATUS.md), [`docs/HANDOVER.md`](HANDOVER.md), and [`docs/CODEX_HANDOVER.md`](CODEX_HANDOVER.md).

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
