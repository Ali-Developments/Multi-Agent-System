# Graph Report - Multi-Agent-System  (2026-11-29)

## Corpus Check
- 82 files · ~28,491 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 4 file(s) not represented in the graph (top: (none) 2, .example 1, .ini 1)

## Summary
- 516 nodes · 1570 edges · 34 communities (10 shown, 24 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 121 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- main.py
- AgentServices
- models.py
- GitHub
- test_contracts.py
- schema_v1.py
- VoiceTutChunkedStream
- tts_adapter.py
- postgres
- TurnTracker
- VoiceEngine
- os
- asyncio
- ArabicEnglishSentenceStream
- VoiceTutWorkerClient
- ArabicEnglishSentenceTokenizer
- workplace-simulator

## God Nodes (most connected - your core abstractions)
1. `transaction()` - 61 edges
2. `AgentServices` - 43 edges
3. `GitHub` - 26 edges
4. `settings()` - 26 edges
5. `AgentRequest` - 25 edges
6. `submission_graph()` - 21 edges
7. `verify()` - 20 edges
8. `AgentResult` - 20 edges
9. `Submission` - 19 edges
10. `AgentStreamEvent` - 19 edges

## Surprising Connections (you probably didn't know these)
- `sessions()` --uses--> `SessionInput`  [INFERRED]
  main.py → api/schemas.py
- `submit_text()` --uses--> `TextSubmissionInput`  [INFERRED]
  main.py → api/schemas.py
- `submissions()` --uses--> `SubmissionInput`  [INFERRED]
  main.py → api/schemas.py
- `delivery()` --uses--> `DeliveryInput`  [INFERRED]
  main.py → api/schemas.py
- `voice_token()` --uses--> `VoiceInput`  [INFERRED]
  main.py → api/schemas.py

## Import Cycles
- None detected.

## Communities (34 total, 24 thin omitted)

### Community 0 - "main.py"
Cohesion: 0.09
Nodes (51): authenticated_user(), ChatInput, settings(), engine(), transaction(), now(), Submission, agent_request() (+43 more)

### Community 1 - "AgentServices"
Cohesion: 0.05
Nodes (41): run(), stream(), run(), stream(), run(), stream(), run(), stream() (+33 more)

### Community 2 - "models.py"
Cohesion: 0.10
Nodes (38): direct_graph(), onboard(), submission_graph(), load(), qa(), senior(), transition(), workflow_agent() (+30 more)

### Community 3 - "GitHub"
Cohesion: 0.07
Nodes (20): extract_snapshot(), parse_report(), Runner, main(), main(), import_project(), seed_company(), seed_projects() (+12 more)

### Community 4 - "test_contracts.py"
Cohesion: 0.09
Nodes (16): Settings, require(), execution_status(), AgentRegistry, default_registry(), test_commit_attempt_and_requirement_gates(), test_hidden_artifacts_are_not_a_capability(), test_real_runner_status_classification() (+8 more)

### Community 5 - "schema_v1.py"
Cohesion: 0.14
Nodes (19): Base, Company, Entity, Evaluation, Event, Message, PrivateArtifact, Project (+11 more)

### Community 7 - "tts_adapter.py"
Cohesion: 0.20
Nodes (3): log_metrics(), log_trace(), summarize_latencies()

### Community 8 - "postgres"
Cohesion: 0.12
Nodes (15): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, interval, retries, test, environment, healthcheck (+7 more)

### Community 10 - "VoiceEngine"
Cohesion: 0.06
Nodes (7): test_conversation_bridge_rejects_invalid_role(), test_voice_engine_streaming_completion_and_truncation_detection(), EgyptianWhisperSTT, ConversationBridge, entrypoint(), WorkplaceVoiceAgent, VoiceEngine

### Community 12 - "asyncio"
Cohesion: 0.67
Nodes (3): main(), claim_job(), finish_job()

## Knowledge Gaps
- **1 isolated node(s):** `workplace-simulator`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 144 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **24 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `transaction()` connect `main.py` to `AgentServices`, `models.py`, `GitHub`, `asyncio`?**
  _High betweenness centrality (0.050) - this node is a cross-community bridge._
- **Are the 20 inferred relationships involving `AgentServices` (e.g. with `run()` and `stream()`) actually correct?**
  _`AgentServices` has 20 INFERRED edges - model-reasoned connections that need verification._
- **What connects `workplace-simulator` to the rest of the system?**
  _1 weakly-connected nodes found - possible missing edges._
- **Should `main.py` be split into smaller, more focused modules?**
  _Cohesion score 0.08666666666666667 - nodes in this community are weakly interconnected._
- **Why does `VoiceTutWorkerClient` connect `VoiceTutWorkerClient` to `TurnTracker`, `VoiceEngine`, `VoiceTutChunkedStream`, `tts_adapter.py`?**
  _High betweenness centrality (0.049) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `GitHub` (e.g. with `Runner` and `AgentServices`) actually correct?**
  _`GitHub` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `AgentServices` be split into smaller, more focused modules?**
  _Cohesion score 0.054431960049937576 - nodes in this community are weakly interconnected._