# Agent Replacement and Integration Guide

## 1. Modular Boundary

Each teammate owns their role directory under `agents/<role>/`:
- `agents/client/` — Mohamed Mahmoud
- `agents/pm/` — Salma
- `agents/senior/` — Ali
- `agents/qa/` — Ziad

The core orchestrator, FastAPI backend, and Voice Engine interact **only** with `agents/<role>/entrypoint.py`. No external module imports internal files such as `agents/<role>/prompts.py`, custom graphs, or helper modules.

## 2. Step-by-Step Replacement Process

1. **Open your assigned agent directory** (`agents/<role>/`).
2. **Add or update internal modules** (e.g., `graph.py`, `prompts.py`, `tools.py`, `state.py`).
3. **Preserve the public entrypoint** in `agents/<role>/entrypoint.py`:
   ```python
   from typing import AsyncIterator
   from core.contracts import AgentRequest, AgentResult, AgentStreamEvent
   from services.agent_services import AgentServices

   async def stream(request: AgentRequest, services: AgentServices) -> AsyncIterator[AgentStreamEvent]:
       ...

   async def run(request: AgentRequest, services: AgentServices) -> AgentResult:
       ...
   ```
4. **Use the shared request and response contracts** defined in [core/contracts.py](file:///d:/Competitions/AOU/Multi-Agent-System/core/contracts.py) (`OUTPUTS[role]`).
5. **Use authorized shared services** via the injected `services: AgentServices` instance:
   - `services.context()` — Company policies, scenario context, project base commit, requirements, and tasks (`client`, `pm`, `senior`, `qa`).
   - `services.history()` — Recent conversation turns for the current role (`client`, `pm`, `senior`, `qa`).
   - `services.reports()` — QA and Senior review summaries for the active submission (`pm`, `senior`, `qa`).
   - `services.submission_content()` — Normalized text or PyMuPDF-extracted PDF content and extraction metadata (`pm`, `senior`, `qa`).
   - `await services.tree()` — List repository file paths at the pinned commit (`senior`, `qa`).
   - `await services.read_file(path)` — Read source file content at the pinned commit (`senior`, `qa`).
   - `services.create_task(title, priority)` — Create task during `session_created` onboarding (`pm` only).
6. **Verify runtime replacement in registry**:
   ```python
   from core.registry import default_registry
   from agents.senior import entrypoint as custom_senior

   registry = default_registry()
   registry.register("senior", custom_senior, replace=True)
   ```
7. **Run contract and live integration tests**:
   ```powershell
   $env:RUN_DATABASE_TESTS='1'
   .\.venv\Scripts\python.exe -m pytest -v
   .\.venv\Scripts\python.exe -m scripts.verify_agents
   ```
