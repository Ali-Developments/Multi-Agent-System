# Stage 7: Requirement-Change Proposals and Approval Workflow (Proposal P1)

**Priority:** P1 (T01–T08), P2 (T09–T10) · **Owner:** Backend owner (tables, endpoints, orchestration), with Mohamed (Client), Salma (PM replanning), Ziad (QA/version gate) and Ali & Ziad (contract/orchestrator review) · **Depends on:** S1, S3 · **Needs decisions:** **D-03** (blocking)

## Objective
Simulate a real-world scope change safely:
- requirements are versioned;
- reviews of older versions cannot complete the task;
- the PM replans;
- the learner clearly sees what changed.

No agent ever mutates requirements directly.

## Expected outcome (with D-03 option B, recommended)
- A scenario can define authored change requests.
- The backend fires one at a defined trigger, e.g. after the first submission is reviewed.
- An operator can also fire it manually during a demo.
- The change creates `Requirement v2`, emits `requirement_change_approved`, the Client explains it and the PM replans, and the learner's next submission is evaluated against v2.
- Learner-raised change requests from the Client are stored as **open questions** and shown in the UI, but not applied.

## Context you need (self-contained)
- `requirements(session_id, version, content JSONB{requirements[], acceptance_criteria[]})`, unique `(session_id, version)`.
- `tasks.requirement_id` is **unique** and FK to `requirements`. One task points at one requirement row.
- Submissions copy `requirements_version` at creation. `Review.requirement_version` is stored.
- `completion_allowed()` already requires `review_version == current_version`, where `current_version = Requirement(task.requirement_id).version` in the `transition` node.
- QA (`agents/qa/validation.py criteria_from_context`) reads the **latest** requirement version from `services.context()`, and flags `requirement_mismatch` when the submission's version is older.
- The Client already emits `ProposedEvent(type="clarification", data={"kind": "requirement_change_proposal" | "open_question", "status": "proposed_pending_approval", ...})`. Proposed events are stored only inside `agent_events.result` for chat (`AgentService.finish`). Nothing reads them.
- `ProposedEvent.type` is a Literal `clarification | task_proposed | review_proposed`. `AgentRequest.event_type` is a Literal `user_message | session_created | submission_review`. Adding events means a **contract change** (shared; Ali & Ziad).
- Proposal source: `docs/agents/CLIENT_AGENT_SHARED_PROPOSALS.md` P1/P3/P5.

## Design (recommended)
1. **Authored changes** live in the scenario JSON:
   `"change_requests": [{"id": "CR1", "trigger": "after_review:1", "summary": "...", "requirements_add": [...], "acceptance_criteria_add": [...], "acceptance_criteria_replace": {"AC2": "..."}}]`.
   They are validated by the S2 schema. If a scenario is executable, each change needs its own validated suite id (otherwise v2 is review-only).
2. **Table `requirement_change_requests`** (migration `0006` or shared with `0004` if timing allows):
   `id, session_id, source ("scenario"|"client_proposal"), source_ref (CR id or chat request_id), based_on_version, payload JSONB, status ("proposed"|"approved"|"rejected"|"superseded"|"open_question"), decided_by ("system"|"operator"|user_id), decided_at, created_at`.
3. **Apply** (`services/requirement_service.py apply_change(change_id, actor)`). In one transaction with the session row locked:
   - check `based_on_version == latest`;
   - insert `Requirement(version=latest+1, content=merged)`;
   - **re-point** `task.requirement_id` to the new row (satisfies the unique constraint, because the old row is no longer referenced by this task);
   - set the task status to `revision` if a submission exists (validate the transition);
   - insert `Event(kind="requirement_change", event_key=f"reqchange:{change_id}")`.
4. **Orchestrate** (`core/orchestrator.py requirement_change(session_id, change_id)`): Client (explain the change, `event_type="requirement_change_approved"`) → PM (replan, communicate). Persist both replies as system messages (reuse the S1 helper). The worker handles `kind="requirement_change"`.
5. **Trigger:** after the `transition` node, if the scenario has a change with `trigger="after_review:<n>"` and attempt `n` was just reviewed and not yet applied, enqueue the apply. Optionally, apply only if the task is not completed (see D-03 note in the open questions).
6. **Open questions:** `AgentService.finish` stores Client `ProposedEvent`s with `kind ∈ {requirement_change_proposal, open_question}` as `status="open_question"` rows. They are exposed in the workspace (`open_questions`).

## Tasks

| ID | Pri | Task | Files | Depends | Parallel |
|---|---|---|---|---|---|
| S7-T01 | P1 | Contract PR (shared): add `"requirement_change_approved"` to `AgentRequest.event_type`. Optionally add `ProposedEvent.type="requirement_change"`, or keep `clarification` + `data.kind` (recommended: keep, no contract change needed). Update registry/role tests. **Ali & Ziad + Mohamed + Salma.** | `core/contracts.py`, tests | D-03 | T02 |
| S7-T02 | P1 | Migration + model `requirement_change_requests`. Index `(session_id, status)`. | `database/` | — | T01 |
| S7-T03 | P1 | Scenario schema: `change_requests[]` (S2 `ScenarioFile`). Author CR1 for the hero scenario with Mohamed, e.g. "existing value `None` must now be treated as missing", which changes AC2 and is educational. Validate it with Ziad if the scenario is executable. | `data/scenarios/setdefault.json`, `services/scenario_schema.py` | S2-T01 | T02 |
| S7-T04 | P1 | `requirement_service.apply_change()` + unit and DB tests (version race → 409; re-point task; status `revision`). | `services/requirement_service.py` | T02 | T05 |
| S7-T05 | P1 | Orchestration: a `requirement_change` workflow (Client → PM), worker support for the new event kind, an automatic trigger after `transition` (design step 5). **Orchestrator PR, Ali & Ziad review.** | `core/orchestrator.py`, `scripts/worker.py`, `services/event_service.py` (claim kinds) | T01, T04 | — |
| S7-T06 | P1 | Persist Client open questions and proposals from chat (`AgentService.finish`). Expose them in the workspace (`open_questions[]`) and timeline (`requirement_change`, `open_question`). | `services/agent_service.py`, `services/workspace_service.py` | T02 | T05 |
| S7-T07 | P1 | Operator endpoint `POST /admin/sessions/{id}/requirement-changes/{cr_id}/apply`, protected by `ADMIN_TOKEN` (env), for live demos. Disabled when unset. | `api/admin.py` | T04 | — |
| S7-T08 | P1 | Submission guard: reject a new submission whose `requirements_version` would be older than the latest. `create_*` copies the current version, so this matters only for a race; add a check inside the locked transaction. | `services/submission_service.py` | T04 | — |
| S7-T09 | P2 | Item-level stable IDs in `Requirement.content` (`{"id": "R1", "text": ...}`) with a read-compat shim (proposal P5). Coordinate with Mohamed: `agents/client/requirements.py` assigns positional labels today. | `database/`, `agents/client/` (owner) | T04 | — |
| S7-T10 | P2 | Frontend: v2 banner, requirement diff, open questions (S4-T11). | `frontend/` | T06 | — |

## DB / API changes
- New table `requirement_change_requests`.
- `AgentRequest.event_type` gains `requirement_change_approved`.
- Workspace gains `open_questions[]` and `requirement_history[]`; the timeline gains change entries.
- Admin endpoint (token-gated).

## Testing requirements
- DB (fake agents):
  - a CR applied after attempt 1 → task `revision`, requirement v2;
  - an attempt-1 review cannot complete the task;
  - an attempt-2 submission is evaluated against v2;
  - the Client and PM change messages are persisted;
  - applying twice is idempotent;
  - concurrent apply → one succeeds, the other 409.
- QA: with fakes, the QA request context contains v2 criteria (`criteria_from_context`).
- Live (manual): one run with real agents to check that the Client explanation and PM replanning are coherent.

## Acceptance criteria / Definition of done
- [ ] No agent can change requirements; only `requirement_service` can, and only from an approved change.
- [ ] Version gating works end-to-end and is covered by tests.
- [ ] The learner sees what changed and why (Client) and what to do next (PM).
- [ ] D-03 is recorded as an ADR; the shared contract change is approved by Ali and Ziad.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| Scope creep (generic change engine) | Only the authored CR path plus open-question storage; no learner self-approval |
| Executable scenarios need a v2 suite | Mark v2 review-only (`executable=false` for that version) unless Ziad validates a v2 suite |
| Demo timing (the change fires at the wrong moment) | Use the trigger `after_review:1` plus the operator endpoint as an override |
