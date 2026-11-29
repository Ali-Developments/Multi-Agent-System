# Project Manager Agent (`agents/pm/`)

- **Owner**: Salma
- **Public Entrypoint**: [agents/pm/entrypoint.py](file:///d:/Competitions/AOU/Multi-Agent-System/agents/pm/entrypoint.py)
- **Prompt Definition**: [agents/pm/prompts.py](file:///d:/Competitions/AOU/Multi-Agent-System/agents/pm/prompts.py)
- **Output Schema**: `PMOutput` (`reply`, `evidence`, `task_title`: `str | None`, `priority`: `low | normal | high`)
- **Authorized Capabilities (`PERMISSIONS["pm"]`)**:
  - `context`, `history`, `reports`, `submission_content`, and `create_task` (restricted to `event_type == "session_created"`).
- **Responsibilities**:
  1. **Onboarding Task Creation**: Converts the approved scenario requirements into a persisted `Task` record in PostgreSQL (`status = "assigned"`).
  2. **Progress & Review Synthesis**: Receives QA and Senior review reports during `submission_review` and communicates the deterministic task transition (`changes_requested`, `completed`, or `blocked`) to the developer.
  3. **Transition Enforcement**: Cannot mark a task completed unless the backend deterministic gate (`completion_allowed`) passes.

