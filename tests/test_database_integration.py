"""Real PostgreSQL tests. Every test rolls back or cleans up its controlled identities and records."""
import hashlib
import os
import secrets
from uuid import uuid4
import fitz
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, inspect, delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as SQLSession
from database.connection import engine, transaction
from database.models import (
    User,
    Project,
    Scenario,
    Session,
    Requirement,
    Task,
    Submission,
    TestRun as TestRunRecord,
    Review,
    Evaluation,
    Event,
    Base,
)
from services.agent_services import owned_session
from core.policies import completion_allowed
from main import app

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_DATABASE_TESTS") != "1",
        reason="Set RUN_DATABASE_TESTS=1 for real PostgreSQL",
    ),
]


@pytest.fixture
def db():
    with engine().connect() as connection:
        tx = connection.begin()
        with SQLSession(connection) as session:
            yield session
        tx.rollback()


def records(db):
    project = db.scalar(select(Project).where(Project.repository == "msiemens/tinydb")) or db.scalar(select(Project))
    scenario = db.scalar(select(Scenario).where(Scenario.project_id == project.id))
    if scenario is None:
        scenario = db.scalar(select(Scenario))
        project = db.get(Project, scenario.project_id)
    user = User(
        name="Contract test identity",
        github_login="controlled-test",
        token_hash=uuid4().hex + uuid4().hex,
    )
    db.add(user)
    db.flush()
    session = Session(
        user_id=user.id,
        project_id=project.id,
        scenario_id=scenario.id,
        working_repository=project.repository,
        repository_id=None,
    )
    db.add(session)
    db.flush()
    return user, session


def test_migration_matches_all_models(db):
    assert set(Base.metadata.tables) <= set(inspect(db.bind).get_table_names())
    for name, table in Base.metadata.tables.items():
        assert set(table.columns.keys()) == {
            c["name"] for c in inspect(db.bind).get_columns(name)
        }


def test_real_github_projects_and_scenarios_seeded(db):
    projects = db.scalars(select(Project)).all()
    assert len(projects) >= 3
    repos = {p.repository for p in projects}
    assert {"msiemens/tinydb", "miguelgrinberg/microblog", "fastapi/full-stack-fastapi-template"} <= repos
    scenarios = db.scalars(select(Scenario).where(Scenario.status == "available")).all()
    assert len(scenarios) >= 3


def test_private_session_isolation(db):
    user, session = records(db)
    assert owned_session(db, session.id, user.id).id == session.id
    with pytest.raises(PermissionError):
        owned_session(db, session.id, uuid4())


def test_requirement_versions_are_unique(db):
    _, session = records(db)
    db.add(Requirement(session_id=session.id, version=1, content={"controlled_test": True}))
    db.flush()
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(Requirement(session_id=session.id, version=1, content={}))
        db.flush()


def test_duplicate_events_cannot_commit(db):
    _, session = records(db)
    key = "test:" + uuid4().hex
    db.add(
        Event(
            event_key=key,
            session_id=session.id,
            kind="test",
            correlation_id=uuid4(),
            payload={},
        )
    )
    db.flush()
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            Event(
                event_key=key,
                session_id=session.id,
                kind="test",
                correlation_id=uuid4(),
                payload={},
            )
        )
        db.flush()


def test_direct_text_and_pdf_submissions_and_security_controls():
    """Verify text submission, PDF submission, oversized/corrupted PDF rejection, unauthorized access, and outdated attempt isolation."""
    raw_token_owner = secrets.token_urlsafe(32)
    raw_token_other = secrets.token_urlsafe(32)
    owner_id = None
    other_id = None
    session_id = None
    task_id = None
    created_submission_ids = []

    try:
        with transaction() as db:
            scenario = db.scalar(select(Scenario).where(Scenario.status == "available"))
            project = db.get(Project, scenario.project_id)
            owner = User(
                name="Controlled Test Owner",
                github_login=None,
                token_hash=hashlib.sha256(raw_token_owner.encode()).hexdigest(),
            )
            other = User(
                name="Controlled Test Intruder",
                github_login=None,
                token_hash=hashlib.sha256(raw_token_other.encode()).hexdigest(),
            )
            db.add_all([owner, other])
            db.flush()
            owner_id, other_id = owner.id, other.id

            session = Session(
                user_id=owner.id,
                project_id=project.id,
                scenario_id=scenario.id,
                working_repository=project.repository,
                repository_id=None,
            )
            db.add(session)
            db.flush()
            session_id = session.id

            req = Requirement(
                session_id=session.id,
                version=1,
                content={
                    "requirements": scenario.public_context["client_requirements"],
                    "acceptance_criteria": scenario.public_context["acceptance_criteria"],
                },
            )
            db.add(req)
            db.flush()

            task = Task(
                session_id=session.id,
                requirement_id=req.id,
                title=scenario.title,
                priority="normal",
                status="assigned",
            )
            db.add(task)
            db.flush()
            task_id = task.id

        client = TestClient(app)
        owner_headers = {"Authorization": f"Bearer {raw_token_owner}"}
        other_headers = {"Authorization": f"Bearer {raw_token_other}"}

        # 1. Text submission (Attempt 1)
        resp_text = client.post(
            f"/tasks/{task_id}/submissions/text",
            headers=owner_headers,
            json={"text_content": "def setdefault(field, value):\n    def transform(doc):\n        if field not in doc:\n            doc[field] = value\n    return transform"},
        )
        assert resp_text.status_code == 201, resp_text.text
        sub1 = resp_text.json()
        created_submission_ids.append(sub1["id"])
        assert sub1["submission_type"] == "TEXT"
        assert sub1["attempt_number"] == 1
        assert sub1["extraction_status"] == "extracted"

        # 2. Unauthorized user cannot submit or read owner's submissions
        resp_unauth = client.post(
            f"/tasks/{task_id}/submissions/text",
            headers=other_headers,
            json={"text_content": "Unauthorized submission attempt"},
        )
        assert resp_unauth.status_code == 403
        assert client.get(f"/submissions/{sub1['id']}", headers=other_headers).status_code == 403
        assert client.get(f"/tasks/{task_id}/submissions", headers=other_headers).status_code == 403

        # 3. Corrupted PDF rejection
        resp_corrupt = client.post(
            f"/tasks/{task_id}/submissions/pdf",
            headers=owner_headers,
            files={"file": ("corrupt.pdf", b"%PDF-1.4 broken binary payload", "application/pdf")},
        )
        assert resp_corrupt.status_code == 400

        # 4. Oversized PDF rejection (>10MB)
        oversized_payload = b"%PDF-1.4\n" + (b"0" * 10_500_000)
        resp_oversized = client.post(
            f"/tasks/{task_id}/submissions/pdf",
            headers=owner_headers,
            files={"file": ("huge.pdf", oversized_payload, "application/pdf")},
        )
        assert resp_oversized.status_code == 413

        # 5. Valid PDF submission (Attempt 2 / Revision)
        doc = fitz.open()
        p = doc.new_page()
        p.insert_text((40, 40), "Attempt 2 PDF Revision: Complete setdefault implementation and pytest suite.")
        pdf_bytes = doc.tobytes()
        doc.close()

        resp_pdf = client.post(
            f"/tasks/{task_id}/submissions/pdf",
            headers=owner_headers,
            files={"file": ("solution_v2.pdf", pdf_bytes, "application/pdf")},
        )
        assert resp_pdf.status_code == 201, resp_pdf.text
        sub2 = resp_pdf.json()
        created_submission_ids.append(sub2["id"])
        assert sub2["submission_type"] == "PDF"
        assert sub2["attempt_number"] == 2
        assert sub2["extraction_status"] == "extracted"
        assert sub2["extraction_metadata"]["page_count"] == 1
        assert "Attempt 2 PDF Revision" in sub2["extracted_content"]

        # 6. List submissions & verify attempt ordering
        list_resp = client.get(f"/tasks/{task_id}/submissions", headers=owner_headers)
        assert list_resp.status_code == 200
        items = list_resp.json()
        assert len(items) == 2
        assert [i["attempt_number"] for i in items] == [1, 2]

        # 7. Outdated submission review cannot approve newer submission
        assert not completion_allowed(
            qa_status="passed",
            verdict="approved",
            latest_submission=False,
            review_version=1,
            current_version=1,
            reviewed_attempt=1,
            tested_attempt=1,
            current_attempt=2,
        )

    finally:
        with transaction() as db:
            if session_id:
                db.execute(delete(Event).where(Event.session_id == session_id))
            if task_id:
                db.execute(delete(Evaluation).where(Evaluation.task_id == task_id))
                for sid in created_submission_ids:
                    db.execute(delete(TestRunRecord).where(TestRunRecord.submission_id == sid))
                    db.execute(delete(Review).where(Review.submission_id == sid))
                db.execute(
                     Task.__table__.update().where(Task.id == task_id).values(latest_submission_id=None)
                )
                db.execute(delete(Submission).where(Submission.task_id == task_id))
                db.execute(delete(Task).where(Task.id == task_id))
            if session_id:
                db.execute(delete(Requirement).where(Requirement.session_id == session_id))
                db.execute(delete(Session).where(Session.id == session_id))
            if owner_id:
                db.execute(delete(User).where(User.id == owner_id))
            if other_id:
                db.execute(delete(User).where(User.id == other_id))
