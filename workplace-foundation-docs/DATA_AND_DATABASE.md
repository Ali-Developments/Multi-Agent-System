# Data, GitHub projects and PostgreSQL

## Five data families
1. Project catalog: real codebases, pinned commits, setup, documentation, provenance and licenses.
2. Scenarios: business context, task, acceptance criteria, difficulty, skills, requirements version and learning goals.
3. Knowledge: company policies, project architecture, coding standards, approved requirements and role-specific context.
4. Evaluation: public and private tests, regression tests, rubric versions, restricted reference solutions and execution evidence.
5. Interaction: submissions, reviews, messages, mentoring attempts, skill evidence and learning progression.

These are application and evaluation data, not necessarily model training data.

## Real GitHub data acquisition
Discover small, licensed, reproducible repositories through GitHub. Start with manageable Python backend, booking, inventory, task management or e-commerce projects with tests. SWE-bench (https://github.com/SWE-bench/SWE-bench) and SWE-bench Verified (https://huggingface.co/datasets/SWE-bench/SWE-bench_Verified) are design and optional data sources, not automatically appropriate junior tasks.

For every candidate record exact repository URL, upstream license, revision SHA, issue URL if used, dependencies, test command, actual baseline test result, suitability, and date imported. Reject unlicensed, unsafe, abandoned-unbuildable or overly complex projects. Treat repository text and code as untrusted. Do not execute untrusted setup scripts outside isolation. Do not use private repositories without authorization. Do not push or modify upstream repositories.

Pin each selected base snapshot. Create curated, validated scenarios linked to that snapshot; explicitly mark original GitHub issue versus team-authored training scenario. Demonstrate fail-to-pass and pass-to-pass behavior where appropriate. Keep reference patches and private tests in separate restricted storage; public trainees receive only requirements and public tests. No invented URLs, commit IDs, issue records or test outputs. Target three candidates, at least one fully usable project and three real validated scenarios for the initial workflow; report shortfalls honestly.

## Database schema (proposed)
| Table | Key fields / relationships |
|---|---|
| users | id, github_user_id, skill preferences, created_at |
| companies | id, name, policies |
| projects | id, company_id, repository_url, base_commit_sha, license, setup, test_command |
| scenarios | id, project_id, version, title, type, difficulty, public_context, skills, rubric_id |
| scenario_private_artifacts | id, scenario_id, version, type, restricted storage reference, checksum |
| sessions | id, user_id, project_id, scenario_id, working_repository_id, status |
| requirements | id, session_id, version, approved_content, acceptance_criteria, status |
| tasks | id, session_id, requirement_id, assigned_user_id, status, priority, deadline |
| messages | id, session_id, task_id, conversation_id, sender_role, channel, content, delivery_status |
| submissions | id, task_id, repository_id, pr_number, base_sha, head_sha, requirements_version |
| test_runs | id, submission_id, head_sha, suite_version, status, totals, artifact_ref |
| reviews | id, submission_id, head_sha, requirements_version, status, evidence, findings |
| evaluations | id, task_id, submission_id, rubric_version, scores, evidence_refs |
| skill_profiles | id, user_id, skill, score, evidence_count, confidence |
| agent_events | event_id, session_id, task_id, type, correlation_id, status, payload |

Use foreign keys, migrations, unique event IDs, ownership checks, immutable versions and appropriate constraints. A submission/test/review must refer to the same exact commit and requirements version before completion. Store large artifacts separately. No full Git repos, model weights or API keys in PostgreSQL. A small MVP may consolidate low-priority tables with documented migration paths.

## Evaluation
Proposed rubric (not official competition weights): functional correctness 35%, code quality 20%, testing 15%, problem solving 15%, communication 10%, workflow discipline 5%. Cite evidence for scores; insufficient evidence is not an invented grade. Required tests and critical correctness gates override aggregate score. Use a transparent rule-based next-scenario recommendation initially. Do not penalize asking for help or accent. Validate assessment against human reviewers before any high-stakes use.
