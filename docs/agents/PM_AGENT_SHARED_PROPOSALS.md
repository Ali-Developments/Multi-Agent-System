# Project Manager Agent — Shared Integration Status & Proposals

> **Deferred Product Decision — Student Submission Method**: How students submit code (GitHub Pull Requests, GitHub repository links, direct file uploads, or another transport) has **not** been finalized. All work below preserves existing `Submission` APIs, database schemas, and `services/submission_service.py` without assuming a future submission mechanism.

Initial PM development on `feature/pm-agent` began isolated inside `agents/pm/`. Subsequent agreed fixes (F-01, F-03, P1, partial P2, P5 PM persistence, P6) updated `services/agent_services.py`, `core/orchestrator.py`, `core/state.py`, and `main.py` without database schema migrations or voice-transport changes.

---

## P1. Expose `priority` and `requirement_id` in `AgentServices.context()["tasks"]` — **IMPLEMENTED (unit/mock tested)**

- **Implementation (`services/agent_services.py`, `agents/pm/planning.py`, `agents/pm/schemas.py`)**:
  - `AgentServices.context()` now orders `Task` rows chronologically (`order_by(Task.created_at, Task.id)`) and includes `"priority": t.priority` and `"requirement_id": str(t.requirement_id) if t.requirement_id else None`.
  - `build_pm_frame()` populates `PMFrame.persisted_priority`, `PMFrame.persisted_requirement_id`, and `PMFrame.persisted_requirement_version`, exposing all three in `to_prompt_dict()["task_state"]` and preserving `persisted_priority` on retried `session_created`.
- **Verification**: Unit and SQLite-backed ORM tests in `tests/test_task_resolution.py` and `tests/test_pm_agent.py`. Live PostgreSQL 17 integration **not verified**.

---

## P2. Task Fallback for Voice & Non-Task-Scoped Chat — **PARTIALLY IMPLEMENTED; remainder INTENTIONALLY DEFERRED**

- **Implemented (`main.py`, `services/agent_services.py`)**: `_resolve_primary_task_id(db, session_id)` resolves the newest non-completed `Task` (or newest task if all are completed) across `/agents/{role}/chat`, `/agents/{role}/stream`, and `/voice/internal/stream`, while eager `owned_task()` rejects unauthorized `task_id` overrides before SSE streaming (`403`).
- **Intentionally Deferred**: Adding `task_id` to `VoiceRelayChatInput` (`api/schemas.py:39-44`) is deferred because LiveKit rooms (`workplace-<session_id>-<role>`) do not carry `task_id` and `_resolve_primary_task_id()` already supplies primary task scope. Session-level fallback inside `AgentServices.submission()` (`services/agent_services.py`) is also intentionally withheld to preserve strict task-scoped defense in depth when `request.task_id` is omitted by direct callers.

---

## P3. Persistent Deadline, Effort, Milestone, Description & Blocker Fields — **DEFERRED (Optional Post-MVP)**

- **Finding (`database/models.py:126-145`, `core/contracts.py:74-76`)**: `Task` currently lacks `description`, `due_at`, `estimated_minutes`, `milestone_checklist`, `progress_status`, and `active_blocker`. Not required for the current PM milestone; avoided speculative migration `0004`.
- **Current PM Guardrail**: Until persisted fields exist, the PM never invents calendar due dates, scheduled reminders, or percentage progress metrics.

---

## P4. Requirement Change Approval & PM Replanning Event — **DEFERRED (Aligns with Client Agent P1)**

- **Finding (`core/contracts.py:44`, `core/orchestrator.py`)**: `AgentRequest.event_type` supports `user_message | session_created | submission_review`; no approval endpoint or `requirement_changed` orchestrator flow exists yet. Historical task-scoped `requirement_id` behavior is preserved, while `PMFrame.version_changes` already diffs multi-version `Requirement` rows when present.

---

## P5. Persist System Kickoff & Review Synthesis Messages — **IMPLEMENTED FOR PM (unit/mock tested); Client kickoff DEFERRED**

- **Implemented (`core/orchestrator.py`, `main.py`, `core/state.py`)**: `onboard()` persists PM's system kickoff (`pm_kickoff_request_id`, with F-01 partial-onboarding recovery across `Event` and `Message`) and `_run_pm_debrief()` persists one idempotent submission debrief (`_pm_debrief_request_id`) without altering authoritative QA/Senior outcomes.
- **Deferred (Client scope)**: `onboard()` still does not persist the Client Agent's initial reply (`Client Agent P2`).

---

## P6. Multi-Attempt Submission History Summary in `AgentServices` — **IMPLEMENTED (unit/mock tested)**

- **Implementation (`services/agent_services.py`, `agents/pm/schemas.py`, `agents/pm/planning.py`)**:
  - `AgentServices.reports()` now includes a bounded (`MAX_ATTEMPT_HISTORY = 10`) chronological `"attempt_history"` list strictly scoped to `Submission.task_id == sub.task_id` (`submission_id`, `attempt_number`, `submission_type`, `requirements_version`, `extraction_status`, `status`, `qa_status`, `senior_verdict`, `submitted_at`), omitting raw code/content and hidden artifacts.
  - `PMFrame.attempt_history` surfaces this bounded summary inside `submission_and_reviews`.
- **Verification**: Unit and SQLite-backed tests in `tests/test_pm_submission_handoff.py` and `tests/test_task_resolution.py`. Live PostgreSQL 17 integration **not verified**.

---

## P7. Export Shared Cross-Role Policy Constant — **DEFERRED (Aligns with Client Agent P4)**

- **Finding (`services/agent_runtime.py:133-140`, `agents/client/prompts.py:10-17`, `agents/pm/prompts.py:7-14`)**: Intentionally deferred so `agents/client` is not modified solely for policy-string deduplication during PM work.
