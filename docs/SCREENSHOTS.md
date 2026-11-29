# Application Screenshot Gallery (`docs/SCREENSHOTS.md`)

All screenshots below were captured directly from the running **React 19 + FastAPI + PostgreSQL 17 + Groq LLM + LiveKit Cloud** application using headless Chrome (`scripts/verify_frontend.py`) with zero mock responses, zero console errors, and zero API errors.

---

## 1. Developer Onboarding & Authentication (`1440x900`)
New developers register directly in the UI (`POST /users`) or resume an existing session with a Bearer token (`GET /me`).

![Onboarding and Authentication](screenshots/onboarding.png)

---

## 2. Read-Only GitHub Project Catalog & Validated Scenarios (`1440x900`)
Displays the three imported MIT-licensed repositories (`msiemens/tinydb`, `miguelgrinberg/microblog`, `fastapi/full-stack-fastapi-template`) with pinned commit SHAs and validated training scenarios.

![Project Catalog and Scenarios](screenshots/project-catalog.png)

---

## 3. Task Workspace — Brief & Solution Submission (`1440x900`)
Side-by-side engineering desk showing Client/PM business requirements, numbered acceptance criteria, GitHub provenance link, and direct Text/PDF submission controls.

![Task Details and Brief](screenshots/task-details.png)

---

## 4. PDF Solution Upload Mode (`1440x900`)
Multipart PDF upload (`<= 10 MB`, up to 100 pages) parsed page-by-page with PyMuPDF (`fitz`) on the backend.

![PDF Solution Upload](screenshots/pdf-submission.png)

---

## 5. Coworker Channels — Streaming Chat with Senior Engineer (`1440x900`)
Live Server-Sent Events (SSE) conversation with **Ali** (Principal / Senior Software Engineer) inspecting `tinydb/operations.py` and providing progressive hints in Egyptian Arabic without solving the task for the learner.

![Coworker Channels Streaming Chat](screenshots/agent-chat.png)

---

## 6. Revision Request — Attempt #1 Text Submission (`35.3%`)
Attempt 1 (`TEXT`) containing the falsy `if not doc.get(field):` bug is rejected by QA (**Ziad**) and Senior Engineer (**Ali**), transitioning the task to `Changes Requested` with actionable feedback.

![Attempt 1 Revision Request](screenshots/revision-request.png)

---

## 7. Completed Review Pipeline — Attempt #2 PDF Approval (`92.0%`)
Attempt 2 (2-page PDF) passes PyMuPDF extraction, QA static verification (`Passed`), Senior Engineer review (`Approved`), and the 6-category educational rubric (`92.0%`, `Critical Gate Passed`, `Task: Completed`).

![Completed Multi-Agent Review Pipeline](screenshots/review-pipeline.png)

---

## 8. Developer Performance & Recharts Skill Telemetry (`1440x900`)
Aggregated `SkillProfile` matrix, Recharts `BarChart` rubric distribution, expandable attempt history, and rule-based next scenario recommendations.

![Developer Performance Dashboard](screenshots/developer-performance.png)

---

## 9. Dynamic 4-Role LiveKit Voice Meeting Room (`1440x900`)
WebRTC voice room connected to `workplace-<session_id>-senior` on LiveKit Cloud (`1 remote participant connected`, `Mode: dynamic_room_routing:senior`) backed by Groq Whisper STT and the shared VoiceTut Egyptian Tashkeel GPU worker.

![LiveKit Voice Meeting Room](screenshots/voice-meeting.png)

---

## 10. Mobile Responsive Workspace (`390x844`)
Verified zero horizontal overflow (`scrollWidth <= innerWidth`) across `1920x1080`, `1440x900`, `768x1024`, and `390x844`.

![Mobile Responsive Layout](screenshots/mobile-workspace.png)
