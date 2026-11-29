# Project Overview — Agentic AI Virtual Software Workplace Simulator

## 1. Objective

The **Virtual Software Workplace Simulator** is an educational multi-agent platform designed for the AI Summit 2026 Hackathon. A human software developer joins a simulated engineering company (**Nile Software Systems**) staffed by four collaborating AI coworkers:

- **Client Agent**: Presents business objectives, scenario requirements, and domain clarifications.
- **Project Manager (PM) Agent**: Converts approved requirements into actionable tasks, tracks lifecycle statuses, synthesizes QA and Senior reviews, and triggers final assessment.
- **Senior Software Engineer Agent**: Provides repository-aware mentoring, progressive hints, architecture discussion, and evidence-based solution reviews.
- **QA Engineer Agent**: Evaluates submitted solutions against acceptance criteria, functional requirements, and repository conventions using structured evaluation methods and explicit evidence tags.

The human developer remains responsible for solving the engineering problem. The platform does not generate autonomous completed assignments for the learner, and the agents are not four disconnected chatbots—they share durable PostgreSQL state, typed contracts, structured workflow events, and role-scoped tools.

## 2. User Journey

```mermaid
flowchart TD
    Start[Developer selects Project & Scenario] --> Session[Create Session & Persist Requirement v1]
    Session --> Onboard[Onboarding Event: Client explains -> PM creates Task]
    Onboard --> Work[Developer inspects codebase & consults Senior/Client via Text or Voice]
    Work --> Submit[Developer submits solution directly via Text or PDF]
    Submit --> SubService[SubmissionService validates & extracts content via PyMuPDF]
    SubService --> Event[TASK_SUBMITTED Event]
    Event --> QA[QA Agent evaluates criteria & records evidence types]
    QA --> Senior[Senior Agent reviews code, PDF pages, repository files & QA report]
    Senior --> Gate{Deterministic Completion Gate}
    Gate -->|Incomplete or failing criteria| Rev[PM requests revision: status = changes_requested]
    Rev --> Work
    Gate -->|QA passed + Senior approved + version/attempt match| Comp[PM marks Task completed]
    Comp --> Eval[EvaluationService computes rubric assessment & updates SkillProfile]
```

## 3. Architectural Highlights

1. **Modular Monolith + Independent Agent Entrypoints**: Each agent role (`client`, `pm`, `senior`, `qa`) exposes a strict public entrypoint (`agents/<role>/entrypoint.py`) implementing `run(request, services)` and `stream(request, services)`. Teammates can replace internal agent graphs without modifying core orchestration or other agents.
2. **Read-Only GitHub Knowledge Source**: Real open-source GitHub repositories (`msiemens/tinydb`, `miguelgrinberg/microblog`, `fastapi/full-stack-fastapi-template`) provide authentic codebases, commit SHAs, licenses, and issues without requiring learners to connect a GitHub account or open Pull Requests.
3. **Direct Text & PDF Task Submissions**: Learners submit code, architectural explanations, test plans, and implementation evidence either as direct text or uploaded PDF documents parsed with **PyMuPDF (`fitz`)**.
4. **Independent Egyptian Arabic Voice Engine**: A dedicated voice facade (`voice/voice_engine.py`) connects LiveKit Agents, Silero VAD, Groq Whisper STT (16 kHz PCM16), and the local `masterofaudio2077/voicetut-egyptian-tashkeel` GPU worker (Abdelrahman speaker, 32 inference steps) to the selected workplace agent over authenticated SSE streaming.

## 4. Team Ownership

| Member | Role & Ownership |
|---|---|
| **Ali** | Joint architecture lead, Senior Engineer Agent (`agents/senior/`), Voice Engine integration (`voice/`) |
| **Ziad** | Joint architecture lead, QA Engineer Agent (`agents/qa/`), sandbox runner (`sandbox/`), system-wide agent quality & evaluation |
| **Salma** | Project Manager Agent (`agents/pm/`) |
| **Mohamed Mahmoud** | Client Agent (`agents/client/`) |
| **Full-Stack Owner (previously assigned to Salah)** | FastAPI backend routes (`main.py`, `api/`), database integration, and frontend interface |

