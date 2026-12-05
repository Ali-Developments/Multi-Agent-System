# Stage 0 Baseline (Fedora)

**Date:** 2026-12-05 · **Commit:** `main` @ `5fe5c27` plus Stage 0 changes (uncommitted) · **Machine:** Fedora, Python 3.12.15 (uv), Node 22.23.1, Docker, PostgreSQL 17 container.

## Results

| Check | Result |
|---|---|
| `uv venv --python 3.12` + `uv pip install -e '.[test,voice-api]'` | ✅ installs cleanly |
| `alembic upgrade head` on an empty DB | ✅ head = `0003` |
| `alembic check` (model vs migration drift) | ✅ "No new upgrade operations detected" |
| `scripts.seed_database` | ✅ 1 company, 3 projects, 3 scenarios, **all `draft`** (B7, expected) |
| ruff (ruff 0.17.6, before the config pin) | ❌ 119 findings, see "Ruff" below |
| ruff (after pinning `select = ["E4","E7","E9","F"]`) | ✅ All checks passed |
| pytest without DB | ✅ **76 passed, 23 skipped** |
| pytest with `RUN_DATABASE_TESTS=1` | ⚠️ **94 passed, 3 skipped, 2 failed** |
| `npm ci && npm run build` (tsc + vite) | ✅ built in 5 s, 0 vulnerabilities, no warnings |
| `scripts/dev_up.sh` → `/health`, `/ready`, Vite `:5173`, Vite proxy `/api/health` | ✅ all 200 |
| `scripts/dev_down.sh` | ✅ ports freed, no stray processes |
| Live agent smoke run (S0-T07) | ✅ full loop with real agents (KodeKloud gateway, `gpt-6-luna`); see "Live run" below |

The 3 skipped tests with DB on are the live-LLM Client tests (`RUN_LLM_TESTS=1` + `LLM_API_KEY`).

## The 2 DB test failures (expected, B7)
- `tests/test_database_integration.py::test_real_github_projects_and_scenarios_seeded`: asserts ≥3 `available` scenarios; there are 0.
- `tests/test_database_integration.py::test_direct_text_and_pdf_submissions_and_security_controls`: picks an `available` scenario and gets `None`.

Both come from scenario availability requiring gitignored validation artifacts. Confirmed by re-running after marking TINY-3 `available` in the local DB: **95 passed, 3 skipped, 1 failed**. Only the "≥3 available" assertion still fails, and the full text/PDF submission and security test passes on Linux. Fixed by Stage 2 (S2-T01, S2-T04) after decision D-04.

## Ruff
ruff ≥0.17 widened its **default** rule set. With no `select` in `pyproject.toml`, ruff 0.17.6 reported 119 findings: 52 `I001` import order, 40 `B008` (FastAPI `Depends(...)` defaults; false positives for FastAPI), 5 `BLE001`, 5 `UP017`, and others. With ruff's classic defaults (`E4, E7, E9, F`) the tree is clean, which matches what the team saw on older ruff.

**Change made:** `[tool.ruff.lint] select = ["E4","E7","E9","F"]` in `pyproject.toml`, so every machine lints the same way. Widening the rule set (e.g. adding `I`, `B` with FastAPI exemptions) is a separate, team-agreed cleanup.

## Smoke run without an LLM key (API flow up to the first agent call)
1. `POST /auth/register` → token ✅
2. `GET /tickets` → `[]` (all scenarios `draft`, B7)
3. Local-DB-only workaround: TINY-3 set to `available` → `GET /tickets` lists it ✅
4. `POST /sessions {scenario_id}` → `onboarding_pending` ✅
5. The worker claims the onboarding event → the Client agent fails in `build_llm` (no key) → **all 3 attempts used within a few seconds, event `failed`, `error="workflow_execution_failed"`**
6. `POST /sessions/{id}/onboard` → **HTTP 500, plain-text "Internal Server Error"**

New findings from this run, to be handled in Stage 6:
- **No backoff between worker retries.** `finish_job` puts a failed event straight back to `pending`, and the worker re-claims it at the next 2 s poll, so a transient provider error (e.g. a 429) burns all 3 attempts in seconds. → S6-T03 (add `next_attempt_at` / exponential backoff) and S6-T08.
- **Inline onboard on a failed event returns a bare 500.** The `RuntimeError` from the agent isn't mapped. → S6-T05.
- **The cause isn't recorded.** `Event.error` is a generic `workflow_execution_failed`; the real cause ("no LLM key", "rate limited") is only in the logs. → S1-T07, S6-T03.
- **Startup doesn't check configuration.** The API starts happily with no LLM key. → S5-T04 (fail fast when `ENV` is demo/prod).

## Live run with real agents (S0-T07)

**Provider:** OpenAI-compatible gateway `LLM_BASE_URL=https://api.ai.kodekloud.com/v1`, `LLM_MODEL=gpt-6-luna` (64 models listed by `/v1/models`). A probe confirmed the call styles the agents rely on: plain chat, `response_format=json_object`, tool calling, and JSON with `tool_choice="none"`, each about 3 s. `services/llm_factory.py` sends `reasoning_effort` only for `gpt-oss` models, so no code change was needed.

**Flow:** fresh DB (`db_reset.sh`), TINY-3 marked available locally, `dev_up.sh --no-frontend`, all work run by the **worker** (event-driven, no inline `/onboard` or `/process` calls).

| Step | Time | Outcome |
|---|---|---|
| Onboarding (Client → PM) | 13 s | Task "Add a non-destructive default update operation" created; the PM reply is a clear task summary |
| Attempt 1: buggy `if not doc.get(field)` + claim "all tests passed" | 53 s | QA `failed`: AC2 `not_met` (static_analysis), AC1/AC3 met. Senior `changes_requested`: presence check, missing falsy tests, **flags the claimed test run as unverified**. Task `changes_requested`, aggregate 61.0 |
| Attempt 2: correct logic, tests without imports | 59 s | QA `passed` (3/3 met). Senior `changes_requested`: missing imports in the test snippet, and asks to "run the tests". Aggregate 80.0 |
| Attempt 3: + imports, tests declared as a test plan | 56 s | QA `passed`. Senior `changes_requested`: add type annotations like neighbouring ops (**true**: TinyDB's `operations.py` is annotated at the pinned SHA), and test initializing absent fields with falsy defaults. Aggregate 80.0 |
| Attempt 4: annotations + falsy-default tests | 75 s | QA `passed`, Senior **approved**, task **`completed`**, aggregate **94.2**, gate passed, 6 skill rows |

The attempt 1 and attempt 4 texts are saved as demo fixtures: `tests/fixtures/demo/setdefault_attempt_bad.txt` and `setdefault_attempt_good.txt` (S2-T07).

**Findings from the live run:**
- **L1. The Senior raises one new issue per round (demo risk).** Its feedback is repo-grounded and fair, but it never lists all blocking issues at once, and in attempts 2–3 it called the implementation correct while still requesting changes. Once S1-T04's attempt limit exists, a learner could run out of attempts. It also asks the learner to "run the tests", which a text/PDF submission can never prove. **Owner: Ali (`agents/senior/prompts.py`).** Suggested fix: list all blocking findings in one review; separate blocking from non-blocking ("nit") findings and approve when only nits remain; never require execution evidence for direct submissions. → S8-T08 / S8-T10.
- **L2. Nothing reaches the learner's message history.** `GET /sessions/{id}/messages` returned 0 messages after onboarding and 4 reviews. The kickoff (B3) and every PM decision (B2) are confirmed lost. → S1-T02, S1-T03.
- **L3. Grading constants confirmed (B10).** `code_quality` was exactly 55 and `problem_solving` exactly 50 on every `changes_requested`, then 90 and 88 on approval, regardless of the review content. → S8-T02/T03.
- **L4. Review latency is about 55–75 s** per submission (QA + Senior + PM) with this model. Plan the demo narration and pipeline UI around it (S9-T01/T02, DEMO_READINESS).
- **L5. Model choice is open.** Only `gpt-6-luna` was tried. Compare 2–3 candidates on the fixtures for verdict stability and latency before the demo (S8-T10, D-14).

## Other Stage 0 findings
- `defusedxml` (imported by `sandbox/runner.py`) was only in `requirements.txt`, not in `pyproject.toml`, so `pip install .` (as the Docker images in S5 will do) would miss it. **Fixed:** added to `pyproject.toml` dependencies.
- `uv.lock` is stale: it has no `defusedxml`. The scripts use `uv pip install` from `pyproject.toml`, not `uv sync`. Regenerating the lock (`uv lock`) is a team choice.
- PyMuPDF warns that `import fitz` is deprecated in favour of `import pymupdf` (`services/submission_service.py`). Harmless for now.
- pytest warns `cannot collect test class 'TestRun'` (the model name starts with `Test`). Cosmetic.

## Not done in Stage 0
- **S0-T03 (`.env.example` review):** blocked. This session's permissions deny reading `.env*` files. Do it by hand: make sure every key in `core/config.py` plus `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, `LIVEKIT_URL`, `VOICE_*` and `TTS_PYTHON_EXE` is listed with placeholders.
- **S0-T08 (portable Docker path in the sandbox)** and **S0-T09 (Graphify)** are P1 and were not attempted.
