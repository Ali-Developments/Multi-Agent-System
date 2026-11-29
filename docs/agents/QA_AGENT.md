# QA Engineer Agent (`agents/qa/`)

- **Owner**: Ziad (Joint Architecture Lead)
- **Public Entrypoint**: [agents/qa/entrypoint.py](file:///d:/Competitions/AOU/Multi-Agent-System/agents/qa/entrypoint.py)
- **Prompt Definition**: [agents/qa/prompts.py](file:///d:/Competitions/AOU/Multi-Agent-System/agents/qa/prompts.py)
- **Output Schema**: `QAOutput`
  - `reply`: Public QA explanation to the developer.
  - `explanation`: Structured technical summary of the QA evaluation.
  - `verdict`: `passed | failed | changes_requested | insufficient_evidence`
  - `evaluation_methods`: List of methods applied:
    - `document_review`
    - `requirements_validation`
    - `static_code_review`
    - `test_plan_review`
    - `automated_execution` (restricted by orchestrator to actual sandbox test runs; stripped if no container test suite ran)
  - `findings`: List of `QAFinding` objects (`criterion`, `status`: `met | not_met | partial | unverified`, `evaluation_method`, `evidence_type`, `detail`).
- **Supported Evidence Types**:
  - `executed_test` (only when Docker sandbox runner executed tests)
  - `static_analysis`
  - `document_evidence`
  - `llm_assessment`
  - `user_reported`
  - `insufficient_evidence`
  - `not_verified`
- **Authorized Capabilities (`PERMISSIONS["qa"]`)**:
  - `context`, `history`, `reports`, `tree`, `read_file`, `submission_content`, `diff`.
- **Integrity Rules**:
  - Never claims automated tests ran or passed merely because a PDF or text submission contains code or claims tests passed.
  - Rejects submissions with `extraction_status == "insufficient_extraction"`.

