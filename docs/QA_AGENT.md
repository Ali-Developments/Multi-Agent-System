# QA Engineer Agent (`agents/qa/`)

Owner: Ziad. Public contract unchanged: `run(request, services)` and `stream(request, services)` in `agents/qa/entrypoint.py`.

## 1. Baseline assessment (before this change)
- `entrypoint.py` only delegated to the shared tool loop with a one-paragraph prompt.
- Nothing mapped findings to the approved acceptance criteria; a model could omit a failed criterion.
- `core/orchestrator.py` (`qa` node, `elif verdict == "passed" and not findings: qa_status = "passed"`) accepts a pass with **zero findings**. Shared file; see section 9.
- The orchestrator already strips `automated_execution` / `executed_test` for direct submissions, but the agent itself did not, and `met` backed by `user_reported` was accepted.
- Stale attempt, requirement-version mismatch and partial PDF extraction were checked only later by `completion_allowed`, not in the QA report.

## 2. Architecture
```
Authorized context (services.context + submission_content)
  -> ReviewFrame (server-owned facts: criteria, attempt, versions, extraction, signals)
  -> prompt + per-review brief -> shared bounded tool loop (LLM, <=5 turns)
  -> validate_qa_output (deterministic, fail-closed) -> QAOutput -> orchestrator persists TestRun
```
LLM: requirement interpretation, code tracing, edge cases, defects, coverage assessment.
Deterministic (`agents/qa/validation.py`): schema-valid findings, one finding per approved criterion, evidence-type rules, verdict rules, attempt/version/extraction gates, honest basis disclosure. Validation only ever lowers confidence.

## 3. Validation rules
| Rule | Effect |
|---|---|
| Approved criterion without finding | added as `unverified` / `not_verified` |
| Findings are matched to criteria (token similarity), criterion text canonicalized, order kept | unmatched findings become `Additional observation: ...` |
| `automated_execution` / `executed_test` without runner report | `static_code_review` / `static_analysis` |
| `met` with `user_reported`, `insufficient_evidence`, `not_verified` | `unverified` |
| `met` with only `llm_assessment` | `partial` |
| No submission, `insufficient_extraction`, stale attempt, requirement version mismatch | verdict `insufficient_evidence`, no `met` |
| `partial_extraction` | cannot be `passed` (`changes_requested`) |
| Any `not_met` with `passed` | `failed` |
| Any non-met mandatory with `passed`; empty findings; no criteria; no cited submission evidence | not `passed` |
| Submission instruction-like text | flagged in explanation, treated as data |
| No runner report | explanation and reply state the code was not executed |

Consultation (`user_message`) is never validated into a verdict and cannot alter official results.

## 4. Evidence policy
document_evidence (stated in submission), static_analysis (traced visible code), llm_assessment (weak, cannot support `met`), user_reported (claims, cannot support `met`), executed_test (only with an authorized runner report), insufficient_evidence / not_verified (status `unverified`). `interpret_runner_report` classifies infrastructure errors separately from learner failures using `core.policies.execution_status`.

## 5. Tool and permission inventory
Permitted for `qa` (`core/permissions.py`): context, history, reports, tree, read_file, diff, submission_content. LLM-callable (`services/agent_runtime.tools_for`): `repository_tree`, `read_file`, `submission_content`. Context, history and reports are fetched by the runtime; the entrypoint also calls `context` and `submission_content`. No shell, Python, file-system, database, private-artifact or GitHub-write capability. No permission changes were made.

## 6. Report specification
`QAOutput` is unchanged (reply, evidence, explanation, verdict, evaluation_methods, findings[criterion, status, evaluation_method, evidence_type, detail]). `evaluation_methods` is recomputed from findings. Identifiers (attempt, requirement version) are stamped by the orchestrator, not the model.

## 7. Example reports
Valid: three criteria all `met` / `static_analysis`, each citing a code line; verdict `passed`; explanation states no execution occurred.
Invalid (and what validation does): verdict `passed`, `findings: []` -> three `unverified` findings, verdict `insufficient_evidence`. Verdict `passed` with "all tests passed" claimed by the developer as `met` -> `unverified`, no pass.

## 8. Test strategy
`tests/test_qa_validation.py`: deterministic unit tests plus entrypoint wiring with the agent loop stubbed (no LLM, no DB). Live LLM review remains covered by `scripts/verify_agents.py`. Not covered by automation: live prompt-injection resistance of the model, voice output, and a real runner report, because direct submissions have no runner.

## 9. Required shared-system changes (not made; for the architecture leads)
1. `core/orchestrator.py` `qa` node: delete the `elif verdict == "passed" and not findings` branch (fail closed). QA now never returns that combination, but the gate should not depend on it.
2. Direct execution of submissions needs an agreed artifact format, an isolation model (no network, resource limits, no secrets, not a bare container), and a runner report passed into QA context; `ReviewFrame.has_runner_report` is ready for it.
3. Optional contract extension: per-finding `evidence_refs` and `severity` on `QAFinding`.
4. `services/evaluation_service.assess` infers testing coverage with substring checks (`"test" in ...`); consider using `evaluation_method == "test_plan_review"` only.

## 10. QA to Senior
The Senior Agent reads the persisted `TestRun` via `services.reports()`. Findings now always cover every approved criterion in order and carry honest evidence types, so Senior can rely on them. QA does not call Senior or PM and does not assign skill scores.

## 11. Security
Submission and repository text are untrusted data; per-review criteria and facts come only from authorized services; model citations are filtered to server-collected evidence by the shared runtime; failure to build the review frame returns an error, never a verdict; cross-session access is enforced by `AgentServices`.
