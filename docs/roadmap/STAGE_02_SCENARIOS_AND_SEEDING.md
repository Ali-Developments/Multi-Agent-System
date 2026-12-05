# Stage 2: Scenario Validation, Seeding and Availability

**Priority:** P0 (T01–T04), P1 (T05–T08) · **Owner:** Backend owner (seeding and status logic) + Ziad (validation semantics) + Mohamed (scenario content) · **Depends on:** S0 · **Needs decisions:** **D-04** (blocking), D-09 (for T06)

## Objective
A fresh environment must show available tickets, and executed-test validation must not be confused with reviewability.

## Expected outcome
`seed_database` on a clean DB yields at least 3 tickets in `GET /tickets`. Each scenario reports whether it is *reviewable* (direct text/PDF review) and whether it is *executable* (sandbox suite validated).

## Context you need (self-contained)
- Scenario files: `data/scenarios/{setdefault,divide,multiply}.json`. All are TinyDB at `811910ccf6eeb84a76bf5fdd8ce36800737edf22`, with fields such as `scenario_id`, `project_id`, `base_commit_sha`, `ticket_key`, `client_requirements[]`, `acceptance_criteria[]`, `suite`, `difficulty_rank`, and an optional `template_repository`.
- `scripts/seed_database.py seed_scenarios()` sets `status="available"` **only** if `artifacts/scenario-<id>.json` exists. Otherwise it sets `draft`. `api/tickets.py` lists only `available`, and `POST /sessions` returns 409 for non-available scenarios.
- `scripts/validate_scenario.py`:
  - needs private tests plus a reference solution **outside** the repo, and `artifacts/qa-image.json` (built by `scripts/build_qa_image.py`);
  - runs fail-to-pass in Docker;
  - writes a `PrivateArtifact(kind="evaluation_suite")` row and the artifact JSON.
- Only the `GITHUB_PR` path in `core/orchestrator.py` reads `scenario.validation` and `PrivateArtifact`. **Direct text/PDF review never uses them.**
- Projects `miguelgrinberg/microblog` and `fastapi/full-stack-fastapi-template` are imported (manifests in `data/manifests/`) but have no scenarios.
- B16: `scripts/import_github_projects.py` imports the repo's *current default-branch HEAD*. Re-running it produces a new SHA and project_id that no scenario matches.

## Tasks

| ID | Pri | Task | Files | Depends | Parallel |
|---|---|---|---|---|---|
| S2-T01 | P0 | **Implement D-04 option B.** Seeder: `available` when the scenario JSON passes a schema check (pydantic model `ScenarioFile`) **and** its project/SHA matches. `validation` gets `{"executable": bool, ...}`; `executable=true` only when an artifact JSON exists. Keep backward compatibility: existing `validation` contents are preserved. | `scripts/seed_database.py`, new `services/scenario_schema.py` | D-04 | T03 |
| S2-T02 | P0 | Gate the sandbox path on `scenario.validation.get("executable")` (it currently checks `validation.get("image")`). Return a clear `infrastructure_error`/`not_executable` instead of a KeyError. **Ziad review.** | `core/orchestrator.py` (legacy PR branch), later STAGE_10 | T01 | — |
| S2-T03 | P0 | `scripts/seed_database.py --check`: print a table of scenario → reviewable/executable/template_repository/status. Fail non-zero if any scenario file is invalid. Use it in CI (S5). | `scripts/seed_database.py` | — | T01 |
| S2-T04 | P0 | Fix the DB tests that assume validation artifacts exist (`test_real_github_projects_and_scenarios_seeded`, `test_direct_text_and_pdf_submissions_and_security_controls`) so they pass on a fresh DB under the new semantics. | `tests/test_database_integration.py` | T01 | — |
| S2-T05 | P1 | Guard B16: `import_github_projects.py` gets `--pin <sha>` and refuses to `--persist` a SHA that differs from the existing manifest unless `--force-new-snapshot` is given. Document the rule in `docs/DATA_STRATEGY.md`. Add `scripts/fetch_snapshots.py` to populate `artifacts/imports/<project_id>/{tree,documents}.json` **at the pinned SHA**, so agents don't depend on GitHub at demo time. | `scripts/import_github_projects.py`, new `scripts/fetch_snapshots.py` | — | any |
| S2-T06 | P1 | Template repositories for D-01 (C) / STAGE_10: for each TinyDB scenario, create a template repo in the learner org at the base SHA (bug present, hidden tests absent). Set `template_repository` in the scenario JSON. **Needs the real GitHub App/org (D-09).** | `data/scenarios/*.json` | D-01, D-09 | — |
| S2-T07 | P1 | **Demo scenario hardening.** Choose one hero scenario (recommend `setdefault`, already proven live twice). Write a known-bad and a known-good learner submission (text and PDF) under `tests/fixtures/demo/`. They are used by S11, and should **not** contain the hidden suite. | `tests/fixtures/demo/` | — | any |
| S2-T08 | P2 | Author 1–2 scenarios for Microblog or the FastAPI template (Mohamed for content, Ziad for validation). Each needs requirements, acceptance criteria, a suite id and a validated private suite if it is to be executable. | `data/scenarios/` | T01 | any |
| S2-T09 | P2 | Make the private validation assets reproducible for the team: a documented, access-controlled location (not git), plus `scripts/validate_all.sh`. | docs | — | — |

## DB / API changes
- No schema change: `scenarios.validation` is JSONB.
- `GET /tickets` items may add `"executable": bool` (additive). Document it in S3-T06.

## Testing requirements
- Unit: `ScenarioFile` validation (missing criteria, mismatched SHA, bad suite id).
- DB: fresh DB + seed → 3 available scenarios, `executable=false`. With a fake artifact JSON present → `executable=true`.
- CI: `seed_database --check` passes on every PR.

## Acceptance criteria / Definition of done
- [ ] Fresh clone + `dev_up.sh` → `GET /tickets` returns 3 tickets.
- [ ] No code path treats `available` as "hidden suite validated". The sandbox requires `executable`.
- [ ] D-04 is recorded as an ADR in `docs/DECISIONS.md` and Ziad has approved it.
- [ ] Demo fixtures for the hero scenario exist and S11 references them.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| The team rejects D-04 B | Fall back to option C: `SEED_ALLOW_UNVALIDATED=1`, honoured only when `ENV=dev` |
| Scenario content quality (vague acceptance criteria) causes erratic QA | Hero scenario only for the demo; the criteria are already precise for `setdefault` |
| Leaking hidden tests through fixtures | Fixtures contain only learner-style submissions; the hidden suite lives outside the repo |
