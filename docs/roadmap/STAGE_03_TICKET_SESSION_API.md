# Stage 3: Ticket → Session → Workspace API

**Priority:** P0 · **Owner:** Backend owner · **Depends on:** S1 (message persistence), S2-T01 (tickets visible) · **Needs decisions:** **D-02** (blocking), D-01 (for T02 repo linkage), D-06 (for T04), D-11 (consumer)

## Objective
Give the frontend one coherent, poll-friendly API for the full learner journey on a ticket: start → onboarding → brief → chat → submit → watch the review pipeline → read the PM decision and evaluation → revise.

## Expected outcome
- `POST /tickets/{id}/start` creates or returns the session, and onboarding runs in the background.
- `GET /tickets/{id}/workspace` returns everything the workspace screen needs in one call.
- `GET /submissions/{id}/status` reports the pipeline stage.
- `GET /sessions/{id}/timeline` returns the team activity.
- Long LLM work never blocks an HTTP request.
- The contract is written down in `docs/API_CONTRACTS.md`, with TypeScript types.

## Context you need (self-contained)
- Today the ticket list (`api/tickets.py`) is built from `Scenario` rows. A ticket's status comes from the latest `Task` for any session of that user + scenario (`_learner_task_status`), or from `LearnerRepository.status`.
- `POST /sessions` (`main.py:346`):
  - creates `Session`, `Requirement(version=1, content={requirements, acceptance_criteria})` and `Event(kind="onboarding", event_key=f"onboarding:{session.id}")`;
  - **B6:** requires `working_repository` to be owned by `user.github_login`, which is self-declared and incompatible with org repos.
- `POST /sessions/{id}/onboard` runs `onboard()` inline under `execute_event` (advisory lock). `scripts/worker.py` also claims `onboarding` and `submission` events (polling every 2 s, max 3 attempts, 15-min lease).
- Submissions: `POST /tasks/{task_id}/submissions/text|pdf` create the `Submission` and an `Event(kind="submission", event_key=f"submission:{id}")`. `POST /submissions/{id}/process` runs the graph inline (possibly minutes).
- Result rows: `TestRun` (QA; `result` JSON has `status`, `verdict`, `findings[]`, `counts`, `explanation`), `Review` (Senior; `findings` JSON has `verdict`, `findings[]`, `reply`), `Evaluation.assessment` (`categories`, `aggregate`, `critical_gate_passed`, `strengths`, `weaknesses`, `recommendations`).
- Existing read endpoints: `/sessions/{id}` (detail), `/sessions/{id}/tasks`, `/sessions/{id}/requirements`, `/sessions/{id}/messages?role=`, `/sessions/{id}/events`, `/submissions/{id}/qa`, `/submissions/{id}/review`, `/tasks/{id}/evaluation`, `/tasks/{id}/submissions`.
- Frontend client: `frontend/src/lib/api.ts` already wraps most of these. Types are in `frontend/src/types/api.ts` and `types/tickets.ts`.

## Proposed API contract (agree with the frontend owner in S3-T06)

```
POST /tickets/{ticket_id}/start            -> 200/201 { session_id, task_id|null, onboarding: "pending"|"running"|"done"|"failed" }
  idempotent per (user, scenario, active session); optional body { use_repository: bool }

GET  /tickets/{ticket_id}/workspace        -> 200 {
  ticket: {...existing ticket fields},
  session: { id, status, created_at } | null,
  onboarding: { status, error|null },
  requirement: { id, version, requirements[], acceptance_criteria[] },
  requirement_history: [{ version, created_at }],
  task: { id, title, priority, status, revision_count, latest_submission_id } | null,
  repository: {...existing setup view} | null,
  submissions: [{ id, attempt_number, type, status, submitted_at, pipeline_stage }],
  latest_review: {                       // for latest submission
     submission_id, pipeline_stage,
     qa: { status, verdict, counts, findings[] } | null,
     senior: { verdict, findings[], reply } | null,
     pm_message: { content, created_at } | null,
     evaluation: { aggregate, critical_gate_passed, categories } | null,
     error: { code, retryable } | null
  } | null,
  open_questions: [],                    // filled by STAGE_07
  allowed_actions: { submit: bool, reason?: string }
}

GET  /submissions/{id}/status              -> { pipeline_stage: "received"|"qa"|"senior"|"decision"|"evaluated"|"failed",
                                               submission_status, task_status, event: {status, attempts, error} }
GET  /sessions/{id}/timeline?after=<ts>    -> [{ at, kind: "kickoff"|"task_created"|"submitted"|"qa_report"|"senior_review"
                                                 |"pm_decision"|"evaluation"|"requirement_change"|"error",
                                                 role|null, summary, ref: {type, id} }]
```

`pipeline_stage` is derived, not stored:
- `received`: event pending, no `TestRun`;
- `qa`: event running, no `TestRun`;
- `senior`: `TestRun` exists, no `Review`;
- `decision`: `Review` exists, no `Evaluation`, or the PM message is missing;
- `evaluated`: done;
- `failed`: event `failed`.

This matches the 5-stage pipeline in `PRODUCT.md` (Received, QA assessment, Senior review, PM decision, Evaluation).

## Tasks

| ID | Pri | Task | Files | Depends | Parallel |
|---|---|---|---|---|---|
| S3-T01 | P0 | Migration `0004_workspace`:<br>• `sessions.learner_repository_id UUID NULL FK`<br>• partial unique index `uq_active_session_user_scenario ON sessions(user_id, scenario_id) WHERE status='active'`<br>• `messages.submission_id` (if S1-T03 chose the column)<br>• index `agent_events(session_id, kind)` | `database/models.py`, `database/migrations/versions/0004_workspace.py` | S0 | T06 |
| S3-T02 | P0 | `POST /tickets/{id}/start` (D-02 B).<br>• Lock the user row (or rely on the unique index plus `IntegrityError` → re-read).<br>• Create `Session`, `Requirement v1` and the onboarding `Event` via a shared `services/session_service.py:start_session()`.<br>• Link `LearnerRepository` if `ready`; working repo = learner repo `full_name`.<br>• Replace the `github_login` ownership check: for org repos, ownership is proven by the `LearnerRepository` row belonging to the user; for user-owned repos, require `github_id`.<br>• Keep `POST /sessions` as a thin deprecated wrapper over the same service. | `api/tickets.py` (coordinate with Ziad), new `services/session_service.py`, `main.py` | T01, D-02 | T03 |
| S3-T03 | P0 | `GET /tickets/{id}/workspace` aggregate, built in `services/workspace_service.py` with a pure `pipeline_stage()` function. One DB transaction, no N+1 (≤ ~10 queries). `allowed_actions.submit` uses the same rules as S1-T04. | `services/workspace_service.py`, `api/tickets.py` or new `api/workspace.py` | T02, S1-T04 | T04 |
| S3-T04 | P0 | `GET /sessions/{id}/timeline` (D-06 A): merges `system` messages, submissions, `TestRun`/`Review`/`Evaluation` rows and failed events, ordered by time, with `after` for polling. | `services/workspace_service.py`, `main.py` or `api/workspace.py` | S1-T02/T03 | T03 |
| S3-T05 | P0 | **Fix B8: async-first execution.**<br>• `start` and the submission endpoints return immediately.<br>• After commit, schedule `execute_event(...)` with FastAPI `BackgroundTasks`, so it runs in-process even without the worker. The advisory lock prevents double execution with the worker.<br>• `POST /sessions/{id}/onboard` and `POST /submissions/{id}/process` stay for compatibility, but the UI stops calling them.<br>• Add `GET /submissions/{id}/status`. | `main.py`, `api/*`, `services/event_service.py` | T02 | T03 |
| S3-T06 | P0 | Write the contract: update `docs/API_CONTRACTS.md` with the endpoints above, error codes (401/403/404/409 with machine-readable `code`), polling guidance (1.5–3 s while stage ∉ {evaluated, failed}) and examples. Get the frontend owner's sign-off **before** S4 starts building. | `docs/API_CONTRACTS.md` | — (draft first) | T01 |
| S3-T07 | P0 | Typed client: add `startTicket`, `getWorkspace`, `getSubmissionStatus`, `getTimeline` to `frontend/src/lib/api.ts`, with types in `frontend/src/types/`. No UI. | `frontend/src/lib/api.ts`, `frontend/src/types/*` | T06 | T03 |
| S3-T08 | P0 | Ticket list status mapping: extend `_status()` with `review_in_progress`, `changes_requested` and `completed`, based on the task status, so the Tickets page shows progress. | `api/tickets.py` | T02 | — |
| S3-T09 | P1 | `GET /sessions/{id}/messages`: add `conversation` and `channel` filters and `after` pagination for chat polling; make sure system messages are included or excluded as D-06 specifies. | `main.py` | S1-T02 | any |
| S3-T10 | P2 | "Restart ticket": `POST /tickets/{id}/restart` marks the active session `abandoned` and starts a new one. | `api/tickets.py` | T02 | any |

## DB / API changes
- Migration `0004_workspace` (T01). New endpoints: `start`, `workspace`, `submissions/{id}/status`, `sessions/{id}/timeline`, plus optional `restart`.
- `POST /sessions` behavior changes (ownership check). Mark it deprecated in the OpenAPI description.
- Error bodies gain a stable `code` field (coordinate with S6-T05).

## Testing requirements
- Unit: `pipeline_stage()` truth table; `allowed_actions` matrix.
- DB integration:
  - `start` is idempotent: two concurrent calls produce one session (use threads or two connections).
  - Onboarding runs via the background task with the fake registry (S1-T05 harness).
  - The workspace payload shape is checked against a JSON snapshot.
  - The timeline orders events and filters with `after`.
  - Cross-user access to someone else's workspace returns 403/404.
- Contract: an OpenAPI snapshot test (`tests/test_openapi_contract.py`) so frontend-facing changes are deliberate.

## Acceptance criteria / Definition of done
- [ ] With a fake registry: start ticket → poll the workspace → `task` appears and the kickoff is in the timeline, with no call to `/onboard`.
- [ ] Submit text → `GET /submissions/{id}/status` moves through `received → qa → senior → decision → evaluated` and the workspace shows QA, Senior, PM and evaluation.
- [ ] No endpoint used by the UI runs an LLM call inside the request.
- [ ] B6 is fixed: a self-declared `github_login` grants nothing.
- [ ] `docs/API_CONTRACTS.md` is updated and acknowledged by the frontend owner; TS client types compile (`npm run build`).

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| Background tasks die with the API process (reload or crash) | The worker is the durable backstop (events remain `pending`/`running` with a lease); dev_up starts the worker |
| Polling load | Small payloads; 2 s interval; stop polling at terminal states; SSE later (P2) |
| Conflicting edits with Ziad in `api/tickets.py` | Put new endpoints in `api/workspace.py`; touch `tickets.py` only for `start`/status |
