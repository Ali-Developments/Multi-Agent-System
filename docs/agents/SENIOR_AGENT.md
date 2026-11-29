# Agent Guides — Client, PM, Senior Engineer, and QA Engineer

## Senior Software Engineer Agent (`agents/senior/`)

- **Owner**: Ali (Joint Architecture Lead)
- **Public Entrypoint**: [agents/senior/entrypoint.py](file:///d:/Competitions/AOU/Multi-Agent-System/agents/senior/entrypoint.py)
- **Prompt Definition**: [agents/senior/prompts.py](file:///d:/Competitions/AOU/Multi-Agent-System/agents/senior/prompts.py)
- **Output Schema**: `SeniorOutput` (`reply`, `evidence`, `verdict`: `mentoring | approved | changes_requested`, `findings`: `list[str]`)
- **Authorized Capabilities (`PERMISSIONS["senior"]`)**:
  - `context`: Scenario business context, project base commit, versioned requirements, and active tasks.
  - `history`: Conversation history for the current session and role.
  - `reports`: QA findings and previous review summaries for the current submission.
  - `tree`: Repository file tree at the pinned commit SHA.
  - `read_file`: Read actual repository source files (e.g., `tinydb/operations.py`, `tests/test_operations.py`).
  - `submission_content`: Normalized extracted text and page-level PDF metadata for direct submissions.
  - `diff`: Pinned commit diff when reviewing optional `GITHUB_PR` submissions.
- **Responsibilities**:
  1. **Mentoring (`event_type = "user_message"`)**: Provides repository-aware explanations, progressive hints, and architectural guidance without writing the full solution for the learner.
  2. **Solution Review (`event_type = "submission_review"`)**: Evaluates submitted PDF or text solutions against requirements, repository conventions, QA findings, and edge cases. References actual submission passages, PDF page numbers (`[Page N]`), and repository files.

