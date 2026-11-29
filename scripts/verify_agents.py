"""Opt-in live integration harness: real PostgreSQL, GitHub reads, direct text/PDF submissions, and provider calls.

Uses a labeled integration identity and actual imported scenario, never a fabricated PR or mock agent.
"""
import asyncio
import hashlib
import json
import os
import secrets
from pathlib import Path
from uuid import uuid4
import fitz
from dotenv import load_dotenv
from sqlalchemy import select
from database.connection import transaction
from database.models import (
    User,
    Session,
    Project,
    Scenario,
    Requirement,
    Task,
    Submission,
    TestRun,
    Review,
    Evaluation,
    SkillProfile,
    Event,
)
from core.config import settings
from core.contracts import AgentRequest
from core.registry import default_registry
from core.orchestrator import onboard
from services.agent_service import AgentService
from services.submission_service import (
    create_text_submission,
    create_pdf_submission,
    process_submission,
)


def _ensure_api_key():
    load_dotenv()
    sibling_env = Path(r"D:\Competitions\AOU\Simulation work\.env")
    if sibling_env.exists():
        load_dotenv(sibling_env, override=True)
    if not os.getenv("LLM_API_KEY") and os.getenv("GROQ_API_KEY"):
        os.environ["LLM_API_KEY"] = os.environ["GROQ_API_KEY"]
    settings.cache_clear()


def _build_improved_solution_pdf(scenario_title: str) -> bytes:
    doc = fitz.open()
    page1 = doc.new_page()
    page1_text = (
        f"INTEGRATION TEST ARTIFACT - Complete Technical Solution\n"
        f"Scenario: {scenario_title}\n"
        f"Target Module: tinydb/operations.py (Pinned Commit: 811910ccf6eeb84a76bf5fdd8ce36800737edf22)\n\n"
        "1. Requirement & Architecture Analysis\n"
        "In TinyDB, all update helpers in tinydb/operations.py (such as delete, increment, decrement, add, subtract, set)\n"
        "are factory functions that return a closure `transform(doc)` which mutates `doc` in-place.\n\n"
        "2. Full Implementation for tinydb/operations.py\n"
        "```python\n"
        "def setdefault(field, value):\n"
        '    """\n'
        "    Set a given field to value only if the field is not already present in the document.\n"
        "    Preserves any existing value, including None and False.\n"
        '    """\n'
        "    def transform(doc):\n"
        "        if field not in doc:\n"
        "            doc[field] = value\n"
        "    return transform\n"
        "```\n\n"
        "3. Acceptance Criteria Verification\n"
        "- Criterion 1: `setdefault(field, value)` returns an in-place transform closure `transform(doc)`.\n"
        "- Criterion 2: Existing values including `None`, `False`, `0`, and `''` are preserved because `field not in doc`\n"
        "  checks key membership rather than truthiness (`doc.get(field)` would fail on None/False).\n"
        "- Criterion 3: Missing fields are initialized to `value`, and all unrelated keys in `doc` remain untouched.\n"
    )
    page1.insert_text((40, 40), page1_text, fontsize=9.5)

    page2 = doc.new_page()
    page2_text = (
        "4. Unit Testing Strategy (tests/test_operations.py)\n"
        "Following the existing conventions in tests/test_operations.py:\n\n"
        "```python\n"
        "from tinydb.operations import setdefault\n\n"
        "def test_setdefault_adds_missing_field(db):\n"
        "    db.update(setdefault('status', 'pending'), where('int') == 1)\n"
        "    assert db.get(where('int') == 1)['status'] == 'pending'\n\n"
        "def test_setdefault_preserves_existing_value(db):\n"
        "    db.update(setdefault('char', 'z'), where('int') == 1)\n"
        "    assert db.get(where('int') == 1)['char'] == 'a'\n\n"
        "def test_setdefault_preserves_none_and_false(db):\n"
        "    doc_id = db.insert({'flag': False, 'nullable': None, 'other': 42})\n"
        "    db.update(setdefault('flag', True), doc_ids=[doc_id])\n"
        "    db.update(setdefault('nullable', 'filled'), doc_ids=[doc_id])\n"
        "    stored = db.get(doc_id=doc_id)\n"
        "    assert stored['flag'] is False\n"
        "    assert stored['nullable'] is None\n"
        "    assert stored['other'] == 42\n"
        "```\n\n"
        "5. Edge Cases Covered\n"
        "- Key absent -> initialized to default value.\n"
        "- Key present with truthy value -> preserved.\n"
        "- Key present with None -> preserved.\n"
        "- Key present with False or 0 -> preserved.\n"
        "- Unrelated document fields -> preserved without side effects.\n"
    )
    page2.insert_text((40, 40), page2_text, fontsize=9.5)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


async def verify():
    _ensure_api_key()
    registry = default_registry()
    service = AgentService(registry)

    with transaction() as db:
        scenario = db.scalar(
            select(Scenario).where(
                Scenario.status == "available",
                Scenario.title == "Add a non-destructive default update operation",
            )
        )
        if scenario is None:
            scenario = db.scalar(
                select(Scenario).where(Scenario.status == "available").order_by(Scenario.title)
            )
        if scenario is None:
            raise RuntimeError("Validated scenario required")
        project = db.get(Project, scenario.project_id)

    token = secrets.token_urlsafe(32)
    with transaction() as db:
        user = User(
            name="Live E2E Integration Verification (Controlled Test Artifact)",
            github_login=None,
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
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

    report = {
        "session_id": str(session.id),
        "user_id": str(user.id),
        "project_id": str(project.id),
        "project": project.repository,
        "base_sha": project.base_sha,
        "scenario_id": str(scenario.id),
        "scenario_title": scenario.title,
        "fixture": "INTEGRATION_TEST_ARTIFACT: Controlled E2E direct text & PDF submission verification (no PR required)",
        "agents": {},
        "submissions": [],
    }

    # Step 3 & 4: Run Client and PM onboarding to present requirements and persist task
    print("1. Running Client & PM onboarding...")
    await onboard(session.id, registry)
    with transaction() as db:
        task = db.scalar(select(Task).where(Task.session_id == session.id))
        assert task is not None, "PM onboarding must create and persist a task"
        task_id = task.id
        report["persisted_task_id"] = str(task.id)
        report["initial_task_status"] = task.status
        report["task_title"] = task.title
    print(f"   Task created: {task_id} ({report['task_title']}) status={report['initial_task_status']}")
    await asyncio.sleep(15)

    # Step 3b: Explicit Client clarification question
    conversation = uuid4()
    client_req = AgentRequest(
        request_id=uuid4(),
        session_id=session.id,
        user_id=user.id,
        project_id=project.id,
        scenario_id=scenario.id,
        task_id=task_id,
        conversation_id=conversation,
        target_agent="client",
        channel="text",
        correlation_id=uuid4(),
        event_type="user_message",
        message="Please explain the business requirements for setdefault and confirm what should happen if a field already has None or False.",
    )
    client_res = await service.run(client_req)
    assert client_res.status == "success"
    assert await service.run(client_req) == client_res
    report["agents"]["client"] = client_res.model_dump(mode="json")
    print("2. Client clarification verified.")
    await asyncio.sleep(15)

    # Step 5: Ask Senior Agent a repository-aware mentoring question
    senior_req = AgentRequest(
        request_id=uuid4(),
        session_id=session.id,
        user_id=user.id,
        project_id=project.id,
        scenario_id=scenario.id,
        task_id=task_id,
        conversation_id=conversation,
        target_agent="senior",
        channel="text",
        correlation_id=uuid4(),
        event_type="user_message",
        message="Can you inspect tinydb/operations.py and explain how existing operations like set or increment are structured? Give me a progressive hint without solving setdefault.",
    )
    senior_res = await service.run(senior_req)
    assert senior_res.status == "success"
    report["agents"]["senior"] = senior_res.model_dump(mode="json")
    print("3. Senior mentoring verified (evidence count:", len(senior_res.evidence_references), ").")
    await asyncio.sleep(20)

    # Step 6: Submit an intentionally incomplete text solution
    incomplete_text = (
        "INTEGRATION TEST ARTIFACT - Attempt 1 (Incomplete Text Solution)\n"
        "Here is my draft for tinydb/operations.py:\n"
        "```python\n"
        "def setdefault(field, value):\n"
        "    def transform(doc):\n"
        "        if not doc.get(field):\n"
        "            doc[field] = value\n"
        "    return transform\n"
        "```\n"
        "I have not written any unit tests yet."
    )
    sub1 = create_text_submission(user, task_id, incomplete_text)
    print(f"4. Submitted Attempt 1 (TEXT): {sub1.id} attempt={sub1.attempt_number}")

    # Step 7, 8, 9, 10: Run actual QA, Senior review, and PM transition
    wf1 = await process_submission(sub1.id, registry)
    with transaction() as db:
        sub1_db = db.get(Submission, sub1.id)
        qa1 = db.scalar(select(TestRun).where(TestRun.submission_id == sub1.id))
        rev1 = db.scalar(select(Review).where(Review.submission_id == sub1.id))
        eval1 = db.scalar(select(Evaluation).where(Evaluation.submission_id == sub1.id))
        task_after_1 = db.get(Task, task_id)
        report["submissions"].append(
            {
                "submission_id": str(sub1_db.id),
                "type": sub1_db.submission_type,
                "attempt_number": sub1_db.attempt_number,
                "submission_status": sub1_db.status,
                "task_status_after": task_after_1.status,
                "task_revision_count": task_after_1.revision_count,
                "workflow_result": wf1,
                "qa_report": qa1.result if qa1 else None,
                "senior_review": rev1.findings if rev1 else None,
                "evaluation": eval1.assessment if eval1 else None,
            }
        )
    print(
        f"   Attempt 1 reviewed: qa={qa1.status}, senior={rev1.verdict}, task_status={task_after_1.status}, revisions={task_after_1.revision_count}"
    )
    await asyncio.sleep(20)

    # Step 11 & 12: Submit an improved PDF solution and verify real PDF extraction
    pdf_bytes = _build_improved_solution_pdf(scenario.title)
    sub2 = create_pdf_submission(
        user,
        task_id,
        pdf_bytes,
        filename="tinydb_setdefault_solution.pdf",
        content_type="application/pdf",
    )
    print(
        f"5. Submitted Attempt 2 (PDF): {sub2.id} attempt={sub2.attempt_number} extraction_status={sub2.extraction_status} pages={sub2.extraction_metadata.get('page_count')}"
    )

    # Step 13, 14, 15, 16: Run actual review workflow again and verify records
    wf2 = await process_submission(sub2.id, registry)
    with transaction() as db:
        sub2_db = db.get(Submission, sub2.id)
        qa2 = db.scalar(select(TestRun).where(TestRun.submission_id == sub2.id))
        rev2 = db.scalar(select(Review).where(Review.submission_id == sub2.id))
        eval2 = db.scalar(select(Evaluation).where(Evaluation.submission_id == sub2.id))
        task_after_2 = db.get(Task, task_id)
        skills = db.scalars(select(SkillProfile).where(SkillProfile.user_id == user.id)).all()
        events = db.scalars(select(Event).where(Event.session_id == session.id)).all()
        report["submissions"].append(
            {
                "submission_id": str(sub2_db.id),
                "type": sub2_db.submission_type,
                "attempt_number": sub2_db.attempt_number,
                "file_path": sub2_db.file_path,
                "extraction_status": sub2_db.extraction_status,
                "extraction_metadata": sub2_db.extraction_metadata,
                "submission_status": sub2_db.status,
                "task_status_after": task_after_2.status,
                "task_revision_count": task_after_2.revision_count,
                "workflow_result": wf2,
                "qa_report": qa2.result if qa2 else None,
                "senior_review": rev2.findings if rev2 else None,
                "evaluation": eval2.assessment if eval2 else None,
            }
        )
        report["final_task_status"] = task_after_2.status
        report["skill_profiles"] = [{"skill": s.skill, "evidence": s.evidence} for s in skills]
        report["session_events"] = [
            {"id": str(e.id), "key": e.event_key, "kind": e.kind, "status": e.status} for e in events
        ]

    print(
        f"   Attempt 2 reviewed: qa={qa2.status}, senior={rev2.verdict}, task_status={task_after_2.status}"
    )
    Path("artifacts/live-agents.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("End-to-end verification completed and written to artifacts/live-agents.json")
    return report


if __name__ == "__main__":
    asyncio.run(verify())
