# Virtual AI Workplace Simulator

Status: Proposed foundation, for team agreement. This is a design reference, not a claim that implementation already exists.

## Objective
Train junior software developers through realistic work inside a virtual software company. A human developer works on actual code using their own IDE and GitHub. Four AI coworkers coordinate requirements, task planning, mentoring, code review and evidence-based QA. The aim is to improve human engineering ability, not to let AI complete the assignment for the human.

## Roles and ownership
- Ali and Ziad jointly own the multi-agent architecture, integration and evaluation. Ali focuses on Senior Engineer and shared voice integration; Ziad focuses on QA and execution tools.
- Salma owns the Project Manager agent.
- Mohamed Mahmoud owns the Client agent.
- Salah was previously assigned full-stack, database and API integration; confirm current ownership with the team.

## User journey
1. Select a real training project and scenario appropriate to the developer's skills.
2. Client presents business requirements; PM creates an actionable task from approved requirements.
3. Developer clones the assigned repository, works in an external IDE, asks for clarification or mentoring via text or voice.
4. Developer submits a GitHub PR. QA runs real tests against the exact commit in an isolated runner.
5. Senior reviews evidence and the diff. PM coordinates revisions or completion according to validated rules.
6. The platform creates an evidence-linked learning report and recommends a next scenario.

## MVP
One complete end-to-end workflow, four functional agents, real GitHub-derived codebases and curated scenarios, persistent application data, real QA, review/revision loop, and at least one working voice conversation using the existing Egyptian Voice Engine. Start with one fully validated project and three scenarios; aim for three small candidate projects without sacrificing validation. Avoid custom IDE, VR, autonomous code generation for the learner, and unnecessary microservices.

## Differentiation hypothesis
Adaptive workplace simulation with evidence-based skill assessment, progressive mentoring, versioned requirements, and a shared Egyptian Arabic voice interface. These are research hypotheses, not proof of novelty. Compare with Kadra, QuestIT, Wilco, Forage, ChatDev and SWE-bench before making novelty claims.

## Competition deliverables
Working MVP, GitHub source code, technical report (maximum 10 pages), slides, five-minute demo, AI model documentation (datasets, methodology, evaluation, ethics), proposal and university approval. Confirm current submission details from the official application materials.
