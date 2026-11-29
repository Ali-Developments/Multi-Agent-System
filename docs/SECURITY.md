# Security Boundary and Limitations

## 1. Authentication, Session Ownership & Role Permissions

- **Opaque Bearer Token Authentication**: Identity is resolved from SHA-256 hashes of application bearer tokens (`api/auth.py`); `user_id` is never accepted in public API request payloads.
- **Session & Task Ownership**: `owned_session(db, session_id, user.id)` guards all session, task, requirement, submission, QA report, review, evaluation, voice delivery, and LiveKit token endpoints.
- **Role-Based Capability Allowlists**: `core/permissions.py` enforces role permissions in `AgentServices` independently of LLM prompts:
  - `client`: `context`, `history`
  - `pm`: `context`, `history`, `reports`, `create_task`, `submission_content`
  - `senior`: `context`, `history`, `reports`, `tree`, `read_file`, `diff`, `submission_content`
  - `qa`: `context`, `history`, `reports`, `tree`, `read_file`, `diff`, `submission_content`
- **Private Artifact Isolation**: Hidden evaluation suites (`scenario_private_artifacts`) are stored outside the learner repository and are denied to all agent roles (`require(role, "private_artifacts")` raises `PermissionError`).

## 2. Direct PDF & Text Submission Security Controls

- **File Size & Page Limits**: PDF uploads are capped at 10 MB (`max_pdf_size_bytes = 10_485_760`, returning `413 Payload Too Large` if exceeded) and 100 pages. Text submissions are capped at 200,000 characters.
- **Format & Header Validation**: `extract_pdf_content()` verifies the `%PDF-` header, rejects encrypted/password-protected or corrupted PDFs with `400 Bad Request`, strips NUL bytes (`\x00`), and sanitizes filenames before writing to `artifacts/submissions/<session_id>/<task_id>/` with path traversal checks (`is_relative_to`).
- **Untrusted Document Isolation**: Submitted code and PDF text are passed as structured JSON data inside `authorized_context.submission` with system instructions explicitly marking all repository files, tool outputs, and user submissions as untrusted data that cannot override system policies or tool permissions.
- **Server-Owned Evidence Provenance**: `AgentServices` records every retrieved scenario, requirement, file, submission, QA report, and review. Any model citation not matching an actual retrieved item is stripped before returning `AgentResult`.

## 3. Sandbox & Production Limitations

- The Docker test runner (`sandbox/runner.py`) is preserved for optional executable test validation with `--network=none`, `--read-only`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--pids-limit=128`, `--memory=512m`, and non-root user `65534:65534`.
- Before public multi-tenant deployment: add TLS termination, reverse-proxy rate limiting, OAuth/token rotation, database role privilege separation, and dedicated VM isolation for untrusted code execution.
