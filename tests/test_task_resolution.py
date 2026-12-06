"""Regression tests verifying primary-task resolution across chat, stream, and voice."""

import hashlib
import hmac
import importlib.util
import json
import secrets
import sys
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import api.auth
import database.connection as db_conn
import services.agent_services as agent_services_mod
import services.event_service as event_service_mod
from agents.pm import entrypoint as pm_entrypoint
from agents.pm import graph as pm_graph
from api.schemas import ChatInput
from core.contracts import AgentRequest, AgentResult, AgentStreamEvent
from core.registry import AgentRegistry
from database.models import (
    Base,
    Company,
    Event,
    Message,
    Project,
    Requirement,
    Review,
    Scenario,
    Session,
    Submission,
    Task,
    User,
)
from database.models import TestRun as TestRunRecord


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(element, compiler, **kw):
    return compiler.visit_JSON(element, **kw)


class _ScriptedPMLLM:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = 0
        self.prompts = []

    async def ainvoke(self, messages):
        self.calls += 1
        self.prompts.append(messages)
        item = self.responses.pop(0) if self.responses else self._default_payload()
        return type("Msg", (), {"content": item if isinstance(item, str) else json.dumps(item)})()

    @staticmethod
    def _default_payload():
        return {
            "intent": "progress_status",
            "task_title": None,
            "priority": "normal",
            "priority_rationale": "Grounded in session state.",
            "blocker_type": "none",
            "recommended_coworker": "none",
            "suggested_milestones": [],
            "mandatory_revisions": [],
            "optional_improvements": [],
            "ambiguities_for_client": [],
            "reply": "Reviewed your task context and persisted reports in Arabic للعربي or English.",
        }


def _pm_decision_json(reply: str):
    return {
        "intent": "progress_status",
        "task_title": None,
        "priority": "normal",
        "priority_rationale": "Grounded in session state.",
        "blocker_type": "none",
        "recommended_coworker": "none",
        "suggested_milestones": [],
        "mandatory_revisions": [],
        "optional_improvements": [],
        "ambiguities_for_client": [],
        "reply": reply,
    }


def _wrap_pm_spy(observed: list):
    class _SpyPM:
        async def run(self, request, services):
            observed.append(
                {
                    "channel": request.channel,
                    "task_id": request.task_id,
                    "session_id": request.session_id,
                }
            )
            return await pm_entrypoint.run(request, services)

        async def stream(self, request, services):
            async for ev in pm_entrypoint.stream(request, services):
                yield ev

    return _SpyPM()


def _parse_final_sse(response) -> dict:
    events = []
    for raw_line in response.text.splitlines():
        if raw_line.startswith("data: "):
            events.append(json.loads(raw_line[6:]))
    finals = [ev for ev in events if ev.get("type") == "final"]
    assert finals, f"No final SSE event received: {response.text}"
    return finals[-1]["result"]


def _worker_headers(secret: str) -> dict[str, str]:
    sig = hmac.new(secret.encode(), b"workplace-voice-worker-v1", hashlib.sha256).hexdigest()
    return {"Authorization": f"VoiceWorker {sig}"}


@pytest.fixture
def task_env(monkeypatch):
    if importlib.util.find_spec("defusedxml") is None:
        monkeypatch.setitem(sys.modules, "defusedxml", SimpleNamespace(ElementTree=None))
    if importlib.util.find_spec("jwt") is None:
        monkeypatch.setitem(sys.modules, "jwt", SimpleNamespace(encode=lambda *a, **k: ""))

    import main
    import services.agent_service as agent_service_mod
    import services.submission_service as submission_service_mod
    from core import orchestrator

    sqlite_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(sqlite_engine)
    session_factory = sessionmaker(sqlite_engine, expire_on_commit=False)

    def _test_transaction():
        return session_factory.begin()

    for mod in (
        db_conn,
        orchestrator,
        event_service_mod,
        submission_service_mod,
        agent_services_mod,
        agent_service_mod,
        api.auth,
        main,
    ):
        if hasattr(mod, "transaction"):
            monkeypatch.setattr(mod, "transaction", _test_transaction)
    monkeypatch.setattr(db_conn, "engine", lambda: sqlite_engine)
    monkeypatch.setenv("LIVEKIT_API_SECRET", "voice-worker-test-secret")

    owner_token = secrets.token_urlsafe(24)
    other_token = secrets.token_urlsafe(24)

    with db_conn.transaction() as db:
        company = Company(name="Nile Software Systems", policies={})
        db.add(company)
        db.flush()

        project = Project(
            company_id=company.id,
            repository="msiemens/tinydb",
            base_sha="811910ccf6eeb84a76bf5fdd8ce36800737edf22",
            manifest={"name": "TinyDB"},
        )
        db.add(project)
        db.flush()

        scenario = Scenario(
            project_id=project.id,
            version=1,
            title="Add a non-destructive default update operation",
            status="available",
            public_context={
                "ticket_key": "TINY-3",
                "task_title": "Add a non-destructive default update operation",
                "business_context": "Inventory updates need a non-destructive default operation.",
                "task_category": "feature",
                "difficulty": "junior",
                "estimated_minutes": 45,
                "client_requirements": [
                    "Fill an absent field while preserving an existing value.",
                    "Support any value including None and False.",
                ],
                "acceptance_criteria": [
                    "setdefault(field, value) returns an in-place transform.",
                    "An existing value, including None and False, is preserved.",
                ],
            },
            validation={},
        )
        db.add(scenario)
        db.flush()

        owner = User(
            name="Owner Dev",
            github_login=None,
            token_hash=hashlib.sha256(owner_token.encode()).hexdigest(),
        )
        other = User(
            name="Other Dev",
            github_login=None,
            token_hash=hashlib.sha256(other_token.encode()).hexdigest(),
        )
        db.add_all([owner, other])
        db.flush()

        session = Session(
            user_id=owner.id,
            project_id=project.id,
            scenario_id=scenario.id,
            working_repository=project.repository,
            repository_id=None,
        )
        foreign_session = Session(
            user_id=other.id,
            project_id=project.id,
            scenario_id=scenario.id,
            working_repository=project.repository,
            repository_id=None,
        )
        db.add_all([session, foreign_session])
        db.flush()

        req_v1 = Requirement(
            session_id=session.id,
            version=1,
            content={
                "requirements": scenario.public_context["client_requirements"],
                "acceptance_criteria": scenario.public_context["acceptance_criteria"],
            },
        )
        req_foreign = Requirement(
            session_id=foreign_session.id,
            version=1,
            content={
                "requirements": scenario.public_context["client_requirements"],
                "acceptance_criteria": scenario.public_context["acceptance_criteria"],
            },
        )
        db.add_all([req_v1, req_foreign])
        db.flush()

        foreign_task = Task(
            session_id=foreign_session.id,
            requirement_id=req_foreign.id,
            title="Foreign user task",
            priority="normal",
            status="assigned",
        )
        db.add(foreign_task)
        db.flush()

        session_id = session.id
        owner_id = owner.id
        req_v1_id = req_v1.id
        foreign_task_id = foreign_task.id

    observed = []
    reg = AgentRegistry()

    class _StubAgent:
        def __init__(self, role):
            self._role = role

        async def run(self, request, services):
            return AgentResult(request_id=request.request_id, agent_role=self._role, status="success", reply="ok")

        async def stream(self, request, services):
            res = await self.run(request, services)
            yield AgentStreamEvent(type="text_delta", text=res.reply)
            yield AgentStreamEvent(type="final", result=res)

    for role in ("client", "senior", "qa"):
        reg.register(role, _StubAgent(role))
    reg.register("pm", _wrap_pm_spy(observed))
    monkeypatch.setattr(main, "registry", reg)
    monkeypatch.setattr(main.agent_service, "registry", reg)

    yield {
        "main": main,
        "client": TestClient(main.app),
        "headers": {"Authorization": f"Bearer {owner_token}"},
        "voice_headers": _worker_headers("voice-worker-test-secret"),
        "session_id": session_id,
        "owner_id": owner_id,
        "req_v1_id": req_v1_id,
        "foreign_task_id": foreign_task_id,
        "observed": observed,
    }
    pm_graph.llm_factory = pm_graph._default_llm


def _add_task_with_review(
    session_id: UUID,
    user_id: UUID,
    req_id: UUID,
    *,
    title: str,
    status: str,
    created_at: datetime,
    priority: str = "normal",
    qa_status: str = "failed",
    review_verdict: str = "changes_requested",
    qa_detail: str = "Falsy key check overwrites None/False.",
    senior_finding: str = "Use `field not in doc` instead of truthiness.",
    sub_code: str = "def setdefault(f, v): return lambda doc: doc",
) -> UUID:
    with db_conn.transaction() as db:
        task = Task(
            session_id=session_id,
            requirement_id=req_id,
            title=title,
            priority=priority,
            status=status,
            revision_count=1 if status == "changes_requested" else 0,
            created_at=created_at,
        )
        db.add(task)
        db.flush()

        sub = Submission(
            user_id=user_id,
            session_id=session_id,
            task_id=task.id,
            submission_type="TEXT",
            text_content=sub_code,
            extracted_content=sub_code,
            extraction_status="extracted",
            extraction_metadata={"page_count": 1, "total_characters": len(sub_code)},
            requirements_version=1,
            requirement_version=1,
            attempt_number=1,
            status="approved" if status == "completed" else "changes_requested",
        )
        db.add(sub)
        db.flush()

        task.latest_submission_id = sub.id
        db.add(
            TestRunRecord(
                submission_id=sub.id,
                head_sha=sub.head_sha,
                status=qa_status,
                result={
                    "status": qa_status,
                    "verdict": qa_status,
                    "counts": {"criteria_total": 2, "met": 2 if qa_status == "passed" else 1},
                    "evaluation_methods": ["static_code_review"],
                    "findings": [
                        {
                            "criterion": "Preserve None and False",
                            "status": "met" if qa_status == "passed" else "not_met",
                            "evaluation_method": "static_code_review",
                            "evidence_type": "static_analysis",
                            "detail": qa_detail,
                        }
                    ],
                    "explanation": qa_detail,
                },
            )
        )
        db.add(
            Review(
                submission_id=sub.id,
                head_sha=sub.head_sha,
                requirement_version=1,
                verdict=review_verdict,
                findings={
                    "verdict": review_verdict,
                    "findings": [senior_finding],
                    "attempt_number": 1,
                    "requirement_version": 1,
                },
            )
        )
        return task.id


def test_session_with_no_tasks_keeps_task_id_none(task_env):
    llm = _ScriptedPMLLM(
        _pm_decision_json("No task has been created for this session yet."),
        _pm_decision_json("No task has been created for this session yet."),
    )
    pm_graph.llm_factory = lambda: llm
    client = task_env["client"]
    sid = str(task_env["session_id"])

    chat_res = client.post(
        "/agents/pm/chat",
        headers=task_env["headers"],
        json={"session_id": sid, "conversation_id": sid, "message": "What is my task?"},
    )
    assert chat_res.status_code == 200

    stream_res = client.post(
        "/agents/pm/stream",
        headers=task_env["headers"],
        json={"session_id": sid, "conversation_id": sid, "message": "Stream check"},
    )
    assert stream_res.status_code == 200
    _parse_final_sse(stream_res)

    assert [o["task_id"] for o in task_env["observed"]] == [None, None]


def test_single_active_task_without_task_id_attaches_submission_reports_and_evidence(task_env):
    t1_id = _add_task_with_review(
        task_env["session_id"],
        task_env["owner_id"],
        task_env["req_v1_id"],
        title="Active setdefault task",
        status="changes_requested",
        created_at=datetime.now(UTC) - timedelta(minutes=5),
    )
    llm = _ScriptedPMLLM(
        _pm_decision_json("Fix AC2 falsy check flagged by QA and Senior before resubmitting."),
        _pm_decision_json("Fix AC2 falsy check flagged by QA and Senior before resubmitting."),
        _pm_decision_json("الحالة الرسمية: مطلوب تعديلات — راجع ملاحظة الـ QA والسينيور قبل الرفع تاني."),
    )
    pm_graph.llm_factory = lambda: llm
    client = task_env["client"]
    sid = str(task_env["session_id"])

    chat_res = client.post(
        "/agents/pm/chat",
        headers=task_env["headers"],
        json={"session_id": sid, "conversation_id": sid, "message": "What happened on my submission?"},
    )
    assert chat_res.status_code == 200
    chat_body = chat_res.json()

    stream_res = client.post(
        "/agents/pm/stream",
        headers=task_env["headers"],
        json={"session_id": sid, "conversation_id": sid, "message": "What happened on my submission?"},
    )
    assert stream_res.status_code == 200
    stream_body = _parse_final_sse(stream_res)

    voice_res = client.post(
        "/voice/internal/stream",
        headers=task_env["voice_headers"],
        json={
            "session_id": sid,
            "conversation_id": str(uuid4()),
            "role": "pm",
            "message": "إيه أخبار التسليم؟",
        },
    )
    assert voice_res.status_code == 200
    voice_body = _parse_final_sse(voice_res)

    # Chat, stream, and voice relay all resolve the exact same task_id and expose full evidence.
    assert [o["task_id"] for o in task_env["observed"]] == [t1_id, t1_id, t1_id]
    for body in (chat_body, stream_body, voice_body):
        kinds = {e["kind"] for e in body["evidence_references"]}
        assert {"scenario", "requirement", "submission", "test_run", "review"} <= kinds

    # Verify authorized_context passed to PM prompt includes submission, QA report, and Senior review cleanly.
    for prompt_idx in (0, 1, 2):
        prompt_json = json.loads(llm.prompts[prompt_idx][1].content.split("\n\nReturn ONLY")[0])
        ctx = prompt_json["authorized_context"]
        sub_reviews = ctx["submission_and_reviews"]
        assert sub_reviews["reports_unavailable_reason"] is None
        assert sub_reviews["submission"]["submission_type"] == "TEXT"
        assert sub_reviews["qa_report"]["status"] == "failed"
        assert sub_reviews["senior_review"]["verdict"] == "changes_requested"
        assert ctx["task_state"]["active_task"]["id"] == str(t1_id)


def test_single_completed_task_without_task_id_still_resolves_reports_and_evidence(task_env):
    t_done = _add_task_with_review(
        task_env["session_id"],
        task_env["owner_id"],
        task_env["req_v1_id"],
        title="Completed setdefault task",
        status="completed",
        created_at=datetime.now(UTC) - timedelta(minutes=10),
        qa_status="passed",
        review_verdict="approved",
        qa_detail="All criteria met.",
        senior_finding="Clean solution.",
    )
    llm = _ScriptedPMLLM(
        _pm_decision_json("Your task is completed and both QA and Senior approved it."),
        _pm_decision_json("Your task is completed and both QA and Senior approved it."),
    )
    pm_graph.llm_factory = lambda: llm
    client = task_env["client"]
    sid = str(task_env["session_id"])

    chat_res = client.post(
        "/agents/pm/chat",
        headers=task_env["headers"],
        json={"session_id": sid, "conversation_id": sid, "message": "Summarize my review"},
    ).json()
    stream_res = _parse_final_sse(
        client.post(
            "/agents/pm/stream",
            headers=task_env["headers"],
            json={"session_id": sid, "conversation_id": sid, "message": "Summarize my review"},
        )
    )

    assert [o["task_id"] for o in task_env["observed"]] == [t_done, t_done]
    for body in (chat_res, stream_res):
        assert {"submission", "test_run", "review"} <= {e["kind"] for e in body["evidence_references"]}
    ctx = json.loads(llm.prompts[0][1].content.split("\n\nReturn ONLY")[0])["authorized_context"]
    assert ctx["submission_and_reviews"]["reports_unavailable_reason"] is None
    assert ctx["blocker_signals"]["observed_blockers"] == []
    assert ctx["submission_and_reviews"]["review_outcome"] == "completed"


def test_multiple_tasks_older_completed_newer_active_prefers_active_across_all_channels(task_env):
    with db_conn.transaction() as db:
        req_v2 = Requirement(
            session_id=task_env["session_id"],
            version=2,
            content={"requirements": ["Rule 2"], "acceptance_criteria": ["AC2"]},
        )
        db.add(req_v2)
        db.flush()
        req_v2_id = req_v2.id

    base_ts = datetime.now(UTC) - timedelta(hours=1)
    t_old_done = _add_task_with_review(
        task_env["session_id"],
        task_env["owner_id"],
        task_env["req_v1_id"],
        title="Older completed task",
        status="completed",
        created_at=base_ts,
        qa_status="passed",
        review_verdict="approved",
        qa_detail="Old passed",
        senior_finding="Old approved",
    )
    t_new_active = _add_task_with_review(
        task_env["session_id"],
        task_env["owner_id"],
        req_v2_id,
        title="Newer active task",
        status="changes_requested",
        created_at=base_ts + timedelta(minutes=10),
        qa_detail="Newer failure",
        senior_finding="Newer feedback",
    )
    assert t_old_done != t_new_active

    llm = _ScriptedPMLLM(
        _pm_decision_json("Focus on the newer active task revisions."),
        _pm_decision_json("Focus on the newer active task revisions."),
        _pm_decision_json("خلينا نركز دلوقتي على تعديلات المهمة الجديدة."),
    )
    pm_graph.llm_factory = lambda: llm
    client = task_env["client"]
    sid = str(task_env["session_id"])

    assert client.post(
        "/agents/pm/chat",
        headers=task_env["headers"],
        json={"session_id": sid, "conversation_id": sid, "message": "Status?"},
    ).status_code == 200
    assert client.post(
        "/agents/pm/stream",
        headers=task_env["headers"],
        json={"session_id": sid, "conversation_id": sid, "message": "Status?"},
    ).status_code == 200
    assert client.post(
        "/voice/internal/stream",
        headers=task_env["voice_headers"],
        json={"session_id": sid, "conversation_id": str(uuid4()), "role": "pm", "message": "الحالة إيه؟"},
    ).status_code == 200

    assert [o["task_id"] for o in task_env["observed"]] == [t_new_active, t_new_active, t_new_active]


def test_multiple_active_tasks_and_explicit_override_and_invalid_foreign_task_rejection(task_env):
    with db_conn.transaction() as db:
        req_v2 = Requirement(
            session_id=task_env["session_id"],
            version=2,
            content={"requirements": ["Rule 2"], "acceptance_criteria": ["AC2"]},
        )
        db.add(req_v2)
        db.flush()
        req_v2_id = req_v2.id

    base_ts = datetime.now(UTC) - timedelta(hours=1)
    t_old_active = _add_task_with_review(
        task_env["session_id"],
        task_env["owner_id"],
        task_env["req_v1_id"],
        title="Older active task",
        status="assigned",
        created_at=base_ts,
        qa_detail="Old active QA detail",
        senior_finding="Old active Senior finding",
    )
    t_new_active = _add_task_with_review(
        task_env["session_id"],
        task_env["owner_id"],
        req_v2_id,
        title="Newer active task",
        status="changes_requested",
        created_at=base_ts + timedelta(minutes=15),
        qa_detail="Newer active QA detail",
        senior_finding="Newer active Senior finding",
    )

    llm = _ScriptedPMLLM(
        _pm_decision_json("Checking newer active task."),
        _pm_decision_json("Checking newer active task."),
        _pm_decision_json("نراجع المهمة الأحدث دلوقتي."),
        _pm_decision_json("Checking explicit older active task."),
        _pm_decision_json("Checking explicit older active task."),
    )
    pm_graph.llm_factory = lambda: llm
    client = task_env["client"]
    sid = str(task_env["session_id"])

    # Default resolution across chat, stream, and voice picks newest active task.
    assert client.post(
        "/agents/pm/chat",
        headers=task_env["headers"],
        json={"session_id": sid, "conversation_id": sid, "message": "Latest?"},
    ).status_code == 200
    assert client.post(
        "/agents/pm/stream",
        headers=task_env["headers"],
        json={"session_id": sid, "conversation_id": sid, "message": "Latest?"},
    ).status_code == 200
    assert client.post(
        "/voice/internal/stream",
        headers=task_env["voice_headers"],
        json={"session_id": sid, "conversation_id": str(uuid4()), "role": "pm", "message": "إيه الأحدث؟"},
    ).status_code == 200

    # Explicit valid task_id overrides default primary selection on chat and stream.
    assert client.post(
        "/agents/pm/chat",
        headers=task_env["headers"],
        json={
            "session_id": sid,
            "conversation_id": sid,
            "task_id": str(t_old_active),
            "message": "Check older task",
        },
    ).status_code == 200
    assert client.post(
        "/agents/pm/stream",
        headers=task_env["headers"],
        json={
            "session_id": sid,
            "conversation_id": sid,
            "task_id": str(t_old_active),
            "message": "Check older task",
        },
    ).status_code == 200

    assert [o["task_id"] for o in task_env["observed"]] == [
        t_new_active,
        t_new_active,
        t_new_active,
        t_old_active,
        t_old_active,
    ]
    explicit_ctx = json.loads(llm.prompts[3][1].content.split("\n\nReturn ONLY")[0])["authorized_context"]
    assert explicit_ctx["task_state"]["active_task"]["id"] == str(t_old_active)
    assert explicit_ctx["submission_and_reviews"]["qa_report"]["explanation"] == "Old active QA detail"

    # Invalid and foreign task IDs must NEVER fall back to primary task and must return HTTP 403 before streaming.
    before_calls = len(task_env["observed"])
    for bad_task_id in (str(uuid4()), str(task_env["foreign_task_id"])):
        bad_chat = client.post(
            "/agents/pm/chat",
            headers=task_env["headers"],
            json={
                "session_id": sid,
                "conversation_id": sid,
                "task_id": bad_task_id,
                "message": "Should fail",
            },
        )
        assert bad_chat.status_code == 403
        assert bad_chat.json()["detail"] == "Task scope mismatch"

        bad_stream = client.post(
            "/agents/pm/stream",
            headers=task_env["headers"],
            json={
                "session_id": sid,
                "conversation_id": sid,
                "task_id": bad_task_id,
                "message": "Should fail",
            },
        )
        assert bad_stream.status_code == 403
        assert bad_stream.headers["content-type"].startswith("application/json")
        assert bad_stream.json()["detail"] == "Task scope mismatch"
    assert len(task_env["observed"]) == before_calls


def test_sse_explicit_task_authorization_before_stream_and_defense_in_depth(task_env, monkeypatch):
    main = task_env["main"]
    client = task_env["client"]
    sid = str(task_env["session_id"])

    with db_conn.transaction() as db:
        owner_session = db.get(Session, task_env["session_id"])
        project_id = owner_session.project_id
        scenario_id = owner_session.scenario_id
        other_owner_session = Session(
            user_id=task_env["owner_id"],
            project_id=project_id,
            scenario_id=scenario_id,
            working_repository=owner_session.working_repository,
            repository_id=None,
        )
        db.add(other_owner_session)
        db.flush()
        other_owner_req = Requirement(
            session_id=other_owner_session.id,
            version=1,
            content={"requirements": ["Other session rule"], "acceptance_criteria": ["Other AC"]},
        )
        db.add(other_owner_req)
        db.flush()
        other_owner_task = Task(
            session_id=other_owner_session.id,
            requirement_id=other_owner_req.id,
            title="Same user other session task",
            priority="normal",
            status="assigned",
        )
        db.add(other_owner_task)
        db.flush()
        same_user_other_session_task_id = other_owner_task.id

    valid_task_id = _add_task_with_review(
        task_env["session_id"],
        task_env["owner_id"],
        task_env["req_v1_id"],
        title="Valid active task",
        status="in_progress",
        created_at=datetime.now(UTC) - timedelta(minutes=2),
    )

    llm = _ScriptedPMLLM(
        _pm_decision_json("Explicit valid task stream."),
        _pm_decision_json("Omitted task stream."),
    )
    pm_graph.llm_factory = lambda: llm

    tx_calls = []
    real_tx = main.transaction

    def _counting_tx():
        tx_calls.append(1)
        return real_tx()

    monkeypatch.setattr(main, "transaction", _counting_tx)

    stream_calls = 0
    real_stream = main.agent_service.stream

    async def _spying_stream(req):
        nonlocal stream_calls
        stream_calls += 1
        async for event in real_stream(req):
            yield event

    monkeypatch.setattr(main.agent_service, "stream", _spying_stream)

    streaming_responses = 0
    real_streaming_response = main.StreamingResponse

    def _spying_streaming_response(*args, **kwargs):
        nonlocal streaming_responses
        streaming_responses += 1
        return real_streaming_response(*args, **kwargs)

    monkeypatch.setattr(main, "StreamingResponse", _spying_streaming_response)

    with db_conn.transaction() as db:
        before_events = len(db.scalars(select(Event)).all())
        before_messages = len(db.scalars(select(Message)).all())

    for bad_task_id in (uuid4(), task_env["foreign_task_id"], same_user_other_session_task_id):
        tx_calls.clear()
        resp = client.post(
            "/agents/pm/stream",
            headers=task_env["headers"],
            json={
                "session_id": sid,
                "conversation_id": sid,
                "task_id": str(bad_task_id),
                "message": "Blocked before SSE starts",
            },
        )
        assert resp.status_code == 403
        assert resp.headers["content-type"].startswith("application/json")
        assert resp.json()["detail"] == "Task scope mismatch"
        assert len(tx_calls) == 1

    assert stream_calls == 0
    assert streaming_responses == 0
    assert len(task_env["observed"]) == 0

    with db_conn.transaction() as db:
        assert len(db.scalars(select(Event)).all()) == before_events
        assert len(db.scalars(select(Message)).all()) == before_messages

    # Single-transaction agent_request preserves valid explicit task_id and omitted primary resolution on SSE.
    tx_calls.clear()
    valid_stream = client.post(
        "/agents/pm/stream",
        headers=task_env["headers"],
        json={
            "session_id": sid,
            "conversation_id": sid,
            "task_id": str(valid_task_id),
            "message": "Explicit valid task",
        },
    )
    assert valid_stream.status_code == 200
    assert valid_stream.headers["content-type"].startswith("text/event-stream")
    _parse_final_sse(valid_stream)
    assert len(tx_calls) == 1

    tx_calls.clear()
    omitted_stream = client.post(
        "/agents/pm/stream",
        headers=task_env["headers"],
        json={
            "session_id": sid,
            "conversation_id": sid,
            "message": "Omitted task resolves primary",
        },
    )
    assert omitted_stream.status_code == 200
    assert omitted_stream.headers["content-type"].startswith("text/event-stream")
    _parse_final_sse(omitted_stream)
    assert len(tx_calls) == 1
    assert stream_calls == 2
    assert streaming_responses == 2
    assert [o["task_id"] for o in task_env["observed"]] == [valid_task_id, valid_task_id]

    # Defense in depth: AgentServices still enforces task scope directly when called without agent_request().
    for bad_task_id in (uuid4(), task_env["foreign_task_id"], same_user_other_session_task_id):
        direct_req = AgentRequest(
            request_id=uuid4(),
            session_id=task_env["session_id"],
            user_id=task_env["owner_id"],
            target_agent="pm",
            project_id=project_id,
            scenario_id=scenario_id,
            task_id=bad_task_id,
            conversation_id=task_env["session_id"],
            channel="text",
            event_type="user_message",
            message="Direct scope check",
            correlation_id=uuid4(),
        )
        with pytest.raises(PermissionError, match="Task scope mismatch"):
            agent_services_mod.AgentServices(direct_req)

    # Also verify agent_request() itself never exceeds one DB transaction for explicit or omitted task_id.
    owner_user = SimpleNamespace(id=task_env["owner_id"])
    tx_calls.clear()
    explicit_req = main.agent_request(
        "pm",
        ChatInput(session_id=task_env["session_id"], conversation_id=task_env["session_id"], task_id=valid_task_id, message="hi"),
        owner_user,
    )
    assert explicit_req.task_id == valid_task_id
    assert len(tx_calls) == 1

    tx_calls.clear()
    omitted_req = main.agent_request(
        "pm",
        ChatInput(session_id=task_env["session_id"], conversation_id=task_env["session_id"], message="hi"),
        owner_user,
    )
    assert omitted_req.task_id == valid_task_id
    assert len(tx_calls) == 1


def test_agent_services_context_exposes_persisted_priority_and_requirement_id_across_multiple_tasks(task_env):
    from agents.pm.planning import build_pm_frame

    with db_conn.transaction() as db:
        sess = db.get(Session, task_env["session_id"])
        project_id = sess.project_id
        scenario_id = sess.scenario_id
        req_v2 = Requirement(
            session_id=task_env["session_id"],
            version=2,
            content={
                "requirements": ["Rule 1", "Rule 2 urgent fix"],
                "acceptance_criteria": ["AC1", "AC2"],
            },
        )
        db.add(req_v2)
        db.flush()
        req_v2_id = req_v2.id

    now_ts = datetime.now(UTC)
    # Insert newer task first with explicit newer created_at to verify chronological DB ordering.
    newer_task_id = _add_task_with_review(
        task_env["session_id"],
        task_env["owner_id"],
        req_v2_id,
        title="Newer urgent task",
        status="in_progress",
        priority="high",
        created_at=now_ts - timedelta(minutes=1),
    )
    older_task_id = _add_task_with_review(
        task_env["session_id"],
        task_env["owner_id"],
        task_env["req_v1_id"],
        title="Older completed task",
        status="completed",
        priority="low",
        created_at=now_ts - timedelta(minutes=10),
    )

    with db_conn.transaction() as db:
        sess = db.get(Session, task_env["session_id"])
        owner_req = AgentRequest(
            request_id=uuid4(),
            session_id=task_env["session_id"],
            user_id=task_env["owner_id"],
            target_agent="pm",
            project_id=project_id,
            scenario_id=scenario_id,
            task_id=None,
            conversation_id=task_env["session_id"],
            channel="text",
            event_type="user_message",
            message="What priority and requirement version apply to my active task?",
            correlation_id=uuid4(),
        )

    services = agent_services_mod.AgentServices(owner_req)
    ctx = services.context()
    assert [t["id"] for t in ctx["tasks"]] == [str(older_task_id), str(newer_task_id)]
    assert ctx["tasks"][0]["priority"] == "low"
    assert ctx["tasks"][0]["requirement_id"] == str(task_env["req_v1_id"])
    assert ctx["tasks"][1]["priority"] == "high"
    assert ctx["tasks"][1]["requirement_id"] == str(req_v2_id)

    primary_frame, _ = build_pm_frame(owner_req, services)
    assert primary_frame.active_task is not None
    assert primary_frame.active_task["id"] == str(newer_task_id)
    assert primary_frame.persisted_priority == "high"
    assert primary_frame.suggested_priority == "high"
    assert primary_frame.persisted_requirement_id == str(req_v2_id)
    assert primary_frame.persisted_requirement_version == 2
    prompt_task_state = primary_frame.to_prompt_dict()["task_state"]
    assert prompt_task_state["persisted_priority"] == "high"
    assert prompt_task_state["persisted_requirement_id"] == str(req_v2_id)
    assert prompt_task_state["persisted_requirement_version"] == 2

    explicit_older_req = owner_req.model_copy(update={"request_id": uuid4(), "task_id": older_task_id})
    older_frame, _ = build_pm_frame(explicit_older_req, agent_services_mod.AgentServices(explicit_older_req))
    assert older_frame.active_task is not None and older_frame.active_task["id"] == str(older_task_id)
    assert older_frame.persisted_priority == "low"
    assert older_frame.suggested_priority == "low"
    assert older_frame.persisted_requirement_id == str(task_env["req_v1_id"])
    assert older_frame.persisted_requirement_version == 1

    # Missing optional priority / nullable foreign fields never crash AgentServices.context()
    with db_conn.transaction() as db:
        t_older = db.get(Task, older_task_id)
        t_older.latest_submission_id = None
    safe_ctx = agent_services_mod.AgentServices(owner_req).context()
    assert safe_ctx["tasks"][0]["latest_submission_id"] is None
    assert safe_ctx["tasks"][0]["priority"] == "low"


def test_reports_attempt_history_bounded_and_strictly_task_scoped(task_env):
    from agents.pm.planning import build_pm_frame

    with db_conn.transaction() as db:
        sess = db.get(Session, task_env["session_id"])
        project_id = sess.project_id
        scenario_id = sess.scenario_id
        req_v2 = Requirement(
            session_id=task_env["session_id"],
            version=2,
            content={"requirements": ["Rule 1", "Rule 2"], "acceptance_criteria": ["AC1", "AC2"]},
        )
        db.add(req_v2)
        db.flush()
        req_v2_id = req_v2.id

    other_task_id = _add_task_with_review(
        task_env["session_id"],
        task_env["owner_id"],
        task_env["req_v1_id"],
        title="Separate completed task",
        status="completed",
        priority="low",
        created_at=datetime.now(UTC) - timedelta(minutes=20),
    )

    with db_conn.transaction() as db:
        primary_task = Task(
            session_id=task_env["session_id"],
            requirement_id=req_v2_id,
            title="Multi-attempt active task",
            priority="high",
            status="changes_requested",
            revision_count=11,
            created_at=datetime.now(UTC) - timedelta(minutes=5),
        )
        db.add(primary_task)
        db.flush()
        primary_task_id = primary_task.id

        last_sub_id = None
        for idx in range(1, 13):
            sub = Submission(
                user_id=task_env["owner_id"],
                session_id=task_env["session_id"],
                task_id=primary_task_id,
                submission_type="TEXT",
                text_content=f"secret solution attempt {idx}",
                extracted_content=f"secret solution attempt {idx}",
                extraction_status="extracted",
                extraction_metadata={},
                requirements_version=2,
                attempt_number=idx,
                status="changes_requested",
                head_sha=f"sha_{idx}",
            )
            db.add(sub)
            db.flush()
            db.add(
                TestRunRecord(
                    submission_id=sub.id,
                    head_sha=f"sha_{idx}",
                    status="failed" if idx < 12 else "passed",
                    result={"status": "failed" if idx < 12 else "passed", "counts": {"criteria_total": 2, "met": 1 if idx < 12 else 2}, "findings": []},
                )
            )
            db.add(
                Review(
                    submission_id=sub.id,
                    head_sha=f"sha_{idx}",
                    requirement_version=2,
                    verdict="changes_requested" if idx < 12 else "approved",
                    findings={"verdict": "changes_requested" if idx < 12 else "approved", "attempt_number": idx, "requirement_version": 2, "findings": []},
                )
            )
            last_sub_id = sub.id
        primary_task.latest_submission_id = last_sub_id

        other_sub = db.scalar(select(Submission).where(Submission.task_id == other_task_id))
        other_sub_id = other_sub.id
        foreign_sub = Submission(
            user_id=None,
            session_id=uuid4(),
            task_id=task_env["foreign_task_id"],
            submission_type="TEXT",
            text_content="foreign secret",
            extracted_content="foreign secret",
            extraction_status="extracted",
            extraction_metadata={},
            requirements_version=1,
            attempt_number=1,
            status="approved",
            head_sha="foreign_sha",
        )
        db.add(foreign_sub)
        db.flush()
        foreign_sub_id = foreign_sub.id

    scoped_req = AgentRequest(
        request_id=uuid4(),
        session_id=task_env["session_id"],
        user_id=task_env["owner_id"],
        target_agent="pm",
        project_id=project_id,
        scenario_id=scenario_id,
        task_id=primary_task_id,
        conversation_id=task_env["session_id"],
        channel="text",
        event_type="user_message",
        message="What happened across my attempts?",
        correlation_id=uuid4(),
    )
    services = agent_services_mod.AgentServices(scoped_req)
    rep = services.reports()
    assert len(rep["attempt_history"]) == 10
    assert [item["attempt_number"] for item in rep["attempt_history"]] == list(range(3, 13))
    seen_sub_ids = {item["submission_id"] for item in rep["attempt_history"]}
    assert str(other_sub_id) not in seen_sub_ids
    assert str(foreign_sub_id) not in seen_sub_ids
    assert "secret solution attempt" not in json.dumps(rep["attempt_history"])

    frame, _ = build_pm_frame(scoped_req, services)
    assert len(frame.attempt_history) == 10
    assert frame.to_prompt_dict()["submission_and_reviews"]["attempt_history"] == frame.attempt_history

    # Cross-task and unscoped submission_id payload access still fail closed.
    for bad_sub_id, tid in ((other_sub_id, primary_task_id), (foreign_sub_id, primary_task_id), (other_sub_id, None)):
        bad_req = scoped_req.model_copy(
            update={"request_id": uuid4(), "task_id": tid, "payload": {"submission_id": str(bad_sub_id)}}
        )
        with pytest.raises(PermissionError, match="Submission scope mismatch"):
            agent_services_mod.AgentServices(bad_req).reports()


def test_historical_task_scoped_requirements_do_not_mismatch_newer_session_versions(task_env):
    from agents.pm.planning import build_pm_frame

    with db_conn.transaction() as db:
        sess = db.get(Session, task_env["session_id"])
        project_id = sess.project_id
        scenario_id = sess.scenario_id
        req_v2 = Requirement(
            session_id=task_env["session_id"],
            version=2,
            content={"requirements": ["V2 extra rule"], "acceptance_criteria": ["AC_V2_ONLY"]},
        )
        db.add(req_v2)
        db.flush()
        req_v2_id = req_v2.id

    now_ts = datetime.now(UTC)
    historical_t1 = _add_task_with_review(
        task_env["session_id"],
        task_env["owner_id"],
        task_env["req_v1_id"],
        title="Historical v1 completed task",
        status="completed",
        priority="low",
        qa_status="passed",
        review_verdict="approved",
        created_at=now_ts - timedelta(minutes=10),
    )
    active_t2 = _add_task_with_review(
        task_env["session_id"],
        task_env["owner_id"],
        req_v2_id,
        title="Active v2 task",
        status="changes_requested",
        priority="high",
        qa_status="failed",
        review_verdict="changes_requested",
        created_at=now_ts - timedelta(minutes=2),
    )
    # _add_task_with_review sets requirement_version=1 by default; align active_t2 submission/review to v2.
    with db_conn.transaction() as db:
        t2_sub = db.scalar(select(Submission).where(Submission.task_id == active_t2))
        t2_sub.requirements_version = 2
        t2_sub.requirement_version = 2
        t2_rev = db.scalar(select(Review).where(Review.submission_id == t2_sub.id))
        t2_rev.requirement_version = 2
        t2_rev.findings = {**t2_rev.findings, "requirement_version": 2}

    base_req = AgentRequest(
        request_id=uuid4(),
        session_id=task_env["session_id"],
        user_id=task_env["owner_id"],
        target_agent="pm",
        project_id=project_id,
        scenario_id=scenario_id,
        task_id=historical_t1,
        conversation_id=task_env["session_id"],
        channel="text",
        event_type="submission_review",
        message="Confirm completion of my historical task.",
        correlation_id=uuid4(),
    )
    t1_frame, _ = build_pm_frame(base_req, agent_services_mod.AgentServices(base_req))
    assert t1_frame.persisted_requirement_id == str(task_env["req_v1_id"])
    assert t1_frame.persisted_requirement_version == 1
    assert t1_frame.latest_requirement_version == 2
    assert t1_frame.requirement_version_mismatch is False
    assert t1_frame.completion_gate_passed is True
    assert t1_frame.review_outcome == "completed"
    assert [r["text"] for r in t1_frame.task_requirements] == [
        "Fill an absent field while preserving an existing value.",
        "Support any value including None and False.",
    ]
    assert "V2 extra rule" not in json.dumps(t1_frame.task_requirements)

    t2_req = base_req.model_copy(update={"request_id": uuid4(), "task_id": active_t2, "event_type": "user_message"})
    t2_frame, _ = build_pm_frame(t2_req, agent_services_mod.AgentServices(t2_req))
    assert t2_frame.persisted_requirement_id == str(req_v2_id)
    assert t2_frame.persisted_requirement_version == 2
    assert t2_frame.persisted_priority == "high"
    assert [r["text"] for r in t2_frame.task_requirements] == ["V2 extra rule"]
    assert [a["text"] for a in t2_frame.task_acceptance_criteria] == ["AC_V2_ONLY"]


def test_agent_services_reports_preserves_qa_attempt_and_version_and_pm_flags_mismatches(task_env):
    from agents.pm.planning import build_pm_frame

    with db_conn.transaction() as db:
        sess = db.get(Session, task_env["session_id"])
        project_id = sess.project_id
        scenario_id = sess.scenario_id

    task_id = _add_task_with_review(
        task_env["session_id"],
        task_env["owner_id"],
        task_env["req_v1_id"],
        title="Task with mismatched QA metadata",
        status="completed",
        priority="normal",
        qa_status="passed",
        review_verdict="approved",
        qa_detail="Verified",
        senior_finding="Looks good",
        created_at=datetime.now(UTC) - timedelta(minutes=1),
    )

    with db_conn.transaction() as db:
        sub = db.scalar(select(Submission).where(Submission.task_id == task_id))
        sub.attempt_number = 2
        qa_row = db.scalar(select(TestRunRecord).where(TestRunRecord.submission_id == sub.id))
        rev_row = db.scalar(select(Review).where(Review.submission_id == sub.id))
        rev_row.findings = {**rev_row.findings, "attempt_number": 2, "requirement_version": 1}
        qa_row.result = {**qa_row.result, "attempt_number": 1, "requirement_version": 1}

    req = AgentRequest(
        request_id=uuid4(),
        session_id=task_env["session_id"],
        user_id=task_env["owner_id"],
        target_agent="pm",
        project_id=project_id,
        scenario_id=scenario_id,
        task_id=task_id,
        conversation_id=task_env["session_id"],
        channel="text",
        event_type="submission_review",
        message="Check submission review.",
        correlation_id=uuid4(),
    )
    services = agent_services_mod.AgentServices(req)
    rep = services.reports()
    assert rep["qa"]["attempt_number"] == 1
    assert rep["qa"]["requirement_version"] == 1

    stale_qa_frame, _ = build_pm_frame(req, services)
    assert stale_qa_frame.stale_submission is True
    assert stale_qa_frame.completion_gate_passed is False
    assert stale_qa_frame.review_outcome == "stale_submission"

    # Align QA attempt to 2, but evaluate QA against v2 while task.requirement_id is v1.
    with db_conn.transaction() as db:
        sub = db.scalar(select(Submission).where(Submission.task_id == task_id))
        qa_row = db.scalar(select(TestRunRecord).where(TestRunRecord.submission_id == sub.id))
        qa_row.result = {**qa_row.result, "attempt_number": 2, "requirement_version": 2}

    req2 = req.model_copy(update={"request_id": uuid4()})
    services2 = agent_services_mod.AgentServices(req2)
    rep2 = services2.reports()
    assert rep2["qa"]["attempt_number"] == 2
    assert rep2["qa"]["requirement_version"] == 2

    mismatch_frame, _ = build_pm_frame(req2, services2)
    assert mismatch_frame.requirement_version_mismatch is True
    assert mismatch_frame.completion_gate_passed is False
    assert mismatch_frame.review_outcome == "requirement_version_mismatch"
