# AGENTS.md — Shared Coding Agent Instructions & Project Memory Protocol

This file is the authoritative entry point for **OpenAI Codex**, **Google Antigravity**, and any other coding agent operating in `D:\Competitions\AOU\Multi-Agent-System` (`Ali-Developments/Multi-Agent-System`).

**DO NOT explore the codebase blindly or rebuild working components.** Follow the shared handover protocol below before reading or editing code.

---

## 1. Mandatory Pre-Session Handover Protocol

Before starting any task, every coding agent MUST execute these steps in order:

1. **Read concise handover documentation**:
   - Read `AGENTS.md` (this file).
   - Read [`docs/CODEX_HANDOVER.md`](docs/CODEX_HANDOVER.md) and [`docs/HANDOVER.md`](docs/HANDOVER.md) for the complete architecture map, implementation history, verified runtime evidence, and ordered next tasks.
   - Read [`docs/IMPLEMENTATION_STATUS.md`](docs/IMPLEMENTATION_STATUS.md) and [`docs/DECISIONS.md`](docs/DECISIONS.md) to confirm verified vs. unverified functionality and architectural decisions.
2. **Identify current Git branch, commit, and local uncommitted changes**:
   - Run `git status` and `git log -n 3 --oneline` (and `git diff --stat` if uncommitted changes exist).
   - Never run destructive Git commands (`git reset --hard`, `git clean -fd`, force checkout, or force push).
   - Treat the local working tree and local Graphify index (`graphify-out/graph.json`) as authoritative for uncommitted local changes; the hosted Graphify Cloud graph reflects only the latest pushed GitHub commit.
3. **Recall relevant Graphify repository memory & query the knowledge graph**:
   - If connected to Graphify Cloud MCP (`https://api.graphify.com/mcp`) for `Ali-Developments/Multi-Agent-System`, call `recall` to retrieve stored architectural decisions and project context.
   - Use local Graphify (`graphify query "<question>"`, `graphify explain "<symbol>"`, `graphify path "<A>" "<B>"`) or the local `graphify` MCP server (`query_graph`, `get_node`, `shortest_path`, `get_neighbors`, `graph_stats`) against `graphify-out/graph.json` (**82 code files · 516 nodes · 1,570 edges · 34 communities**).
   - Because `graphify-out/graph.json` uses **code-only AST extraction**, read Markdown documentation under `docs/` separately when prose details are needed.
4. **Inspect only the relevant source files** identified by Graphify and the handover docs before editing.

---

## 2. Mandatory Post-Milestone & Knowledge Synchronization Protocol

Do **not** wait until the end of a long session to record progress (usage or context limits may interrupt a session at any time). After every meaningful implementation milestone:

1. **Run automated tests and linter**:
   ```powershell
   $env:RUN_DATABASE_TESTS='1'
   .\.venv\Scripts\python.exe -m pytest -v
   python -m ruff check core services agents database api sandbox scripts voice tests main.py
   ```
2. **Refresh the local Graphify index when source files change** (AST-only, zero API cost):
   ```powershell
   graphify update .
   ```
3. **Update shared Markdown memory**:
   - Update [`docs/HANDOVER.md`](docs/HANDOVER.md) and [`docs/CODEX_HANDOVER.md`](docs/CODEX_HANDOVER.md).
   - Update [`docs/IMPLEMENTATION_STATUS.md`](docs/IMPLEMENTATION_STATUS.md) and [`docs/CHANGELOG.md`](docs/CHANGELOG.md).
   - Record new architectural or schema decisions in [`docs/DECISIONS.md`](docs/DECISIONS.md).
4. **Synchronize GitHub & Graphify Cloud Memory (Only When Authorized)**:
   - When authorized to commit and push, push reviewed changes to `Ali-Developments/Multi-Agent-System` (`main` branch) so Graphify Cloud re-indexes the repository.
   - Because code indexing does not automatically extract prose architectural decisions into Graphify Memory, explicitly save new architectural decisions using Graphify Cloud's `remember` tool (one focused decision per record, referencing relevant files/commits) and verify with `recall`.

---

## 3. Core Architectural Invariants (Do Not Violate)

1. **Modular Agent Entrypoints**:
   - The four workplace coworkers expose strict public entrypoints:
     - `agents/client/entrypoint.py` (Owner: Mohamed Mahmoud)
     - `agents/pm/entrypoint.py` (Owner: Salma)
     - `agents/senior/entrypoint.py` (Owner: Ali)
     - `agents/qa/entrypoint.py` (Owner: Ziad)
   - Each entrypoint must expose `async def run(request: AgentRequest, services: AgentServices) -> AgentResult` and `def stream(request: AgentRequest, services: AgentServices) -> AsyncIterator[AgentStreamEvent]`.
   - Core orchestration (`core/orchestrator.py`) and FastAPI (`main.py`) must never import internal agent modules.
2. **No Mock Runtime Agents**:
   - Every runtime agent calls the configured OpenAI-compatible LLM (`openai/gpt-oss-20b` via Groq by default) and uses authorized `AgentServices` tools. Never introduce offline scripted responses or fake evaluation scores.
3. **Direct Text and PDF Task Submissions (No Mandatory GitHub PRs)**:
   - Learners submit solutions directly via `POST /tasks/{task_id}/submissions/text` or `POST /tasks/{task_id}/submissions/pdf` (parsed with **PyMuPDF / `fitz`** in `services/submission_service.py`).
   - GitHub (`services/github_service.py`) is an authoritative **read-only project knowledge source** (`msiemens/tinydb`, `miguelgrinberg/microblog`, `fastapi/full-stack-fastapi-template`). Never require a learner GitHub fork or PR URL for the MVP workflow.
4. **Real PostgreSQL Persistence**:
   - PostgreSQL 17 runs on `127.0.0.1:55432` (`multi-agent-system-postgres-1`). SQLite is rejected by `core/config.py`.
   - Schema changes require a new Alembic migration (`database/migrations/versions/`) — never edit frozen migration `0001_foundation.py`.
5. **Independent Egyptian Arabic Voice Engine**:
   - `voice/voice_engine.py` is the single public facade. Role agents must never import LiveKit, STT, or TTS libraries.
   - Preserve the approved VoiceTut configuration: `masterofaudio2077/voicetut-egyptian-tashkeel`, reference speaker `Abdelrahman`, `32` inference steps, guidance scale `2.0`, cached `VoiceClonePrompt`, natural sentence-only segmentation (`. ! ? ؟ \n`), and the existing isolated GPU Python interpreter. Never redownload model checkpoints.
6. **Git & GitHub Safety**:
   - Never commit or push automatically without explicit user authorization.
   - Never commit `.env`, API keys, model weights (`models/`), runtime submission files (`artifacts/`), audio outputs (`*.wav`), or private evaluation suites (`private/`).
