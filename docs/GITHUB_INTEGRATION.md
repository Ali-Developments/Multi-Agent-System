# Read-Only GitHub Integration

`GitHub` ([services/github_service.py](file:///d:/Competitions/AOU/Multi-Agent-System/services/github_service.py)) fixes the API host (`https://api.github.com`), validates `owner/repository` and full 40-character commit SHAs, disables HTTP redirects, and limits source file reads to regular files under 100 KB.

## 1. Repository Catalog & Pinned Snapshots

The importer ([scripts/import_github_projects.py](file:///d:/Competitions/AOU/Multi-Agent-System/scripts/import_github_projects.py)) resolves the repository's default branch commit SHA, inspects metadata, SPDX license, languages, and file trees, and writes public JSON manifests to `data/manifests/` plus pinned tree/document snapshots under `artifacts/imports/<project_id>/`.

Three real open-source repositories are imported and persisted in PostgreSQL (`projects`):
- `msiemens/tinydb` (`811910ccf6eeb84a76bf5fdd8ce36800737edf22`, MIT) — Fully validated with 233 passing upstream tests and 3 curated training scenarios (`setdefault`, `divide`, `multiply`).
- `miguelgrinberg/microblog` (`a975ef64864354867c88e0ed3a17ba7d17dca752`, MIT) — Catalog candidate.
- `fastapi/full-stack-fastapi-template` (`f8c6c147b12bb1c4d3253cc1b06f8b5ef81b10dd`, MIT) — Catalog candidate.

## 2. Role in the Direct Submission Architecture

- **No GitHub Account or PR Required for Learners**: Developers create accounts locally (`python -m scripts.create_user`), start sessions directly against a validated scenario (`POST /sessions` with `{"scenario_id": "..."}`), and submit their solutions as Text (`POST /tasks/{task_id}/submissions/text`) or PDF (`POST /tasks/{task_id}/submissions/pdf`).
- **Repository-Aware Agent Tools**: When the Senior Engineer or QA Engineer calls `repository_tree` or `read_file`, `AgentServices` reads from the pinned snapshot (`artifacts/qa-build/snapshot/` or `artifacts/imports/<project_id>/`) or queries the GitHub API at the exact `base_sha` (`811910ccf6eeb84a76bf5fdd8ce36800737edf22`) and records a server-owned `file` citation (`https://github.com/msiemens/tinydb/blob/<sha>/<path>`).
- **Optional Legacy PR Adapter**: The legacy PR submission endpoint (`POST /tasks/{task_id}/submissions`) and signed webhook handler (`POST /webhooks/github`) remain isolated for optional future use without complicating the direct Text/PDF MVP workflow.
