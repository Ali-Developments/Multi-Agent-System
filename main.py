import asyncio
import contextlib
import hashlib
import hmac
import json
import os
import secrets
from datetime import timedelta
from uuid import UUID, uuid4, uuid5
from dotenv import dotenv_values, load_dotenv
from fastapi import FastAPI, Depends, HTTPException, Request, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from sqlalchemy import select, text
from core.config import settings
from core.contracts import AgentRequest, Role
from core.registry import default_registry
from core.orchestrator import onboard, pm_kickoff_request_id
from database.connection import transaction
from database.models import (
    Company,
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
from api.interview import router as interview_router
from api.github_auth import router as github_auth_router
from api.tickets import router as tickets_router
from api.schemas import (
    ChatInput,
    SessionInput,
    SubmissionInput,
    TextSubmissionInput,
    DeliveryInput,
    VoiceInput,
    VoiceRelayChatInput,
    VoiceRelayDeliveryInput,
    RegisterUserInput,
    UpdateUserPreferencesInput,
)
from services.agent_services import owned_session, owned_task
from services.agent_service import AgentService
from services import voice_interview
from services.event_service import execute_event, WorkflowBusy
from services.github_service import GitHub
from services.submission_service import (
    create_text_submission,
    create_pdf_submission,
    get_submission,
    list_task_submissions,
    process_submission,
    submit,
)

load_dotenv()


def apply_cors(target_app: FastAPI, allow_origins: list[str] | None = None) -> None:
    """Attach credentialed CORS middleware using explicit non-wildcard origins."""
    origins = settings().cors_origin_list if allow_origins is None else allow_origins
    target_app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


app = FastAPI(title="Virtual Software Workplace", version="0.3.0")
apply_cors(app)
app.include_router(github_auth_router)
app.include_router(tickets_router)
app.include_router(interview_router)
registry = default_registry()
agent_service = AgentService(registry)


@app.exception_handler(PermissionError)
async def forbidden(request, exc):
    return JSONResponse(status_code=403, content={"detail": str(exc) or "Resource unavailable or unauthorized"})


@app.exception_handler(ValueError)
async def invalid(request, exc):
    return JSONResponse(status_code=400, content={"detail": str(exc) or "Request conflicts with current state or policy"})


@app.exception_handler(WorkflowBusy)
async def workflow_busy(request, exc):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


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


@app.post("/auth/register", status_code=201)
def register_user(body: RegisterUserInput):
    token = secrets.token_urlsafe(32)
    with transaction() as db:
        user = User(
            name=body.name.strip(),
            github_login=body.github_login.strip() if body.github_login else None,
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
            preferences=body.preferences or {},
        )
        db.add(user)
        db.flush()
        return {
            "id": user.id,
            "name": user.name,
            "github_login": user.github_login,
            "preferences": user.preferences,
            "token": token,
        }


@app.get("/users/me")
def me(user=Depends(authenticated_user)):
    with transaction() as db:
        company = db.scalar(select(Company))
        return {
            "id": user.id,
            "name": user.name,
            "github_login": user.github_login,
            "preferences": user.preferences or {},
            "company": (
                {"id": company.id, "name": company.name, "policies": company.policies}
                if company
                else None
            ),
        }


@app.patch("/users/me")
def update_me(body: UpdateUserPreferencesInput, user=Depends(authenticated_user)):
    with transaction() as db:
        db_user = db.get(User, user.id)
        if body.name is not None:
            db_user.name = body.name.strip()
        if body.github_login is not None:
            db_user.github_login = body.github_login.strip() or None
        if body.preferences:
            merged = dict(db_user.preferences or {})
            merged.update(body.preferences)
            db_user.preferences = merged
        db.flush()
        return {
            "id": db_user.id,
            "name": db_user.name,
            "github_login": db_user.github_login,
            "preferences": db_user.preferences or {},
        }


@app.get("/companies")
def companies(user=Depends(authenticated_user)):
    with transaction() as db:
        return [
            {"id": c.id, "name": c.name, "policies": c.policies}
            for c in db.scalars(select(Company))
        ]


@app.get("/sessions")
def list_sessions(user=Depends(authenticated_user)):
    with transaction() as db:
        rows = db.scalars(
            select(Session).where(Session.user_id == user.id).order_by(Session.created_at.desc())
        ).all()
        result = []
        for s in rows:
            proj = db.get(Project, s.project_id)
            scen = db.get(Scenario, s.scenario_id)
            session_tasks = db.scalars(select(Task).where(Task.session_id == s.id)).all()
            result.append(
                {
                    "id": s.id,
                    "project_id": s.project_id,
                    "project_name": proj.manifest.get("name") if proj else s.working_repository,
                    "repository": proj.repository if proj else s.working_repository,
                    "base_sha": proj.base_sha if proj else None,
                    "scenario_id": s.scenario_id,
                    "scenario_title": scen.title if scen else "Scenario",
                    "status": s.status,
                    "created_at": s.created_at,
                    "task_count": len(session_tasks),
                    "latest_task_status": session_tasks[0].status if session_tasks else "onboarding_pending",
                }
            )
        return result


@app.get("/sessions/{session_id}")
def get_session_detail(session_id: UUID, user=Depends(authenticated_user)):
    with transaction() as db:
        s = owned_session(db, session_id, user.id)
        proj = db.get(Project, s.project_id)
        scen = db.get(Scenario, s.scenario_id)
        company = db.get(Company, proj.company_id) if (proj and proj.company_id) else db.scalar(select(Company))
        session_tasks = db.scalars(select(Task).where(Task.session_id == s.id)).all()
        reqs = db.scalars(
            select(Requirement).where(Requirement.session_id == s.id).order_by(Requirement.version.desc())
        ).all()
        return {
            "id": s.id,
            "user_id": s.user_id,
            "project_id": s.project_id,
            "scenario_id": s.scenario_id,
            "working_repository": s.working_repository,
            "status": s.status,
            "created_at": s.created_at,
            "company": {"id": company.id, "name": company.name, "policies": company.policies} if company else None,
            "project": {"id": proj.id, **proj.manifest} if proj else None,
            "scenario": {"id": scen.id, "title": scen.title, "status": scen.status, "context": scen.public_context} if scen else None,
            "requirements": [{"id": r.id, "version": r.version, "content": r.content} for r in reqs],
            "tasks": [
                {
                    "id": t.id,
                    "title": t.title,
                    "priority": t.priority,
                    "status": t.status,
                    "revision_count": t.revision_count,
                    "latest_submission_id": t.latest_submission_id,
                }
                for t in session_tasks
            ],
        }


@app.post("/sessions/{session_id}/onboard")
async def run_session_onboarding(session_id: UUID, user=Depends(authenticated_user)):
    with transaction() as db:
        owned_session(db, session_id, user.id)
        existing_task = db.scalar(select(Task).where(Task.session_id == session_id))
        if existing_task:
            onboarding_event = db.scalar(
                select(Event).where(Event.event_key == f"onboarding:{session_id}")
            )
            if onboarding_event is None or onboarding_event.status == "done":
                kickoff_msg = db.scalar(
                    select(Message).where(
                        Message.session_id == session_id,
                        Message.request_id == pm_kickoff_request_id(session_id),
                        Message.agent_role == "pm",
                        Message.sender == "assistant",
                    )
                )
                pm_reply = kickoff_msg.content if kickoff_msg else None
                if (
                    pm_reply is None
                    and onboarding_event is not None
                    and isinstance(onboarding_event.result, dict)
                ):
                    pm_reply = onboarding_event.result.get("reply") or None
                return {
                    "session_id": session_id,
                    "status": "already_onboarded",
                    "task_id": existing_task.id,
                    "task_title": existing_task.title,
                    "pm_reply": pm_reply,
                }
    async def run_onboarding():
        return (await onboard(session_id, registry)).model_dump(mode="json")

    pm_result = await execute_event(f"onboarding:{session_id}", run_onboarding)
    with transaction() as db:
        created_task = db.scalar(select(Task).where(Task.session_id == session_id))
        return {
            "session_id": session_id,
            "status": "onboarded",
            "task_id": created_task.id if created_task else None,
            "task_title": created_task.title if created_task else None,
            "pm_reply": pm_result.get("reply") if isinstance(pm_result, dict) else None,
        }


@app.get("/sessions/{session_id}/messages")
def session_messages(
    session_id: UUID,
    role: Role | None = None,
    user=Depends(authenticated_user),
):
    with transaction() as db:
        owned_session(db, session_id, user.id)
        stmt = select(Message).where(Message.session_id == session_id)
        if role:
            stmt = stmt.where(Message.agent_role == role)
        rows = db.scalars(stmt.order_by(Message.created_at.asc())).all()
        return [
            {
                "id": m.id,
                "session_id": m.session_id,
                "request_id": m.request_id,
                "conversation_id": m.conversation_id,
                "agent_role": m.agent_role,
                "sender": m.sender,
                "channel": m.channel,
                "content": m.content,
                "delivery_status": m.delivery_status,
                "created_at": m.created_at,
            }
            for m in rows
        ]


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


def _resolve_primary_task_id(db, session_id: UUID) -> UUID | None:
    """Resolve a session's primary task: newest non-completed task, else newest task."""
    tasks = db.scalars(
        select(Task)
        .where(Task.session_id == session_id)
        .order_by(Task.created_at.desc(), Task.id.desc())
    ).all()
    if not tasks:
        return None
    for task in tasks:
        if (task.status or "").lower() != "completed":
            return task.id
    return tasks[0].id


def agent_request(role, body, user):
    with transaction() as db:
        session = owned_session(db, body.session_id, user.id)
        if body.task_id is not None:
            owned_task(db, body.task_id, session.id)
            resolved_task_id = body.task_id
        else:
            resolved_task_id = _resolve_primary_task_id(db, session.id)
    payload = body.model_dump()
    payload["task_id"] = resolved_task_id
    return AgentRequest(
        **payload,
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


SSE_HEARTBEAT_SECONDS = 15.0
SSE_HEADERS = {
    "Cache-Control": "no-cache, no-transform",
    "X-Accel-Buffering": "no",
}


async def sse_event_stream(
    stream_events,
    *,
    heartbeat_interval: float = SSE_HEARTBEAT_SECONDS,
    is_disconnected=None,
):
    """Yield SSE data lines with lightweight comment heartbeats and safe disconnect cleanup."""
    aiter = stream_events.__aiter__()
    pending_task = None
    try:
        while True:
            if pending_task is None:
                pending_task = asyncio.create_task(aiter.__anext__())
            done, _ = await asyncio.wait({pending_task}, timeout=heartbeat_interval)
            if pending_task not in done:
                if is_disconnected is not None and await is_disconnected():
                    break
                yield ": keepalive\n\n"
                continue
            try:
                event = pending_task.result()
            except StopAsyncIteration:
                pending_task = None
                break
            pending_task = None
            yield "data: " + event.model_dump_json() + "\n\n"
    finally:
        if pending_task is not None and not pending_task.done():
            pending_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, StopAsyncIteration):
                await pending_task
        aclose = getattr(aiter, "aclose", None)
        if aclose is not None:
            with contextlib.suppress(asyncio.CancelledError):
                await aclose()


def _sse_response(req: AgentRequest, request: Request) -> StreamingResponse:
    return StreamingResponse(
        sse_event_stream(agent_service.stream(req), is_disconnected=request.is_disconnected),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


@app.post("/agents/{role}/stream")
async def stream(role: Role, body: ChatInput, request: Request, user=Depends(authenticated_user)):
    req = agent_request(role, body, user)
    return _sse_response(req, request)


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


@app.post("/submissions/{submission_id}/process")
async def run_submission_processing(submission_id: UUID, user=Depends(authenticated_user)):
    sub = get_submission(user, submission_id)
    outcome = await process_submission(sub.id, registry)
    with transaction() as db:
        updated_sub = db.get(Submission, sub.id)
        updated_task = db.get(Task, sub.task_id)
        pm_status = outcome.get("pm_status") if isinstance(outcome, dict) else None
        pm_reply = outcome.get("pm_reply") if isinstance(outcome, dict) else None
        return {
            "submission_id": sub.id,
            "submission_status": updated_sub.status if updated_sub else sub.status,
            "task_status": updated_task.status if updated_task else None,
            "pm_status": pm_status,
            "pm_reply": pm_reply,
            "workflow_outcome": outcome,
        }


@app.get("/users/me/evaluations")
def user_evaluations(user=Depends(authenticated_user)):
    with transaction() as db:
        user_sessions = db.scalars(select(Session).where(Session.user_id == user.id)).all()
        session_map = {s.id: s for s in user_sessions}
        if not session_map:
            return []
        user_tasks = db.scalars(
            select(Task).where(Task.session_id.in_(list(session_map.keys())))
        ).all()
        task_map = {t.id: t for t in user_tasks}
        if not task_map:
            return []
        evals = db.scalars(
            select(Evaluation)
            .where(Evaluation.task_id.in_(list(task_map.keys())))
            .order_by(Evaluation.created_at.desc())
        ).all()
        results = []
        for ev in evals:
            t = task_map.get(ev.task_id)
            s = session_map.get(t.session_id) if t else None
            scen = db.get(Scenario, s.scenario_id) if s else None
            sub = db.get(Submission, ev.submission_id)
            results.append(
                {
                    "id": ev.id,
                    "task_id": ev.task_id,
                    "task_title": t.title if t else "Task",
                    "task_status": t.status if t else "unknown",
                    "session_id": s.id if s else None,
                    "scenario_title": scen.title if scen else "Scenario",
                    "submission_id": ev.submission_id,
                    "submission_type": sub.submission_type if sub else "TEXT",
                    "attempt_number": sub.attempt_number if sub else 1,
                    "created_at": ev.created_at,
                    "assessment": ev.assessment,
                }
            )
        return results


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


def _voice_env(name: str) -> str:
    # settings() reads .env without exporting it, so the LiveKit keys are looked up here.
    return os.getenv(name) or dotenv_values(".env").get(name) or ""


def _verify_voice_worker_hmac(authorization: str) -> None:
    secret = _voice_env("LIVEKIT_API_SECRET")
    if not secret or not authorization.startswith("VoiceWorker "):
        raise HTTPException(401, "Valid VoiceWorker signature required")
    provided = authorization[len("VoiceWorker ") :].strip()
    expected = hmac.new(secret.encode(), b"workplace-voice-worker-v1", hashlib.sha256).hexdigest()
    if not hmac.compare_digest(provided, expected):
        raise HTTPException(401, "Invalid VoiceWorker signature")


@app.post("/voice/token")
def voice_token(body: VoiceInput, user=Depends(authenticated_user)):
    with transaction() as db:
        session = owned_session(db, body.session_id, user.id)
    try:
        from livekit import api as livekit_api
    except ImportError:
        raise HTTPException(503, "Install the voice-api optional dependency")
    key, secret, url = (
        _voice_env(name) for name in ("LIVEKIT_API_KEY", "LIVEKIT_API_SECRET", "LIVEKIT_URL")
    )
    if not all((key, secret, url)):
        raise HTTPException(503, "LiveKit is not configured")
    conversation_id = body.conversation_id or uuid5(
        UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8"), f"voice:{session.id}:{body.role}"
    )
    room = f"workplace-{session.id}-{body.role}"
    participant_meta = json.dumps(
        {
            "session_id": str(session.id),
            "role": body.role,
            "conversation_id": str(conversation_id),
            "user_id": str(user.id),
        }
    )
    token = (
        livekit_api.AccessToken(key, secret)
        .with_identity(str(user.id))
        .with_name(user.name)
        .with_metadata(participant_meta)
        .with_ttl(timedelta(minutes=10))
        .with_grants(livekit_api.VideoGrants(room_join=True, room=room))
        .to_jwt()
    )
    return {
        "token": token,
        "url": url,
        "room": room,
        "role": body.role,
        "conversation_id": str(conversation_id),
        "role_selection": f"dynamic_room_routing:{body.role}",
    }


@app.post("/voice/internal/stream")
async def voice_internal_stream(body: VoiceRelayChatInput, request: Request):
    _verify_voice_worker_hmac(request.headers.get("authorization", ""))
    with transaction() as db:
        known = db.get(Session, body.session_id) is not None
    scripted = await voice_interview.reply(body.session_id, body.role, body.message) if known else None
    if scripted is not None:
        events = [{"type": "text_delta", "text": scripted}, {"type": "final", "result": {"reply": scripted}}]
        return StreamingResponse(
            (f"data: {json.dumps(e, ensure_ascii=False)}\n\n" for e in events),
            media_type="text/event-stream",
            headers=SSE_HEADERS,
        )
    with transaction() as db:
        session = db.get(Session, body.session_id)
        if not session:
            raise HTTPException(404, "Session not found")
        primary_task_id = _resolve_primary_task_id(db, session.id)
        req = AgentRequest(
            request_id=body.request_id,
            session_id=session.id,
            user_id=session.user_id,
            target_agent=body.role,
            project_id=session.project_id,
            scenario_id=session.scenario_id,
            task_id=primary_task_id,
            # One shared history for text and calls: the agent remembers both.
            conversation_id=session.id,
            channel="voice",
            event_type="user_message",
            message=body.message,
            correlation_id=body.request_id,
        )
    return _sse_response(req, request)


@app.post("/voice/internal/delivery/{request_id}")
def voice_internal_delivery(
    request_id: UUID, body: VoiceRelayDeliveryInput, request: Request
):
    _verify_voice_worker_hmac(request.headers.get("authorization", ""))
    with transaction() as db:
        message = db.scalar(
            select(Message).where(
                Message.request_id == request_id,
                Message.session_id == body.session_id,
                Message.sender == "assistant",
            )
        )
        if not message:
            raise HTTPException(404)
        if message.channel != "voice":
            raise HTTPException(409)
        message.delivery_status = body.status
    return {"status": body.status}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
