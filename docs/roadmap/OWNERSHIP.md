# Ownership, Shared-File Boundaries and Coordination

## 1. People and areas

| Person | Owns | Source |
|---|---|---|
| **Backend owner (you)** | FastAPI routes (`main.py`, `api/`), DB integration and new migrations, submission and event services, worker, environment/infra/CI/deployment, system integration and E2E tests | `docs/TEAM_GUIDE.md` ("Full-Stack Owner", previously Salah) + your assignment |
| **Ali** (architecture co-lead) | Senior agent (`agents/senior/`), shared contracts (`core/`), voice (`voice/`, `voice_agent/`), GPU voice host | TEAM_GUIDE, AGENTS.md |
| **Ziad** (architecture co-lead) | QA agent (`agents/qa/`), sandbox (`sandbox/`), evaluation (`services/evaluation_service.py`), frontend redesign (`frontend/`, `PRODUCT.md`, `DESIGN.md`), GitHub App work (`api/tickets.py`, `api/github_auth.py`, `services/github_app.py`) | TEAM_GUIDE + git authorship of `dbfa584`, `964e0f5` |
| **Salma** | PM agent (`agents/pm/`) | TEAM_GUIDE |
| **Mohamed Mahmoud** | Client agent (`agents/client/`), scenario requirement content | TEAM_GUIDE |

Frontend workspace ownership is open: see [D-11](DECISIONS_REQUIRED.md#d-11-workspace-frontend-ownership).

## 2. Hard boundaries (do not cross)

1. **Never edit another owner's `agents/<role>/` internals.** Integrate only through `entrypoint.py` (`run`, `stream`) and `core/contracts.py`.
2. `core/orchestrator.py` and `main.py` must never import agent-internal modules.
3. **No mock runtime agents and no fake scores.** Fakes are allowed **only in tests**, e.g. a fake registry entry in `tests/`.
4. Never edit migration `0001_foundation.py`. Schema changes go in new revisions (`0004_…` onward).
5. Never change the VoiceTut profile: model, speaker `Abdelrahman`, 32 steps, guidance 2.0, segmentation.
6. Never commit `.env`, keys, `models/`, `artifacts/`, `private/` or `*.wav`. Never commit or push without explicit authorization.
7. Role permissions (`core/permissions.py`) only widen with the role owner's and an architecture lead's approval.

## 3. Proposed shared-file matrix ([D-13](DECISIONS_REQUIRED.md#d-13-shared-file-change-process))

| File / area | Primary owner | You may change without prior sign-off? | Review required |
|---|---|---|---|
| `main.py`, `api/*.py` (except `tickets.py`, `github_auth.py`) | You | Yes | PR review by anyone |
| `api/tickets.py`, `api/github_auth.py`, `services/github_app.py` | Ziad | Small fixes yes; behavior changes no | Ziad |
| `api/schemas.py` | You | Additive yes; breaking no | Frontend owner |
| `database/models.py` + new migrations | You | Additive yes | Ali or Ziad for constraint changes |
| `services/submission_service.py`, `services/event_service.py`, `scripts/worker.py` | You | Yes | Ziad (QA impact) for status semantics |
| `core/orchestrator.py` | Ali & Ziad | **No.** Open a PR | Ali **and** Ziad |
| `core/contracts.py`, `core/permissions.py`, `core/policies.py`, `core/registry.py` | Ali & Ziad | **No.** Additive optional fields via PR | Ali **and** Ziad + affected role owner |
| `services/agent_runtime.py`, `services/agent_services.py`, `services/agent_service.py` | Ali & Ziad | Bug fixes via PR | Ali or Ziad |
| `services/evaluation_service.py` | Ziad | No | Ziad |
| `sandbox/` | Ziad | No (you may add Linux helpers) | Ziad |
| `voice/`, `voice_agent/` | Ali | Config/env plumbing only | Ali |
| `frontend/` | D-11 | API client/types yes; UI per D-11 | Frontend owner |
| `scripts/*.sh`, `Dockerfile*`, `docker-compose*.yml`, `.github/workflows/` | You | Yes | — |
| `data/scenarios/*.json` | Mohamed (content) + Ziad (validation) | No | Both |
| `docs/roadmap/*` | You | Yes | — |

## 4. Coordination required per stage

| Stage | Who must be involved | What to agree |
|---|---|---|
| [S1](STAGE_01_ORCHESTRATION_FIXES.md) | Ali, Ziad (orchestrator); Salma (PM output persisted); Mohamed (kickoff persisted) | PR on `core/orchestrator.py`; message channel/visibility semantics |
| [S2](STAGE_02_SCENARIOS_AND_SEEDING.md) | Ziad (D-04), Mohamed (scenario content) | Reviewable vs executable split; new scenarios |
| [S3](STAGE_03_TICKET_SESSION_API.md) | Frontend owner (D-11), Ziad (tickets router) | API contract doc S3-T06 |
| [S4](STAGE_04_WORKSPACE_FRONTEND.md) | Frontend owner | Screens, states, copy (PRODUCT.md principles) |
| [S5](STAGE_05_DEPLOYMENT_CI.md) | Ali (voice host), all (CI gate) | Required CI checks before merge |
| [S6](STAGE_06_RELIABILITY_SECURITY.md) | Ali/Ziad for runtime changes | Error codes, logging fields |
| [S7](STAGE_07_REQUIREMENT_CHANGES.md) | Mohamed (Client), Salma (PM replanning), Ziad (QA uses latest version), Ali & Ziad (contract/orchestrator) | D-03 |
| [S8](STAGE_08_AGENTS_AND_GRADING.md) | All four agent owners; Ziad (evaluation) | D-10, agent delivery dates |
| [S9](STAGE_09_STREAMING_AND_VOICE.md) | Ali | D-05, D-07, GPU host availability |
| [S10](STAGE_10_SANDBOX_AND_GITHUB.md) | Ziad (sandbox, GitHub App), Ali | D-01, D-09 |
| [S11](STAGE_11_E2E_AND_DEMO.md) | Everyone | Demo script, presenters, fallback plan |

## 5. Working agreements (proposed)

- One branch per task group: `feature/s1-orchestration-fixes`, `feature/s3-ticket-start`, and so on. PRs go into `main`.
- Each PR description lists task IDs (e.g. `S1-T01, S1-T02`) and the acceptance criteria it meets.
- Changes to shared contracts are **additive with defaults** wherever possible, so other owners' code keeps validating.
- After each milestone, follow `AGENTS.md §2`: tests, ruff, `graphify update .`, and doc updates (HANDOVER, IMPLEMENTATION_STATUS, CHANGELOG, DECISIONS).
- Agent owners announce entrypoint behavior changes in the team channel, because integration tests in `tests/test_orchestration.py` (S1-T05) will pin the expected structured outputs.
