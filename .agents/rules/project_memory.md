---
trigger: always_on
description: Follow the shared coding agent memory and handover protocol across Codex, Antigravity, and other agents.
---

## Shared Project Memory & Automatic Handover Protocol

To make work seamlessly transferable between OpenAI Codex, Google Antigravity, and other coding agents without wasting context or repeating analysis:

### Before Starting Work
1. Read `AGENTS.md` at the repository root.
2. Read `docs/HANDOVER.md` for the latest implementation state, verified features, environment configuration, and next priorities.
3. Read `docs/IMPLEMENTATION_STATUS.md` and `docs/DECISIONS.md` when working on architecture, contracts, database schema, or evaluation rules.
4. Inspect `git status` and `git diff` (if Git is initialized) to understand uncommitted changes. Never discard existing work.
5. Check Graphify freshness and use `graphify query`, `graphify explain`, or `graphify path` (or Graphify MCP tools) to identify exact files and symbol dependencies before opening source files.

### After Every Meaningful Milestone
1. Run relevant tests (`$env:RUN_DATABASE_TESTS='1'; .\.venv\Scripts\python.exe -m pytest -v`) and linter (`python -m ruff check core services agents database api sandbox scripts voice tests main.py`).
2. Run `graphify update .` whenever Python source files are added or modified.
3. Update `docs/HANDOVER.md`, `docs/IMPLEMENTATION_STATUS.md`, and `docs/CHANGELOG.md` immediately after completing a milestone — do not wait until the end of a long session.
4. Record any architectural or contract decisions in `docs/DECISIONS.md`.
5. Never claim unverified functionality (such as physical human microphone/room listening) is verified unless actually performed.

