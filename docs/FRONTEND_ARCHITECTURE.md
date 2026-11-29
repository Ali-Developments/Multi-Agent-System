# Frontend Architecture — Nile Software Systems Virtual Workplace

## 1. Overview & Architectural Principles

The frontend (`frontend/`) is a production React 19 + TypeScript + Vite 6 + Tailwind CSS v4 Single-Page Application (SPA) designed as a **Precision Engineering Studio** inspired by Linear, Vercel, Raycast, and GitHub. It serves as the primary learner workstation for the **Agentic AI Virtual Software Workplace Simulator**, connecting directly to the FastAPI backend (`main.py`), PostgreSQL 17 database (`127.0.0.1:55432`), and LiveKit Cloud + local GPU Egyptian Arabic Voice Engine (`voice/voice_engine.py`).

### Non-Negotiable Frontend Invariants
1. **Zero Simulated Backend State**: All projects, scenarios, tasks, requirements, chat messages, submissions, QA reports, Senior reviews, PM assessments, skill profiles, and voice tokens are fetched from or persisted to the real FastAPI + PostgreSQL backend.
2. **Evidence-Grounded UI**: Every evaluation category score, QA criterion verdict, Senior review finding, and skill profile metric displays its actual PostgreSQL Evidence UUID (`submission_id`, `test_run_id`, `review_id`, `evaluation_id`) and verification mode (`direct_submission_evidence`, `static_analysis`, `document_assessed_unexecuted`).
3. **Code-Split Bundle Architecture**: Route-level `React.lazy` + `Suspense` boundaries in [`frontend/src/main.tsx`](../frontend/src/main.tsx) combined with Rollup `manualChunks` (`livekit`, `recharts`, `markdown`) in [`frontend/vite.config.ts`](../frontend/vite.config.ts) isolate heavy third-party bundles so the core application shell loads rapidly without Vite chunk-size warnings.

---

## 2. Directory & Module Map

```text
frontend/
├── index.html                      # Dark-first HTML root (#0A0D12), IBM Plex Sans & JetBrains Mono fonts
├── package.json                    # React 19, React Router 7, TanStack Query 5, LiveKit Client, Recharts, Tailwind v4
├── vite.config.ts                  # /api dev proxy -> 127.0.0.1:8000 + manualChunks (livekit, recharts, markdown)
└── src/
    ├── main.tsx                    # QueryClientProvider, WorkspaceProvider, BrowserRouter, React.lazy route boundaries
    ├── index.css                   # Tailwind v4 @theme, CSS custom properties, responsive studio grid & component classes
    ├── types/
    │   └── api.ts                  # Strict TypeScript contracts mirroring api/schemas.py & core/contracts.py
    ├── lib/
    │   └── api.ts                  # Typed REST client, SSE stream reader, XMLHttpRequest PDF upload progress, localStorage auth
    ├── design-system/
    │   └── tokens.ts               # AI coworker roster (Mohamed Mahmoud, Salma, Ali, Ziad), role accents, status badges
    ├── context/
    │   └── WorkspaceContext.tsx    # Auth user, active session switcher, project/scenario catalog, active coworker role
    └── components/
        ├── shell/
        │   └── WorkspaceShell.tsx  # Sticky top command bar, session switcher, responsive drawer, AI coworker roster
        ├── onboarding/
        │   ├── OnboardingPage.tsx  # Registration (POST /users) & Bearer token sign-in (GET /me)
        │   └── ProfilePage.tsx     # Developer profile & preferences editor (PATCH /me)
        ├── projects/
        │   └── ProjectCatalogPage.tsx # Imported GitHub repositories, pinned commit SHAs, scenario launcher
        ├── tasks/
        │   └── TaskWorkspace.tsx   # Client/PM brief, Text & PDF submission forms, 5-stage pipeline, QA/Senior/PM feedback
        ├── chat/
        │   ├── ChatPage.tsx        # 4-coworker role channels, live SSE token streaming, AbortController cancel, evidence cards
        │   └── Markdown.tsx        # GitHub-flavored Markdown & syntax-highlighted code blocks with copy button
        ├── voice/
        │   └── VoicePage.tsx       # 4-coworker LiveKit room selector, WebRTC microphone controls, audio meter, live transcript
        ├── performance/
        │   ├── Assessment.tsx      # 6-category weighted rubric breakdown, progress bars, strengths & recommendations
        │   └── PerformancePage.tsx # Skill profile matrix, Recharts BarChart telemetry, assessment history, next scenarios
        └── shared/
            ├── AgentAvatar.tsx     # Role-colored iconography & status dot for the 4 AI coworkers
            ├── UI.tsx              # Badge, Heading, ErrorNotice, human(), optional() helpers
            └── WorkflowPipeline.tsx # Pipeline visualization helper
```

---

## 3. State Management & Data Flow

1. **Global Workspace Context ([`WorkspaceContext.tsx`](../frontend/src/context/WorkspaceContext.tsx))**:
   - Persists the learner's Bearer token (`nile_workplace_bearer_token_v1`) and active session UUID (`nile_workplace_active_session_v1`) in `localStorage`.
   - Fetches `/me`, `/projects`, `/scenarios`, `/sessions`, and `/sessions/{id}` and exposes `registerNewUser`, `loginWithToken`, `startScenarioSession`, `refreshWorkspace`, and `activeRole`.
2. **Server State Polling & Cache Invalidation (`@tanstack/react-query`)**:
   - [`TaskWorkspace.tsx`](../frontend/src/components/tasks/TaskWorkspace.tsx) uses `useQuery` with `refetchInterval: 3000` for `/tasks/{id}/submissions`, `/sessions/{id}/events`, `/submissions/{id}/qa`, `/submissions/{id}/review`, and `/tasks/{id}/evaluation`.
   - Submitting a Text or PDF solution immediately invalidates query caches and invokes `POST /submissions/{id}/process`, which is serialized on the backend via a PostgreSQL transaction advisory lock (`pg_try_advisory_xact_lock`).
3. **Draft Persistence & Navigation Protection**:
   - Unsubmitted text drafts are saved per user and task in `sessionStorage` (`nile-draft:<user_id>:<task_id>`).
   - A `beforeunload` listener warns the learner before closing the tab while a submission review is running or unsaved work exists.

---

## 4. Production Build Metrics

Verified via `npm run build` (`tsc -b && vite build`):

| Asset Chunk | Raw Size | Gzip Size | Responsibility |
| :--- | ---: | ---: | :--- |
| `dist/index.html` | `1.12 kB` | `0.58 kB` | Entry HTML & font preconnects |
| `dist/assets/index-*.css` | `44.58 kB` | `9.57 kB` | Design tokens, Tailwind v4 utilities, responsive rules |
| `dist/assets/index-*.js` | `351.67 kB` | `107.06 kB` | Core React 19 shell, router, TanStack Query, workspace context |
| `dist/assets/TaskWorkspace-*.js` | `12.93 kB` | `4.47 kB` | Lazy-loaded assignment desk & submission pipeline |
| `dist/assets/VoicePage-*.js` | `8.56 kB` | `3.36 kB` | Lazy-loaded 4-role LiveKit voice meeting room UI |
| `dist/assets/ChatPage-*.js` | `6.59 kB` | `2.84 kB` | Lazy-loaded SSE coworker chat channels |
| `dist/assets/PerformancePage-*.js` | `5.65 kB` | `2.30 kB` | Lazy-loaded skill matrix & evaluation history |
| `dist/assets/Assessment-*.js` | `3.81 kB` | `1.42 kB` | Shared 6-category rubric visualization |
| `dist/assets/ProfilePage-*.js` | `2.33 kB` | `1.09 kB` | Lazy-loaded developer profile settings |
| `dist/assets/markdown-*.js` | `355.75 kB` | `108.49 kB` | Isolated Markdown + syntax highlighting chunk |
| `dist/assets/recharts-*.js` | `400.00 kB` | `110.06 kB` | Isolated Recharts visualization engine chunk |
| `dist/assets/livekit-*.js` | `591.95 kB` | `156.97 kB` | Isolated LiveKit WebRTC client chunk |

