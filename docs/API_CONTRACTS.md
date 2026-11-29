# Backend FastAPI Contracts and Endpoints

Base URL (local development): `http://127.0.0.1:8000`
Interactive OpenAPI / Swagger UI: `http://127.0.0.1:8000/docs`

All endpoints except `/health`, `/ready`, and `/webhooks/github` require an `Authorization: Bearer <APPLICATION_TOKEN>` header.

## 1. Health & Identity

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Returns `{"status": "alive", "agents": ["client", "pm", "senior", "qa"]}` |
| `GET` | `/ready` | Verifies PostgreSQL connectivity (`SELECT 1`) |
| `GET` | `/users/me` | Returns authenticated user profile (`id`, `name`, `github_login`) |
| `GET` | `/users/me/skills` | Lists persisted `SkillProfile` records and evidence for the user |
| `GET` | `/users/me/recommendations` | Returns rule-based next scenario recommendations |

## 2. Projects, Scenarios & Sessions

| Method | Path | Request Body | Description |
|---|---|---|---|
| `GET` | `/projects` | — | Lists all imported real GitHub project manifests |
| `GET` | `/projects/{project_id}` | — | Returns a single project manifest by UUID |
| `GET` | `/scenarios` | — | Lists all validated (`status = "available"`) training scenarios |
| `POST` | `/sessions` | `{"scenario_id": "<UUID>", "working_repository": null}` | Creates a training session, persists Requirement v1, and queues onboarding (`working_repository` is optional) |
| `GET` | `/sessions/{session_id}/tasks` | — | Lists tasks assigned in the session (`id`, `title`, `status`, `revision_count`, `latest_submission_id`) |
| `GET` | `/sessions/{session_id}/requirements` | — | Lists versioned requirements for the session |
| `GET` | `/sessions/{session_id}/events` | — | Lists background workflow events (`onboarding`, `submission`, `chat`) |

## 3. Agent Chat & Streaming

### `POST /agents/{role}/chat`
- **Roles**: `client`, `pm`, `senior`, `qa`
- **Request JSON** (`ChatInput`):
  ```json
  {
    "request_id": "eadfaa91-a377-43b7-8e0d-4f4932aa02e9",
    "session_id": "765807a7-d194-4dc1-9bfb-c48cfc7d7b43",
    "conversation_id": "765807a7-d194-4dc1-9bfb-c48cfc7d7b43",
    "task_id": "05f71d93-5fcf-49d5-a97f-0a776f32b313",
    "message": "Can you inspect tinydb/operations.py and explain how update operations work?",
    "channel": "text"
  }
  ```
- **Response JSON** (`AgentResult`):
  Contains `request_id`, `agent_role`, `status`, `reply`, `structured_data`, `proposed_events`, `evidence_references`, and `error`.

### `POST /agents/{role}/stream`
- Same `ChatInput` payload; returns `text/event-stream` SSE lines (`data: {"type": "text_delta", ...}` followed by `data: {"type": "final", ...}`).

## 4. Direct Task Submissions, Reviews & Evaluations

| Method | Path | Content-Type | Description |
|---|---|---|---|
| `POST` | `/tasks/{task_id}/submissions/text` | `application/json` | Submit a direct text solution (`{"text_content": "..."}`). Returns `201 Created` with full submission metadata. |
| `POST` | `/tasks/{task_id}/submissions/pdf` | `multipart/form-data` | Upload a PDF solution (`file=@solution.pdf`). Extracts page text and metadata with PyMuPDF and returns `201 Created`. |
| `GET` | `/submissions/{submission_id}` | `application/json` | Retrieve full submission record including `extracted_content`, `extraction_status`, `extraction_metadata`, `attempt_number`, and `status`. |
| `GET` | `/tasks/{task_id}/submissions` | `application/json` | List all submission attempts for the task ordered by `attempt_number`. |
| `GET` | `/submissions/{submission_id}/qa` | `application/json` | Retrieve the QA Engineer evaluation (`status`, `verdict`, `evaluation_methods`, `findings` with `evidence_type`, `explanation`). |
| `GET` | `/submissions/{submission_id}/review` | `application/json` | Retrieve the Senior Engineer review (`verdict`, `findings`, `requirement_version`, `attempt_number`). |
| `GET` | `/tasks/{task_id}/evaluation` | `application/json` | Retrieve the rubric evaluation for the task's latest submission (`categories`, `aggregate`, `strengths`, `weaknesses`, `recommendations`). |

## 5. Voice Integration Endpoints

- `POST /voice/token`: Issues a short-lived LiveKit room JWT for `workplace-<session_id>`.
- `POST /messages/{request_id}/delivery`: Records voice playout status (`interrupted` or `playout_observed`).

