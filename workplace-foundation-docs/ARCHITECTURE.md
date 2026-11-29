# Architecture and ownership

## Design
Modular monolith for the application and agent system; separate local LiveKit/GPU voice worker. One public agent service for text, voice and authenticated workflow events. No mandatory LLM router when the target role is known. No agent imports another agent's internal modules.

```mermaid
flowchart TD
    UI[Frontend / CLI] --> API[Backend API]
    VOICE[Voice Engine worker] --> API
    GH[GitHub webhooks] --> API
    API --> S[Agent Service]
    S --> G[LangGraph orchestrator]
    G --> C[Client entrypoint]
    G --> P[PM entrypoint]
    G --> E[Senior entrypoint]
    G --> Q[QA entrypoint]
    C --> T[Authorized services]
    P --> T
    E --> T
    Q --> T
    T --> DB[(PostgreSQL)]
    T --> R[GitHub repository API]
    T --> X[Isolated test runner]
```

## Suggested structure
```
workplace-simulator/
  core/                 # contracts, state, registry, orchestrator, policies
  agents/
    client/entrypoint.py
    pm/entrypoint.py
    senior/entrypoint.py
    qa/entrypoint.py
  services/             # projects, tasks, requirements, GitHub, history, assessment
  voice/                # voice_engine.py, worker, adapters, config
  database/             # models, repositories, migrations
  api/                  # routes, auth, webhooks, stream endpoints
  data/                 # public catalog, scenarios, rubrics, seed manifests
  sandbox/              # controlled runner, no secrets
  tests/                # contracts, workflows, real integration checks
  docs/                 # implementation documentation and ADRs
  scripts/              # setup, seeding, validation
  main.py
  .env.example
  README.md
```
Each agent package can have its own graph.py, prompts.py, tools.py, state.py, logic and tests. Only entrypoint.py is the integration boundary. Register once in the central registry. Replace internal code without changing the public contract. Shared contract changes require team agreement and tests.

## Workflows
Chat: validate session and role, invoke only the selected agent, stream public text, finalize outcome. A voice interruption cancels or invalidates the conversation generation, not an already committed task mutation or independent QA job.

Task: approved requirements -> PM assignment -> human work -> PR event -> real QA -> Senior review -> PM transition -> final evaluation. Failure leads to revision, not automatic completion. Bind QA and review to exact head commit and requirements version; reject stale results. Use short event-driven graph runs, durable database state, idempotent events and a persistent job queue for long QA work. No LLM waiting for hours while humans code.

## State and authority
PostgreSQL owns durable business state; GitHub owns repository content; LangGraph owns execution state. Store IDs in the graph, not whole repositories, credentials or duplicated authoritative histories. Backend enforces permissions and transition rules; agents propose actions through typed, authorized tools. Use real baseline role implementations if team modules are unavailable. No fake agent responses or mock runtime data.
