# DevSim AI: Implementation Roadmap to Hackathon Readiness

**Created:** 2026-12-05 from a code-first inspection of `main` @ `5fe5c27`. **Audience:** the backend/integration owner, other team members, and coding agents picking up a stage in a separate session.

## How to use this directory

| File | Purpose |
|---|---|
| [CURRENT_STATE.md](CURRENT_STATE.md) | What actually works, what is partial or broken (bugs B1–B17), Fedora machine facts |
| [DECISIONS_REQUIRED.md](DECISIONS_REQUIRED.md) | Open decisions D-01…D-15 with options, recommendations and blocked tasks |
| [OWNERSHIP.md](OWNERSHIP.md) | Who owns what, shared-file rules, coordination per stage |
| `STAGE_XX_*.md` | Self-contained stage plans: context, tasks `SX-TYY`, DB/API changes, tests, DoD, risks |
| [DEMO_READINESS.md](DEMO_READINESS.md) | End-to-end checklist, demo story, script, day-of runbook |

Conventions:
- **Task IDs** are `S<stage>-T<nn>`; **decisions** are `D-nn`; **bugs** are `B<n>` (from CURRENT_STATE).
- **Priority:** **P0** is required for a working hackathon MVP; **P1** is reliability and product quality; **P2** is optional or post-hackathon.
- Each stage document can be handed to a fresh coding session as-is. It includes the code facts the implementer needs.

---

## 1. Goal and scope

Deliver one complete, demonstrable learner journey with real agents:

> **Ticket → start → Client kickoff + PM task → mentoring chat → submit (text/PDF) → QA → Senior → deterministic gate → PM decision → evaluation → revise → complete → skill profile**

The journey must be correct (fail-closed), visible (every agent output reaches the learner), reproducible (one-command Linux setup), and survivable on stage (pre-warm, retries, fallbacks).

Everything else ranks below that: requirement changes, voice, executed tests, grading upgrades.

**Not in scope** (avoid): rewriting the agents or orchestrator; a new message bus; Kubernetes; real-time collaboration; multi-tenant companies; replacing LangGraph.

---

## 2. Stage order

| # | Stage | Priority | Main owner | Depends on | Blocking decisions |
|---|---|---|---|---|---|
| 0 | [Environment and baseline](STAGE_00_ENVIRONMENT.md) | P0 | You | — | — |
| 1 | [Orchestration correctness and hand-offs](STAGE_01_ORCHESTRATION_FIXES.md) | P0 | You + Ali/Ziad review | S0 | D-13, D-15 (defaults given) |
| 2 | [Scenarios, seeding, availability](STAGE_02_SCENARIOS_AND_SEEDING.md) | P0 / P1 | You + Ziad + Mohamed | S0 | **D-04** |
| 3 | [Ticket → session → workspace API](STAGE_03_TICKET_SESSION_API.md) | P0 | You | S1, S2-T01 | **D-02**, D-01, D-06 |
| 4 | [Workspace frontend](STAGE_04_WORKSPACE_FRONTEND.md) | P0 / P1 | Frontend owner (D-11) + you | S3-T06/T07 | D-11, D-01, D-06 |
| 5 | [Docker, config, CI/CD, deployment](STAGE_05_DEPLOYMENT_CI.md) | P0 / P1 | You | S0 | D-08, D-09 |
| 6 | [Reliability, security, observability](STAGE_06_RELIABILITY_SECURITY.md) | P0 (T03, T05, T06) / P1 | You | S1, S3 | D-09, D-14 |
| 7 | [Requirement-change workflow](STAGE_07_REQUIREMENT_CHANGES.md) | P1 | You + Mohamed + Salma + Ziad | S1, S3 | **D-03** |
| 8 | [Four-agent integration and grading](STAGE_08_AGENTS_AND_GRADING.md) | P0 (T01, T05) / P1 | You + all agent owners | S1 | D-10 |
| 9 | [Streaming progress and voice](STAGE_09_STREAMING_AND_VOICE.md) | P1 / P2 | You + Ali | S3, S4 | D-05, D-07 |
| 10 | [Sandbox and repository submissions](STAGE_10_SANDBOX_AND_GITHUB.md) | P1 / P2 | Ziad + you | S1–S3 | **D-01**, **D-09** |
| 11 | [E2E and demo preparation](STAGE_11_E2E_AND_DEMO.md) | P0 | You + everyone | S1–S5 (+ optional S7, S9, S10) | D-12, D-14 |

## 3. Dependency overview

```mermaid
flowchart LR
  S0[S0 Env & baseline] --> S1[S1 Orchestration fixes]
  S0 --> S2[S2 Scenarios & seeding]
  S0 --> S5[S5 Docker / CI]
  S1 --> S3[S3 Ticket-session API]
  S2 --> S3
  S3 --> S4[S4 Workspace UI]
  S1 --> S8[S8 Agents & grading]
  S1 --> S6[S6 Reliability & security]
  S3 --> S6
  S3 --> S7[S7 Requirement changes]
  S3 --> S9[S9 Streaming & voice]
  S4 --> S9
  S2 --> S10[S10 Sandbox & repo submissions]
  S3 --> S10
  S4 --> S11[S11 E2E & demo]
  S5 --> S11
  S6 --> S11
  S8 --> S11
  S7 -.optional.-> S11
  S9 -.optional.-> S11
  S10 -.optional.-> S11
  classDef p0 fill:#fde2e2,stroke:#c0392b;
  class S0,S1,S2,S3,S4,S5,S11 p0;
```

### Critical path (P0)
**S0 → S1 → S3 → S4 → S11**, with **S2-T01** (tickets visible) feeding S3 and **S5-T01..T05, T07** feeding S11.

The longest and riskiest item on it is **S4 (workspace UI)**. Unblock it early by agreeing the API contract (**S3-T06**) on day 1–2, so the frontend can build against it while S3 is implemented.

### Decisions on the critical path
Settle these first; they block P0 work:
- **D-04** (scenario availability) blocks S2 and therefore an empty ticket list.
- **D-02** (session lifecycle) blocks S3.
- **D-11** (who builds the UI) blocks S4.
- **D-01** (submission model) only changes UI copy for P0; it blocks S10.
- **D-12** (demo date/format) sets the cut line.

---

## 4. Parallel work opportunities

| While you do… | Others can do in parallel |
|---|---|
| S0 (env) | Ziad/Mohamed decide D-04; Ziad (or the UI owner) sketches the workspace UI from `PRODUCT.md`; Ali checks the GPU voice host (S9-T04) |
| S1 (orchestrator PR) | S5-T01..T04 (Docker/config); S2-T01..T04 (seeding); S3-T06 contract draft |
| S3 (API) | S4 UI against the agreed contract (mock data from the contract examples); Salma/Ali build-outs S8-T07/T08 against the conformance suite (S8-T01) |
| S4 integration | S6-T03/T05/T06; S8-T05; S5-T08 CI |
| S11 rehearsals | S7, S9, S10 only if P0 is green |

Independent units that suit separate sessions or branches: **S5** (infra), **S2** (seeding), **S8-T01** (conformance tests), **S6-T05/T06** (errors/auth flag), **S9-T06** (voice auth, Ali).

---

## 5. Recommended implementation order (backend owner)

1. **S0**, all P0 tasks. You can't verify anything on Fedora without it.
2. **Raise the critical decisions** (D-01, D-02, D-04, D-11, D-12, D-13) with the team, in one message or meeting, using `DECISIONS_REQUIRED.md`.
3. **S1** (T01–T05), opened as a PR for Ali and Ziad right away.
4. **S2** T01–T04 (once D-04 is settled) and **S3-T06** (contract draft) in parallel.
5. **S3** T01–T05, T07, T08.
6. **S5** T01–T05, T07 (compose + fake registry for tests), then **S8-T01, S8-T05**.
7. Support **S4** integration; **S6** T03, T05, T06.
8. **S11** T01–T06, T10 (E2E, rehearsal, demo tooling).
9. If time remains, in this order: **S8-T02/T03/T10** (grading credibility) → **S7** (requirement change beat) → **S9** (status events, voice) → **S10** (executed tests).

---

## 6. Priority cut lines

| If the time to demo is… | Do |
|---|---|
| ≤ 1 week | P0 only: S0, S1, S2-T01..T04, S3 (minus T09–T10), S4-T01..T07, S5-T01..T05, T07, S6-T03/T05/T06, S8-T01/T05, S11 P0 |
| 1–2 weeks | + S8-T02/T03/T10, S6-T01/T08, S5-T08, S9-T01/T03, S7 (scenario-authored change) |
| > 2 weeks | + S9 voice (T04–T07), S10 (T01–T07), the remaining P1s |
| After the hackathon | P2s: S6-T10..T12, S7-T09/T10, S9-T08..T10, S10-T09..T11, S2-T08/T09, S3-T10 |

---

## 7. Progress tracker

Update the `Status` column as work lands (`todo` / `wip` / `done` / `blocked:D-xx`). Detailed checklists live in each stage file.

| Stage | P0 tasks | P1 tasks | P2 tasks | Status | Notes |
|---|---|---|---|---|---|
| S0 | T01–T07 | T08–T09 | — | done (P0) | T03 left to do by hand (.env access); live loop verified with `gpt-6-luna`. See [BASELINE.md](BASELINE.md) |
| S1 | T01–T05 | T06–T07 | — | todo | PR → Ali & Ziad |
| S2 | T01–T04 | T05–T07 | T08–T09 | blocked:D-04 | |
| S3 | T01–T08 | T09 | T10 | blocked:D-02 | T06 can start now |
| S4 | T01–T07 | T08–T10 | T11–T12 | blocked:D-11 | |
| S5 | T01–T05, T07 | T06, T08–T10 | T11 | todo | |
| S6 | T03, T05, T06 | T01, T02, T04, T07–T09 | T10–T12 | todo | |
| S7 | — | T01–T08 | T09–T10 | blocked:D-03 | |
| S8 | T01, T05 | T02–T04, T06–T10 | T11 | todo | T02/T03 need D-10 |
| S9 | — | T01–T07 | T08–T10 | blocked:D-05/D-07 | |
| S10 | — | T01–T08 | T09–T11 | blocked:D-01/D-09 | |
| S11 | T01–T06, T10 | T07–T09 | — | todo | |

### Decision tracker
See the table at the top of [DECISIONS_REQUIRED.md](DECISIONS_REQUIRED.md).

---

## 8. Definition of "hackathon ready"

All **P0** items in [DEMO_READINESS.md §1](DEMO_READINESS.md) are checked, the CI E2E passes, three consecutive real-agent rehearsals pass, and the fallbacks exist.

## 9. Rules that apply to every stage

- Follow `AGENTS.md`: entrypoint boundaries; no mock runtime agents; no edits to `0001_foundation.py`; preserve the VoiceTut profile; no commits or pushes without authorization; no secrets or artifacts in git.
- Shared files need review per [OWNERSHIP.md §3](OWNERSHIP.md).
- After each milestone: ruff + pytest (`RUN_DATABASE_TESTS=1`), `graphify update .`, and update `docs/HANDOVER.md`, `docs/CODEX_HANDOVER.md`, `docs/IMPLEMENTATION_STATUS.md`, `docs/CHANGELOG.md`, `docs/DECISIONS.md`, plus this tracker.
