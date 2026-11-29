# Implementation and acceptance plan

1. Inspect the existing local project, team code and environment. Preserve existing work and approved voice engine; document findings.
2. Agree on contracts, core layout, database ownership, role-specific permissions and API schemas. Create the registry, shared services and LangGraph event/chat workflows.
3. Use real GitHub sources to populate a provenance manifest, seed PostgreSQL and validate at least one real codebase and three curated scenarios. Keep all private tests and reference patches restricted.
4. Integrate existing teammate agents where available; otherwise build minimal functional LLM/tool-backed implementations under each role's stable entrypoint. Never substitute scripted responses or fake QA. Do not overwrite team work.
5. Add real repository reads, authenticated PR ingestion, exact commit testing, review and validated status transitions. Manual PR submission can be an MVP fallback if webhooks cannot run locally, but still use real GitHub data and real tests.
6. Expose text API and streaming interface, then integrate the local voice engine without changing the approved TTS quality. Provide a CLI or lightweight developer test UI only if needed; do not replace existing frontend.
7. Run real integration checks: scenario seed, client->PM task, Senior grounded mentoring, actual PR diff, failed then passing QA, revision loop, final assessment. Verify session isolation, duplicate events and stale commits. Test voice with one selected role. Never report unperformed tests as passing.
8. Write actual implementation-aligned documentation: README.md, docs/PROJECT_OVERVIEW.md, ARCHITECTURE.md, DATA_STRATEGY.md, DATABASE_SCHEMA.md, AGENT_INTEGRATION.md, API_CONTRACTS.md, WORKFLOW.md, VOICE_ENGINE.md, SECURITY.md, SETUP.md, TEAM_GUIDE.md, TESTING.md, IMPLEMENTATION_STATUS.md, and docs/agents/{client,pm,senior,qa}.md. Include Mermaid diagrams and exact startup commands.

## Acceptance gates
- Four registered functional agent modules (or clearly identified external blockers, not fake implementations).
- Actual licensed GitHub project provenance and validated runnable scenarios.
- Real PostgreSQL or explicitly configured persistent development database, migrations and seed script.
- A teammate can replace their agent through the entrypoint without modifying other agents.
- Text and voice access the same role and context. Changing the voice implementation does not require agent changes.
- Real test evidence, commit binding, validated task completion and audit trail.
- No credentials, private voice recordings, hidden evaluation answers or model weights committed to a public repo.
- Do not publish or push until explicitly authorized. Do not modify upstream GitHub projects. Report all unresolved credentials, licensing, sandbox or environment limitations.
