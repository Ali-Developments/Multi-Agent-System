# LangGraph Orchestration and Multi-Agent Workflows

[core/orchestrator.py](file:///d:/Competitions/AOU/Multi-Agent-System/core/orchestrator.py) and [services/agent_runtime.py](file:///d:/Competitions/AOU/Multi-Agent-System/services/agent_runtime.py) implement the system's LangGraph state machines.

## 1. End-to-End Submission & Review Graph (`submission_graph`)

```mermaid
flowchart TD
    Client[Client Agent presents scenario requirements] --> PMCreate[PM Agent creates & persists Task]
    PMCreate --> Dev[Human Developer writes solution & consults Senior/Client]
    Dev --> Submit[PDF or Text Submission]
    Submit --> SubSvc[SubmissionService: PyMuPDF extraction & attempt lock]
    SubSvc --> Event[TASK_SUBMITTED Event in agent_events]
    Event --> QA[LangGraph qa node: QA Agent evaluates criteria & evidence types]
    QA --> Check{qa_status == infrastructure_error?}
    Check -->|no| Senior[LangGraph senior node: Senior Agent reviews solution, pages & code]
    Check -->|yes| Trans[LangGraph transition node: Deterministic Gate]
    Senior --> Trans
    Trans --> Eval[EvaluationService computes rubric scores & updates SkillProfile]
    Eval --> PM[PM Agent communicates approved/completed or changes_requested status]
```

## 2. Internal Agent Tool Loop (`services/agent_runtime.build_graph`)

Each role execution builds a compiled `StateGraph(AgentState)` with three nodes:
1. **`reason`**: Invokes the tool-bound LLM (`openai/gpt-oss-20b`) up to 5 turns.
2. **`tools`**: Executes authorized role tools (`repository_tree`, `read_file`, `submission_content`).
3. **`finalize`**: Invokes the LLM in strict JSON mode (`response_format={"type": "json_object"}`), validates output against the role's Pydantic schema (`ClientOutput`, `PMOutput`, `SeniorOutput`, `QAOutput`), repairs any transient schema formatting error once if needed, filters `evidence` against server-owned `services.evidence`, and persists any authorized onboarding task creation.

## 3. Workflow Properties & Guarantees

- **Persistent State**: Every state transition, submission attempt, QA report (`test_runs`), Senior review (`reviews`), rubric assessment (`evaluations`), and skill update (`skill_profiles`) is committed atomically to PostgreSQL.
- **Validated Transitions**: `core/policies.validate_task_transition()` and `completion_allowed()` enforce valid task lifecycle transitions (`assigned -> submitted -> under_review -> changes_requested -> resubmitted -> under_review -> completed`).
- **Attempt & Requirement Version Isolation**: Reviews and QA reports record `attempt_number` and `requirement_version`. An approval on Attempt 1 cannot approve Attempt 2, and a requirement version bump invalidates stale approvals.
- **Event Idempotency**: `AgentService` locks the session row and deduplicates chat requests by `chat:<request_id>` and SHA-256 payload fingerprint. Background jobs in `agent_events` use `FOR UPDATE SKIP LOCKED` with a 15-minute lease and bounded retries.
