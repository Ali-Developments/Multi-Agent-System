# Project Manager Agent (`agents/pm/`)

- **Owner**: Salma
- **Public Entrypoint (unchanged signatures)**: `agents/pm/entrypoint.py`
  - `async def run(request: AgentRequest, services: AgentServices) -> AgentResult`
  - `async def stream(request: AgentRequest, services: AgentServices) -> AsyncIterator[AgentStreamEvent]`
- **Shared Output Schema (unchanged)**: `PMOutput` (`reply`, `evidence`, `task_title`: `str | None`, `priority`: `"low" | "normal" | "high"`)
- **Authorized Capabilities (`PERMISSIONS["pm"]`, unchanged)**: `{"context", "history", "reports", "create_task", "submission_content"}` (`create_task` restricted to `event_type == "session_created"`)

The Project Manager Agent converts approved business requirements into a bounded engineering task during onboarding, tracks actual persisted progress and submission status, prioritizes work thoughtfully, classifies blockers, synthesizes QA and Senior review reports into actionable revision plans, and coordinates requirement-change impacts without ever writing the developer's solution or overriding the deterministic completion gate.

---

## 1. Baseline Assessment (Before This Change)

| Area | Baseline | Gap Identified |
|---|---|---|
| Runtime & Reasoning | Delegated directly to generic `services.agent_runtime.stream_agent` with a 5-line `PROMPT`. | No operating-mode separation (`session_created` vs `user_message` vs `submission_review`), no deterministic state pre-analysis, and raw `suite` metadata leaked into prompt context. |
| Task Planning & Idempotency | Relied solely on `agent_runtime.finish()` to call `services.create_task()` and reject missing `task_title`. | No structured planning rationale, no explicit missing/ambiguous requirement check, and no agent-side duplicate-onboarding awareness when `tasks` already exist. |
| Completion Gate Protection | Prompt instruction only ("never declare completion unless..."). | An optimistic LLM reply could still tell the developer "Task is completed!" during `changes_requested`, `insufficient_extraction`, `stale_submission`, or `requirement_version_mismatch`. |
| Progress, Deadlines & Blockers | No guardrails against invented percentages, calendar due dates, scheduled reminders, or direct agent handoffs. | LLM could fabricate progress %, due dates, reminders, or claim it messaged Client/Senior/QA directly. |
| Voice Experience | Single shared policy sentence. | No deterministic stripping of Markdown headers, lists, code fences, or brackets before VoiceTut TTS synthesis. |

---

## 2. Role Architecture (`agents/pm/`)

```text
agents/pm/
├── entrypoint.py   # Public run(request, services) & stream(request, services); checks role == "pm"
├── graph.py        # Compiled LangGraph StateGraph (PMState): context -> route -> reason -> validate -> repair(<=1) -> finalize
├── planning.py     # Deterministic PMFrame builder: requirement catalog/version diff, priority signals, completion_allowed gate, review & blocker classifiers
├── schemas.py      # Private PMFrame & PMDecision models (strict extra="forbid", never exposed on shared contracts)
├── validation.py   # Deterministic guards: find_problems(), strip_code(), completion/deadline/percentage/mutation/handoff checks, to_spoken(), finalize()
└── prompts.py      # SHARED_POLICY + PM_PERSONA + mode-specific instructions (onboarding_planning, review_synthesis, progress_consultation)
```

### LangGraph Workflow (`agents/pm/graph.py`)

```text
START
  └─▶ gather_context (calls authorized services; builds deterministic PMFrame)
        ├─[session_created & missing_requirements]─▶ missing_requirements_reply ─▶ END  (0 LLM calls)
        └─[normal]─▶ plan_and_reason (1 structured JSON LLM call -> PMDecision)
                       └─▶ validate_decision
                             ├─[problems & !repair_attempted]─▶ repair_decision (<=1 LLM call) ─▶ validate_decision
                             └─[valid or already repaired]─▶ finalize_output (deterministic fallbacks + create_task on fresh onboarding) ─▶ END
```

- **Minimal LLM calls**: 0 calls when onboarding has missing requirements; 1 call in normal operation; at most 1 repair call if JSON parsing or invariant validation fails (`repair_decision` always routes back through `validate_decision` for post-repair verification, never looping).
- **Deterministic vs LLM responsibility**:
  - **Deterministic code** owns session/task/submission state retrieval (including persisted `Task.priority`, `Task.requirement_id`, `TestRun` `attempt_number`/`requirement_version` when present, and bounded `attempt_history`), requirement version diffing, `completion_allowed()` gate verification, stale-attempt and version-mismatch detection (for submission, QA, and Senior), empty-findings QA pass fail-closed gating, `{}`/non-dict Senior review normalization, QA-fail/Senior-approve coworker routing (`"qa"`), F-03 duplicate-onboarding protection (`one_initial_task_per_session`), priority signal extraction, uniform Markdown-normalized overclaim/QA-pass/Senior-approval/deadline/%/mutation/handoff stripping, Egyptian Arabic voice-channel fallback, `to_spoken()`, and `services.create_task()` invocation.
  - **LLM** owns business-to-engineering task framing, title generation, priority rationale, developer intent comprehension, empathetic coaching, blocker explanation, and structured revision synthesis.
- **Submission transport status (Deferred)**: How students submit code (GitHub PR vs repo link vs direct upload vs another mechanism) remains undecided and is not altered by PM work.

---

## 3. Operating Modes & Behavior

1. **`onboarding_planning` (`event_type == "session_created"`)**:
   - **Missing requirements**: Refuses to invent scope or call `create_task`; recommends clarifying requirements with the Client Agent and emits `ProposedEvent(type="clarification", data={"kind": "pm_missing_requirements", ...})`.
   - **Duplicate / retried onboarding**: Detects existing persisted tasks (`task_already_exists_for_onboarding`), skips duplicate `create_task` calls, and preserves the existing persisted task title.
   - **Fresh approved requirement**: Translates `R1..Rn` and `AC1..ACn` into ONE bounded `task_title` and reasoned `priority` (`low | normal | high`), explains objective, scope, expected deliverables (implementation, approach explanation, edge cases, tests, and verifiable submission via the workspace), suggested milestones (guidance only — no extra persisted tickets), effort estimate (`estimated_minutes` if present, explicitly not a hard deadline), and flags any requirement ambiguities for Client clarification.
2. **`review_synthesis` (`event_type == "submission_review"`)**:
   - Classifies the authoritative outcome deterministically into one of:
     - `completed` (only when `core.policies.completion_allowed()` passes, `extraction_status not in ("insufficient_extraction", "partial_extraction")`, and `task.status` is not `changes_requested`/`blocked`),
     - `changes_requested` (synthesizes QA criteria + Senior findings, separates **mandatory revisions** from **optional improvements**, preserves revision history),
     - `insufficient_evidence` (e.g., blank/image-only PDF `insufficient_extraction`),
     - `stale_submission` (attempt mismatch or `submission_id != task.latest_submission_id`),
     - `requirement_version_mismatch` (submission/review targets older requirement version),
     - `infrastructure_failure` / `task_blocked`, or
     - `review_pending`.
   - **Hard Gate**: Deterministic `find_problems()` and `finalize()` mathematically block any positive completion claim whenever `review_outcome != "completed"`.
3. **`progress_consultation` (`event_type == "user_message"`)**:
   - Answers questions (*"What should I work on now?"*, *"Am I ready to submit?"*, *"What happened to my previous submission?"*, *"What should I prioritize?"*) strictly from persisted `Task`, `Requirement`, `Submission`, `TestRun`, and `Review` state.
   - Distinguishes developer-reported progress from persisted/verified status.
   - **Deadlines & Workload**: Reports `scenario.estimated_minutes` as suggested effort and recommends execution order; never invents active due dates, calendar reminders, or progress percentages.
   - **Blocker Routing**: Classifies blockers (`unclear_requirement` -> Client Agent, `technical_uncertainty` -> Senior Engineer, `testing_question` -> QA Engineer, `extraction_issue` / `failed_acceptance_criteria` / `infrastructure_problem`) and recommends the coworker for the developer to consult without fabricating direct handoffs.
   - **Requirement Changes**: Diffs multi-version `Requirement` records when present (`v1 -> v2`), analyzes planning/scope impact, and distinguishes unapproved proposals from persisted requirement versions.

---

## 4. Structured Contracts & Tool Inventory

- **Input**: `AgentRequest` (`request_id`, `session_id`, `user_id`, `project_id`, `scenario_id`, `task_id`, `target_agent="pm"`, `event_type`, `channel`, `message`, `conversation_id`, `payload`, `correlation_id`).
- **Output**: `AgentResult` wrapping `PMOutput` (`reply`, `evidence`, `task_title`, `priority`).
  - `task_title` is non-null during valid `session_created` onboarding and forced to `None` during `user_message` and `submission_review`.
  - `evidence` only emits server-collected `Evidence` objects from `services.evidence`.

| Authorized Capability | When Called by PM | Purpose |
|---|---|---|
| `services.context()` | Every run | Company, sanitized scenario view (no `suite`), versioned requirements, chronologically ordered tasks (`id`, `requirement_id`, `title`, `priority`, `status`, `revision_count`, `latest_submission_id`) |
| `services.history()` | Every run | Last 12 messages in `session_id` + `conversation_id` + `agent_role="pm"` |
| `services.reports()` | `submission_review`, `user_message` | Target submission metadata, QA `TestRun` (including `attempt_number` & `requirement_version` when present), Senior `Review`, and bounded `attempt_history` (latest 10 attempts for that task) |
| `services.submission_content()` | `submission_review`, task-scoped `user_message` with submission | Normalized text/PDF extraction status and page metadata |
| `services.create_task(title, priority)` | Fresh `session_created` only | Persists one bounded initial `Task` per session (F-03 idempotency) for the latest approved `Requirement` |

Forbidden everywhere: hidden evaluation suites, reference solutions, repository writes, raw SQL/DB access, shell execution, and foreign-session lookups.

---

## 5. Text & Voice Channels

- **`system`**: Structured English for automated `onboard()` and `submission_graph` review notifications.
- **`text`**: Concise, actionable Markdown in English or Arabic matching the developer's message.
- **`voice`**: Natural spoken **Egyptian Arabic** formatted through `validation.to_spoken()`, stripping Markdown headings, lists, backticks, links, and brackets into clean punctuated sentences compatible with `VoiceEngine` / VoiceTut (`workplace-<session_id>-pm`).

---

## 6. Example Task Assignments & Revision Communications

### Example 1 — Onboarding Assignment (`msiemens/tinydb`, Scenario `TINY-3` / `setdefault`)
- **Approved Requirements**: `R1` (fill absent field while preserving existing value), `R2` (support `None` and `False`).
- **PMOutput**:
  - `task_title`: `"Implement non-destructive setdefault update operation"`
  - `priority`: `"normal"` (standard bounded junior feature without active incident risk)
  - `reply`: Outlines objective, scope (`tinydb/operations.py`), expected deliverables (implementation, reasoning, edge-case coverage for absent/`None`/`False`/unrelated fields, and unit tests via the workspace submission flow), suggested 3-step checklist, and `~45 minutes` suggested effort (explicitly noting no hard calendar deadline is enforced).

### Example 2 — Revision Communication (`changes_requested`, Attempt 1 Failed QA + Senior Changes Requested)
- **Observed State**: `qa.status = "failed"` (AC2 `not_met`: truthiness check overwrites `None`/`False`), `review.verdict = "changes_requested"`, `task.status = "changes_requested"`, `revision_count = 1`.
- **PMOutput**:
  - `task_title`: `null`
  - `reply`: Clearly confirms task status is `changes_requested` (not completed), separates **Mandatory Fixes** (1. preserve `None` and `False` using key membership, 2. add unit tests covering falsy values) from **Optional Improvements** (docstring formatting), preserves Attempt 1 history, and encourages resubmitting Attempt 2.

---

## 7. Verification Status

- **Implemented, Unit/Mock & PostgreSQL Integration Verified (2026-12-06 — `ruff` clean `0` errors; `217 passed, 3 skipped` in PM+voice suites; `14 passed` in `tests/test_security.py`; Alembic `0003 (head)` + all `20` PostgreSQL integration tests passed against local PostgreSQL 19.0; `309 passed, 6 skipped` across full repository `pytest` with `0` failed and `0` collection errors)**:
  - `tests/test_pm_agent.py` (188 passed deterministic tests; 3 opt-in live LLM tests skipped without `RUN_LLM_TESTS=1`/`LLM_API_KEY`): onboarding task creation, missing requirements (`0` LLM calls), ambiguous requirements (`clarification` event), priority signals and persisted `priority`/`requirement_id` (P1), F-03 onboarding idempotency across requirement versions, QA `attempt_number`/`requirement_version` mismatch rejection (including `attempt_number=0`), fail-closed empty-findings/malformed-count QA pass gating (preserving genuine automated sandbox runs with passing tests), `{}`/non-dict Senior review normalization (`review_pending`/`insufficient_evidence`, never `stale_submission`), QA-fail + Senior-approve `"qa"` coworker routing, progress/deadline/percentage guardrails with uniform Markdown normalization, Markdown/possessive/arrow/trailing-negation fabricated `"QA passed"`/`"Senior approved"` guards (EN/AR) without blocking legitimate negative/conditional phrasing, review gate alignment across all outcomes, post-repair revalidation (`repair_decision -> validate_decision -> finalize_output`, max 1 repair call), Egyptian Arabic voice fallback on English repair outputs, prompt injection/session isolation, and registry compatibility.
  - `tests/test_pm_onboarding_handoff.py` (8 passed): F-01 partial onboarding recovery across `Event` and kickoff `Message` plus idempotent retry without duplicate task creation.
  - `tests/test_pm_submission_handoff.py` (7 passed): P5 idempotent debrief persistence, P6 bounded multi-attempt `attempt_history` propagation without exposing code or cross-task data, and E2E orchestrator empty-findings QA pass fail-closed debrief handling.
  - `tests/test_task_resolution.py` (10 passed): primary-task resolution across chat/SSE/voice, eager pre-stream `403`, P1 ORM task context fields + historical task-scoped requirement fidelity, P6 task-scoped attempt history cap (`<= 10`), and `AgentServices.reports()` propagation of QA `attempt_number`/`requirement_version` into PM mismatch checks.
  - `tests/test_voice_streaming.py` (4 passed): Voice facade/room-routing contract checks (mocked HTTP/SSE only).
  - `tests/test_security.py` (14 passed): Archive extraction, PDF validation, config/SQLite rejection, and FastAPI auth contract checks (`.venv` unblocked via `defusedxml==0.7.1` & `PyJWT[crypto]`).
  - **PostgreSQL integration (`RUN_DATABASE_TESTS=1`) — Verified against local PostgreSQL 19.0 (`127.0.0.1:55432/workplace`)**: Alembic `0003 (head)` applied cleanly (`upgrade head` exit `0`), `scripts/seed_database.py` executed with the `3` seeded scenarios activated from `draft` to `available` in the disposable test DB, and all `20` DB tests passed (`tests/test_database_integration.py` [6], `tests/test_github_tickets.py` [13], `tests/test_workflow_lock.py` [1]).
- **Unverified Locally**:
  - **Live LLM calls (`RUN_LLM_TESTS=1`)**: **Not verified** (`6` skipped across `tests/test_pm_agent.py` [3] and `tests/test_client_agent.py` [3]; API keys unset).
  - **Live VoiceTut playback / LiveKit / Groq STT audio**: **Unverified locally** (`models/voicetut_egyptian_tashkeel/`, LiveKit/STT/TTS runtime packages, and `.env` credentials are absent).
