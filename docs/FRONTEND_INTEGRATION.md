# Frontend-Backend Integration Map

This document maps every frontend view and action in `frontend/src/` to its authoritative FastAPI endpoint in [`main.py`](../main.py), request/response schema in [`api/schemas.py`](../api/schemas.py), and PostgreSQL 17 persistence model in [`database/models.py`](../database/models.py).

---

## 1. Endpoint & Component Matrix

| Frontend Component | User Action / View | HTTP Endpoint | Request / Response Contract | PostgreSQL Tables Read / Written |
| :--- | :--- | :--- | :--- | :--- |
| `OnboardingPage.tsx` | Register new developer profile | `POST /users` | `RegisterUserInput` -> `{ id, api_token, company_id, ... }` | `User`, `Company` |
| `OnboardingPage.tsx` | Sign in with existing Bearer token | `GET /me` | `Authorization: Bearer <token>` -> `UserProfile` | `User`, `Company` |
| `ProfilePage.tsx` | Update name or preferences | `PATCH /me` | `UpdateUserPreferencesInput` -> `UserProfile` | `User` |
| `WorkspaceContext.tsx` | Load read-only GitHub repositories | `GET /projects` | `ProjectManifest[]` (TinyDB, Microblog, FastAPI Template) | `Project` |
| `WorkspaceContext.tsx` | Load validated training scenarios | `GET /scenarios` | `ScenarioItem[]` (`status == 'available'`) | `Scenario` |
| `WorkspaceContext.tsx` | List learner's simulation sessions | `GET /sessions` | `SessionSummary[]` | `Session`, `Project`, `Scenario`, `Task` |
| `ProjectCatalogPage.tsx` | Launch new scenario session | `POST /sessions` | `SessionInput` (`{ scenario_id }`) | `Session`, `Requirement`, `Event` (`onboarding:<id>`) |
| `ProjectCatalogPage.tsx` / `TaskWorkspace.tsx` | Run Client + PM onboarding workflow | `POST /sessions/{id}/onboard` | Executes Client (`Mohamed Mahmoud`) & PM (`Salma`) | `Requirement`, `Task`, `Message`, `Event` |
| `WorkspaceContext.tsx` | Load active session workspace state | `GET /sessions/{id}` | `SessionDetail` (project, scenario, requirements, tasks) | `Session`, `Project`, `Scenario`, `Requirement`, `Task` |
| `TaskWorkspace.tsx` | Poll session workflow events | `GET /sessions/{id}/events` | `SessionEventItem[]` (`pending`, `running`, `done`, `failed`) | `Event` |
| `ChatPage.tsx` | Load role-filtered chat/voice transcript | `GET /sessions/{id}/messages?role=<role>` | `ChatMessageItem[]` (`channel: "text" \| "voice"`) | `Message` |
| `ChatPage.tsx` | Stream live response from AI coworker | `POST /agents/{role}/stream` | `ChatInput` -> SSE `text_delta`, `final`, `error` | `Message`, `Requirement`, `Task`, `Event` |
| `TaskWorkspace.tsx` | Submit direct written solution | `POST /tasks/{id}/submissions/text` | `TextSubmissionInput` (`20..200,000` chars) -> `SubmissionItem` | `Submission`, `Task`, `Event` (`submission:<id>`) |
| `TaskWorkspace.tsx` | Upload PDF solution (`XMLHttpRequest`) | `POST /tasks/{id}/submissions/pdf` | `multipart/form-data` (`<=10 MB`, PyMuPDF extraction) -> `SubmissionItem` | `Submission`, `Task`, `Event` (`submission:<id>`) |
| `TaskWorkspace.tsx` | Execute QA -> Senior -> PM review pipeline | `POST /submissions/{id}/process` | Protected by `pg_try_advisory_xact_lock` -> `{ status, task_status, ... }` | `Submission`, `TestRun`, `Review`, `Evaluation`, `SkillProfile`, `Task`, `Event` |
| `TaskWorkspace.tsx` | List all submission attempts for task | `GET /tasks/{id}/submissions` | `SubmissionItem[]` (includes `extracted_content` & page metadata) | `Submission` |
| `TaskWorkspace.tsx` | Inspect QA report for selected attempt | `GET /submissions/{id}/qa` | `QAReport` (criterion findings, evaluation methods) | `TestRun` |
| `TaskWorkspace.tsx` | Inspect Senior Engineer review | `GET /submissions/{id}/review` | `SeniorReview` (verdict, reply, findings, evidence links) | `Review` |
| `TaskWorkspace.tsx` | Inspect 6-category PM evaluation | `GET /tasks/{id}/evaluation` | `TaskEvaluation` (aggregate, categories, strengths, recommendations) | `Evaluation` |
| `PerformancePage.tsx` | Load full evaluation history across sessions | `GET /me/evaluations` | `UserEvaluationHistoryItem[]` | `Evaluation`, `Submission`, `Task`, `Session`, `Scenario` |
| `PerformancePage.tsx` | Load learner's aggregated skill profile | `GET /me/skills` | `SkillProfileItem[]` | `SkillProfile` |
| `PerformancePage.tsx` | Load rule-based next scenario recommendations | `GET /recommendations` | `{ user_id, rule, scenario_ids }` | `SkillProfile`, `Evaluation`, `Scenario` |
| `VoicePage.tsx` | Request role-specific LiveKit room token | `POST /voice/token` | `VoiceInput` (`{ session_id, role }`) -> `VoiceTokenResponse` | `Session` |

---

## 2. Dynamic Four-Role LiveKit Voice Architecture

To enable natural Egyptian Arabic voice meetings with all four AI coworkers (`client`, `pm`, `senior`, `qa`) while sharing a **single persistent GPU VoiceTut worker** (`Abdelrahman`, `32` inference steps, guidance scale `2.0`, cached `VoiceClonePrompt`):

1. **Dynamic Room Naming (`POST /voice/token`)**:
   - When the learner selects a coworker tab on [`VoicePage.tsx`](../frontend/src/components/voice/VoicePage.tsx) and clicks **Join <Name>'s voice room**, the frontend posts `{ session_id, role }` to `POST /voice/token`.
   - The backend mints a LiveKit JWT for room `workplace-<session_uuid>-<role>` with deterministic `conversation_id = uuid5(NAMESPACE_DNS, f"voice:{session.id}:{role}")` and participant metadata.
2. **Room-Based Worker Dispatch ([`voice/voice_engine.py`](../voice/voice_engine.py) & [`voice/livekit_worker.py`](../voice/livekit_worker.py))**:
   - `VoiceEngine.for_room(ctx.room.name)` parses `workplace-<session_uuid>-<role>` via `parse_workplace_room()` and instantiates a role-scoped `ConversationBridge` while sharing the process-wide `_SHARED_TTS_WORKER` GPU singleton.
3. **HMAC-Authenticated Internal Worker Relay**:
   - `ConversationBridge.for_worker_secret()` signs internal requests with `LIVEKIT_API_SECRET` (`Authorization: VoiceWorker <hmac>`) against `POST /voice/internal/stream` and `POST /voice/internal/delivery/{request_id}`, allowing a single LiveKit worker process to serve any authenticated learner session and any of the 4 coworker roles dynamically.

---

## 3. Workflow Execution Concurrency Guard

Both inline API triggers (`POST /sessions/{id}/onboard`, `POST /submissions/{id}/process`) and the background event polling worker (`scripts/worker.py`) call `services/event_service.py::execute_event`.
- `execute_event()` acquires a transaction-level PostgreSQL advisory lock (`SELECT pg_try_advisory_xact_lock(:key)` hashed from `event_key`) before claiming the `Event` row.
- If another process is already executing that event, `execute_event()` returns `None` immediately, preventing duplicate LLM runs or duplicate `TestRun`/`Review`/`Evaluation` rows.

