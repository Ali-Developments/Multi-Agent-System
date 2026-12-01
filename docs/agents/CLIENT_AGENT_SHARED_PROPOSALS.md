# Client Agent — Proposed Shared Changes (for architecture leads Ali & Ziad)

Nothing in this file is implemented. The Client Agent change on `feature/client-agent` touches only
`agents/client/`, its tests and documentation. Each item below needs approval from the
architecture leads before anyone edits shared code.

## P1. Requirement-change approval workflow (highest value)

**Finding.** There is no approval or persistence path for requirement changes: no endpoint, no
event type, no service method. `ProposedEvent` is not consumed by `core/orchestrator.py` or
`services/agent_service.py` (it is only stored inside the chat `Event.result`). `AgentServices`
has no requirement-write method. `CODEX_HANDOVER.md §6.2` already lists this as a next task.

**Proposal.**
1. Contract: add `"requirement_change"` to `ProposedEvent.type` (or keep `clarification` with
   `data.kind = "requirement_change_proposal"`, which the Client already emits).
2. Table `requirement_change_requests` (new Alembic migration `0003_…`): `id`, `session_id`,
   `source_request_id`, `based_on_requirement_id`, `based_on_version`, `payload` (JSONB),
   `status` (`proposed | approved | rejected | superseded`), `decided_by`, timestamps.
3. `AgentService.finish`: when the result is a successful `client` reply, persist proposals with
   `status="proposed"`. The agent still cannot mutate requirements.
4. Endpoint `POST /sessions/{id}/requirement-changes/{change_id}/decision` (owner-only, or a
   scenario-scripted system actor). On approval, in one transaction with the session row locked:
   insert `Requirement(version = latest + 1)` with the merged content, reject the request if
   `based_on_version != latest`, enqueue `requirement_change_approved`.
5. Orchestrator event `requirement_change_approved` → PM agent replans / communicates, task
   status moves to `revision` if work exists.
6. Review reuse is already blocked by `completion_allowed(review_version == current_version)`; also
   reject new submissions whose `requirements_version` is older than the latest version.

## P2. Persist the kickoff briefing

`onboard()` calls the Client with `event_type="session_created"` but discards the result, so the
developer never sees the business briefing and the PM never reads it. Proposal: in `onboard()`,
store the Client reply as a `Message(agent_role="client", sender="assistant", channel="system",
conversation_id=session.id)` before invoking the PM.

## P3. Scenario-authored change requests (controlled, educational)

To let the Client introduce realistic mid-session changes without randomness, add an optional
`change_requests` list to `data/scenarios/*.json` (authored and validated like the scenario itself,
each with its own validated suite) and an event `client_change_request` that the backend fires
(e.g. after the first submission). The Client would then present one authored change through the
P1 workflow. Without authored changes the Client only proposes when the developer exposes a gap.

## P4. Shared policy text

`services/agent_runtime.stream_agent` keeps the cross-role policy inline. The Client keeps an
identical copy in `agents/client/prompts.py::SHARED_POLICY`. Proposal: export it as a constant
(e.g. `services.agent_runtime.SHARED_POLICY`) so role pipelines import one source of truth.

## P5. Item-level requirement identifiers

`Requirement.content` stores plain string lists. The Client assigns positional labels (`R1`,
`AC1`) for the latest version only. If requirement changes become real (P1), store items with
stable IDs (`{"id": "R1", "text": …}`) so labels survive reordering across versions.

## No permission changes requested

The Client keeps `{"context", "history"}`. P1 deliberately keeps writes in backend services.
