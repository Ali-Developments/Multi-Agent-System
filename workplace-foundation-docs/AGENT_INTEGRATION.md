# Agent integration contract v1 (proposed)

## Public entrypoint
Each owner exposes one Python file: agents/<role>/entrypoint.py. All internal code remains under that role's directory. Implement `async def run(request: AgentRequest, services: AgentServices) -> AgentResult` and `async def stream(request: AgentRequest, services: AgentServices) -> AsyncIterator[AgentStreamEvent]` (the latter yields public text deltas and a final result; one execution per request, not a second LLM call). Exact names and types must be agreed before development.

## Request and response
AgentRequest: contract_version, request_id, session_id, user_id, project_id, optional task_id, target_agent, event_type, channel (text/voice/system), message, typed event payload, optional conversation_id and correlation_id. Identity comes from validated server-side authentication, not untrusted client fields.

AgentResult: agent_role, request_id, status (success/error), reply, role-specific validated structured data, typed proposed domain events, evidence references. Use Pydantic discriminated unions for domain events and typed outputs where practical.

Stream events: text_delta, final, error; optional safe status updates. Never speak tool calls, hidden reasoning, private tests or raw tool results. Emit exactly one terminal event. Preserve cancellation, order and final partial-chunk flushing. Persist only authorized conversation content, with voice delivery status where observable.

## Responsibilities and tools
| Role | Responsibilities | Authorized tools (examples) |
|---|---|---|
| Client | Business requirements and clarification; approved change proposals | read scenario, read business constraints, propose requirements/change |
| PM | Create tasks, priorities, coordinate lifecycle | read approved requirements, create task, request transition, read QA/review |
| Senior | Repository-aware mentoring, review, technical discussion | read project/code/diff, read QA summary, submit review, record hint |
| QA | Real isolated execution and evidence interpretation | resolve submission SHA, run approved suite, read execution artifacts, submit QA report |

AgentServices is injected and scoped to the current role/session. The backend validates all writes. No agent can read hidden solutions through generic retrieval or directly access arbitrary database credentials. User code cannot override system policies.

## Event routing
- user_message -> selected role only
- session_created / requirements_requested -> Client then PM on validated requirements
- pull_request_opened / pull_request_updated -> QA, then Senior on pass, PM on validated result
- requirement_change_approved -> versioned requirement, invalidate outdated evaluation, PM replan
- task_completed -> evaluation, skill profile update, next-scenario recommendation

Duplicate webhooks must not duplicate side effects. New commits invalidate outdated approvals. Runner infrastructure errors are distinct from failed student tests.

## Replacement acceptance tests
Replace an agent's internal graph with a team implementation while preserving entrypoint signatures. Verify registry routing, request/result schema, real data access, permission denial, streaming integrity, error propagation, and no changes to other agent packages or voice engine. Use actual runtime agents and data; report integration tests honestly. Test doubles may be used strictly within isolated unit tests if the team permits; they must never be the running product.
