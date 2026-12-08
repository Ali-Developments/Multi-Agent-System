"""Request-scoped capabilities; no arbitrary IDs or private-artifact retrieval tools."""
import json
from pathlib import Path
from uuid import UUID

from sqlalchemy import select

from core.config import settings
from core.permissions import require
from database.connection import transaction
from database.models import (
    Company,
    Message,
    Project,
    Requirement,
    Review,
    Scenario,
    Session,
    Submission,
    Task,
    TestRun,
)
from services.github_service import GitHub

MAX_ATTEMPT_HISTORY = 10


def owned_session(db, session_id, user_id):
    row = db.get(Session, session_id)
    if row is None or row.user_id != user_id:
        raise PermissionError("Session not found")
    return row


def owned_task(db, task_id, session_id):
    row = db.get(Task, task_id)
    if row is None or row.session_id != session_id:
        raise PermissionError("Task scope mismatch")
    return row


class AgentServices:
    def __init__(self, request):
        self.request = request
        self.evidence = []
        self.github = GitHub(settings().github_token)
        with transaction() as db:
            session = owned_session(db, request.session_id, request.user_id)
            if session.project_id != request.project_id:
                raise PermissionError("Project scope mismatch")
            if request.scenario_id and session.scenario_id != request.scenario_id:
                raise PermissionError("Scenario scope mismatch")
            if request.task_id:
                owned_task(db, request.task_id, session.id)
            self.session = session
            self.project = db.get(Project, session.project_id)

    def check(self, operation):
        require(self.request.target_agent, operation)

    def cite(self, kind, reference, sha=None):
        item = {"kind": kind, "reference": str(reference), "commit_sha": sha}
        if item not in self.evidence:
            self.evidence.append(item)

    def context(self):
        self.check("context")
        with transaction() as db:
            scenario = db.get(Scenario, self.session.scenario_id)
            reqs = db.scalars(
                select(Requirement)
                .where(Requirement.session_id == self.session.id)
                .order_by(Requirement.version)
            ).all()
            tasks = db.scalars(
                select(Task)
                .where(Task.session_id == self.session.id)
                .order_by(Task.created_at, Task.id)
            ).all()
            company = db.get(Company, self.project.company_id) if self.project.company_id else None
            self.cite("scenario", scenario.id)
            for req in reqs:
                self.cite("requirement", req.id)
            stage = {}
            latest = tasks[-1].latest_submission_id if tasks else None
            if self.request.target_agent == "senior" and self.request.event_type == "user_message" and latest:
                run = db.scalar(select(TestRun).where(TestRun.submission_id == latest))
                if run and (run.result or {}).get("discussion") == "open":
                    stage = {
                        "review_stage": "Design discussion in progress. Respond to the developer's reasoning and ask at "
                        "most one follow-up question. No verdict yet: do not say approved or changes requested."
                    }
            return {
                **stage,
                "company": {"name": company.name, "policies": company.policies} if company else None,
                "scenario": scenario.public_context,
                "scenario_id": str(scenario.id),
                "project": {"repository": self.project.repository, "base_sha": self.project.base_sha},
                "requirements": [{"id": str(r.id), "version": r.version, "content": r.content} for r in reqs],
                "tasks": [
                    {
                        "id": str(t.id),
                        "requirement_id": str(t.requirement_id) if t.requirement_id else None,
                        "title": t.title,
                        "priority": t.priority,
                        "status": t.status,
                        "revision_count": t.revision_count,
                        "latest_submission_id": str(t.latest_submission_id) if t.latest_submission_id else None,
                    }
                    for t in tasks
                ],
            }

    def history(self):
        self.check("history")
        with transaction() as db:
            rows = db.scalars(
                select(Message)
                .where(
                    Message.session_id == self.session.id,
                    Message.conversation_id == self.request.conversation_id,
                    Message.request_id != self.request.request_id,
                )
                .order_by(Message.created_at.desc())
                .limit(30)
            ).all()
            # Coworkers see what was said to each other in this conversation, labelled by who it was.
            return [
                {
                    "sender": m.sender,
                    "text": m.content
                    if m.agent_role == self.request.target_agent
                    else f"[conversation with {m.agent_role}] {m.content[:800]}",
                    "delivery": m.delivery_status,
                }
                for m in reversed(rows)
            ]

    def submission(self):
        raw = self.request.payload.get("submission_id")
        with transaction() as db:
            if not raw and self.request.task_id:
                task = db.get(Task, self.request.task_id)
                if task and task.latest_submission_id:
                    raw = str(task.latest_submission_id)
            if not raw:
                return None
            sub = db.get(Submission, UUID(str(raw)))
            if sub is None or sub.task_id != self.request.task_id:
                raise PermissionError("Submission scope mismatch")
            return sub

    def submission_content(self):
        self.check("submission_content")
        sub = self.submission()
        if sub is None:
            return None
        content = sub.extracted_content if sub.extracted_content is not None else (sub.text_content or "")
        self.cite("submission", sub.id, sub.head_sha)
        return {
            "submission_id": str(sub.id),
            "submission_type": sub.submission_type,
            "attempt_number": sub.attempt_number,
            "requirements_version": sub.requirements_version,
            "extraction_status": sub.extraction_status,
            "extraction_metadata": sub.extraction_metadata or {},
            "status": sub.status,
            "content": content,
        }

    def reports(self):
        self.check("reports")
        sub = self.submission()
        if sub is None:
            return {}
        with transaction() as db:
            qa = db.scalar(select(TestRun).where(TestRun.submission_id == sub.id))
            review = db.scalar(select(Review).where(Review.submission_id == sub.id))
            task_subs = db.scalars(
                select(Submission)
                .where(Submission.task_id == sub.task_id)
                .order_by(Submission.attempt_number.asc(), Submission.created_at.asc(), Submission.id.asc())
            ).all()
            recent_subs = task_subs[-MAX_ATTEMPT_HISTORY:]
            recent_ids = [item.id for item in recent_subs]
            qa_by_sub = (
                {
                    row.submission_id: row
                    for row in db.scalars(select(TestRun).where(TestRun.submission_id.in_(recent_ids))).all()
                }
                if recent_ids
                else {}
            )
            review_by_sub = (
                {
                    row.submission_id: row
                    for row in db.scalars(select(Review).where(Review.submission_id.in_(recent_ids))).all()
                }
                if recent_ids
                else {}
            )
            attempt_history = [
                {
                    "submission_id": str(item.id),
                    "attempt_number": item.attempt_number,
                    "submission_type": item.submission_type,
                    "requirements_version": item.requirements_version,
                    "extraction_status": item.extraction_status,
                    "status": item.status,
                    "qa_status": qa_by_sub[item.id].status if item.id in qa_by_sub else None,
                    "senior_verdict": review_by_sub[item.id].verdict if item.id in review_by_sub else None,
                    "submitted_at": item.submitted_at.isoformat() if item.submitted_at else None,
                }
                for item in recent_subs
            ]
            if qa:
                self.cite("test_run", qa.id, sub.head_sha)
            if review:
                self.cite("review", review.id, sub.head_sha)
            qa_result = (qa.result if isinstance(qa.result, dict) else {}) if qa else {}
            qa_payload = None
            if qa:
                qa_payload = {
                    "status": qa.status,
                    "counts": qa_result.get("counts", {}),
                    "verdict": qa_result.get("verdict", qa.status),
                    "evaluation_methods": qa_result.get("evaluation_methods", []),
                    "findings": qa_result.get("findings", []),
                    "explanation": qa_result.get("explanation"),
                }
                # How each attempt did when QA questioned the developer, so every coworker knows.
                runs = {r.submission_id: r for r in db.scalars(select(TestRun).where(TestRun.submission_id.in_(recent_ids)))}
                notes = [
                    f"Attempt {item.attempt_number}: developer {'passed' if check['passed'] else 'did not pass'} QA's "
                    f"questions ({check['score']}/100). {check['feedback'][:300]}"
                    for item in recent_subs
                    if item.id in runs and (check := (runs[item.id].result or {}).get("interview") or {}).get("passed") is not None
                ]
                if notes:
                    qa_payload["explanation"] = "\n".join([qa_payload["explanation"] or "", *notes]).strip()
                if qa_result.get("attempt_number") is not None:
                    qa_payload["attempt_number"] = qa_result.get("attempt_number")
                if qa_result.get("requirement_version") is not None:
                    qa_payload["requirement_version"] = qa_result.get("requirement_version")

            return {
                "submission": {
                    "id": str(sub.id),
                    "submission_type": sub.submission_type,
                    "attempt_number": sub.attempt_number,
                    "requirements_version": sub.requirements_version,
                    "extraction_status": sub.extraction_status,
                    "status": sub.status,
                },
                "qa": qa_payload,
                "review": review.findings if review else None,
                "attempt_history": attempt_history,
            }

    def snapshot(self):
        sub = self.submission()
        if sub and sub.submission_type == "GITHUB_PR" and sub.repository and sub.head_sha:
            return (sub.repository, sub.head_sha)
        return (self.project.repository, self.project.base_sha)

    async def tree(self):
        self.check("tree")
        repository, sha = self.snapshot()
        if sha == self.project.base_sha:
            cached_tree = Path("artifacts/imports") / str(self.project.id) / "tree.json"
            if cached_tree.exists():
                data = json.loads(cached_tree.read_text(encoding="utf-8"))
                return [f["path"] for f in data if f.get("type") == "blob"]
        return [f["path"] for f in await self.github.tree(repository, sha) if f["type"] == "blob"]

    async def read_file(self, path: str):
        self.check("read_file")
        repository, sha = self.snapshot()
        clean_path = path.strip().lstrip("/\\").replace("\\", "/")
        if ".." in clean_path.split("/"):
            raise ValueError("Invalid pinned file reference")
        if sha == self.project.base_sha:
            snapshot_file = Path("artifacts/qa-build/snapshot") / clean_path
            if (
                self.project.repository == "msiemens/tinydb"
                and snapshot_file.exists()
                and snapshot_file.is_file()
            ):
                text = snapshot_file.read_text(encoding="utf-8")
                self.cite("file", f"https://github.com/{repository}/blob/{sha}/{clean_path}", sha)
                return text
            cached_docs = Path("artifacts/imports") / str(self.project.id) / "documents.json"
            if cached_docs.exists():
                docs = json.loads(cached_docs.read_text(encoding="utf-8"))
                if clean_path in docs:
                    self.cite("file", f"https://github.com/{repository}/blob/{sha}/{clean_path}", sha)
                    return docs[clean_path]
        text = await self.github.file(repository, sha, clean_path)
        self.cite("file", f"https://github.com/{repository}/blob/{sha}/{clean_path}", sha)
        return text

    async def diff(self):
        self.check("diff")
        sub = self.submission()
        if sub is None or sub.submission_type != "GITHUB_PR" or not sub.base_sha or not sub.head_sha:
            return []
        diff = await self.github.diff(sub.repository, sub.base_sha, sub.head_sha)
        self.cite("diff", sub.url or str(sub.id), sub.head_sha)
        return diff

    def create_task(self, title, priority):
        self.check("create_task")
        if self.request.event_type != "session_created":
            raise PermissionError("Task creation only in the authorized onboarding workflow")
        with transaction() as db:
            db.execute(select(Session).where(Session.id == self.session.id).with_for_update())
            req = db.scalar(
                select(Requirement)
                .where(Requirement.session_id == self.session.id)
                .order_by(Requirement.version.desc())
            )
            if not req:
                raise ValueError("Approved requirements required")
            task = db.scalar(select(Task).where(Task.requirement_id == req.id))
            if not task:
                task = Task(
                    session_id=self.session.id,
                    requirement_id=req.id,
                    title=title[:300],
                    priority=priority,
                    status="assigned",
                )
                db.add(task)
                db.flush()
            return str(task.id)
