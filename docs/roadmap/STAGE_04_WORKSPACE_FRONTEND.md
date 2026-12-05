# Stage 4: Ticket Workspace, Team Chat, Submissions and Feedback UI

**Priority:** P0 (T01–T07), P1 (T08–T10) · **Owner:** Frontend owner per **D-11** (recommended: Ziad for UI); backend owner for API wiring and E2E · **Depends on:** S3-T06 (contract agreed), S3-T07 (typed client). It can start against the contract while S3 is implemented. · **Needs decisions:** D-01 (submit panel), D-06 (chat model), D-11

## Objective
Build the missing core screen. A learner opens a ticket and does the whole job there: read the brief, talk to each role, submit text or a PDF, watch the review pipeline, read the verdicts with evidence, and revise.

## Expected outcome
A route `/tickets/:ticketId` (the workspace) completes the journey with the real backend. The Home/Tickets pages link into it. The old Chat/Task/Voice pages remain deleted; their logic is reused only as reference.

## Context you need (self-contained)
- Stack: React 19, TypeScript, Vite 6, Tailwind v4, TanStack Query, react-router. Routes are in `frontend/src/main.tsx`. Pages are in `frontend/src/pages/`. UI kit is in `frontend/src/components/ui/`: `Pipeline`, `Verdict`, `Evidence`, `TicketStatus`, `Panel`, `Notice` and others already exist.
- Product rules (`PRODUCT.md`):
  - agents are **not personified** (no names or avatars; "AI review", "AI client", etc.);
  - a 5-stage pipeline: Received, QA assessment, Senior review, PM decision, Evaluation;
  - every verdict shows its evidence;
  - WCAG AA, no colour-only pass/fail, logical CSS properties (RTL-safe);
  - no horizontal overflow at 1920/1440/768/390.
- Design references: `DESIGN.md`, `design-system/nile-software-systems/MASTER.md`, `docs/DESIGN_SYSTEM.md`.
- API (from S3):
  - `POST /tickets/{id}/start`, `GET /tickets/{id}/workspace`, `GET /submissions/{id}/status`, `GET /sessions/{id}/timeline`;
  - chat via `POST /agents/{role}/stream` (SSE: `data: {"type":"text_delta"|"final"|"error"|"status", ...}`) with body `{session_id, conversation_id, task_id, message, channel:"text", request_id}`;
  - messages via `GET /sessions/{id}/messages?role=`;
  - submissions via `POST /tasks/{task_id}/submissions/text` (`{text_content}`) and `/pdf` (multipart `file`).

  Client methods exist in `frontend/src/lib/api.ts` (`streamAgentMessage`, `submitTextSolution`, `submitPdfSolution`, …).
- Reference implementation of the deleted pages: `git show 964e0f5^:frontend/src/components/chat/ChatPage.tsx`, `.../tasks/TaskWorkspace.tsx`, `.../voice/VoicePage.tsx`, `.../context/WorkspaceContext.tsx`.
- Role capabilities to state in the UI (from `core/permissions.py`):
  - Client: business questions only; cannot see code.
  - PM: task status and outcomes.
  - Senior: code and architecture hints; never the full solution.
  - QA: testing strategy; the official verdict comes only from submissions.

## Screen outline (recommended)
```
┌ Ticket header: key · title · status · attempt n/5 ─────────────────────────────┐
│ Left (main)                                   │ Right (rail)                    │
│  Tabs: Brief | Team | Submit | Reviews        │  Pipeline (5 stages, live)      │
│  • Brief: client kickoff + requirements v{n}  │  Team activity timeline         │
│    + acceptance criteria + repo (optional)    │  (kickoff, task, QA, review…)   │
│  • Team: role selector (Client/PM/Senior/QA)  │                                 │
│    → chat thread, capability note per role    │                                 │
│  • Submit: text editor | PDF upload           │                                 │
│  • Reviews: per attempt: QA findings table    │                                 │
│    (criterion, status, method, evidence type),│                                 │
│    Senior findings, PM decision, scores       │                                 │
└───────────────────────────────────────────────┴─────────────────────────────────┘
```

## Tasks

| ID | Pri | Task | Files | Depends | Parallel |
|---|---|---|---|---|---|
| S4-T01 | P0 | Route `/tickets/:ticketId` plus a data hook `useWorkspace(ticketId)` (TanStack Query; polls every 2 s while onboarding is running or a submission is in `received/qa/senior/decision`, otherwise idle). | `frontend/src/main.tsx`, `pages/WorkspacePage.tsx`, `lib/workspace.ts` | S3-T07 | T02 |
| S4-T02 | P0 | Start flow: the Tickets list and Setup page get a "Start ticket" button → `startTicket` → navigate to the workspace. While onboarding runs, show a progress state; on failure show a retry (S6-T03). | `pages/TicketsPage.tsx`, `pages/SetupPage.tsx` | T01 | T03 |
| S4-T03 | P0 | Brief tab: the Client kickoff message, requirement version, requirement items and acceptance criteria (numbered R1/AC1, the same positional labels as `agents/client/requirements.py`), and the repo card (optional, from setup). | `pages/workspace/Brief.tsx` | T01 | T04 |
| S4-T04 | P0 | Team tab (D-06 A): role selector, chat thread per role (history from `/sessions/{id}/messages?role=`), send via SSE stream, render Markdown and code (reuse `react-markdown` + `rehype-highlight`, already in the bundle). Show `status` events as a progress line once S9-T01 lands. Show an error state with retry (new `request_id`). Use a stable `conversation_id` = `session.id`. | `pages/workspace/Team.tsx`, `components/chat/*` | T01 | T05 |
| S4-T05 | P0 | Submit tab: text editor (max 200 000 chars, counter) and PDF upload (≤10 MB, `.pdf` only, page count shown after upload from `extraction_metadata`). Disabled with a reason when `allowed_actions.submit=false`. After submit → switch to the Reviews tab and start polling. Under D-01 C, add copy explaining that code and tests must be included in the submission. | `pages/workspace/Submit.tsx` | T01 | T04 |
| S4-T06 | P0 | Pipeline and Reviews: a live 5-stage `Pipeline` from `pipeline_stage`; per attempt, a QA findings table (criterion, met/partial/not_met/unverified with icon **and** text, evaluation method, evidence type), Senior verdict and findings, the PM decision message, and evaluation scores per category with an "insufficient evidence" state. Flag extraction warnings (`partial_extraction`, image-only pages). | `pages/workspace/Reviews.tsx`, `components/ui/Pipeline.tsx` | T01 | T04 |
| S4-T07 | P0 | Team activity timeline rail from `/sessions/{id}/timeline?after=`. | `pages/workspace/Timeline.tsx` | S3-T04 | T06 |
| S4-T08 | P1 | Copy fixes for D-01: Performance page category descriptions mention "pull request" (`pages/Placeholders.tsx` CATEGORIES). Align them with text/PDF submissions until STAGE_10. | `pages/Placeholders.tsx` | D-01 | any |
| S4-T09 | P1 | Home page "Continue where you left off" → the active workspace (from `/sessions`). | `pages/HomePage.tsx` | T01 | any |
| S4-T10 | P1 | Responsive and a11y pass at 1920/1440/768/390, both themes; keyboard-only flow through submit; reduced motion. Reuse `scripts/verify_frontend.py` ideas (Playwright/headless Chrome) for screenshots. | — | T01–T07 | — |
| S4-T11 | P2 | Requirement-change UI (STAGE_07): "Requirements changed to v2" banner, diff view, open questions list. | `pages/workspace/Brief.tsx` | S7 | — |
| S4-T12 | P2 | Voice room entry per role (STAGE_09). | `pages/workspace/Voice.tsx` | S9 | — |

## DB / API changes
None. This stage consumes S3. Any missing field goes back to S3 as a contract change, not as a frontend workaround.

## Testing requirements
- Component tests (optional, P1): Vitest + Testing Library for `pipeline_stage` rendering and the findings table. Vitest is **not installed yet**; adding it is a frontend-owner decision.
- E2E (P0, backend owner): a Playwright script (`tests/e2e/workspace.spec.ts` or extend `scripts/verify_frontend.py`) that runs the S11 journey against a backend using the **fake agent registry** (an env flag that is only allowed in test, see S5-T07), so CI never calls the LLM.
- Manual: one full journey with real agents before each demo rehearsal.

## Acceptance criteria / Definition of done
- [ ] From Tickets → Start → the workspace shows the kickoff and the task within one polling cycle after onboarding completes.
- [ ] Chat with each of the 4 roles works; history persists across reloads.
- [ ] Text and PDF submissions show live pipeline progress and end with QA, Senior, PM and the evaluation visible.
- [ ] A failing attempt shows `changes_requested` with actionable findings, and resubmission is enabled. A passing attempt shows `completed` and submission is disabled.
- [ ] No horizontal overflow at the 4 widths; no colour-only status; `npm run build` is clean.
- [ ] No personified agent names or avatars.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| Frontend owner bandwidth (Ziad also owns QA, sandbox and evaluation) | Settle D-11 early; the backend owner can build a plain version using the existing UI kit |
| Contract churn | S3-T06 sign-off before building; OpenAPI snapshot test |
| Long review times feel broken | Pipeline with stage labels and elapsed time; status events (S9-T01) |
