# Public Agent Contract 1.0

[core/contracts.py](file:///d:/Competitions/AOU/Multi-Agent-System/core/contracts.py) defines strict Pydantic models (`extra="forbid"`).

## 1. Entrypoint Signature

Every role package (`agents/client/entrypoint.py`, `agents/pm/entrypoint.py`, `agents/senior/entrypoint.py`, `agents/qa/entrypoint.py`) must implement:

```python
async def run(request: AgentRequest, services: AgentServices) -> AgentResult: ...
def stream(request: AgentRequest, services: AgentServices) -> AsyncIterator[AgentStreamEvent]: ...
```

`AgentRegistry.register()` inspects the function signatures at startup and verifies that `run` is an async coroutine function and both `run` and `stream` accept `["request", "services"]`.

## 2. Request and Result Models

- **`AgentRequest`**:
  - `contract_version`: `"1.0"`
  - `request_id`, `session_id`, `user_id`, `project_id`, `conversation_id`, `correlation_id`: `UUID`
  - `task_id`, `scenario_id`: `UUID | None`
  - `target_agent`: `"client" | "pm" | "senior" | "qa"`
  - `channel`: `"text" | "voice" | "system"`
  - `event_type`: `"user_message" | "session_created" | "submission_review"`
  - `message`: `str` (up to 16,000 chars)
  - `payload`: `dict` (e.g., `{"submission_id": "<UUID>"}` for system review events)

- **`AgentResult`**:
  - `request_id`: `UUID`
  - `agent_role`: `Role`
  - `status`: `"success" | "error"`
  - `reply`: Validated public reply string (must match `structured_data["reply"]`)
  - `structured_data`: Role-validated output dictionary (`ClientOutput`, `PMOutput`, `SeniorOutput`, `QAOutput`)
  - `proposed_events`: `list[ProposedEvent]`
  - `evidence_references`: `list[Evidence]` (`kind` in `scenario | requirement | file | diff | submission | test_run | review`)
  - `error`: Safe error code string on failure

## 3. Role-Specific Structured Outputs

| Role | Schema | Role-Specific Fields |
|---|---|---|
| `client` | `ClientOutput` | `requirement_ids: list[str]`, `clarification: str \| None` |
| `pm` | `PMOutput` | `task_title: str \| None`, `priority: "low" \| "normal" \| "high"` |
| `senior` | `SeniorOutput` | `verdict: "mentoring" \| "approved" \| "changes_requested"`, `findings: list[str]` |
| `qa` | `QAOutput` | `explanation: str`, `verdict: "passed" \| "failed" \| "changes_requested" \| "insufficient_evidence"`, `evaluation_methods: list[EvaluationMethod]`, `findings: list[QAFinding]` |

### QA Evaluation Methods & Evidence Types

- **`EvaluationMethod`**: `document_review`, `requirements_validation`, `static_code_review`, `test_plan_review`, `automated_execution`.
- **`EvidenceType`**: `executed_test`, `static_analysis`, `document_evidence`, `llm_assessment`, `user_reported`, `insufficient_evidence`, `not_verified`.

## 4. Single-Execution Streaming Contract

`stream` is an async generator yielding `AgentStreamEvent` (`text_delta`, `final`, `error`, `status`). `run` consumes `stream` once, and `AgentService` caches completed requests by `request_id` + SHA-256 request fingerprint in PostgreSQL (`agent_events`). The LLM is never invoked twice for the same request.
