# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack
Existing codebase (React 19, TypeScript, Tailwind CSS v4 per README). The current `frontend/` is being discarded and rebuilt from scratch; the stack for the rebuild is not re-decided here.

## Users
Junior software developers, primarily Egyptian, who want to bridge isolated coding exercises and real engineering team work. They work alone in the app, helped and reviewed by AI in text (English UI) and Egyptian Arabic voice. Confirmed by the user: primary audience is Egyptian juniors, UI in English, voice meetings in Egyptian Arabic.

## Product Purpose
DevSim AI is an AI-powered platform where learners work real tickets on real open-source GitHub codebases and get them reviewed the way an engineering team would. Behind the product, four role agents (client, project manager, senior engineer, QA) answer questions, give hints, test and review. They are internal system components: the product presents them as AI-powered help and review, never as named characters. Mohamed Mahmoud, Salma, Ali and Ziad are the development team members who own each agent (see AGENTS.md), not names for the agents. Success is the learner building judgment in requirements analysis, debugging and communication, not receiving finished solutions. Built for the AI Summit 2026 Hackathon.

## Positioning
Not a coding-exercise site and not an autonomous coding assistant. It is a workplace with roles, handoffs, review gates and consequences: four role agents with strict boundaries share one durable state, so a submission passes QA, senior review and a PM decision. Mentors never write the learner's solution.

## Operating Context
Task workspace with requirements and acceptance criteria; a 5-stage review pipeline (Received, QA assessment, Senior review, PM decision, Evaluation); streaming AI chat with code blocks and verified evidence citations; direct text or PDF submissions (no GitHub PRs); four-role voice meeting rooms over LiveKit; a persistent 6-dimension skill profile. Projects: msiemens/tinydb, miguelgrinberg/microblog, fastapi/full-stack-fastapi-template.

## Capabilities and Constraints
- Four fixed roles with strict boundaries (client never sees code, PM cannot alter verdicts, senior never gives the full solution, QA never fakes execution).
- Evidence-driven, fail-closed QA: verdicts cite typed evidence.
- Voice uses VoiceTut Egyptian Arabic; UI must show a role's voice state clearly.
- Responsive, with no horizontal overflow at 1920, 1440, 768 and 390 wide.
- Surfaces in scope for the redesign (user-confirmed): app workspace, voice meeting rooms, marketing landing page, docs/README visuals.

## Brand Commitments
- Brand name: **DevSim AI** (confirmed). "Nile Software Systems" is the in-world fictional company, not the product brand.
- The agents are not personified in the product: no names, characters or persona avatars. Describe what the AI does and never does.
- No visual commitments carried over: the existing dark engineering UI is an anti-reference, to be replaced.

## Evidence on Hand
README screenshots of the current UI (`docs/screenshots/`) exist but are the discarded design. No testimonials, customer logos, benchmarks or user numbers are on hand; do not fabricate any.

## Product Principles
1. A workplace, not a chatbot: roles, handoffs and gates are visible in the interface.
2. The learner does the thinking; the interface never implies the AI does their work.
3. Every verdict is traceable to evidence; show the proof, never a bare score.
4. The AI is presented as AI-powered help and review, with explicit limits on what it does and never does.
5. Egyptian context is a strength, not decoration: voice in Egyptian Arabic, a company rooted in Nile imagery only where it earns its place.

## Accessibility & Inclusion
Arabic voice transcripts and any Arabic text must render correctly; keep layout direction-safe (logical CSS properties) even though the UI is English-first. Meet WCAG AA contrast, visible focus, reduced-motion support, and do not rely on color alone for pass/fail or role identity.
