# Current State: Verified Implementation Status and Known Gaps

**Inspected:** 2026-12-05 on `main` @ `5fe5c27` (clean tree). Remote branches `feature/frontend-redesign` and `feature/qa-agent` are fully merged (0 commits ahead of `main`). There are no open feature branches.

**How this was verified:** by reading the code. No tests, migrations or app runs were executed on the Fedora machine for this report (no `.venv` exists yet; see [STAGE_00](STAGE_00_ENVIRONMENT.md)). Where the docs under `docs/` contradict the code, **the code wins**. Known contradictions are listed in §7.

Status legend: ✅ complete · 🟡 partial · ❌ missing · 🐞 broken/bug

---

## 1. What the system is

DevSim AI is a training simulator. A junior developer works a "ticket" (a scenario on a real open-source repo pinned to a fixed commit). Four LLM role agents review and coach the work:
- **Client**: business requirements.
- **PM**: task creation and outcome communication.
- **Senior**: mentoring and code review.
- **QA**: acceptance-criteria verification.

The agents never call each other. They coordinate through **PostgreSQL rows** (`requirements`, `tasks`, `submissions`, `test_runs`, `reviews`, `evaluations`, `agent_events`, `messages`), sequenced by **LangGraph** graphs in `core/orchestrator.py`.

```
Browser (React, frontend/) ─► FastAPI (main.py, api/tickets.py, api/github_auth.py)
   │
   ├─ chat:    AgentService (services/agent_service.py) ─► direct_graph ─► registry ─► agents/<role>/entrypoint.py
   │                                                                                    │
   │                               shared tool loop services/agent_runtime.py  (Client uses its own pipeline)
   │                                                                                    │
   │                               AgentServices facade (services/agent_services.py) + core/permissions.py
   │
   ├─ onboarding: POST /sessions inserts Event(kind=onboarding) ─► onboard(): Client ─► PM(create_task)
   │
   ├─ submit:  submission_service ─► Event(kind=submission) ─► submission_graph:
   │              qa ─► senior ─► transition (completion gate + assess() + SkillProfile) ─► PM
   │
   └─ worker:  scripts/worker.py polls agent_events; execute_event() takes pg advisory lock
```

---

## 2. Component matrix

| Area | Status | Evidence / notes |
|---|---|---|
| Contracts (`AgentRequest`, `AgentResult`, role outputs) | ✅ | `core/contracts.py`. `extra="forbid"`; `AgentResult` validates `structured_data` against the role schema. |
| Registry and entrypoint contract | ✅ | `core/registry.py`. Signature-checks `run`/`stream`. |
| Role permissions | ✅ | `core/permissions.py`, enforced by `AgentServices.check()`. |
| Completion gate and task transitions | ✅ | `core/policies.py` `completion_allowed()`, `validate_task_transition()`. |
| DB schema and migrations | ✅ | `0001_foundation` (frozen) → `0002_direct_submissions` → `0003_github_tickets`. 16 tables incl. `learner_repositories`. |
| Request idempotency (chat) | ✅ | `AgentService.prepare()`: `chat:<request_id>` + SHA-256 fingerprint, session row lock. |
| Durable workflow events and worker | 🟡 | `services/event_service.py` + `scripts/worker.py`. Advisory lock, 3 retries, 15-min lease. **No API to retry a `failed` event**, and no dead-letter visibility in the UI. |
| Client agent | ✅ | `agents/client/` own pipeline (1 LLM call + ≤1 repair), 22 tests. Emits requirement-change *proposals* that nobody consumes. |
| QA agent | ✅ | `agents/qa/` with deterministic `validation.py` (fail-closed). 30+ tests. |
| Senior agent | 🟡 | Baseline only: a 12-line prompt in `agents/senior/prompts.py` on the shared tool loop. Works per the docs' live runs, but has not been built out by its owner. |
| PM agent | 🟡 | Baseline only: a 5-line prompt. Creates the task during onboarding. Its submission-review synthesis is **discarded** (see §4 B2). |
| Shared tool loop | ✅ | `services/agent_runtime.py`: ≤5 reasoning turns, JSON schema finalize + 1 repair, citation filtering. |
| Direct text/PDF submissions | ✅ / 🐞 | `services/submission_service.py` (PyMuPDF, 10 MB / 100 pages). **Bug B4:** submissions are accepted on `completed` tasks and overwrite the status. |
| QA → Senior → gate → PM graph | ✅ / 🐞 | `core/orchestrator.py` `submission_graph`. Resumable (skips existing TestRun/Review/Evaluation). **Bug B1:** fail-open branch. |
| Executed tests (Docker sandbox) | 🟡 | `sandbox/runner.py` is hardened and used **only** for the legacy `GITHUB_PR` path. Direct submissions are never executed. |
| Rubric evaluation and skill profile | 🟡 | `services/evaluation_service.py`. `code_quality` and `problem_solving` are fixed constants derived from the Senior verdict (90/55, 88/50). `communication` is based on text length. `SkillProfile` stores only the latest evidence (overwrite, no history). |
| GitHub read-only catalog | ✅ | 3 manifests in `data/manifests/`. `AgentServices.tree/read_file` use local snapshots in `artifacts/` and fall back to the GitHub API. |
| Scenarios | 🟡 | 3 TinyDB scenarios in `data/scenarios/`. **On a fresh DB they stay `draft`**, because `seed_scenarios()` needs the gitignored `artifacts/scenario-<id>.json` produced by `validate_scenario.py`, which in turn needs private suites and reference solutions that live outside the repo. Microblog and the FastAPI template have no scenarios. No scenario has `template_repository`. |
| GitHub App sign-in | 🟡 | `api/github_auth.py`, `services/github_app.py`. Tested only against mocks; no real App has been created. |
| Ticket list and setup (learner repo from template) | 🟡 | `api/tickets.py`. Mock-tested only. Nothing links a ticket to a `Session`/`Task`. |
| `POST /sessions` | 🐞 | Its ownership check (`main.py:358`) compares the repo owner to the **self-declared** `github_login`, which is incompatible with org-owned learner repos. Also, no UI calls it any more. |
| Chat API (`/agents/{role}/chat`, `/stream`) | ✅ / 🟡 | Works. "Streaming" is buffered: a single `text_delta` followed by `final`. The `status` event type exists in the contract but is unused. |
| Voice (LiveKit + Whisper + VoiceTut) | 🟡 | `voice/`, `voice_agent/`. Routing to all four roles via `/voice/token` and an HMAC relay. Requires a CUDA GPU host plus a separate VoiceTut venv. Human mic/speaker test never done. **No frontend voice page now** (removed in the redesign). |
| Frontend | 🟡 | `frontend/` (React 19, Vite 6, TanStack Query). Pages: Landing, Sign-in, Welcome, Home, Tickets, Setup, Performance, Profile, Design. **Missing: ticket workspace, team chat, submission, review pipeline view, voice room.** `lib/api.ts` already has client methods for every backend endpoint. The old `ChatPage`, `TaskWorkspace`, `VoicePage` and `WorkspaceContext` can be recovered from `git show 964e0f5^:frontend/src/...` as reference. |
| Tests | 🟡 | 8 test files. Strong unit coverage for contracts, QA, Client, security and voice parsing. **No test drives `submission_graph`/`onboard` with fake agents.** No frontend tests. DB tests are gated by `RUN_DATABASE_TESTS=1`; live LLM tests by `RUN_LLM_TESTS=1`. |
| CI/CD | ❌ | No `.github/workflows`. |
| Containerization | 🟡 | `docker-compose.yml` runs Postgres only. No backend/worker/frontend images. `sandbox/Dockerfile` is the QA image. |
| Linux dev scripts | ❌ | All `scripts/*.ps1` are Windows-only. `validate_scenario.py` and `runner.py` fall back to Windows Docker paths. `voice_agent/config.py` already supports a Linux venv path. |
| Observability | ❌ | Ad-hoc `logging` only. No request IDs in logs, no metrics, no structured logs, no LLM cost or latency tracking. |

---

## 3. Fedora machine facts (2026-12-05)

- Host Python is **3.15.2**. Too new for several pinned wheels (psycopg-binary, PyMuPDF, possibly pydantic-core). Use `uv` (installed at `~/.local/bin/uv`) with Python **3.12**.
- Node 22.23, Docker (`/usr/local/bin/docker`) and Podman, and `psql` are installed.
- No `.venv`, no `artifacts/`, no `.env` in the checkout.

---

## 4. Known bugs and gaps (referenced by task IDs)

| ID | Severity | Finding | Where | Fixed by |
|---|---|---|---|---|
| **B1** | High | QA fail-open: `elif verdict == "passed" and not findings: qa_status = "passed"`. The QA entrypoint currently prevents this, but the shared gate shouldn't rely on it. | `core/orchestrator.py:183` | S1-T01 |
| **B2** | High | The PM's post-review synthesis is computed and then thrown away (`workflow_agent` result is ignored and not persisted as a `Message`). The learner never sees the PM's decision. | `core/orchestrator.py:352` | S1-T03 |
| **B3** | High | The Client kickoff briefing is thrown away in `onboard()`, and the PM does not receive it (proposal P2). | `core/orchestrator.py:79` | S1-T02 |
| **B4** | High | `_enqueue_submission_event` sets `task.status` to `submitted/resubmitted` without `validate_task_transition`, so a `completed` task can be reopened by a new submission. There is also no limit on attempts. | `services/submission_service.py:121-125` | S1-T04 |
| **B5** | Medium | Requirement-change proposals from the Client are never consumed (P1). | `core/contracts.py ProposedEvent`, `services/agent_service.py` | STAGE_07 |
| **B6** | Medium | `POST /sessions` ownership check uses the self-declared `github_login` (which can be edited via `PATCH /users/me`) and requires a user-owned repo. This conflicts with the GitHub App org repos. | `main.py:346-358` | S3-T02 |
| **B7** | Medium | On a fresh install every scenario is `draft`, so the ticket list is empty. | `scripts/seed_database.py` | STAGE_02 |
| **B8** | Medium | `POST /sessions/{id}/onboard` and `POST /submissions/{id}/process` run 2–3 multi-turn LLM pipelines inside one HTTP request (up to 600 s). This risks proxy and browser timeouts. | `main.py:266, 523` | S3-T05 |
| **B9** | Medium | A failed workflow event (after 3 attempts) has no retry endpoint and no UI surfacing. | `services/event_service.py` | S6-T03 |
| **B10** | Medium | Grading constants: `code_quality` and `problem_solving` are fixed numbers derived from the Senior verdict. Testing is inferred by substring checks. | `services/evaluation_service.py` | STAGE_08 |
| **B11** | Low | The generic `ValueError`/`PermissionError` handlers echo exception text to clients. | `main.py:80-88` | S6-T05 |
| **B12** | Low | `/auth/register` is open, with no flag to disable it in a public deployment. | `main.py:132` | S6-T06 |
| **B13** | Low | The voice worker "HMAC" signs a constant string, so it is effectively a static shared bearer that can act for any session. | `main.py:724` | S9-T06 |
| **B14** | Low | The `submissions` table has duplicate columns `requirements_version` and `requirement_version`. `TASK_STATUSES` allows upper-case duplicates. | `database/models.py` | P2 cleanup (S6-T10) |
| **B15** | Low | `history()` is filtered per role, so each agent sees only its own thread with the learner. This is by design, but there is no shared "team" view. | `services/agent_services.py:97` | D-06 / S4 |
| **B16** | Low | Re-running `scripts/import_github_projects.py` imports the repo's *current* HEAD, which produces a new `project_id`/SHA and orphans the scenarios. | `scripts/import_github_projects.py` | S2-T05 (document / guard) |
| **B17** | Low | `SkillProfile` keeps only the latest evaluation per skill. | `core/orchestrator.py` transition | S8-T04 |

---

## 5. What a working demo needs that does not exist today

1. A fresh environment that boots with **available** tickets (B7).
2. A path from a **ticket** to a **session and task**: start ticket → onboarding → kickoff visible (B3, B6).
3. A **ticket workspace UI**: brief, per-role chat, submit text/PDF, live review pipeline, PM verdict, evaluation (frontend gap).
4. Correct, fail-closed **review outcomes** that are **visible** to the learner (B1, B2, B4).
5. A **one-command** start on the demo machine (Linux scripts / compose).

Everything else (requirement changes, sandbox execution, voice, grading upgrades) improves the product but is not required for a complete user journey.

---

## 6. Existing endpoints (backend contract surface)

`/health`, `/ready`, `/auth/register`, `/auth/github/{status,login,callback}`, `/users/me` (GET/PATCH), `/companies`, `/projects`, `/projects/{id}`, `/scenarios`, `/tickets`, `/tickets/{id}`, `/tickets/{id}/setup` (GET/POST), `/sessions` (GET/POST), `/sessions/{id}`, `/sessions/{id}/onboard`, `/sessions/{id}/messages`, `/sessions/{id}/tasks`, `/sessions/{id}/requirements`, `/sessions/{id}/events`, `/agents/{role}/chat`, `/agents/{role}/stream`, `/messages/{request_id}/delivery`, `/tasks/{id}/submissions/text`, `/tasks/{id}/submissions/pdf`, `/tasks/{id}/submissions` (GET list; POST legacy PR), `/submissions/{id}`, `/submissions/{id}/process`, `/submissions/{id}/qa`, `/submissions/{id}/review`, `/tasks/{id}/evaluation`, `/users/me/evaluations`, `/users/me/skills`, `/users/me/recommendations`, `/webhooks/github`, `/voice/token`, `/voice/internal/stream`, `/voice/internal/delivery/{id}`.

---

## 7. Documentation contradictions (trust the code)

- Test counts differ between files (38, 40, 57, 77). The current suite has 8 files. Re-measure in S0-T05.
- `docs/HANDOVER.md` §3 still says "not a git repository".
- Paths in the docs are Windows (`D:\Competitions\...`). Graphify statistics differ between docs.
- `docs/IMPLEMENTATION_STATUS.md` lists Chat, Voice and Task workspace pages as verified. **Those pages were deleted** in `964e0f5`.
- ADR-001 ("no GitHub PRs, text/PDF only") conflicts with ADR-008 (GitHub App, per-ticket learner repos) and with the frontend's Performance copy ("Your pull request description"). See [DECISIONS_REQUIRED.md D-01](DECISIONS_REQUIRED.md#d-01-submission-model-textpdf-vs-github-repository).
- `PRODUCT.md` says the four agents must **not** be personified (no names or avatars). The older docs and the deleted UI used `AgentAvatar`.
