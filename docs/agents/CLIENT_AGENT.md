# Client Agent (`agents/client/`)

- **Owner**: Mohamed Mahmoud
- **Public Entrypoint**: [agents/client/entrypoint.py](file:///d:/Competitions/AOU/Multi-Agent-System/agents/client/entrypoint.py)
- **Prompt Definition**: [agents/client/prompts.py](file:///d:/Competitions/AOU/Multi-Agent-System/agents/client/prompts.py)
- **Output Schema**: `ClientOutput` (`reply`, `evidence`, `requirement_ids`: `list[str]`, `clarification`: `str | None`)
- **Authorized Capabilities (`PERMISSIONS["client"]`)**:
  - `context` and `history` only.
  - Cannot read source code files (`read_file`), repository trees (`tree`), submission content (`submission_content`), or private artifacts.
- **Responsibilities**:
  1. Explains business objectives and customer needs grounded strictly in the selected scenario (`scenario.public_context`) and company policies.
  2. Answers developer clarification questions about functional behavior and edge cases.
  3. References persisted `Requirement` IDs and versions in `evidence`.

