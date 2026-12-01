from datetime import datetime, timezone
from uuid import UUID, uuid4
from sqlalchemy import BigInteger, String, Text, ForeignKey, UniqueConstraint, DateTime, CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Entity:
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class User(Entity, Base):
    __tablename__ = "users"
    name: Mapped[str] = mapped_column(String(100))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    github_login: Mapped[str | None] = mapped_column(String(100), nullable=True, default="")
    # Set only by GitHub sign-in, so it is a verified identity (github_login alone can be self-declared).
    github_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, unique=True)
    preferences: Mapped[dict] = mapped_column(JSONB, default=dict)


class Company(Entity, Base):
    __tablename__ = "companies"
    name: Mapped[str] = mapped_column(String(200))
    policies: Mapped[dict] = mapped_column(JSONB, default=dict)


class Project(Entity, Base):
    __tablename__ = "projects"
    company_id: Mapped[UUID | None] = mapped_column(ForeignKey("companies.id"))
    repository: Mapped[str] = mapped_column(String(200))
    base_sha: Mapped[str] = mapped_column(String(40))
    manifest: Mapped[dict] = mapped_column(JSONB)
    __table_args__ = (UniqueConstraint("repository", "base_sha"),)


class Scenario(Entity, Base):
    __tablename__ = "scenarios"
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    version: Mapped[int] = mapped_column(default=1)
    title: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(30), default="draft")
    public_context: Mapped[dict] = mapped_column(JSONB)
    validation: Mapped[dict] = mapped_column(JSONB, default=dict)
    # "owner/name" of our GitHub template repo holding the project with the bug already in it.
    template_repository: Mapped[str | None] = mapped_column(String(200), nullable=True)
    __table_args__ = (UniqueConstraint("project_id", "title", "version"),)


class PrivateArtifact(Entity, Base):
    __tablename__ = "scenario_private_artifacts"
    scenario_id: Mapped[UUID] = mapped_column(ForeignKey("scenarios.id"))
    kind: Mapped[str] = mapped_column(String(30))
    storage_ref: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))


class Session(Entity, Base):
    __tablename__ = "sessions"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    scenario_id: Mapped[UUID] = mapped_column(ForeignKey("scenarios.id"))
    working_repository: Mapped[str | None] = mapped_column(String(200), nullable=True)
    repository_id: Mapped[int | None] = mapped_column(nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="active")


class LearnerRepository(Entity, Base):
    """A learner's own private repo for one ticket, created from the scenario's template."""

    __tablename__ = "learner_repositories"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    scenario_id: Mapped[UUID] = mapped_column(ForeignKey("scenarios.id"))
    full_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    github_repository_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="creating")
    error: Mapped[str | None] = mapped_column(String(200), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    __table_args__ = (
        UniqueConstraint("user_id", "scenario_id", name="uq_learner_repo_user_scenario"),
        CheckConstraint("status IN ('creating','ready','failed')", name="ck_learner_repo_status"),
    )


class Requirement(Entity, Base):
    __tablename__ = "requirements"
    session_id: Mapped[UUID] = mapped_column(ForeignKey("sessions.id"), index=True)
    version: Mapped[int]
    content: Mapped[dict] = mapped_column(JSONB)
    __table_args__ = (UniqueConstraint("session_id", "version"),)


TASK_STATUSES = (
    "assigned",
    "in_progress",
    "submitted",
    "under_review",
    "reviewing",
    "changes_requested",
    "revision",
    "resubmitted",
    "approved",
    "completed",
    "blocked",
    "ASSIGNED",
    "IN_PROGRESS",
    "SUBMITTED",
    "UNDER_REVIEW",
    "CHANGES_REQUESTED",
    "RESUBMITTED",
    "APPROVED",
    "COMPLETED",
    "BLOCKED",
)


class Task(Entity, Base):
    __tablename__ = "tasks"
    session_id: Mapped[UUID] = mapped_column(ForeignKey("sessions.id"), index=True)
    requirement_id: Mapped[UUID] = mapped_column(ForeignKey("requirements.id"), unique=True)
    title: Mapped[str] = mapped_column(String(300))
    priority: Mapped[str] = mapped_column(String(20), default="normal")
    status: Mapped[str] = mapped_column(String(30), default="assigned")
    revision_count: Mapped[int] = mapped_column(default=0)
    latest_submission_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("submissions.id", use_alter=True, name="fk_latest_submission")
    )
    __table_args__ = (
        CheckConstraint(
            "status IN ('assigned','in_progress','submitted','under_review','reviewing',"
            "'changes_requested','revision','resubmitted','approved','completed','blocked',"
            "'ASSIGNED','IN_PROGRESS','SUBMITTED','UNDER_REVIEW','CHANGES_REQUESTED',"
            "'RESUBMITTED','APPROVED','COMPLETED','BLOCKED')",
            name="ck_tasks_status",
        ),
    )


class Message(Entity, Base):
    __tablename__ = "messages"
    session_id: Mapped[UUID] = mapped_column(ForeignKey("sessions.id"), index=True)
    request_id: Mapped[UUID] = mapped_column(index=True)
    conversation_id: Mapped[UUID] = mapped_column(index=True)
    agent_role: Mapped[str] = mapped_column(String(20))
    sender: Mapped[str] = mapped_column(String(20))
    channel: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    delivery_status: Mapped[str] = mapped_column(String(30))
    __table_args__ = (UniqueConstraint("request_id", "sender"),)


class Submission(Entity, Base):
    __tablename__ = "submissions"
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    session_id: Mapped[UUID | None] = mapped_column(ForeignKey("sessions.id"), index=True, nullable=True)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("tasks.id"), index=True)
    submission_type: Mapped[str] = mapped_column(String(20), default="TEXT")
    text_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    extraction_status: Mapped[str] = mapped_column(String(40), default="extracted")
    extraction_metadata: Mapped[dict] = mapped_column(JSONB, default=dict)
    requirements_version: Mapped[int] = mapped_column(default=1)
    attempt_number: Mapped[int] = mapped_column(default=1)
    status: Mapped[str] = mapped_column(String(30), default="submitted")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Optional legacy PR fields preserved for optional GitHub adapter compatibility
    repository_id: Mapped[int | None] = mapped_column(nullable=True)
    repository: Mapped[str | None] = mapped_column(String(200), nullable=True)
    pr_number: Mapped[int | None] = mapped_column(nullable=True)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    base_sha: Mapped[str | None] = mapped_column(String(40), nullable=True)
    head_sha: Mapped[str | None] = mapped_column(String(40), nullable=True)
    requirement_version: Mapped[int] = mapped_column(default=1)
    __table_args__ = (
        UniqueConstraint("task_id", "attempt_number", name="uq_submissions_task_attempt"),
    )


class TestRun(Entity, Base):
    __tablename__ = "test_runs"
    submission_id: Mapped[UUID] = mapped_column(ForeignKey("submissions.id"), unique=True)
    head_sha: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(30))
    result: Mapped[dict] = mapped_column(JSONB)


class Review(Entity, Base):
    __tablename__ = "reviews"
    submission_id: Mapped[UUID] = mapped_column(ForeignKey("submissions.id"), unique=True)
    head_sha: Mapped[str | None] = mapped_column(String(40), nullable=True)
    requirement_version: Mapped[int]
    verdict: Mapped[str] = mapped_column(String(30))
    findings: Mapped[dict] = mapped_column(JSONB)


class Evaluation(Entity, Base):
    __tablename__ = "evaluations"
    task_id: Mapped[UUID] = mapped_column(ForeignKey("tasks.id"), index=True)
    submission_id: Mapped[UUID] = mapped_column(ForeignKey("submissions.id"), unique=True)
    rubric_version: Mapped[int] = mapped_column(default=1)
    assessment: Mapped[dict] = mapped_column(JSONB)


class SkillProfile(Entity, Base):
    __tablename__ = "skill_profiles"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    skill: Mapped[str] = mapped_column(String(100))
    evidence: Mapped[dict] = mapped_column(JSONB)
    __table_args__ = (UniqueConstraint("user_id", "skill"),)


class Event(Entity, Base):
    __tablename__ = "agent_events"
    event_key: Mapped[str] = mapped_column(String(200), unique=True)
    session_id: Mapped[UUID] = mapped_column(ForeignKey("sessions.id"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    correlation_id: Mapped[UUID]
    status: Mapped[str] = mapped_column(String(30), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(default=0)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    payload: Mapped[dict] = mapped_column(JSONB)
    result: Mapped[dict | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(String(100))
