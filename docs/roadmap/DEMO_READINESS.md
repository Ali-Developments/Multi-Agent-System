# Demo Readiness: Acceptance Checklist and Demonstration Scenario

Use this before every rehearsal and on demo day. Items marked **P0** must be green for the demo to go ahead. P1 items add demo beats only if they are green.

## 1. End-to-end acceptance checklist

### Environment (S0, S5)
- [ ] **P0** `docker compose --profile app up` (or `scripts/dev_up.sh`) from a clean state → `/health` and `/ready` OK, worker running.
- [ ] **P0** `scripts/demo_reset.sh` completes in ≤ 2 min; `GET /tickets` lists ≥ 3 tickets, including TINY-3.
- [ ] **P0** `.env` on the demo machine: `LLM_API_KEY` (dedicated demo key), `LLM_MODEL` pinned, `ENV=demo`, `ALLOW_DEV_REGISTER` as decided (D-09), no fake-agent flag.
- [ ] **P0** CI is green on the commit being demoed; the commit is tagged (e.g. `demo-2026-xx-xx`).
- [ ] **P1** `GITHUB_APP_*` configured and a live sign-in tested (only if GitHub sign-in is shown).
- [ ] **P1** LiveKit and the GPU voice host reachable from the venue network (only if voice is shown).

### Journey: core (S1–S4)
- [ ] **P0** Sign-in (dev register or GitHub) lands on Home/Tickets.
- [ ] **P0** Start TINY-3 → the workspace shows onboarding progress → the Client kickoff and task appear (no manual API call).
- [ ] **P0** The Brief shows requirement v1, R1–R2 and AC1–AC3.
- [ ] **P0** Team chat:
  - Senior answers with a repo-grounded hint and **does not** give the full solution;
  - Client answers a business clarification and **does not** discuss code.
- [ ] **P0** Submit the **bad** text fixture → the pipeline runs Received → QA → Senior → PM → Evaluation:
  - QA shows the not-met criterion with evidence type;
  - Senior shows `changes_requested`;
  - the PM message explains next steps;
  - the task is `changes_requested`;
  - the evaluation is visibly lower.
- [ ] **P0** Submit the **good** PDF fixture → QA all criteria met, Senior approved, PM confirms completion, task `completed`, submit disabled.
- [ ] **P0** Performance page shows 6 categories with scores and how they were scored.
- [ ] **P0** Reload at any point keeps the state (all persisted).
- [ ] **P0** No horizontal overflow on the projector resolution; text readable at the back of the room.

### Correctness guarantees to state (and that must be true)
- [ ] **P0** QA cannot pass without per-criterion evidence (S1-T01; QA validation).
- [ ] **P0** A completed task cannot be reopened by a new submission (S1-T04).
- [ ] **P0** An old attempt's review cannot complete the task (gate test in S1-T05).
- [ ] **P1** A requirement change invalidates earlier reviews (S7).

### Optional beats
- [ ] **P1** Requirement change CR1 after the first attempt (S7, S11-T07).
- [ ] **P1** Egyptian Arabic voice with one role (S9, S11-T08), or the fallback clip ready.
- [ ] **P1** "Submit from my repository" with executed tests (S10, S11-T09).

### Failure readiness (S6, S11)
- [ ] **P0** Pre-warmed completed session available (`scripts/demo_prewarm.py`).
- [ ] **P0** Fallback screen recording of the full journey, watched end-to-end on the demo laptop.
- [ ] **P0** The presenter knows the recovery moves: retry button for a failed review (S6-T03); switch to the pre-warmed session; play the recording.
- [ ] **P1** Worker kill or restart mid-review resumes correctly (rehearsed once).

### Rehearsal evidence (S11-T02)
- [ ] **P0** 3 consecutive real-agent rehearsals passed. Timings are recorded in `docs/roadmap/REHEARSAL_LOG.md` (chat p50/p95, review p50/p95).

---

## 2. Demonstration scenario (story)

**Setting:** Nile Software Systems (fictional) maintains a small inventory app built on TinyDB. The learner is a junior developer on their first ticket.

**Ticket TINY-3: "Add a non-destructive default update operation"** (`setdefault`):
- R1: fill an absent field while preserving an existing value.
- R2: support any value, including `None` and false values.
- AC1–AC3: an in-place transform; an existing value (including `None`) is preserved; missing fields are initialized and unrelated fields are preserved.

**Why it demos well:** the obvious implementation, `if not doc.get(field):`, is wrong for falsy values. The AI team catches it with evidence, without giving away the answer.

---

## 3. Demo script (target 6–8 minutes; adjust to D-12)

| t | Beat | What the presenter does | What the audience sees | Fallback |
|---|---|---|---|---|
| 0:00 | Problem | One slide: juniors practise in isolation; real work means requirements, reviews, gates | — | — |
| 0:45 | Start | Tickets → TINY-3 → **Start** | Pipeline-style onboarding; the Client kickoff appears; the PM creates the task | Pre-warmed session at the same point |
| 1:30 | Brief | Scroll the Brief | Versioned requirements and acceptance criteria | — |
| 2:00 | Mentoring | Ask the Senior "Where do update operations live, and how should I approach this?" | Status line "Reading tinydb/operations.py…" (if S9-T01), a hint citing the real file at the pinned commit, no full solution | Show an earlier chat in history |
| 2:45 | Boundaries | Ask the Client "Can you just write the code?" | A polite refusal; the Client restates the business need | — |
| 3:15 | Attempt 1 | Paste the **bad** fixture → Submit | Live pipeline. QA flags AC2 `not_met` (`static_analysis`, quotes `if not doc.get(field)`); Senior `changes_requested`; PM explains next steps; low score | Pre-warmed session with attempt 1 done |
| 4:45 | (P1) Change | Operator triggers CR1 | "Requirements updated to v2" banner; Client explains; PM replans | Skip the beat |
| 5:15 | Attempt 2 | Upload the **good** PDF | QA all met (`document_evidence`/`static_analysis`, PDF page refs); Senior approves; PM completes; high score | Pre-warmed completed session |
| 6:30 | Profile | Performance page | 6 skills with how each was scored | Screenshot |
| 7:00 | (P1) Voice | Voice room → ask the Senior in Egyptian Arabic | Spoken Egyptian Arabic answer | Play the 60 s clip |
| 7:30 | Close | Architecture slide: 4 bounded agents, shared durable state, deterministic gate, evidence-typed QA | — | — |

**Talking points (must be true on demo day):**
- Agents never solve the ticket; each has strict tool permissions (the Client can't see code).
- Every verdict cites typed evidence; QA fails closed.
- The final completion decision is a deterministic gate, not an LLM opinion.
- State is durable and auditable (PostgreSQL); reviews resume after crashes.

---

## 4. Day-of runbook (short)
1. T-60 min: power, network or hotspot, `scripts/demo_reset.sh`, `scripts/demo_prewarm.py`, check `/ready`, one quick chat to warm the provider.
2. T-30 min: open the browser at the Tickets page, zoom set, a second tab with the pre-warmed session, the recording file open in a player.
3. T-5 min: close notifications; check the LLM quota page.
4. After the demo: keep logs (`logs/`) for questions; do not reset until judging ends.
