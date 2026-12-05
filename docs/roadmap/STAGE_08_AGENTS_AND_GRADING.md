# Stage 8: Four-Agent Integration, Contracts and Grading Reliability

**Priority:** P0 (T01, T05), P1 (T02–T04, T06–T10) · **Owner:** Backend owner (integration harness, orchestrator hand-off data), each agent owner for their internals, Ziad for evaluation · **Depends on:** S1 · **Needs decisions:** D-10 (T02–T03), D-13

## Objective
Make sure all four agents work together as a team under explicit, tested contracts, and that scores shown to learners and judges can be explained.

## Context you need (self-contained)
- Entrypoints: `agents/{client,pm,senior,qa}/entrypoint.py`, each with `async run(request, services) -> AgentResult` and `stream(request, services) -> AsyncIterator[AgentStreamEvent]`.
  - **Client** uses its own pipeline (`agents/client/pipeline.py`: 1 JSON LLM call + ≤1 repair).
  - **QA** wraps the shared loop and post-validates (`agents/qa/validation.py`).
  - **PM and Senior** are the shared loop (`services/agent_runtime.py stream_agent`) with short prompts (`agents/pm/prompts.py` 5 lines, `agents/senior/prompts.py` 12 lines).
- Output schemas are in `core/contracts.py`: `ClientOutput{requirement_ids, clarification}`, `PMOutput{task_title, priority}`, `SeniorOutput{verdict: mentoring|approved|changes_requested, findings: list[str]}`, `QAOutput{explanation, verdict, evaluation_methods, findings: list[QAFinding]}`. All of them extend `RoleOutput{reply, evidence}`. `extra="forbid"`, so a new field must be added to the schema first.
- What each agent sees in workflows (`stream_agent`):
  - `authorized_context` = `services.context()` (company, scenario public context, project, requirements, tasks);
  - for senior/qa/pm: `+ reports` (QA and Review for the submission);
  - during `submission_review`: `+ submission` (content);
  - Senior: `+ diff` (PR only);
  - `history` (same role and conversation), `event_type`, `user_message`.
- The **PM is not told the gate outcome explicitly** during the post-review call. It must infer it from `reports` and the task status in the context. The context does include `tasks[].status`, which `transition` already updated before the PM call, but the prompt doesn't point at it.
- Grading: `services/evaluation_service.py assess(test_run, review, submission)`. The weights are functional 35, code_quality 20, testing 15, problem_solving 15, communication 10, workflow 5.
  - Functional = met + 0.5×partial over QA findings.
  - code_quality = 90/55 and problem_solving = 88/50 by Senior verdict.
  - Testing = findings with `test_plan_review`/`automated_execution` **or** containing "test" (substring).
  - communication = content length thresholds.
  - workflow = 90 if requirements_version ≥ 1 (always).
- `SkillProfile(user_id, skill)` is unique; `transition` overwrites `evidence` each time (B17).
- Live verification script: `scripts/verify_agents.py` (calls the real LLM).

## Tasks

| ID | Pri | Task | Files | Depends | Parallel |
|---|---|---|---|---|---|
| S8-T01 | P0 | **Agent conformance suite.** For each role × {`user_message`, `session_created` (client, pm), `submission_review` (qa, senior, pm)}, run the real entrypoint with the LLM replaced by a scripted fake chat model (monkeypatch `services.llm_factory.build_llm` and `agents.client.pipeline.llm_factory`). Assert: the result validates; `reply == structured_data.reply`; no `<think>`; the permission boundary holds (e.g. Client never calls code tools); evidence is server-owned. Owners keep it green when changing internals. | `tests/test_agent_conformance.py` | S1-T05 | T05 |
| S8-T02 | P1 | **D-10 contract (shared).** `SeniorOutput.rubric: dict[Literal[code_quality, problem_solving, testing, communication], RubricRating] \| None = None`, where `RubricRating{rating: int 1..5, evidence: str ≤ 300}`. Optional, so it is backward compatible. Ali updates the Senior prompt to fill it in `submission_review`. **Ali & Ziad.** | `core/contracts.py`, `agents/senior/prompts.py` (Ali) | D-10 | T04 |
| S8-T03 | P1 | **Grading upgrade (Ziad's file; you may draft the PR).**<br>• Use Senior rubric ratings (rating×20) when present, with the evidence string attached; else fall back to the current heuristics marked `status="heuristic"`.<br>• Testing uses only `test_plan_review`/`automated_execution` findings (QA §9.4).<br>• Communication uses the Senior rating if present.<br>• Workflow discipline = first-attempt pass, revision count and requirement-version match (real signals).<br>• Each category reports `method`. | `services/evaluation_service.py` | T02 | — |
| S8-T04 | P1 | **Fix B17.** Keep skill history in `SkillProfile.evidence` as `{"latest": {...}, "history": [≤20 entries]}` and compute `level` = mean of the last 3 scored attempts. No migration (JSONB). Update `/users/me/skills` and the Performance page mapping. | `core/orchestrator.py` (transition), `main.py`, `frontend/src/pages/Placeholders.tsx` | — | T03 |
| S8-T05 | P0 | **Explicit hand-off data for the PM.** In the `transition` → PM call, put the deterministic outcome in the message: `task_status`, `completion_allowed`, `qa_status`, `senior_verdict`, `attempt`, `revision_count`, top unmet criteria. This makes the PM communicate the backend decision rather than infer it. The PM must never contradict it; add an assertion in the conformance test with a fake that echoes the status. **Orchestrator PR + Salma.** | `core/orchestrator.py`, `agents/pm/prompts.py` (Salma) | S1-T03 | T01 |
| S8-T06 | P1 | Hand-off spec doc: `docs/agents/HANDOFFS.md`. For each workflow step, who runs, what context and message it gets, what it must output, and what is persisted. It is the single reference for agent owners. | docs | T05 | any |
| S8-T07 | P1 | PM agent build-out (Salma): onboarding task title and priority from the Client briefing; review synthesis that states next steps; consultation answers about status. Delivered as a PR on `agents/pm/` with conformance tests passing. | `agents/pm/` | T01, T06 | T08 |
| S8-T08 | P1 | Senior agent build-out (Ali): progressive hint levels (track the hint count from history), review checklist aligned with the rubric (T02), PDF page citations. | `agents/senior/` | T01, T02 | T07 |
| S8-T09 | P1 | Shared policy export (proposal P4): `services/agent_runtime.SHARED_POLICY` constant, imported by `agents/client/prompts.py`. **Ali/Ziad + Mohamed.** | `services/agent_runtime.py`, `agents/client/prompts.py` | — | any |
| S8-T10 | P1 | **Calibration run** with the S2-T07 demo fixtures and real agents: run each fixture 3× and record verdict stability and score spread in `docs/roadmap/CALIBRATION.md`. Target: bad fixture never completes, good fixture completes ≥ 2/3, aggregate gap ≥ 30 points. Tune prompts or the hero scenario if not. | `scripts/calibrate.py`, docs | T03, S2-T07 | — |
| S8-T11 | P2 | QA per-finding `evidence_refs` and `severity` (QA §9.3), shown in the UI. | `core/contracts.py`, `agents/qa/` | — | — |

## DB / API changes
- `SeniorOutput` additive field (`rubric`).
- `Evaluation.assessment.categories[*]` gains `method` and `rating_evidence` (JSONB, additive).
- `SkillProfile.evidence` shape → `{latest, history, level}`. Update readers; keep the old shape readable.

## Testing requirements
- Unit: `assess()` table tests (with and without rubric, executed vs document, partial findings).
- Conformance suite (T01) in CI.
- Calibration (T10) manually before the demo, with results recorded.

## Acceptance criteria / Definition of done
- [ ] All four entrypoints pass conformance for every event they handle.
- [ ] The PM's post-review message always matches the stored task status (fake test + calibration spot-check).
- [ ] Every evaluation category shows how it was scored; no hidden constants without a `heuristic` label.
- [ ] The calibration targets in T10 are met or the gaps are documented.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| Agent owners' deliveries are late | The baseline agents already work; T05 + T01 give correctness without waiting for T07/T08 |
| LLM verdict instability | Fail-closed QA validation already limits false passes; calibration finds flaky criteria; the demo uses pre-validated fixtures |
| Contract changes break other owners | Additive optional fields only; conformance suite |
