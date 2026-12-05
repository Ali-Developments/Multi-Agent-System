# Decisions Required

These are open architecture and product questions that the backend owner should not settle alone. Each entry lists:
- the options and their trade-offs;
- a **recommendation**, chosen for the hackathon timeline;
- the **tasks blocked** until it is decided.

Record the outcome in `docs/DECISIONS.md` as a new ADR and tick the box in the summary table.

| ID | Decision | Recommendation (short) | Blocks | Decided? |
|---|---|---|---|---|
| D-01 | Submission model: text/PDF vs GitHub repo | Hybrid: text/PDF is the canonical MVP path; the GitHub repo is an optional workspace; "submit from repo" is P1 | S3-T02, S4-T05, S4-T08, STAGE_10 | ☐ |
| D-02 | When a session is created; ticket ↔ session link | `POST /tickets/{id}/start`, idempotent per (user, scenario), repo optional | S3-T01..T03, S4-T02 | ☐ |
| D-03 | Who approves requirement changes, and what triggers them | Scenario-authored changes fired by the backend; learner proposals shown as open questions only | STAGE_07 | ☐ |
| D-04 | Scenario availability without private suites | Split "reviewable" from "executable" | STAGE_02, S11 | ☐ |
| D-05 | Streaming strategy | Keep validated buffering and add `status` progress events | S9-T01..T03 | ☐ |
| D-06 | Team chat model | Per-role threads plus a read-only team activity timeline | S3-T04, S4-T04 | ☐ |
| D-07 | Voice in the demo | P1: live on the GPU host, with a recorded fallback | S9-T04..T08 | ☐ |
| D-08 | Demo deployment target | Single-host Docker Compose on the demo laptop; cloud VM optional | S5-T05, S5-T06 | ☐ |
| D-09 | Auth for the demo | Keep dev register (behind a flag) and make the GitHub App optional | S6-T06, S2-T06, STAGE_10 | ☐ |
| D-10 | Grading method | Senior emits optional rubric ratings; combined deterministically | S8-T02, S8-T03 | ☐ |
| D-11 | Who builds the workspace frontend | Ziad (redesign author) owns the UI; backend owner owns the API and wiring | STAGE_04 | ☐ |
| D-12 | Hackathon date, demo length, judging format | — (needs facts) | Scope cut in README | ☐ |
| D-13 | Which shared files the backend owner can change without sign-off | See OWNERSHIP §3 proposal | Merge speed of S1, S3, S6 | ☐ |
| D-14 | LLM provider capacity and fallback for the demo | Dedicated demo key, rate-limit guard, a configured fallback model | S6-T08, S11 | ☐ |
| D-15 | Resubmission after completion; attempt limit | `completed` is terminal; max 5 attempts (configurable) | S1-T04 | ☐ |

---

## D-01: Submission model (text/PDF vs GitHub repository)

**Context.**
- ADR-001 made direct text/PDF submissions the MVP path. Everything that works end-to-end today uses it: `submission_service`, `submission_graph`, QA validation and grading.
- The frontend redesign (ADR-008, `api/tickets.py`) then added a GitHub App that creates a private repo per learner per ticket. The UI copy also talks about pull requests.
- Nothing connects a learner repo to a submission. The only code path that *executes* tests (`sandbox/runner.py`) works on a GitHub repo at a commit SHA, through the legacy `GITHUB_PR` adapter.

**Options.**

| Option | Pros | Cons |
|---|---|---|
| A. Text/PDF only; drop the GitHub App | Works today; no external setup; simplest demo | No executed tests (QA is static only); weaker realism; wastes ADR-008 work |
| B. GitHub repo + PR/push is the only path | Most realistic; enables real test execution | Needs a real GitHub App, org and template repos *before* any demo works; long, failure-prone setup; learners need GitHub; large rework of QA/grading paths |
| **C. Hybrid (recommended)** | Demo never depends on GitHub; repo is a nice-to-have workspace; adds executed tests later without breaking anything | Two paths to maintain; UI must explain the choice |

**Recommendation (C):**
- **P0:** The ticket workspace accepts text/PDF. The repo setup screen stays optional ("get the code").
- **P1 (STAGE_10):** add "Submit from my repository". The backend records the learner repo and the head SHA as a `REPOSITORY` submission. The sandbox runs the validated private suite against that SHA, and QA receives the runner report, which allows `executed_test` evidence. The text/PDF explanation can be attached in the same submission.
- Fix the UI copy that mentions pull requests until P1 lands.

**Blocks:** S3-T02 (session ↔ repo link), S4-T05 (submit panel), S4-T08 (copy), all of STAGE_10.

---

## D-02: Session lifecycle: when does a session start?

**Context.** `/tickets` lists scenarios, and `/tickets/{id}/setup` creates a repo. Nothing creates a `Session`. `POST /sessions` exists but is orphaned and has the ownership bug B6. The ticket status is derived from the latest Task of a session for the same scenario.

**Options.**
- A. Create the session when repo setup completes. This ties the demo to GitHub (bad under D-01 C).
- **B. Explicit `POST /tickets/{id}/start` (recommended).** It is idempotent per (user, scenario): it returns the active session if one exists, otherwise creates the session, requirement v1 and the onboarding event. If a `LearnerRepository` in state `ready` exists, it links it.
- C. Let the frontend call the old `POST /sessions`. This keeps the B6 coupling and duplicates the scenario → ticket mapping.

**Recommendation:** B.
- One active session per (user, scenario). "Restart ticket" creates a new session and marks the old one `abandoned`; this is P2.
- Enforce it with a partial unique index (migration `0004`, see S3-T01).

**Blocks:** S3-T01..T03, S4-T02.

---

## D-03: Requirement-change approval

**Context.** The Client emits `ProposedEvent(type="clarification", data.kind="requirement_change_proposal", status="proposed_pending_approval")` when the *learner* proposes or asks for a change. Proposal P1 (`docs/agents/CLIENT_AGENT_SHARED_PROPOSALS.md`) suggests an owner-only approval endpoint. In this product the "owner" of the session is the learner, so P1 as written means **the learner approves their own scope change**. That is not realistic and weakens the exercise.

**Options.**

| Option | Notes |
|---|---|
| A. Learner approves (proposal P1 as written) | Easy, but self-approval; the gate becomes meaningless |
| **B. Scenario-authored changes (proposal P3), fired by the backend (recommended)** | Deterministic, demo-able ("the client changes their mind after your first attempt"); each change is authored, validated and versioned like the scenario. Learner-raised proposals are stored and shown as *open questions to the client*, not applied. |
| C. The PM agent decides with the LLM | Non-deterministic scope changes; hard to grade; risky to demo |

**Recommendation:** B. Implement the P1 *mechanics* (table, versioned requirement insert, `requirement_change_approved` event, PM replanning). Use a **system actor** (the scenario script) as the approver, not the learner.
- Keep a hidden operator endpoint (admin token) so a presenter can trigger the change live in a demo.
- Persisting learner proposals as `open_question` records is cheap; do it anyway.

**Blocks:** STAGE_07.

---

## D-04: Scenario availability on fresh environments

**Context.** `seed_scenarios()` marks a scenario `available` only if `artifacts/scenario-<id>.json` exists. That file is produced by `scripts/validate_scenario.py`, which needs:
- the private evaluation suite and reference solution, both outside the repo;
- `artifacts/qa-image.json`;
- Docker.

On every fresh machine the ticket list is empty (B7). Direct text/PDF review does **not** use the validation data at all; only the sandbox path does.

**Options.**
- A. Distribute the private assets to every dev and demo machine. This leaks hidden tests more widely and is slow.
- **B. Split the concepts (recommended).** `status="available"` means the public scenario is well-formed and reviewable. `validation.executable=true` (set only by `validate_scenario.py`) means the sandbox may run the hidden suite. The seeder marks scenarios available when the JSON passes schema checks. The runner path requires `executable`.
- C. A dev-only `--force-available` seed flag. Quick, but environments then drift from production semantics.

**Recommendation:** B, plus a `scripts/seed_database.py --check` that reports per scenario whether it is reviewable or executable. This needs Ziad's agreement, because he owns evaluation integrity.

**Blocks:** STAGE_02, S11 (demo has tickets).

---

## D-05: Streaming

**Context.** `AgentService.stream` runs the whole agent, then emits one `text_delta` with the full validated reply. This is deliberate: unvalidated tokens must never reach the UI or TTS, and QA buffers explicitly. Latency per reply is about 3–20 s with tool calls.

**Options.**
- **A. Keep buffering and emit `status` events (recommended).** Examples: "Reading tinydb/operations.py", "Checking acceptance criteria", "Writing reply". `AgentStreamEvent.type="status"` already exists in the contract. The tool loop knows the tool names. No safety regression.
- B. Token streaming of the `reply` field: stream the raw final JSON and incrementally parse `reply`. Better perceived latency, but a reply can be shown and then replaced after repair or validation. Conflicts with the QA validator and voice.
- C. Token streaming for chat only (Senior/Client consultation), buffered for official reviews. More complexity; do it post-hackathon if needed.

**Recommendation:** A for the hackathon; C as P2.

**Blocks:** S9-T01..T03.

---

## D-06: Team chat model

**Context.** `AgentServices.history()` returns only the learner's thread with *that* role (`services/agent_services.py:97`). The product wants a "team" feel ("a workplace, not a chatbot").

**Options.**
- **A. Per-role threads plus a team activity timeline (recommended).** The learner picks who to talk to (tabs or a selector). A read-only timeline shows system events: kickoff by the Client, task created by the PM, QA report, Senior review, PM decision, requirement change. It is built from `messages` (channel `system`) and `agent_events`. No new agent coupling.
- B. A shared channel where a router agent picks who answers. Adds an LLM routing hop, ambiguous responsibility and cross-role history leakage (e.g. the Client would see code talk, violating its permission boundary).

**Recommendation:** A.

**Blocks:** S3-T04 (timeline endpoint), S4-T04 (chat UI).

---

## D-07: Voice in the demo

**Context.** Voice needs:
- LiveKit Cloud credentials;
- the Groq Whisper API;
- a CUDA GPU host running the VoiceTut model in a separate venv (currently Ali's Windows RTX 4060).

There is no frontend voice page since the redesign. A human mic/speaker test has never been done.

**Options.** Live voice for one role (Senior or Client) on the GPU host · live voice for all four roles · recorded demo clip only · drop voice.

**Recommendation:** Treat voice as **P1**. Rebuild a minimal voice room for one or two roles (use the old `VoicePage.tsx` as reference), run the worker on the GPU host, and **record a fallback clip** in case live fails on stage. Egyptian Arabic voice is a differentiator, but the text journey must be solid first.

**Blocks:** S9-T04..T08.

---

## D-08: Demo deployment target

**Options.**
- **A. Single-host Docker Compose on the demo laptop (recommended).** Postgres, API, worker, and the frontend served statically. No public exposure. The GitHub OAuth callback works on localhost.
- B. Cloud VM with HTTPS. Shareable link for judges; needs TLS, secrets handling and a public GitHub callback.
- C. Both.

**Recommendation:** A for P0. B is P1 only if judges need hands-on access. The voice worker stays on the GPU host in either case.

**Blocks:** S5-T05, S5-T06.

---

## D-09: Auth for the demo

**Context.** There are two auth paths:
- `POST /auth/register` (open; returns a bearer token);
- GitHub App sign-in, which is not configured anywhere.

**Recommendation:**
- Keep both. Gate `/auth/register` behind `ALLOW_DEV_REGISTER` (default `true` locally, `false` in any public deployment).
- Configure the real GitHub App only if D-01 C P1 is in scope.
- The frontend shows "Continue without GitHub" when `/auth/github/status` reports that sign-in is unavailable.

**Blocks:** S6-T06, S2-T06, STAGE_10.

---

## D-10: Grading method

**Context.** `assess()` uses fixed scores:
- `code_quality` 90/55 and `problem_solving` 88/50, keyed on the Senior verdict;
- `communication` from text length;
- `testing` partly from substring matching.

These look precise but carry almost no information, which is risky if judges ask "how is this scored?".

**Options.**
- A. Keep as is and label it "heuristic".
- **B. Additive contract change (recommended).** `SeniorOutput.rubric: dict[category, {rating: 1-5, evidence: str}] | None` (optional, default `None`, so existing agents still validate). `assess()` uses the ratings when present and falls back to the heuristics otherwise. Testing uses only `evaluation_method == "test_plan_review"` findings (Ziad's QA §9.4).
- C. A separate grader LLM call. Extra cost and latency; another component to validate.

**Recommendation:** B. It needs Ali's sign-off (Senior owner) and Ziad's (evaluation owner).

**Blocks:** S8-T02, S8-T03.

---

## D-11: Workspace frontend ownership

**Context.**
- `TEAM_GUIDE.md` gives "FastAPI backend routes, database integration, **and frontend**" to the full-stack owner (now you).
- Ziad authored the frontend redesign (`964e0f5`, `PRODUCT.md`, `DESIGN.md`), and its handover says "Next: step 3 (Ticket page and Team chat)".

**Recommendation:**
- Ziad, or whoever continues the redesign, owns the visual and UX build of the workspace.
- You own the API contract (S3), the typed client additions in `frontend/src/lib/api.ts`/`types/api.ts`, and the integration and E2E wiring.
- Agree the API contract (S3-T06) first so both sides can work in parallel.

**Blocks:** STAGE_04 assignment.

---

## D-12: Hackathon facts

Needed:
- demo date and time-box;
- live vs recorded;
- whether judges get hands-on access;
- whether a written or video submission is required;
- how many people present.

These drive the P0/P1 cut line in `README.md` §6.

---

## D-13: Shared-file change process

**Context.** `TEAM_GUIDE.md §3` requires Ali/Ziad coordination for `core/*`, `services/agent_*`, `services/submission_service.py`, `services/evaluation_service.py`, `database/`, `main.py` and `api/schemas.py`. As backend owner, most of your work is in these files.

**Recommendation:** See `OWNERSHIP.md §3`.
- You own the API, DB migrations and submission/event services.
- Contracts, permissions, the orchestrator and `agent_runtime` change via a PR reviewed by Ali or Ziad.

---

## D-14: LLM capacity for the demo

**Context.**
- Every agent call goes to Groq `openai/gpt-oss-20b`.
- One submission review costs about 3 agent runs × up to 5 tool turns, plus a JSON finalize and repair.
- Free-tier rate limits can fail a live demo.

**Recommendation:**
- A dedicated paid or higher-limit key for the demo.
- `LLM_FALLBACK_MODEL` support in `services/llm_factory.py` (P1).
- A pre-warmed demo session (S11) so the critical review has already been run once.
- A backoff/retry on HTTP 429 inside the LLM factory.

**Blocks:** S6-T08, S11-T04.

---

## D-15: Resubmission policy (small)

**Recommendation:**
- A `completed` task is terminal; new submissions return `409`.
- Allow submissions only from `assigned`, `in_progress`, `changes_requested`, `revision` and `blocked`.
- While a review is running (`submitted`/`under_review`), reject with `409 "Review in progress"`.
- Max attempts: `MAX_SUBMISSION_ATTEMPTS=5` (setting).

**Blocks:** S1-T04 (it can ship with these defaults and be adjusted later).
