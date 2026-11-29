# Data Strategy and Real GitHub Project Catalog

## 1. GitHub as a Read-Only Knowledge Source

In the current MVP architecture, GitHub serves as an authoritative, read-only source of real software engineering projects, source files, commit trees, licenses, and test suites. Learners do **not** need to connect a GitHub account, fork a repository, or open a GitHub Pull Request to complete tasks.

All GitHub API calls are encapsulated in [services/github_service.py](file:///d:/Competitions/AOU/Multi-Agent-System/services/github_service.py), which:
- Enforces `owner/repository` and 40-character hexadecimal commit SHA validation.
- Disables HTTP redirects and restricts file reads to regular source files under 100 KB.
- Uses local pinned snapshots under `artifacts/imports/<project_id>/` and `artifacts/qa-build/snapshot/` when available to avoid unnecessary network round-trips and rate limits while preserving exact commit provenance.

## 2. Imported Open-Source Project Candidates

Three real, MIT-licensed open-source repositories were imported via [scripts/import_github_projects.py](file:///d:/Competitions/AOU/Multi-Agent-System/scripts/import_github_projects.py) and persisted in PostgreSQL (`projects` table) and `data/manifests/`:

| Project ID | Repository | Pinned Base Commit SHA | License | Languages | Validation Status |
|---|---|---|---|---|---|
| `5c266f38-f9d3-532a-8cdf-ef459dce4c76` | `msiemens/tinydb` | `811910ccf6eeb84a76bf5fdd8ce36800737edf22` | MIT | Python | **passed** (233 upstream tests in 2.288s) |
| `f5eced0a-df1c-5e6e-9df4-4e16e72676e0` | `miguelgrinberg/microblog` | `a975ef64864354867c88e0ed3a17ba7d17dca752` | MIT | Python, HTML, Mako, Dockerfile, Shell | `pending` (catalog candidate) |
| `097359ed-6272-51f1-a87a-221836488325` | `fastapi/full-stack-fastapi-template` | `f8c6c147b12bb1c4d3253cc1b06f8b5ef81b10dd` | MIT | TypeScript, Python, HTML, CSS, Dockerfile | `pending` (catalog candidate) |

## 3. Validated Training Scenarios (`msiemens/tinydb`)

Three curated training scenarios are linked to `msiemens/tinydb` at commit `811910ccf6eeb84a76bf5fdd8ce36800737edf22` and stored in `data/scenarios/` and PostgreSQL (`scenarios` table):

1. **Add a non-destructive default update operation (`setdefault`)**
   - **Scenario ID**: `344c3c04-b91e-57bd-b2fd-cbd530f6467f`
   - **Target File**: `tinydb/operations.py` & `tests/test_operations.py`
   - **Acceptance Criteria**:
     - `setdefault(field, value)` returns an in-place transform closure.
     - Existing values, including `None` and `False`, are preserved.
     - Missing fields are initialized; unrelated fields are preserved.
   - **Validation**: Verified fail-to-pass in isolated Docker image `sha256:48159dcba5e4a8bf04c861d530baaf22e1b174a02e40bfed8fe32889c56608fc` (239 total tests: baseline 6 failures -> reference 0 failures).

2. **Add a numeric division update operation (`divide`)**
   - **Scenario ID**: `f1c0ec03-2223-5454-8e41-15e876b92d65`
   - **Acceptance Criteria**:
     - `divide(field, divisor)` returns an in-place transform.
     - Integer and fractional divisors work using Python true division.
     - Zero division raises `ZeroDivisionError` without mutating the document.
   - **Validation**: Verified fail-to-pass (237 total tests: baseline 4 failures -> reference 0 failures).

3. **Add a numeric multiplication update operation (`multiply`)**
   - **Scenario ID**: `dda092a8-d484-5cc7-a52f-445fcfee81a8`
   - **Acceptance Criteria**:
     - `multiply(field, factor)` returns an in-place transform.
     - Integer and fractional factors work.
     - Missing fields raise `KeyError`; unrelated fields are unchanged.
   - **Validation**: Verified fail-to-pass (237 total tests: baseline 4 failures -> reference 0 failures).

## 4. Provenance and Boundary Rules

- **No Host Execution of Imported Code**: Imported repository code is never executed directly on the host machine.
- **Private Artifacts Separation**: Hidden evaluation suites (`scenario_private_artifacts`) are stored outside the repository and cannot be accessed by any agent tool (`require(role, "private_artifacts")` is denied for all roles).
- **Server-Owned Citations**: `AgentServices` tracks every scenario, requirement, file, submission, QA report, and review retrieved during an agent run and discards any hallucinated citations not in the retrieved evidence set.

