# Project Changelog (`docs/CHANGELOG.md`)

All notable implementation milestones across OpenAI Codex and Google Antigravity sessions are recorded here.

---

## [2026-11-29] — Phase 3: Shared Coding Agent Memory, Graphify MCP Verification & Handover Finalization (Antigravity)
- **Shared Agent Rules & Handover Protocol**:
  - Created [`AGENTS.md`](../AGENTS.md), [`.agents/rules/project_memory.md`](../.agents/rules/project_memory.md), and updated [`.agents/rules/graphify.md`](../.agents/rules/graphify.md).
  - Created persistent project memory files: [`docs/HANDOVER.md`](HANDOVER.md), [`docs/DECISIONS.md`](DECISIONS.md), and [`docs/CHANGELOG.md`](CHANGELOG.md), and updated [`docs/IMPLEMENTATION_STATUS.md`](IMPLEMENTATION_STATUS.md).
- **Graphify MCP & CLI Verification**:
  - Verified local Graphify `v0.9.123` CLI and JSON-RPC stdio MCP server (`graphify.serve`) against `graphify-out/graph.json` (**82 code files · 516 nodes · 1,570 edges · 34 communities · 0 import cycles**).
  - Verified all 13 MCP tools (`query_graph`, `affected`, `get_node`, `get_section`, `get_neighbors`, `get_community`, `god_nodes`, `graph_stats`, `shortest_path`, `import_cycles`, `list_prs`, `get_pr_impact`, `triage_prs`) and traced `submission_service.py` $\rightarrow$ `submission_graph()` $\rightarrow$ `workflow_agent()` $\rightarrow$ `agents/{qa,senior,pm}/entrypoint.py`.
- **Safe Git Tracking Strategy**:
  - Updated [`.gitignore`](../.gitignore) to protect credentials, weights, runtime artifacts, audio files, and Graphify caches while allowing `AGENTS.md`, `.agents/rules/`, `docs/`, and curated `graphify-out/{graph.json,GRAPH_REPORT.md,manifest.json}` to be tracked when the team initializes Git.

---

## [2026-11-29] — Phase 2: Direct Text/PDF Submission Migration & Live End-to-End Verification (Antigravity)
- **Database Migration `0002_direct_submissions.py`**:
  - Added direct submission columns (`user_id`, `session_id`, `submission_type`, `text_content`, `file_path`, `extracted_content`, `extraction_status`, `extraction_metadata`, `requirements_version`, `attempt_number`, `status`, `submitted_at`, `reviewed_at`) to `submissions`.
  - Made GitHub PR fields (`repository_id`, `repository`, `pr_number`, `url`, `base_sha`, `head_sha`), `users.github_login`, and `sessions.working_repository` nullable.
  - Added `uq_submissions_task_attempt` unique constraint and expanded `ck_tasks_status` check constraint on `tasks`.
- **Direct Submission Service ([`services/submission_service.py`](../services/submission_service.py))**:
  - Implemented PyMuPDF (`fitz`) PDF parsing (`extract_pdf_content`), file size/header/page validation, controlled storage under `artifacts/submissions/<session_id>/<task_id>/`, and full submission lifecycle functions (`create_text_submission`, `create_pdf_submission`, `get_submission`, `get_submission_content`, `list_task_submissions`, `process_submission`, `update_submission_status`, `create_revision`).
- **LangGraph Orchestrator & Contracts ([`core/orchestrator.py`](../core/orchestrator.py), [`core/contracts.py`](../core/contracts.py), [`core/policies.py`](../core/policies.py))**:
  - Extended `QAOutput` with `verdict`, `evaluation_methods`, and `findings` (`QAFinding` with `evaluation_method` and `evidence_type`).
  - Updated `submission_graph` so direct text and PDF submissions run through QA Agent $\rightarrow$ Senior Engineer Agent $\rightarrow$ Deterministic Transition & Evaluation $\rightarrow$ PM Agent.
  - Updated `AgentServices` (`services/agent_services.py`) to expose `submission_content()` and read local pinned repository snapshots before remote GitHub API fallback.
- **Evaluation Service ([`services/evaluation_service.py`](../services/evaluation_service.py))**:
  - Implemented 6-category weighted rubric scoring (`functional_correctness` 35%, `code_quality` 20%, `testing` 15%, `problem_solving` 15%, `communication` 10%, `workflow_discipline` 5%) with explicit `document_assessed_unexecuted` vs. `observed_suite_only` distinction and automatic `SkillProfile` updates.
- **FastAPI Endpoints ([`main.py`](../main.py), [`api/schemas.py`](../api/schemas.py))**:
  - Added `POST /tasks/{task_id}/submissions/text`, `POST /tasks/{task_id}/submissions/pdf`, `GET /submissions/{submission_id}`, and `GET /tasks/{task_id}/submissions`, and enriched `GET /submissions/{submission_id}/qa`, `GET /submissions/{submission_id}/review`, and `GET /tasks/{task_id}/evaluation`.
- **Live E2E & Voice Verification**:
  - Seeded `Company` (`Nile Software Systems (Virtual Workplace)`), verified all 3 GitHub projects and 3 TinyDB scenarios in PostgreSQL, executed the full direct text + PDF revision/approval workflow (`artifacts/live-agents.json`), verified Senior Agent voice streaming and GPU VoiceTut WAV synthesis (`artifacts/tts-verification.json`, `artifacts/senior-voice.wav`), and expanded the automated test suite to **38 passing tests** (`0` warnings/errors in `ruff`).

---

## [2026-11-29] — Phase 1: Initial Foundation Implementation (OpenAI Codex)
- Implemented initial modular monolith layout (`core/`, `database/`, `services/`, `agents/`, `api/`, `sandbox/`, `voice/`, `scripts/`, `tests/`, `docs/`).
- Configured PostgreSQL 17 Docker service on port `55432` and initial Alembic migration `0001_foundation.py`.
- Imported 3 real MIT-licensed GitHub repositories (`msiemens/tinydb`, `miguelgrinberg/microblog`, `fastapi/full-stack-fastapi-template`) and validated 3 TinyDB scenarios (`divide`, `multiply`, `setdefault`) in isolated Docker containers (`sha256:48159dcba5e4a8bf04c861d530baaf22e1b174a02e40bfed8fe32889c56608fc`).
- Integrated local `voice_agent/` and `models/voicetut_egyptian_tashkeel/` behind `voice/voice_engine.py` and verified initial 29 contract/security/database tests.

