# Stage 0: Fedora/Linux Environment, Reproducible DB, Baseline

**Priority:** P0 · **Owner:** Backend owner · **Blocks:** every other stage · **Needs decisions:** none

## Objective
Get a clean Linux checkout to the point where one command brings up Postgres, migrates and seeds it, and runs the backend, worker and frontend, and where a measured test baseline exists. The current tooling assumes Windows (`scripts/*.ps1`, `.venv\Scripts\python.exe`, `D:\...` paths).

## Expected outcome
- `scripts/dev_setup.sh`, `scripts/dev_up.sh`, `scripts/dev_down.sh`, `scripts/run_tests.sh` work on Fedora.
- A documented Linux path in `docs/SETUP_LINUX.md`.
- `docs/roadmap/BASELINE.md` records the actual pass/fail/skip counts on Linux, with failures triaged.

## Context you need (self-contained)
- Python deps live in `pyproject.toml`; `requirements.txt` is just `-e .[test]` + `defusedxml`. **Host Python is 3.15**, which is too new for some wheels (psycopg-binary, PyMuPDF). Use `uv` with **Python 3.12**.
- Postgres 17 runs from `docker-compose.yml` on `127.0.0.1:55432` (db, user and password are all `workplace`). Docker and Podman are both installed; Fedora's SELinux may need `:Z` on bind mounts. The compose file only uses a named volume, so this is fine for now.
- Migrations: `alembic upgrade head` (head = `0003`).
- Seeding: `python -m scripts.seed_database` (company, 3 project manifests, 3 scenarios). On a fresh machine all scenarios stay `draft`; see [STAGE_02](STAGE_02_SCENARIOS_AND_SEEDING.md).
- User: `python -m scripts.create_user --name Dev` prints a bearer token. Alternatively use `POST /auth/register`.
- API: `uvicorn main:app --host 127.0.0.1 --port 8000`. Worker: `python -m scripts.worker`.
- Frontend: `cd frontend && npm ci && npm run dev` (port 5173; `/api` is proxied to `:8000`).
- Settings come from `.env` via `core/config.py`. The keys are `DATABASE_URL`, `LLM_API_KEY`/`GROQ_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`, `GITHUB_TOKEN`, the `GITHUB_APP_*` keys, `QA_IMAGE`, `QA_ALLOWED_REPOSITORIES`, `SUBMISSION_STORAGE_DIR`, and so on. LiveKit vars are read with `os.getenv` in `main.py`/`voice/`.
- Tests: `pytest`. DB tests need `RUN_DATABASE_TESTS=1`; live LLM tests need `RUN_LLM_TESTS=1` and `LLM_API_KEY`.
- `AgentServices.read_file/tree` prefer `artifacts/imports/<project_id>/` and `artifacts/qa-build/snapshot/`. Without them they call the GitHub API, so set `GITHUB_TOKEN` to avoid the 60 req/h anonymous limit.

## Tasks

| ID | Pri | Task | Files | Depends | Parallel with |
|---|---|---|---|---|---|
| S0-T01 | P0 | Pin Python 3.12 with uv: add `.python-version` (3.12) and document `uv venv --python 3.12 && uv pip install -e '.[test,voice-api]' defusedxml`. Decide whether to commit `uv.lock` usage (one already exists in the repo) or keep pip. | `.python-version`, `docs/SETUP_LINUX.md` | — | S0-T02 |
| S0-T02 | P0 | Linux scripts mirroring the `.ps1` ones: `dev_setup.sh` (venv, deps, `.env` from example if missing, `npm ci`), `dev_up.sh` (compose up with healthcheck wait → `alembic upgrade head` → seed → API + worker + Vite, logs to `logs/`), `dev_down.sh`, `run_tests.sh` (ruff + pytest with DB flag). | `scripts/*.sh` | S0-T01 | S0-T03 |
| S0-T03 | P0 | `.env.example` review: make sure every setting in `core/config.py` and every `os.getenv` in `main.py`/`voice/` is listed with safe placeholders. Add `ALLOW_DEV_REGISTER` and `MAX_SUBMISSION_ATTEMPTS` placeholders for later stages. Do not put real secrets in it. | `.env.example` | — | S0-T02 |
| S0-T04 | P0 | Reproducible DB reset: `scripts/db_reset.sh` (drop volume or `alembic downgrade base` → `upgrade head` → seed). Verify `alembic upgrade head` from an empty DB and `alembic check` (no model drift). | `scripts/db_reset.sh` | S0-T02 | — |
| S0-T05 | P0 | **Baseline run.** `ruff check …` and `pytest -v` with and without `RUN_DATABASE_TESTS=1`. Record counts and failures in `docs/roadmap/BASELINE.md`. Expected known failures: `test_real_github_projects_and_scenarios_seeded` and `test_direct_text_and_pdf_submissions_and_security_controls`, because no scenario is `available`. | `docs/roadmap/BASELINE.md` | S0-T04 | — |
| S0-T06 | P0 | Frontend baseline: `npm ci && npm run build` (tsc + vite). Record warnings. | — | S0-T02 | S0-T05 |
| S0-T07 | P0 | Live smoke run with a real `LLM_API_KEY`: register a user → (temporarily) mark one scenario available in your local DB only → `POST /sessions` → `POST /sessions/{id}/onboard` → text submission → `POST /submissions/{id}/process`. Record timings and failures. This proves the core loop works on Linux before any change. | `docs/roadmap/BASELINE.md` | S0-T05 | — |
| S0-T08 | P1 | Make the Docker binary lookup portable: `sandbox/runner.py` and `scripts/validate_scenario.py` fall back to a Windows path. Add an env override `DOCKER_BIN` and support Podman (`podman` is CLI-compatible for these flags; verify `--pull=never` and `--user`). **Changes to sandbox need Ziad's review.** | `sandbox/runner.py`, `scripts/validate_scenario.py` | S0-T02 | — |
| S0-T09 | P1 | Graphify on Linux: `graphify update .`. If the tool isn't available, record that and skip it; this is not blocking. | `graphify-out/` | S0-T02 | any |

## DB / API changes
None.

## Testing requirements
- `scripts/run_tests.sh` exits non-zero on any ruff or pytest failure.
- A fresh clone in a new directory → `dev_setup.sh && dev_up.sh` works without manual steps, apart from filling in `.env` secrets.

## Acceptance criteria / Definition of done
- [ ] On a fresh clone, `dev_setup.sh` + `dev_up.sh` reaches healthy `/health` and `/ready` and the Vite page at `:5173` in under 10 minutes.
- [ ] `alembic upgrade head` on an empty DB succeeds, and `alembic check` reports no drift (or the drift is documented).
- [ ] `BASELINE.md` lists exact pass/skip/fail counts for unit, DB and frontend build, each failure with a cause.
- [ ] S0-T07 smoke run shows that a text submission reaches a persisted `TestRun`, `Review` and `Evaluation` on Linux, or the blocking failure is filed against a stage.
- [ ] No Windows-only path is required for the backend, worker, frontend or tests.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| Wheels missing on new Python | Pin 3.12 via uv; never use the system Python |
| SELinux denies container bind mounts (sandbox, later) | Use `:Z`/`:z` or Podman with `--security-opt label=disable` for the sandbox only; document it |
| Groq rate limits during smoke runs | Use small runs; set `LLM_MODEL` explicitly; note D-14 |
| GitHub API anonymous limit | Set `GITHUB_TOKEN` (read-only, public repos) or run `scripts/import_github_projects.py` into `artifacts/imports` (careful with B16: do **not** re-import at a new HEAD) |
