# Stage 11: End-to-End Testing and Hackathon Demo Preparation

**Priority:** P0 · **Owner:** Backend owner (E2E harness, demo environment); everyone (rehearsal) · **Depends on:** S1–S5 (P0 parts); optionally S7, S9, S10 · **Needs decisions:** D-07, D-08, D-12, D-14

## Objective
Prove the complete journey works, automatically in CI with fake agents and manually with real agents, and prepare a demo that survives live-environment failures.

## Expected outcome
- An automated E2E test of the journey (fake agents, CI).
- A real-agent rehearsal checklist.
- A pre-seeded demo state that can be reset in one command.
- A fallback recording.
- The checklist and script in [DEMO_READINESS.md](DEMO_READINESS.md) all ticked.

## Context you need (self-contained)
- The journey: sign in / register → Tickets → Start the ticket → onboarding (Client kickoff, PM creates the task) → chat with Senior (hint) and Client (clarification) → submit a flawed text attempt → pipeline: QA fails criteria, Senior requests changes, PM explains, evaluation is low → revise with a PDF → QA passes, Senior approves, PM completes, evaluation is high → Performance page shows the skills.
- Hero scenario: TinyDB `setdefault` (`data/scenarios/setdefault.json`, ticket TINY-3), proven twice in live runs (docs: 94.2 and 92.0 aggregates). Demo fixtures come from S2-T07 (`tests/fixtures/demo/`).
- Fake agents for CI come from S5-T07 / S1-T05. **Never** use them in the demo runtime (AGENTS.md invariant 2).
- `scripts/verify_frontend.py` (old, Windows/Chrome) and `scripts/verify_agents.py` (live LLM) exist as references.

## Tasks

| ID | Pri | Task | Files | Depends | Parallel |
|---|---|---|---|---|---|
| S11-T01 | P0 | **Automated journey E2E** (Playwright, headless Chromium on Linux) against `docker compose` with `ENV=test` and fake agents. Steps: register → start ticket → kickoff visible → chat with Senior → submit bad text → `changes_requested` → submit good PDF → `completed` → Performance shows scores. Runs in CI as a separate job (P1 to make it required). | `tests/e2e/`, `.github/workflows/ci.yml` | S4, S5-T07 | T02 |
| S11-T02 | P0 | **Real-agent rehearsal script:** `scripts/rehearse.py` drives the same journey through the API with real LLMs and the demo fixtures, and asserts the gate outcomes (bad → not completed, good → completed). Records timings per stage to `docs/roadmap/REHEARSAL_LOG.md`. Run it ≥3 times on the demo machine in the final 48 h. | `scripts/rehearse.py` | S8-T10 | T01 |
| S11-T03 | P0 | **Demo state tooling:** `scripts/demo_reset.sh` (DB reset → seed → create the presenter user with a known token stored only in local `.env.demo`) and `scripts/demo_prewarm.py`. Pre-warm creates (a) a fresh untouched ticket for the live part and (b) a completed session for "show the result" if live LLM is slow. | `scripts/` | S0-T04 | T01 |
| S11-T04 | P0 | **LLM readiness (D-14):** confirm the demo key's quota, pin the model, set the fallback model if implemented, measure p50/p95 latency for chat and full review on the venue network or a hotspot. | docs | S6-T08 (optional) | any |
| S11-T05 | P0 | **Fallbacks:** a screen recording of the full journey (and voice if in scope); screenshots of each stage; an offline copy of slides. Store them outside git. | — | T02 | — |
| S11-T06 | P0 | **Demo script and roles:** who presents, what is clicked, what is said, timings (fit D-12), and what to do if a stage fails (switch to the pre-warmed session, then to the recording). Written in [DEMO_READINESS.md §3](DEMO_READINESS.md). | `docs/roadmap/DEMO_READINESS.md` | D-12 | any |
| S11-T07 | P1 | Requirement-change beat (if S7 is done): trigger CR1 after the first failed attempt via the operator endpoint; show the v2 banner and the PM replanning. | — | S7 | — |
| S11-T08 | P1 | Voice beat (if S9 is done): 30–60 s Egyptian Arabic exchange with the Client or Senior. | — | S9-T07 | — |
| S11-T09 | P1 | Executed-tests beat (if S10 is done): "Submit from my repository" shows executed evidence. | — | S10 | — |
| S11-T10 | P0 | **Final docs sync** per AGENTS.md §2: HANDOVER, CODEX_HANDOVER, IMPLEMENTATION_STATUS (remove stale claims, e.g. the deleted Chat/Voice pages), CHANGELOG, DECISIONS (all D-xx outcomes), README run instructions for Linux, `graphify update .`. | `docs/`, `README.md` | all | — |

## Testing requirements
See [DEMO_READINESS.md §1](DEMO_READINESS.md) for the full acceptance checklist.

## Acceptance criteria / Definition of done
- [ ] The CI E2E passes on `main`.
- [ ] 3 consecutive real-agent rehearsals pass on the demo machine with the gate outcomes as expected; full review ≤ 90 s p95, or the presenter narration covers the wait.
- [ ] Demo reset to a ready state in ≤ 2 minutes.
- [ ] The fallback recording exists and has been watched end-to-end.
- [ ] All D-xx decisions in scope are recorded in `docs/DECISIONS.md`.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| LLM latency or rate limits on stage | Pre-warmed session; dedicated key; fallback recording |
| Non-deterministic verdict on the good fixture | Calibration (S8-T10); use the fixture that passed most reliably; the presenter can show the pre-warmed completed session |
| Venue network | Hotspot; everything except the LLM and LiveKit runs locally |
