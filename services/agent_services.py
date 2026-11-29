"""Request-scoped capabilities; no arbitrary IDs or private-artifact retrieval tools."""
import json
from pathlib import Path
from uuid import UUID
from sqlalchemy import select
from database.connection import transaction
from database.models import (
    Session,
    Project,
    Scenario,
    Requirement,
    Task,
    Message,
    Submission,
    TestRun,
    Review,
    Company,
)
from core.permissions import require
from core.config import settings
from services.github_service import GitHub


def owned_session(db, session_id, user_id):
    row = db.get(Session, session_id)
    if row is None or row.user_id != user_id:
        raise PermissionError("Session not found")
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
                task = db.get(Task, request.task_id)
                if task is None or task.session_id != session.id:
                    raise PermissionError("Task scope mismatch")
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
            tasks = db.scalars(select(Task).where(Task.session_id == self.session.id)).all()
            company = db.get(Company, self.project.company_id) if self.project.company_id else None
            self.cite("scenario", scenario.id)
            for req in reqs:
                self.cite("requirement", req.id)
            return {
                "company": {"name": company.name, "policies": company.policies} if company else None,
                "scenario": scenario.public_context,
                "scenario_id": str(scenario.id),
                "project": {"repository": self.project.repository, "base_sha": self.project.base_sha},
                "requirements": [{"id": str(r.id), "version": r.version, "content": r.content} for r in reqs],
                "tasks": [
                    {
                        "id": str(t.id),
                        "title": t.title,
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
                    Message.agent_role == self.request.target_agent,
                    Message.request_id != self.request.request_id,
                )
                .order_by(Message.created_at.desc())
                .limit(30)
            ).all()
            return [
                {"sender": m.sender, "text": m.content, "delivery": m.delivery_status}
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
            if qa:
                self.cite("test_run", qa.id, sub.head_sha)
            if review:
                self.cite("review", review.id, sub.head_sha)
            return {
                "submission": {
                    "id": str(sub.id),
                    "submission_type": sub.submission_type,
                    "attempt_number": sub.attempt_number,
                    "requirements_version": sub.requirements_version,
                    "extraction_status": sub.extraction_status,
                    "status": sub.status,
                },
                "qa": (
                    {
                        "status": qa.status,
                        "counts": qa.result.get("counts", {}),
                        "verdict": qa.result.get("verdict", qa.status),
                        "evaluation_methods": qa.result.get("evaluation_methods", []),
                        "findings": qa.result.get("findings", []),
                        "explanation": qa.result.get("explanation"),
                    }
                    if qa
                    else None
                ),
                "review": review.findings if review else None,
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
