# PostgreSQL Database Schema and Migration Guide

## 1. Database Engine and Configuration

- **Engine**: PostgreSQL 17 (run via `docker compose up -d postgres`, container `multi-agent-system-postgres-1`).
- **Port**: `127.0.0.1:55432` (mapped to container port `5432` to avoid conflicts with any host PostgreSQL instance on 5432).
- **Driver**: `postgresql+psycopg://` (SQLAlchemy 2.0 + `psycopg` v3). SQLite URLs are explicitly rejected by `Settings.postgres_only`.
- **Migrations**: Managed by Alembic (`database/migrations/versions/0001_foundation.py` and `0002_direct_submissions.py`).

## 2. Entity-Relationship Diagram (ERD)

```mermaid
erDiagram
    COMPANIES ||--o{ PROJECTS : owns
    PROJECTS ||--o{ SCENARIOS : defines
    SCENARIOS ||--o{ SCENARIO_PRIVATE_ARTIFACTS : validates
    USERS ||--o{ SESSIONS : starts
    USERS ||--o{ SKILL_PROFILES : builds
    PROJECTS ||--o{ SESSIONS : targets
    SCENARIOS ||--o{ SESSIONS : instantiates
    SESSIONS ||--o{ REQUIREMENTS : versions
    SESSIONS ||--o{ TASKS : contains
    SESSIONS ||--o{ MESSAGES : logs
    SESSIONS ||--o{ AGENT_EVENTS : queues
    REQUIREMENTS ||--|| TASKS : scopes
    TASKS ||--o{ SUBMISSIONS : receives
    USERS ||--o{ SUBMISSIONS : authors
    SESSIONS ||--o{ SUBMISSIONS : scopes
    SUBMISSIONS ||--o| TEST_RUNS : produces
    SUBMISSIONS ||--o| REVIEWS : produces
    SUBMISSIONS ||--o| EVALUATIONS : produces
    TASKS ||--o{ EVALUATIONS : tracks

    USERS {
        uuid id PK
        string name
        string token_hash UK
        string github_login "nullable"
        jsonb preferences
        timestamptz created_at
    }
    COMPANIES {
        uuid id PK
        string name
        jsonb policies
        timestamptz created_at
    }
    PROJECTS {
        uuid id PK
        uuid company_id FK
        string repository
        string base_sha
        jsonb manifest
        timestamptz created_at
    }
    SCENARIOS {
        uuid id PK
        uuid project_id FK
        int version
        string title
        string status
        jsonb public_context
        jsonb validation
        timestamptz created_at
    }
    SESSIONS {
        uuid id PK
        uuid user_id FK
        uuid project_id FK
        uuid scenario_id FK
        string working_repository "nullable"
        int repository_id "nullable"
        string status
        timestamptz created_at
    }
    REQUIREMENTS {
        uuid id PK
        uuid session_id FK
        int version
        jsonb content
        timestamptz created_at
    }
    TASKS {
        uuid id PK
        uuid session_id FK
        uuid requirement_id FK
        string title
        string priority
        string status
        int revision_count
        uuid latest_submission_id FK
        timestamptz created_at
    }
    SUBMISSIONS {
        uuid id PK
        uuid user_id FK
        uuid session_id FK
        uuid task_id FK
        string submission_type "TEXT | PDF | GITHUB_PR"
        text text_content "nullable"
        text file_path "nullable"
        text extracted_content "nullable"
        string extraction_status
        jsonb extraction_metadata
        int requirements_version
        int attempt_number
        string status
        timestamptz submitted_at
        timestamptz reviewed_at "nullable"
        string head_sha "nullable"
    }
    TEST_RUNS {
        uuid id PK
        uuid submission_id FK
        string head_sha "nullable"
        string status
        jsonb result
        timestamptz created_at
    }
    REVIEWS {
        uuid id PK
        uuid submission_id FK
        string head_sha "nullable"
        int requirement_version
        string verdict
        jsonb findings
        timestamptz created_at
    }
    EVALUATIONS {
        uuid id PK
        uuid task_id FK
        uuid submission_id FK
        int rubric_version
        jsonb assessment
        timestamptz created_at
    }
    SKILL_PROFILES {
        uuid id PK
        uuid user_id FK
        string skill
        jsonb evidence
        timestamptz created_at
    }
    AGENT_EVENTS {
        uuid id PK
        string event_key UK
        uuid session_id FK
        string kind
        uuid correlation_id
        string status
        int attempts
        timestamptz lease_until
        jsonb payload
        jsonb result
        string error
    }
```

## 3. Key Schema Invariants and Constraints

1. **Submissions (`submissions`)**:
   - Supports direct `TEXT` and `PDF` submissions (plus optional `GITHUB_PR` compatibility).
   - Enforces `UniqueConstraint("task_id", "attempt_number", name="uq_submissions_task_attempt")` so every revision increments `attempt_number` deterministically under a row lock (`SELECT ... FOR UPDATE` on `tasks`).
   - Records `requirements_version`, `extraction_status` (`extracted`, `partial_extraction`, `insufficient_extraction`), and `extraction_metadata` (page count, character counts, image counts, SHA-256 checksum).
2. **Task Lifecycle (`tasks`)**:
   - `ck_tasks_status` validates transitions across `assigned`, `in_progress`, `submitted`, `under_review`, `reviewing`, `changes_requested`, `revision`, `resubmitted`, `approved`, `completed`, and `blocked`.
   - `latest_submission_id` always points to the newest submission attempt for the task.
3. **Attempt & Requirement Version Binding**:
   - `test_runs`, `reviews`, and `evaluations` each have a `UniqueConstraint("submission_id")`.
   - `completion_allowed()` verifies that `task.latest_submission_id == submission.id`, `review.requirement_version == current_requirement.version`, and the reviewed/tested attempt numbers match the current submission attempt. An approval on an older submission attempt cannot complete a task after a newer attempt or requirement revision.

