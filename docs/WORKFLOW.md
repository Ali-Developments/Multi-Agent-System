# Learner Workflow and Submission Lifecycle

## 1. End-to-End Lifecycle

```mermaid
sequenceDiagram
    participant Dev as Human Developer
    participant API as FastAPI / SubmissionService
    participant Client as Client Agent
    participant PM as PM Agent
    participant Senior as Senior Engineer Agent
    participant QA as QA Engineer Agent
    participant DB as PostgreSQL

    Dev->>API: POST /sessions (scenario_id)
    API->>DB: Persist Session, Requirement v1 & onboarding event
    API->>Client: Run session_created
    Client->>DB: Cite Scenario & Requirement v1
    API->>PM: Run session_created
    PM->>DB: Create & persist Task (status = assigned)
    Dev->>Senior: POST /agents/senior/chat (Mentoring question)
    Senior->>DB: Read tinydb/operations.py & return progressive hint
    Dev->>API: POST /tasks/{id}/submissions/text (Attempt 1: incomplete)
    API->>DB: Persist Submission #1 (TEXT) & TASK_SUBMITTED event
    API->>QA: Evaluate Attempt 1 against acceptance criteria
    QA->>DB: Persist TestRun (status = failed, findings with evidence_type)
    API->>Senior: Review Attempt 1 & QA report
    Senior->>DB: Persist Review (verdict = changes_requested)
    API->>PM: Deterministic transition -> status = changes_requested (revision_count = 1)
    Dev->>API: POST /tasks/{id}/submissions/pdf (Attempt 2: complete PDF solution)
    API->>DB: PyMuPDF extraction & Persist Submission #2 (PDF)
    API->>QA: Evaluate Attempt 2 PDF content & unit tests
    QA->>DB: Persist TestRun (status = passed)
    API->>Senior: Review Attempt 2 PDF pages & QA report
    Senior->>DB: Persist Review (verdict = approved)
    API->>DB: Completion gate passed -> Task status = completed, persist Evaluation & SkillProfile
    API->>PM: Synthesize final approval for Developer
```

## 2. Step-by-Step Summary

1. **Project & Scenario Selection**: An operator imports real licensed GitHub repositories and seeds validated scenarios into PostgreSQL (`python -m scripts.seed_database`).
2. **Developer Account & Session Creation**: A developer creates an account (`python -m scripts.create_user`) and starts a session (`POST /sessions` with `{"scenario_id": "<UUID>"}`). No GitHub fork or PR is required.
3. **Onboarding**: The Client Agent presents the business context and requirements; the PM Agent creates and persists an assigned `Task` linked to `Requirement` version 1.
4. **Mentoring (Text or Voice)**: The developer asks the Client Agent for requirement clarifications or the Senior Engineer Agent for repository-aware mentoring via text or the Egyptian Arabic Voice Engine.
5. **Direct Submission (Text or PDF)**: The developer submits their solution via `POST /tasks/{task_id}/submissions/text` or `POST /tasks/{task_id}/submissions/pdf`. PDFs are validated and extracted page-by-page using PyMuPDF.
6. **Multi-Agent Review & Revision Loop**:
   - The **QA Agent** evaluates the submission against every acceptance criterion using explicit evaluation methods (`document_review`, `requirements_validation`, `static_code_review`, `test_plan_review`) and tags each finding with its `evidence_type`.
   - The **Senior Agent** reviews code quality, edge cases, repository conventions, and QA findings.
   - The deterministic transition node updates the task status (`changes_requested` if incomplete, or `completed` when QA passes, Senior approves, and version/attempt gates match), persists the rubric `Evaluation`, updates `SkillProfile`, and invokes the **PM Agent** to communicate the outcome.
