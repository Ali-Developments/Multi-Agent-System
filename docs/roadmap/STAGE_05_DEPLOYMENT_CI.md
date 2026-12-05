# Stage 5: Dockerization, Configuration, CI/CD and Deployment

**Priority:** P0 (T01–T05, T07), P1 (T06, T08–T10) · **Owner:** Backend owner · **Depends on:** S0 (can start in parallel with S1–S3) · **Needs decisions:** D-08 (target), D-09 (auth flags), D-14 (LLM key)

## Objective
One reproducible way to run the whole system: on the demo laptop for P0, and on a VM if D-08 requires it. Every PR also gets automatic checks.

## Expected outcome
- `docker compose up` starts postgres, migrations and seed, the API, the worker and the frontend (static).
- GitHub Actions runs ruff, pytest (with a Postgres service, no LLM), the frontend build and `seed --check` on every PR.

## Context you need (self-contained)
- The current `docker-compose.yml` only has `postgres:17` on `127.0.0.1:55432` with the named volume `postgres-data`.
- Backend: Python, FastAPI app `main:app`, worker `python -m scripts.worker`, migrations `alembic upgrade head`, seed `python -m scripts.seed_database`. Settings come from env/`.env` (`core/config.py`); LiveKit settings are read via `os.getenv`.
- Frontend: Vite build to `frontend/dist`. In dev it proxies `/api` → `:8000`; production needs the same path rewrite (`/api/*` → backend `/*`) or a configured base URL (`API_BASE` in `frontend/src/lib/api.ts`; check how it is set).
- The GitHub OAuth redirect defaults to `http://localhost:5173/api/auth/github/callback` and `FRONTEND_URL` to `http://localhost:5173`.
- PDF uploads are stored under `SUBMISSION_STORAGE_DIR` (default `artifacts/submissions`), which needs a persistent volume.
- The sandbox (STAGE_10) needs Docker access from the worker. **Do not** mount the Docker socket into the API container in P0.
- Voice runs on a separate GPU host (Ali). It is not part of this compose.

## Tasks

| ID | Pri | Task | Files | Depends | Parallel |
|---|---|---|---|---|---|
| S5-T01 | P0 | Backend `Dockerfile` (python:3.12-slim, non-root user, `pip install .` from `pyproject.toml`, PyMuPDF wheels). One image, two commands (API, worker). Add a `.dockerignore` (exclude `.env`, `artifacts/`, `models/`, `private/`, `frontend/node_modules`). | `Dockerfile`, `.dockerignore` | S0-T01 | T02 |
| S5-T02 | P0 | Frontend `frontend/Dockerfile`: multi-stage node build → Caddy or nginx serving `dist/`, reverse-proxying `/api/` → `api:8000` with the prefix stripped (same as the Vite proxy). SSE needs buffering off (`flush_interval -1` in Caddy / `proxy_buffering off` in nginx). | `frontend/Dockerfile`, `deploy/Caddyfile` | — | T01 |
| S5-T03 | P0 | `docker-compose.yml` profiles: `db` (today's), `app` (migrate one-shot → seed one-shot → api → worker → web). Healthchecks: api `/ready`. Volumes: postgres, submissions. Bind ports to `127.0.0.1` only. | `docker-compose.yml` | T01, T02 | — |
| S5-T04 | P0 | Config hygiene:<br>• move LiveKit and voice env reads into `Settings`, keeping env names;<br>• add `ENV` (`dev`/`test`/`demo`/`prod`), `ALLOW_DEV_REGISTER`, `MAX_SUBMISSION_ATTEMPTS`, `LOG_LEVEL`, `LLM_FALLBACK_MODEL`;<br>• fail fast at startup when `ENV in (demo, prod)` and `LLM_API_KEY` is empty;<br>• document every key in `.env.example`. | `core/config.py`, `main.py`, `.env.example` | S0-T03 | T01 |
| S5-T05 | P0 | Demo-laptop runbook (D-08 A): `docs/roadmap/RUNBOOK_DEMO.md` with cold start, warm start, reset to the demo state (S11-T03), and a check that the LLM key and quota work. | docs | T03 | — |
| S5-T06 | P1 | Optional VM deployment (D-08 B): HTTPS via Caddy, `FRONTEND_URL` and OAuth redirect set to the public host, `ALLOW_DEV_REGISTER=false` unless judges need it, Postgres backups (nightly `pg_dump`), secrets only via env/secret files. | `deploy/` | T03, D-08 | — |
| S5-T07 | P0 | **Test-only fake agent registry**: a `tests/fakes/agents.py` registry plus a pytest fixture, and an app factory hook (`create_app(registry=...)` or a `WORKPLACE_FAKE_AGENTS=1` env flag honoured **only** when `ENV=test`) so E2E/CI runs never call the LLM. This must not become a runtime mock (AGENTS.md invariant 2). Guard it with an assertion at startup. | `tests/fakes/`, `main.py` (factory) | S1-T05 | T01 |
| S5-T08 | P1 | GitHub Actions `ci.yml`: jobs (1) ruff; (2) pytest with a `postgres:17` service and `RUN_DATABASE_TESTS=1`; (3) `alembic upgrade head` + `alembic check`; (4) `seed_database --check`; (5) `npm ci && npm run build`. No secrets needed. Cache uv and npm. | `.github/workflows/ci.yml` | T07, S2-T03 | — |
| S5-T09 | P1 | Optional nightly or manual workflow `live-agents.yml` (workflow_dispatch) running `RUN_LLM_TESTS=1` tests and `scripts/verify_agents.py` with an `LLM_API_KEY` repository secret. **Requires explicit team approval to add the secret.** | `.github/workflows/live-agents.yml` | T08 | — |
| S5-T10 | P1 | Branch protection proposal (CI must pass, one review) for `main`. A repo-admin action, so ask Ali. | — | T08 | — |
| S5-T11 | P2 | Image publishing (GHCR) and a versioned release tag for the demo build. | workflows | T08 | — |

## DB / API changes
None (configuration only).

## Testing requirements
- `docker compose --profile app up` on a clean machine → `/ready` OK, `GET /tickets` non-empty, frontend loads via `http://127.0.0.1:<port>`.
- CI green on a PR that touches nothing; red on an intentional ruff error (sanity check).

## Acceptance criteria / Definition of done
- [ ] One command starts the full stack from a clean clone (plus `.env`).
- [ ] SSE chat works through the reverse proxy (no buffering).
- [ ] PDF uploads survive container restarts.
- [ ] CI runs on every PR with no LLM calls and no secrets.
- [ ] The fake agent registry cannot activate unless `ENV=test`.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| Proxy buffers SSE, so chat looks frozen | Explicit proxy config plus an E2E check on streaming |
| Secrets leaking into images or logs | `.dockerignore`; env-only secrets; S6 log redaction |
| Docker-in-Docker for the sandbox | Out of P0. In STAGE_10 the worker runs on the host or uses a rootless Podman socket, with Ziad's review |
