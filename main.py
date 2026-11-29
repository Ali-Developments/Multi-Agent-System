import hashlib
import hmac
import json
import os
from datetime import timedelta
from uuid import UUID, uuid4
from fastapi import FastAPI, Depends, HTTPException, Request, UploadFile, File
from fastapi.responses import StreamingResponse, JSONResponse
from sqlalchemy import select, text
from core.config import settings
from core.contracts import AgentRequest, Role
from core.registry import default_registry
from database.connection import transaction
from database.models import (
    Project,
    Scenario,
    Session,
    Requirement,
    Task,
    Submission,
    TestRun,
    Review,
    Evaluation,
    SkillProfile,
    Event,
    Message,
    User,
)
from api.auth import authenticated_user
from api.schemas import (
    ChatInput,
    SessionInput,
    SubmissionInput,
    TextSubmissionInput,
    DeliveryInput,
    VoiceInput,
)
from services.agent_services import owned_session
from services.agent_service import AgentService
from services.github_service import GitHub
from services.submission_service import (
    create_text_submission,
    create_pdf_submission,
    get_submission,
    list_task_submissions,
    submit,
)

app = FastAPI(title="Virtual Software Workplace", version="0.2.0")
registry = default_registry()
agent_service = AgentService(registry)


@app.exception_handler(PermissionError)
async def forbidden(request, exc):
    return JSONResponse(status_code=403, content={"detail": str(exc) or "Resource unavailable or unauthorized"})


@app.exception_handler(ValueError)
async def invalid(request, exc):
    return JSONResponse(status_code=400, content={"detail": str(exc) or "Request conflicts with current state or policy"})


def serialize_submission(sub: Submission) -> dict:
    return {
        "id": sub.id,
        "user_id": sub.user_id,
        "session_id": sub.session_id,
        "task_id": sub.task_id,
        "submission_type": sub.submission_type,
        "text_content": sub.text_content,
        "file_path": sub.file_path,
        "extracted_content": sub.extracted_content,
        "extraction_status": sub.extraction_status,
        "extraction_metadata": sub.extraction_metadata or {},
        "requirements_version": sub.requirements_version,
        "attempt_number": sub.attempt_number,
        "status": sub.status,
        "submitted_at": sub.submitted_at,
        "reviewed_at": sub.reviewed_at,
        "head_sha": sub.head_sha,
    }


@app.get("/health")
def health():
    return {"status": "alive", "agents": registry.roles}


@app.get("/ready")
def ready():
    try:
        with transaction() as db:
            db.execute(text("SELECT 1"))
        return {"database": "ready"}
    except Exception:
        raise HTTPException(503, "PostgreSQL unavailable")


@app.get("/users/me")
def me(user=Depends(authenticated_user)):
    return {"id": user.id, "name": user.name, "github_login": user.github_login}


@app.get("/projects")
def projects(user=Depends(authenticated_user)):
    with transaction() as db:
        return [{"id": p.id, **p.manifest} for p in db.scalars(select(Project))]


@app.get("/projects/{project_id}")
def project(project_id: UUID, user=Depends(authenticated_user)):
    with transaction() as db:
        row = db.get(Project, project_id)
        if not row:
            raise HTTPException(404)
        return {"id": row.id, **row.manifest}


@app.get("/scenarios")
def scenarios(user=Depends(authenticated_user)):
    with transaction() as db:
        return [
            {"id": s.id, "project_id": s.project_id, "title": s.title, "context": s.public_context}
            for s in db.scalars(select(Scenario).where(Scenario.status == "available"))
        ]


@app.post("/sessions", status_code=201)
async def sessions(body: SessionInput, user=Depends(authenticated_user)):
    with transaction() as db:
        scenario = db.get(Scenario, body.scenario_id)
        if not scenario or scenario.status != "available":
            raise HTTPException(409, "Scenario has not passed validation")
        source_project = db.get(Project, scenario.project_id)

    working_repo = source_project.repository
    repo_id = None
    if body.working_repository and body.working_repository != source_project.repository:
        metadata = await GitHub(settings().github_token).metadata(body.working_repository)
        if not user.github_login or metadata["owner"]["login"].lower() != user.github_login.lower():
            raise PermissionError("Training repository must belong to the enrolled user")
        await GitHub(settings().github_token).tree(body.working_repository, source_project.base_sha)
        working_repo = metadata["full_name"]
        repo_id = metadata["id"]

    with transaction() as db:
        session = Session(
            user_id=user.id,
            scenario_id=scenario.id,
            project_id=scenario.project_id,
            working_repository=working_repo,
            repository_id=repo_id,
        )
        db.add(session)
        db.flush()
        db.add(
            Requirement(
                session_id=session.id,
                version=1,
                content={
                    "requirements": scenario.public_context["client_requirements"],
                    "acceptance_criteria": scenario.public_context["acceptance_criteria"],
                },
            )
        )
        db.add(
            Event(
                event_key=f"onboarding:{session.id}",
                session_id=session.id,
                kind="onboarding",
                correlation_id=uuid4(),
                payload={"session_id": str(session.id)},
            )
        )
        return {"id": session.id, "project_id": session.project_id, "scenario_id": session.scenario_id, "status": "onboarding_pending"}


@app.get("/sessions/{session_id}/tasks")
def tasks(session_id: UUID, user=Depends(authenticated_user)):
    with transaction() as db:
        owned_session(db, session_id, user.id)
        return [
            {
                "id": t.id,
                "title": t.title,
                "priority": t.priority,
                "status": t.status,
                "revision_count": t.revision_count,
                "latest_submission_id": t.latest_submission_id,
            }
            for t in db.scalars(select(Task).where(Task.session_id == session_id))
        ]


@app.get("/sessions/{session_id}/requirements")
def requirements(session_id: UUID, user=Depends(authenticated_user)):
    with transaction() as db:
        owned_session(db, session_id, user.id)
        return [
            {"id": r.id, "version": r.version, "content": r.content}
            for r in db.scalars(select(Requirement).where(Requirement.session_id == session_id))
        ]


@app.get("/sessions/{session_id}/events")
def events(session_id: UUID, user=Depends(authenticated_user)):
    with transaction() as db:
        owned_session(db, session_id, user.id)
        return [
            {
                "id": e.id,
                "kind": e.kind,
                "status": e.status,
                "error": e.error,
                "attempts": e.attempts,
                "payload": e.payload,
                "result": e.result,
            }
            for e in db.scalars(select(Event).where(Event.session_id == session_id))
        ]


def agent_request(role, body, user):
    with transaction() as db:
        session = owned_session(db, body.session_id, user.id)
    return AgentRequest(
        **body.model_dump(),
        user_id=user.id,
        target_agent=role,
        project_id=session.project_id,
        scenario_id=session.scenario_id,
        correlation_id=body.request_id,
        event_type="user_message",
    )


@app.post("/agents/{role}/chat")
async def chat(role: Role, body: ChatInput, user=Depends(authenticated_user)):
    return await agent_service.run(agent_request(role, body, user))


@app.post("/agents/{role}/stream")
async def stream(role: Role, body: ChatInput, user=Depends(authenticated_user)):
    req = agent_request(role, body, user)

    async def generate():
        async for event in agent_service.stream(req):
            yield "data: " + event.model_dump_json() + "\n\n"

    return StreamingResponse(
        generate(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


@app.post("/messages/{request_id}/delivery")
def delivery(request_id: UUID, body: DeliveryInput, user=Depends(authenticated_user)):
    with transaction() as db:
        message = db.scalar(
            select(Message).where(Message.request_id == request_id, Message.sender == "assistant")
        )
        if not message:
            raise HTTPException(404)
        owned_session(db, message.session_id, user.id)
        if message.channel != "voice":
            raise HTTPException(409)
        message.delivery_status = body.status
    return {"status": body.status}


@app.post("/tasks/{task_id}/submissions/text", status_code=201)
def submit_text(task_id: UUID, body: TextSubmissionInput, user=Depends(authenticated_user)):
    sub = create_text_submission(user, task_id, body.text_content)
    return serialize_submission(sub)


@app.post("/tasks/{task_id}/submissions/pdf", status_code=201)
async def submit_pdf(
    task_id: UUID,
    file: UploadFile = File(...),
    user=Depends(authenticated_user),
):
    cfg = settings()
    data = await file.read(cfg.max_pdf_size_bytes + 1)
    if len(data) > cfg.max_pdf_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Uploaded PDF exceeds maximum size limit of {cfg.max_pdf_size_bytes} bytes",
        )
    sub = create_pdf_submission(
        user,
        task_id,
        data,
        filename=file.filename,
        content_type=file.content_type,
    )
    return serialize_submission(sub)


@app.get("/submissions/{submission_id}")
def submission_detail(submission_id: UUID, user=Depends(authenticated_user)):
    sub = get_submission(user, submission_id)
    return serialize_submission(sub)


@app.get("/tasks/{task_id}/submissions")
def task_submissions(task_id: UUID, user=Depends(authenticated_user)):
    rows = list_task_submissions(user, task_id)
    return [serialize_submission(s) for s in rows]


@app.post("/tasks/{task_id}/submissions", status_code=202)
async def submissions(task_id: UUID, body: SubmissionInput, user=Depends(authenticated_user)):
    """Optional legacy PR submission endpoint preserved for backward compatibility."""
    sub = await submit(user, task_id, body.pr_number)
    return {"id": sub.id, "head_sha": sub.head_sha, "attempt_number": sub.attempt_number}


def authorized_submission(db, submission_id, user):
    sub = db.get(Submission, submission_id)
    if not sub:
        raise HTTPException(404)
    task = db.get(Task, sub.task_id)
    owned_session(db, task.session_id, user.id)
    return sub


@app.get("/submissions/{submission_id}/qa")
def qa(submission_id: UUID, user=Depends(authenticated_user)):
    with transaction() as db:
        sub = authorized_submission(db, submission_id, user)
        row = db.scalar(select(TestRun).where(TestRun.submission_id == submission_id))
        if not row:
            raise HTTPException(404, "QA pending")
        return {
            "id": row.id,
            "submission_id": sub.id,
            "attempt_number": sub.attempt_number,
            "requirements_version": sub.requirements_version,
            "head_sha": row.head_sha,
            "status": row.status,
            "verdict": row.result.get("verdict", row.status),
            "evaluation_methods": row.result.get("evaluation_methods", []),
            "findings": row.result.get("findings", []),
            "explanation": row.result.get("explanation"),
            "counts": row.result.get("counts"),
            "duration_seconds": row.result.get("duration_seconds"),
        }


@app.get("/submissions/{submission_id}/review")
def review(submission_id: UUID, user=Depends(authenticated_user)):
    with transaction() as db:
        sub = authorized_submission(db, submission_id, user)
        row = db.scalar(select(Review).where(Review.submission_id == submission_id))
        if not row:
            raise HTTPException(404, "Review pending")
        return {
            "id": row.id,
            "submission_id": sub.id,
            "attempt_number": sub.attempt_number,
            "requirement_version": row.requirement_version,
            "head_sha": row.head_sha,
            "verdict": row.verdict,
            "findings": row.findings,
        }


@app.get("/tasks/{task_id}/evaluation")
def evaluation(task_id: UUID, user=Depends(authenticated_user)):
    with transaction() as db:
        task = db.get(Task, task_id)
        if not task:
            raise HTTPException(404)
        owned_session(db, task.session_id, user.id)
        row = db.scalar(
            select(Evaluation).where(Evaluation.submission_id == task.latest_submission_id)
        )
        return row.assessment if row else {"status": "insufficient_evidence"}


@app.get("/users/me/skills")
def skills(user=Depends(authenticated_user)):
    with transaction() as db:
        return [
            {"skill": s.skill, "evidence": s.evidence}
            for s in db.scalars(select(SkillProfile).where(SkillProfile.user_id == user.id))
        ]


@app.post("/webhooks/github", status_code=202)
async def webhook(request: Request):
    raw = await request.body()
    secret = settings().github_webhook_secret
    signature = request.headers.get("x-hub-signature-256", "")
    if (
        not secret
        or len(raw) > 2_000_000
        or not hmac.compare_digest(
            signature, "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
        )
    ):
        raise HTTPException(401, "Invalid webhook signature")
    if request.headers.get("x-github-event") != "pull_request":
        return {"status": "ignored"}
    payload = json.loads(raw)
    if payload.get("action") not in ("opened", "synchronize", "reopened"):
        return {"status": "ignored"}
    with transaction() as db:
        linked = db.scalars(
            select(Submission).where(
                Submission.repository_id == payload["repository"]["id"],
                Submission.pr_number == payload["number"],
            )
        ).all()
        targets = {}
        for sub in linked:
            task = db.get(Task, sub.task_id)
            session = db.get(Session, task.session_id)
            targets[task.id] = db.get(User, session.user_id)
    for task_id, user in targets.items():
        await submit(user, task_id, payload["number"])
    return {"status": "accepted", "linked_tasks": len(targets)}


@app.get("/users/me/recommendations")
def recommendations(user=Depends(authenticated_user)):
    from services.evaluation_service import recommend

    with transaction() as db:
        observed = [
            s.skill
            for s in db.scalars(select(SkillProfile).where(SkillProfile.user_id == user.id))
            if s.evidence.get("status") in ("passed", "observed")
        ]
        completed = [
            str(s.scenario_id)
            for s in db.scalars(
                select(Session)
                .join(Task, Task.session_id == Session.id)
                .where(Session.user_id == user.id, Task.status == "completed")
            )
        ]
        choices = recommend(db.scalars(select(Scenario)).all(), observed, completed)
        return {
            "rule": "Available, unmet scenarios with satisfied prerequisites; easiest first",
            "scenario_ids": [s.id for s in choices],
        }


@app.post("/voice/token")
def voice_token(body: VoiceInput, user=Depends(authenticated_user)):
    with transaction() as db:
        session = owned_session(db, body.session_id, user.id)
    try:
        from livekit import api as livekit_api
    except ImportError:
        raise HTTPException(503, "Install the voice-api optional dependency")
    key, secret, url = (
        os.getenv(name) for name in ("LIVEKIT_API_KEY", "LIVEKIT_API_SECRET", "LIVEKIT_URL")
    )
    if not all((key, secret, url)):
        raise HTTPException(503, "LiveKit is not configured")
    room = f"workplace-{session.id}"
    token = (
        livekit_api.AccessToken(key, secret)
        .with_identity(str(user.id))
        .with_ttl(timedelta(minutes=10))
        .with_grants(livekit_api.VideoGrants(room_join=True, room=room))
        .to_jwt()
    )
    return {
        "token": token,
        "url": url,
        "room": room,
        "role_selection": "operator-bound worker configuration",
    }
