# Implemented Architecture

The application is a modular monolith rooted in this repository, paired with an independent local GPU/LiveKit voice worker process. Existing `voice_agent/`, local VoiceTut model checkpoints, and foundation documents were preserved.

FastAPI authenticates opaque bearer tokens by SHA-256 lookup (`users.token_hash`). User identity is server-derived; callers select only owned sessions, tasks, and submissions. `AgentServices` enforces role capabilities and request scope.

```mermaid
flowchart TD
    Text[Text Chat / SSE / CLI] --> Auth[Bearer Identity & Session Ownership]
    Voice[Voice Process HTTP Bridge] --> Auth
    Auth --> Service[AgentService Request Claim & History]
    Service --> Direct[LangGraph direct_graph: selected_agent]
    Direct --> Registry[AgentRegistry]
    Registry --> Entry["agents/{client,pm,senior,qa}/entrypoint.py"]
    Entry --> Internal[Role Prompt & Shared LangGraph Tool Loop]
    Internal --> Tools[Role-Scoped AgentServices]
    Internal --> LLM[Configured OpenAI-Compatible Provider]
    Tools --> PG[(PostgreSQL 17)]
    Tools --> GH[Read-Only GitHub API & Pinned Snapshots]
    SubAPI["POST /tasks/{id}/submissions/{text,pdf}"] --> SubSvc[SubmissionService + PyMuPDF]
    SubSvc --> PG
    Worker[Database Event Worker / process_submission] --> SubGraph[LangGraph submission_graph: QA -> Senior -> Transition/PM]
    SubGraph --> Registry
    SubGraph --> Eval[EvaluationService & SkillProfile Update]
```

## Core State and Authority

- **PostgreSQL** owns persistent business state (`companies`, `projects`, `scenarios`, `sessions`, `requirements`, `tasks`, `submissions`, `test_runs`, `reviews`, `evaluations`, `skill_profiles`, `messages`, `agent_events`).
- **GitHub (Read-Only) & Pinned Snapshots** own repository source code and commit trees (`msiemens/tinydb`, `miguelgrinberg/microblog`, `fastapi/full-stack-fastapi-template`).
- **SubmissionService** owns direct text and PyMuPDF-extracted PDF artifacts stored under `artifacts/submissions/<session_id>/<task_id>/`.
- **LangGraph** executes bounded, short-lived graphs (`direct_graph`, `submission_graph`, and the internal agent tool loop `reason -> tools -> finalize`).

## Key Architectural Decisions

1. **Direct Text and PDF Submissions First**: Learners submit solutions via `POST /tasks/{task_id}/submissions/text` or `POST /tasks/{task_id}/submissions/pdf`. GitHub Pull Requests, user-owned training forks, and webhooks are no longer mandatory for the MVP (optional legacy PR support remains isolated).
2. **Unified Normalized Submission Context**: Both PDF and text submissions are normalized into `services.submission_content()` so QA, Senior, and PM agents inspect a consistent payload containing `content`, `extraction_status`, `extraction_metadata` (including page-level markers `--- [Page N] ---`), `attempt_number`, and `requirements_version`.
3. **Deterministic Completion Gate**: The PM Agent cannot arbitrarily mark a task complete. `core/policies.completion_allowed()` enforces that QA passed, Senior approved, `extraction_status != "insufficient_extraction"`, the submission is the task's `latest_submission_id`, the reviewed/tested attempt numbers match, and `review.requirement_version` matches the active requirement version.
4. **Validated Buffered Public Streaming**: Public text deltas are emitted after schema and provenance validation so internal reasoning tags (`<think>`) or raw tool payloads never leak into chat or VoiceTut TTS.
