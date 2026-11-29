# Team Ownership and Integration Guide

## 1. Confirmed Team Responsibilities

| Teammate | Ownership & Modules |
|---|---|
| **Ali** | Joint architecture lead, Senior Software Engineer Agent (`agents/senior/`), shared contracts (`core/`), and Egyptian Arabic Voice Engine integration (`voice/`) |
| **Ziad** | Joint architecture lead, QA Engineer Agent (`agents/qa/`), execution & document verification tools, evaluation rubric service (`services/evaluation_service.py`), and system-wide reliability |
| **Salma** | Project Manager Agent (`agents/pm/`), task breakdown, and revision/completion lifecycle communication |
| **Mohamed Mahmoud** | Client Agent (`agents/client/`), scenario requirement explanations, and business clarifications |
| **Full-Stack Owner (previously assigned to Salah)** | FastAPI backend routes (`main.py`, `api/`), database integration, and frontend application |

## 2. How Each Teammate Integrates Their Agent

1. **Open your assigned agent directory**:
   - `agents/client/` (Mohamed Mahmoud)
   - `agents/pm/` (Salma)
   - `agents/senior/` (Ali)
   - `agents/qa/` (Ziad)
2. **Add or update your internal implementation**:
   - You may create `graph.py`, `prompts.py`, `tools.py`, `state.py`, or domain helper modules inside your role folder.
3. **Preserve the public entrypoint (`agents/<role>/entrypoint.py`)**:
   - Keep `async def run(request: AgentRequest, services: AgentServices) -> AgentResult` and `async def stream(request: AgentRequest, services: AgentServices) -> AsyncIterator[AgentStreamEvent]`.
4. **Use the shared request and response contracts (`core/contracts.py`)**:
   - Validate your structured output against `ClientOutput`, `PMOutput`, `SeniorOutput`, or `QAOutput`.
5. **Use authorized shared services (`services: AgentServices`)**:
   - Retrieve project/scenario data via `services.context()`, chat history via `services.history()`, QA/review reports via `services.reports()`, normalized PDF/text submissions via `services.submission_content()`, and pinned repository source files via `await services.tree()` and `await services.read_file(path)`.
6. **Run contract and integration tests**:
   ```powershell
   $env:RUN_DATABASE_TESTS='1'
   .\.venv\Scripts\python.exe -m pytest -v
   .\.venv\Scripts\python.exe -m scripts.verify_agents
   ```
7. **Replace the functional baseline without editing unrelated modules**:
   - Because `core/registry.py` imports only `agents/<role>/entrypoint.py`, replacing your role's internal implementation requires zero edits to other agents, the voice engine, or FastAPI routes.

## 3. Shared Files Requiring Coordination Before Modification

Coordinate with **Ali** and **Ziad** before modifying:
- `core/contracts.py`, `core/permissions.py`, `core/policies.py`, `core/orchestrator.py`, `core/registry.py`, `core/state.py`
- `services/agent_services.py`, `services/agent_runtime.py`, `services/submission_service.py`, `services/evaluation_service.py`
- `database/models.py` and `database/migrations/`
- `main.py` and `api/schemas.py`
