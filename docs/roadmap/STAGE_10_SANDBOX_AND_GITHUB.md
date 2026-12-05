# Stage 10: Secure Code Execution and Repository Submissions (GitHub App)

**Priority:** P1 (T01–T07 if D-01 = C), P2 (T08–T11) · **Owner:** Ziad (sandbox, GitHub App, QA runner plumbing) + backend owner (endpoints, orchestration, infra) · **Depends on:** S1, S2, S3; D-01 and D-09 decided · **Needs decisions:** **D-01** (blocking), **D-09**, D-04

## Objective
Give QA real **executed** evidence. Run the validated hidden test suite against the learner's actual code, inside the existing hardened container, while keeping text/PDF as the MVP path.

## Expected outcome (D-01 option C)
- A learner who set up their ticket repo (`/tickets/{id}/setup`) can click "Submit from my repository".
- The backend records a `REPOSITORY` submission at the repo's head SHA.
- If the scenario is executable, the sandbox runs the private suite.
- QA gets the runner report and may use `automated_execution`/`executed_test` evidence.
- Senior reviews the real diff, and grading uses `observed_suite_only`/executed results.

## Context you need (self-contained)
- **Sandbox** `sandbox/runner.py Runner(image, allowed_repositories).run(repository, sha, suite, evaluation_dir)`:
  - validates the repo against the `QA_ALLOWED_REPOSITORIES` env list, a 40-char SHA, the image as a sha256 digest and the suite name;
  - downloads `https://codeload.github.com/{repo}/tar.gz/{sha}` **without auth** (so **private learner repos will fail**);
  - safe-extracts the archive and runs `docker run --network=none --read-only --cap-drop=ALL --security-opt=no-new-privileges --pids-limit=128 --memory=512m --cpus=1 --user=65534:65534 --tmpfs=/tmp...`;
  - mounts the source read-only and, optionally, `/evaluation` (private suite);
  - parses `junit.xml` → `passed|failed|infrastructure_error` (`core/policies.execution_status`).
- **QA image:** `sandbox/Dockerfile` (python 3.12, pytest) + `sandbox/run_suite.py` (only `tinydb-*` suites; ignores submitted pytest config). Built by `scripts/build_qa_image.py`, which writes `artifacts/qa-image.json`.
- **Today's executed path:** only `submission_type == "GITHUB_PR"` in `core/orchestrator.py` `qa` node. It checks `scenario.validation["image"]` and the private artifact checksum, runs the runner, and **then** asks the QA agent to "explain the executed report". The runner result is not available to the QA agent through services. QA's `ReviewFrame.has_runner_report` exists but is never set (see `docs/QA_AGENT.md §9.2`).
- `AgentServices.diff()` / `snapshot()` only handle `GITHUB_PR` with the unauthenticated `GitHub` client.
- **GitHub App** (`services/github_app.py`): installation tokens (`_installation_headers`), `create_from_template`, `invite_collaborator`, `collaborator_state`. `learner_repositories(user_id, scenario_id, full_name, github_repository_id, status)`.
- The legacy PR flow (`POST /tasks/{id}/submissions` with `pr_number`, `/webhooks/github`, `services/submission_service.submit`) requires a `working_repository` on the session, which is fragile and not used by the UI.

## Options considered for executing *text/PDF* submissions (not recommended for the hackathon)
- **Extract code blocks from text/PDF and patch them into the snapshot.** Ambiguous file mapping, high false failure rate, and it confuses learners.
- **Zip "code bundle" upload of changed files.** Workable without GitHub; listed as P2 (S10-T11).

## Tasks

| ID | Pri | Task | Files | Depends | Parallel |
|---|---|---|---|---|---|
| S10-T01 | P1 | ADR for D-01 C plus the runner-report plumbing design (this doc → `docs/DECISIONS.md`). | docs | D-01 | — |
| S10-T02 | P1 | Linux/Podman build of the QA image and fail-to-pass validation of the hero scenario on the Fedora machine (private suite and reference from Ziad, kept outside the repo) → `validation.executable=true`. Includes S0-T08 portability. | `scripts/build_qa_image.py`, `scripts/validate_scenario.py`, `sandbox/runner.py` | S2-T01, S0-T08 | T03 |
| S10-T03 | P1 | **Runner for private learner repos.**<br>• Download the tarball via the GitHub API (`GET /repos/{full_name}/tarball/{sha}`) with an **installation token**.<br>• Validate the repo against `learner_repositories` (owned by the session's user, status `ready`) instead of only the env allowlist; keep the env list for template/upstream repos. | `sandbox/runner.py`, `services/github_app.py` | T01 | T02 |
| S10-T04 | P1 | `POST /tasks/{task_id}/submissions/repository {explanation?: str}`:<br>• resolve the session's learner repo;<br>• fetch the default-branch head SHA (installation token);<br>• reject if the SHA equals the template base (nothing pushed);<br>• create `Submission(submission_type="REPOSITORY", repository, head_sha, base_sha=template_sha, text_content=explanation)` with the S1-T04 guards;<br>• enqueue the event. | `services/submission_service.py`, `main.py`/`api/workspace.py` | T03, S3 | — |
| S10-T05 | P1 | **Runner report → QA context.**<br>• New table `execution_reports(submission_id unique, status, result JSONB, created_at)` (migration).<br>• `qa` node: for `REPOSITORY` + executable scenario, run the runner first and persist the report, then call the QA agent.<br>• `AgentServices.reports()` includes `execution` (QA/Senior/PM).<br>• QA `build_frame` sets `has_runner_report`.<br>• For non-executable scenarios, review without execution (static).<br>Remove the old "explain the report" special path or route `GITHUB_PR` through the same code. **Ziad (QA) + Ali/Ziad (orchestrator).** | `core/orchestrator.py`, `services/agent_services.py`, `agents/qa/entrypoint.py` (Ziad), `database/` | T03, T04 | — |
| S10-T06 | P1 | Senior diff for `REPOSITORY`: `diff()` uses the GitHub App installation token to compare `base_sha...head_sha`; `snapshot()` returns `(learner repo, head_sha)` so `read_file` sees the learner's code. Citations: `kind="diff"`. | `services/agent_services.py`, `services/github_app.py` | T04 | T05 |
| S10-T07 | P1 | Grading and gate for `REPOSITORY`: `completion_allowed` with SHAs (re-check the live head SHA in `transition`, as the PR path does); `assess()` handles executed results plus Senior rubric (S8-T03). | `core/orchestrator.py`, `services/evaluation_service.py` | T05 | — |
| S10-T08 | P1 | **Real GitHub App setup (D-09).** Create the App (user authorization on; callback `<FRONTEND_URL>/api/auth/github/callback`; permissions Administration write, Contents read/write, Metadata read), install it on the learner org, create the template repos (S2-T06), set the `GITHUB_APP_*` env. Run a live sign-in → setup → push → submit flow. Record the Free-plan limits found. | GitHub (admin), `.env` | D-09 | T02 |
| S10-T09 | P2 | Isolation review: run the worker with rootless Podman or a dedicated Docker host; default seccomp; cleanup of `workplace-private-results` temp dirs; concurrency limit (1–2 runs); disk quota. Threat model note in `docs/SECURITY.md`. | `sandbox/`, docs | T05 | — |
| S10-T10 | P2 | Push webhook (`push` event on learner repos) → optional auto-submit or "new commits since last submission" hint; deprecate the legacy `pr_number` endpoint. | `main.py` | T04 | — |
| S10-T11 | P2 | Code-bundle (zip) submissions for learners without GitHub: safe extraction (reuse `extract_snapshot` rules), overlay onto the pinned snapshot, run the suite. | `services/submission_service.py`, `sandbox/` | T05 | — |

## DB / API changes
- `submissions.submission_type` gains `REPOSITORY` (string column, no enum change).
- New table `execution_reports` (or the TestRun split; Ziad decides).
- New endpoint `POST /tasks/{id}/submissions/repository`.
- `reports()` payload gains `execution`.

## Testing requirements
- Unit: runner arguments (no network flag present, read-only mounts), allowlist via `learner_repositories`, tarball auth header; `REPOSITORY` submission guards.
- DB + fake agents: the REPOSITORY flow with a stubbed runner (passed / failed / infrastructure_error → `blocked`).
- Integration (manual, needs Docker plus the private suite): the hero scenario's bad and good learner repos give `failed`/`passed` executed results.
- Security: a malicious repo (symlinks, huge archive, network attempt, fork bomb) is contained (existing `tests/test_security.py` covers the archive rules; add a runtime case manually).

## Acceptance criteria / Definition of done
- [ ] For an executable scenario, a pushed fix yields `executed_test` evidence and a gate based on real test results.
- [ ] Private learner repos are fetched with short-lived tokens; no long-lived token is stored.
- [ ] Text/PDF flow unchanged; all S1/S3 tests still pass.
- [ ] Isolation flags verified on the Linux host.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| GitHub App/org setup delays | The stage is P1 and off the P0 path; the demo uses text/PDF |
| Runner flakiness or Docker availability at the venue | Pre-run on the demo machine; `infrastructure_error` → `blocked` (handled) with a retry button (S6-T03) |
| Hidden suite leakage | The suite stays outside the repo, mounted read-only; results show counts, not test source |
| Time sink | Cut at T05 if needed: executed QA for the hero scenario only |
