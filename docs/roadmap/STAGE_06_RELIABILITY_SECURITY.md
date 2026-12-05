# Stage 6: Consistency, Retries, Failure Recovery, Security and Observability

**Priority:** P0 (T03, T05, T06), P1 (rest) · **Owner:** Backend owner. Changes to `services/agent_runtime.py`/`llm_factory.py` need Ali/Ziad review · **Depends on:** S1, S3 · **Needs decisions:** D-09, D-14

## Objective
Make failures visible and recoverable, protect the demo from LLM and provider hiccups, and remove the obvious security weak spots without overengineering.

## Context you need (self-contained)
- **Durable events** (`agent_events`):
  - `event_key` is unique; `kind` ∈ {`chat`, `onboarding`, `submission`}; `status` ∈ {`pending`, `running`, `done`, `failed`}; plus `attempts`, `lease_until`, `error` (≤100 chars) and `result`.
  - `services/event_service.py execute_event(key, op)` takes `pg_try_advisory_xact_lock(hash(key))`, marks the event running with a 15-min lease, runs `op` with a 600 s timeout, then calls `finish_job`.
  - `finish_job`: on error → `pending` while `attempts < 3`, else `failed`.
  - `claim_job()` (worker) picks `pending` events, or `running` ones with an expired lease, using `SKIP LOCKED`.
- **Chat idempotency:** `AgentService.prepare()`. A request that failed earlier returns 400 "Request already attempted; use a new request ID", so the UI must generate a new `request_id` to retry.
- **Graph resumability:** `submission_graph` nodes skip work whose rows exist (`TestRun`, `Review`, `Evaluation`), so retries re-run only the missing steps.
- **Error handlers:** `main.py:80-92` map `PermissionError` → 403, `ValueError` → 400 and `WorkflowBusy` → 409, echoing `str(exc)` (B11).
- **Auth:** bearer token, stored as SHA-256 in `users.token_hash`, one token per user. GitHub sign-in rotates it. `/auth/register` is open (B12).
- **LLM:** `services/llm_factory.py build_llm()` (`ChatOpenAI`-compatible against Groq). `agent_runtime` logs the exception type and frame names and never logs the exception message, because provider errors can contain secrets.
- **Logging:** only the `logging` defaults. No request or correlation IDs in logs, even though every `AgentRequest` has `request_id` and `correlation_id`.

## Tasks

| ID | Pri | Task | Files | Depends | Parallel |
|---|---|---|---|---|---|
| S6-T01 | P1 | Structured JSON logging with `request_id`, `session_id`, `event_key`, `role`, `correlation_id` (contextvars set in middleware, `execute_event` and `workflow_agent`). Redact `Authorization`, tokens and keys. | new `core/logging.py`, `main.py`, `services/event_service.py` | — | T02 |
| S6-T02 | P1 | LLM call telemetry: per agent call, record role, event_type, model, latency, tool turns, tokens (if returned), outcome (success, schema_repair, error code). Log it, and optionally store an `agent_runs` row (P2). Gives the demo numbers and cost awareness. **Ali/Ziad review** (touches `agent_runtime`). | `services/agent_runtime.py`, `services/llm_factory.py` | T01 | T01 |
| S6-T03 | P0 | **Fix B9, failure recovery UX.**<br>• `POST /sessions/{id}/events/{event_id}/retry` (owner only): resets a `failed` event to `pending` and `attempts=0`, then schedules a background run.<br>• Surface failed events in the workspace (`latest_review.error`, the onboarding `error`) with `retryable` true or false.<br>• Widen `Event.error` to include `role:event:code` (see S1-T07).<br>• **Retry backoff** (found in the S0 baseline): `finish_job` re-queues immediately, so the worker burns all 3 attempts within seconds. Add `next_attempt_at` (migration) with exponential backoff (e.g. 10 s, 60 s, 5 min) and have `claim_job` respect it. | `main.py`/`api/workspace.py`, `services/event_service.py` | S3-T03 | T05 |
| S6-T04 | P1 | Stuck work: a worker heartbeat log line every N loops; `/ready` reports worker liveness (last-claim timestamp row or advisory check) and counts of pending, running and failed events. Document that the lease (15 min) exceeds the operation timeout (10 min). | `scripts/worker.py`, `main.py` | T01 | — |
| S6-T05 | P0 | **Fix B11.** Error responses become `{code, detail}`. Known domain errors raise typed exceptions (`DomainError(code, http_status, safe_message)`). Generic `ValueError`/`PermissionError` return a generic message, with the full detail logged server-side. Keep the existing status codes. | `core/errors.py`, `main.py`, services | — | T03 |
| S6-T06 | P0 | **Fix B12 / D-09.** `ALLOW_DEV_REGISTER` gates `/auth/register` (403 when false). `PATCH /users/me` must not change `github_login` once `github_id` is set (the verified identity wins). | `main.py` | S5-T04 | — |
| S6-T07 | P1 | Abuse and cost guard: a simple per-user rate limit on `/agents/*` (e.g. 20/min) and on submissions (e.g. 10/hour), implemented in-process (a token bucket keyed by user_id) or with a Postgres counter. Return 429 with `retry_after`. | `main.py` or `core/ratelimit.py` | — | any |
| S6-T08 | P1 | **D-14 provider resilience.** In `llm_factory`: bounded retry with jitter on 429/5xx (max 2), plus an optional `LLM_FALLBACK_MODEL` used after retries are exhausted. Per-call timeout (60 s). **Ali/Ziad review.** | `services/llm_factory.py` | — | any |
| S6-T09 | P1 | Security regression tests: cross-user access on every new endpoint (workspace, timeline, retry, status); PDF upload (already covered); prompt-injection text submission → QA cannot pass (exists for QA validation; add an orchestration-level case using fakes); oversize inputs. | `tests/test_security.py`, `tests/test_workspace_security.py` | S3 | — |
| S6-T10 | P2 | Schema cleanup (B14):<br>• drop the duplicate `submissions.requirement_version` after migrating reads to `requirements_version`;<br>• normalize task statuses to lower case and remove the upper-case variants from the CHECK.<br>New migration `0005`; coordinate with all owners. | `database/` | — | — |
| S6-T11 | P2 | Token management: multiple tokens per user (sessions table for auth) and an expiry, so a second sign-in doesn't log out other devices. | `database/`, `api/auth.py` | — | — |
| S6-T12 | P2 | Retention: delete stored PDFs for abandoned sessions after N days; size cap per user. | `services/submission_service.py`, script | — | — |

## Consistency notes (verify; no change unless a bug is found)
- `transition` locks the `Task` and `Submission` rows (`FOR UPDATE`) and checks `latest_submission_id`, so a stale attempt cannot complete a task. Covered by S1-T05 case 5.
- `create_*_submission` locks the task (`_resolve_owned_task_context` uses `with_for_update`), and `uq_submissions_task_attempt` prevents duplicate attempt numbers.
- `AgentService.prepare` locks the session row to serialize chat claims. Under load this serializes all chats in a session, which is acceptable for a single learner.

## DB / API changes
- New: `POST /sessions/{id}/events/{event_id}/retry`. Error body `{code, detail}` (additive `code`).
- P2: migration `0005` cleanup; auth sessions table.

## Testing requirements
- Unit: error mapping; rate limiter; LLM retry policy with a mocked transport.
- DB: retry endpoint (failed → pending → done with the fake registry); cross-user 403/404 on all new endpoints.
- Chaos (manual, before the demo): kill the worker mid-review → the review resumes after restart. Break `LLM_API_KEY` → the UI shows a retryable error, not a spinner.

## Acceptance criteria / Definition of done
- [ ] No unhandled 500 leaks internal exception text.
- [ ] A failed onboarding or review is visible in the UI and recoverable with one click.
- [ ] Logs for a submission can be filtered by `event_key` across API and worker.
- [ ] Open registration can be switched off by configuration.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| Retry repeats LLM work and cost | Graph resumability skips completed nodes; the retry endpoint applies only to `failed` events |
| Fallback model behaves differently (schema failures) | Run the fallback model through `scripts/verify_agents.py` before enabling it |
