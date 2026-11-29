---
trigger: always_on
description: Consult the graphify knowledge graph at graphify-out/ for codebase and architecture questions.
---

## graphify

This project has a code-only AST knowledge graph at `graphify-out/graph.json` and `graphify-out/GRAPH_REPORT.md` (currently **82 code files · 516 nodes · 1,570 edges · 34 communities**).

Rules:
- Before scanning the repository, consult `AGENTS.md` and `docs/HANDOVER.md`, then query Graphify for code navigation and dependency impact analysis.
- When `graphify-out/graph.json` exists, run `graphify query "<question>"` (CLI) or `query_graph` (MCP). Use `graphify path "<A>" "<B>"` / `shortest_path` for relationships and `graphify explain "<concept>"` / `get_node` for focused concepts and inbound/outbound dependencies.
- Use dependency and impact analysis (`graphify explain "<module_or_symbol>"`) before modifying shared contracts (`core/contracts.py`), database models (`database/models.py`), orchestration (`core/orchestrator.py`), or the Voice Engine (`voice/voice_engine.py`).
- Because the graph was built with **code-only extraction**, Markdown documentation files are not embedded as nodes in `graphify-out/graph.json`; read relevant Markdown files in `docs/` (`docs/HANDOVER.md`, `docs/IMPLEMENTATION_STATUS.md`, `docs/DECISIONS.md`, `docs/ARCHITECTURE.md`) directly.
- Read `graphify-out/GRAPH_REPORT.md` only for high-level community hubs, god nodes, and broad architecture review when `query`/`path`/`explain` do not surface enough context.
- After modifying any code files in a session, run `graphify update .` to keep `graphify-out/graph.json` and `graphify-out/GRAPH_REPORT.md` current (AST-only, zero API cost), and update the node/edge/community counts in `docs/HANDOVER.md` and `docs/IMPLEMENTATION_STATUS.md` if they change.
