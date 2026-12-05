# Stage 1: Orchestration Correctness and Agent Hand-offs

**Priority:** P0 · **Owner:** Backend owner (implementation) + Ali & Ziad (review of `core/orchestrator.py`) · **Depends on:** S0 · **Needs decisions:** D-15 (defaults provided), D-13

## Objective
Make agent-to-agent coordination correct and visible:
- QA cannot fail open.
- The Client's kickoff reaches the learner and the PM.
- The PM's post-review decision reaches the learner.
- Submissions respect the task state machine.
- Pin all of this with orchestration tests that use fake agents.

## Expected outcome
Every agent output produced inside a workflow is either persisted as a learner-visible `Message` or persisted as a structured row (`TestRun`/`Review`/`Evaluation`). No workflow output is discarded. The submission graph is covered by deterministic tests that do not call an LLM.

## Context you need (self-contained)
- **How agents coordinate:** `core/orchestrator.py`.
  - `workflow_agent(role, session_id, registry, task_id=, submission_id=, event=, message=)` builds an `AgentRequest(channel="system")` and calls `registry.get(role).run(request, AgentServices(request))`. It raises on `status != "success"`.
  - `onboard(session_id, registry)` (line 79) calls the Client with `event="session_created"`, **discards the result**, then calls the PM. The PM's `create_task` happens inside `services/agent_runtime.py finish()` when `target_agent=="pm" and event_type=="session_created"`.
  - `submission_graph(registry)` has nodes `qa` → `senior` → `transition` (conditional: QA `infrastructure_error` goes straight to `transition`). Each node first checks for an existing row (`TestRun`, `Review`, `Evaluation`), which makes retries resumable.
  - `transition` locks the task and submission, runs `completion_allowed(...)`, sets statuses, runs `assess()`, upserts `SkillProfile`, **then** calls the PM via `workflow_agent` (line 352) and **ignores the reply**.
- **B1:** the `qa` node, line 183: `elif verdict == "passed" and not findings: qa_status = "passed"`. Ziad's `docs/QA_AGENT.md §9.1` asks for it to be removed.
- **Messages:** the `messages` table has `(session_id, request_id, conversation_id, agent_role, sender, channel, content, delivery_status)`, unique `(request_id, sender)`. Chat history for an agent is `AgentServices.history()`: same session, same `conversation_id`, same `agent_role`. The frontend lists messages via `GET /sessions/{id}/messages?role=`.
- **B4:** `services/submission_service.py _enqueue_submission_event` sets `task.status = "submitted"|"resubmitted"` unconditionally. `core/policies.py VALID_TASK_TRANSITIONS` has no edges out of `completed`.
- **Registry for tests:** `AgentRegistry.register(role, entrypoint, replace=True)` accepts any module-like object with `async run(request, services)` and `stream(request, services)`. Use it to register fake agents that return valid `AgentResult`s (`structured_data` must validate against `ClientOutput`/`PMOutput`/`SeniorOutput`/`QAOutput` and `reply` must equal `structured_data["reply"]`).

## Design notes
- **Conversation IDs for system messages.** Use one per-session *team* conversation for workflow messages: `conversation_id = uuid5(NAMESPACE, f"team:{session_id}")`. This keeps them out of per-role chat history unless they're wanted there. Then decide per role whether the message also appears in the role's chat thread:
  - The kickoff is stored under the Client's per-role conversation **and** surfaced in the team timeline.
  - The PM decision is stored under the PM's conversation.

  Recommended: store the message once with `conversation_id = session.id` (the default conversation the old frontend used for each role) and `channel="system"`. This needs confirmation with the frontend owner and S3-T04.
- **Passing the kickoff to the PM.** `AgentRequest.payload` is **not** forwarded to the LLM: `stream_agent` only sends `authorized_context`, `history`, `channel`, `event_type` and `user_message`. So either:
  - (a) put the briefing text into `message=` for the PM's onboarding call (no shared-code change beyond the orchestrator), or
  - (b) persist the briefing and have `AgentServices.context()` include recent system messages.

  **Recommend (a)** for P0: it is small and contained in the orchestrator.
- **PM reply persistence.** Use `request_id = the PM AgentRequest.request_id` so the unique `(request_id, sender)` constraint makes it idempotent on retry. The orchestrator must pass the `request_id` it generated into the persistence call. `workflow_agent` should return both the request and the result, or accept an optional `persist_as_message=True` flag.

## Tasks

| ID | Pri | Task | Files | Depends | Parallel |
|---|---|---|---|---|---|
| S1-T01 | P0 | **Fix B1.** Delete the `elif verdict == "passed" and not findings` branch. Empty findings → `failed`/`insufficient_evidence`. Add a test. | `core/orchestrator.py` | S0 | T02, T04 |
| S1-T02 | P0 | **P2 kickoff.** In `onboard()`: capture the Client result, persist it as `Message(agent_role="client", sender="assistant", channel="system", content=reply, delivery_status="generated")`, and pass it to the PM's onboarding `message`. Make it idempotent: on worker retry, if a client system message for this session already exists, reuse it instead of calling the LLM again. | `core/orchestrator.py` | S0 | T01 |
| S1-T03 | P0 | **Fix B2.** Persist the PM synthesis reply from `transition` as a `Message(agent_role="pm", channel="system")`, linked to the submission (store `submission_id` in a new column, or keep the mapping in `Event.result`; see the DB note). Return `pm_reply` in the graph state so `Event.result` carries it. | `core/orchestrator.py`, `core/state.py` | T02 (same helper) | — |
| S1-T04 | P0 | **Fix B4 / D-15.** In `create_text_submission`/`create_pdf_submission`, reject with 409 when the task is `completed`/`approved`, or when a review is in progress (`submitted`/`resubmitted`/`under_review`/`reviewing`), or when `attempt_number > MAX_SUBMISSION_ATTEMPTS`. Use `validate_task_transition` before setting the status. Add the setting to `core/config.py`. | `services/submission_service.py`, `core/config.py`, `main.py` (409 mapping) | S0 | T01 |
| S1-T05 | P0 | **Orchestration test harness.** `tests/test_orchestration.py` with a `FakeAgents` registry (deterministic `AgentResult`s per role and event) and DB fixtures (RUN_DATABASE_TESTS). Cases: (1) onboarding creates a Task and a kickoff message; (2) QA pass + Senior approve → `completed`, `Evaluation`, PM message; (3) QA fail → `changes_requested`, `revision_count` +1; (4) QA empty findings → not completed; (5) a stale attempt (a newer submission exists) does not complete the task; (6) a crash after QA → retry resumes without a second QA call; (7) submit on a completed task → 409; (8) insufficient extraction → not completed. | `tests/test_orchestration.py` | T01–T04 | — |
| S1-T06 | P1 | Persist QA and Senior workflow replies as `system` messages too (role threads), so the timeline can show "QA: 2 of 3 criteria met". The structured rows remain the source of truth. | `core/orchestrator.py` | T03 | — |
| S1-T07 | P1 | `workflow_agent` currently opens a DB transaction just to read the session, then builds `AgentServices` (another transaction). This is fine. However, `workflow_agent` raising `RuntimeError(result.error)` loses which role failed: include the role and event in the error (`f"{role}:{event}:{result.error}"`), so `Event.error` is diagnosable. | `core/orchestrator.py` | — | any |

## DB / API changes
- **Optional migration `0004`** (it can be shared with S3-T01):
  - `messages.submission_id UUID NULL FK submissions.id`, so the PM, QA and Senior system messages can be attached to a specific attempt.
  - If this is not wanted, keep the mapping in `Event.result` (`{"pm_message_request_id": ...}`).
- **API:** submission endpoints add `409` responses (`task_completed`, `review_in_progress`, `attempt_limit_reached`). Document them in S3-T06.

## Testing requirements
- Unit: the QA status computation without empty-findings pass; submission state guard matrix (every current status × submit).
- Integration (DB): all S1-T05 cases with fake agents. **No LLM calls in CI.**
- Live (manual, optional): one onboarding plus one review with a real key; check the kickoff and PM messages appear in `GET /sessions/{id}/messages`.

## Acceptance criteria / Definition of done
- [ ] Empty QA findings can never produce `qa_status="passed"` (test).
- [ ] After onboarding, `GET /sessions/{id}/messages` contains the Client kickoff, and the PM's onboarding call received the briefing text (asserted via the fake agent capturing the request).
- [ ] After each review, the learner can read the PM decision as a message linked to the attempt.
- [ ] Submitting to a completed task, or during review, returns 409, and the task status is unchanged.
- [ ] Re-running a failed submission event does not duplicate `TestRun`/`Review`/`Evaluation`/messages.
- [ ] `ruff` clean; full pytest green with `RUN_DATABASE_TESTS=1`.
- [ ] PR reviewed by Ali **and** Ziad (orchestrator is shared).

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| Orchestrator PR stalls waiting for leads | Keep the PR small (T01–T03) and ship T04/T05 separately; request review on day 1 |
| Persisting system messages pollutes the role's LLM history (more tokens, confusion) | Use a distinct `conversation_id` for workflow messages, or cap history; measure prompt sizes |
| Idempotency on retry (duplicate kickoff) | Use deterministic `request_id = uuid5(session_id, "kickoff")` with the unique `(request_id, sender)` constraint |
