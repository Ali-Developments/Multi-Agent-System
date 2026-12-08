"""Regression tests for the PM submission-review handoff across orchestrator, API, and history."""

import asyncio
import hashlib
import importlib.util
import json
import logging
import secrets
import sys
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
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
from core.contracts import AgentRequest, AgentResult, AgentStreamEvent, Evidence
from core.registry import AgentRegistry
from database.models import (
    Base,
    Company,
    Evaluation,
    Event,
    Message,
    Project,
    Requirement,
    Review,
    Scenario,
    Session,
    Task,
    User,
)
from database.models import TestRun as TestRunRecord
from services.agent_services import AgentServices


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
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return type("Msg", (), {"content": item if isinstance(item, str) else json.dumps(item)})()


def _make_role_entrypoint(handler):
    class _StubRole:
        async def run(self, request, services):
            return await handler(request, services)

        async def stream(self, request, services):
            res = await handler(request, services)
            if res.status == "error":
                yield AgentStreamEvent(type="error", error=res.error)
            else:
                yield AgentStreamEvent(type="text_delta", text=res.reply)
                yield AgentStreamEvent(type="final", result=res)

    return _StubRole()


def _pm_json(reply: str, *, intent: str = "revision_guidance", mandatory_revisions=None):
    return {
        "intent": intent,
        "task_title": None,
        "priority": "normal",
        "priority_rationale": "Grounded in persisted submission state.",
        "blocker_type": "none",
        "recommended_coworker": "none",
        "suggested_milestones": [],
        "mandatory_revisions": mandatory_revisions if mandatory_revisions is not None else [],
        "optional_improvements": [],
        "ambiguities_for_client": [],
        "reply": reply,
    }


def _seed_session(token: str):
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

        user = User(
            name="Junior Dev",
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
            title="Implement non-destructive setdefault update operation",
            priority="normal",
            status="assigned",
        )
        db.add(task)
        db.flush()

        return {
            "user_id": user.id,
            "session_id": session.id,
            "project_id": project.id,
            "scenario_id": scenario.id,
            "task_id": task.id,
        }


@pytest.fixture
def handoff_env(monkeypatch):
    # Allow running in minimal venvs lacking optional PR XML/JWT packages untouched by direct-text workflows.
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

    @event.listens_for(sqlite_engine, "connect")
    def _register_pg_lock(dbapi_conn, _connection_record):
        dbapi_conn.create_function("pg_try_advisory_xact_lock", 1, lambda _key: 1)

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
    monkeypatch.setattr(event_service_mod, "engine", lambda: sqlite_engine)

    token = secrets.token_urlsafe(24)
    ids = _seed_session(token)

    def _install_registry(qa_handler, senior_handler, pm_entry=pm_entrypoint):
        reg = AgentRegistry()
        reg.register(
            "client",
            _make_role_entrypoint(
                lambda req, _svc: _async_val(
                    AgentResult(request_id=req.request_id, agent_role="client", status="success", reply="ok")
                )
            ),
        )
        reg.register("qa", _make_role_entrypoint(qa_handler))
        reg.register("senior", _make_role_entrypoint(senior_handler))
        reg.register("pm", pm_entry)
        monkeypatch.setattr(main, "registry", reg)
        monkeypatch.setattr(main.agent_service, "registry", reg)
        return reg

    yield {
        "token": token,
        "headers": {"Authorization": f"Bearer {token}"},
        "install_registry": _install_registry,
        "main": main,
        "orchestrator": orchestrator,
        "process_submission": submission_service_mod.process_submission,
        **ids,
    }
    pm_graph.llm_factory = pm_graph._default_llm


async def _async_val(value):
    return value


async def _qa_failed_handler(request, _services):
    sub_id = request.payload.get("submission_id", "sub")
    return AgentResult(
        request_id=request.request_id,
        agent_role="qa",
        status="success",
        reply="QA found AC2 unmet.",
        structured_data={
            "reply": "QA found AC2 unmet.",
            "explanation": "Truthiness check fails on None/False.",
            "verdict": "failed",
            "evaluation_methods": ["static_code_review"],
            "findings": [
                {
                    "criterion": "setdefault(field, value) returns an in-place transform.",
                    "status": "met",
                    "evaluation_method": "static_code_review",
                    "evidence_type": "static_analysis",
                    "detail": "Closure mutates dict in place.",
                },
                {
                    "criterion": "An existing value, including None and False, is preserved.",
                    "status": "not_met",
                    "evaluation_method": "static_code_review",
                    "evidence_type": "static_analysis",
                    "detail": "doc.get(field) overwrites False and None.",
                },
            ],
        },
        evidence_references=[Evidence(kind="submission", reference=sub_id)],
    )


async def _senior_changes_handler(request, _services):
    sub_id = request.payload.get("submission_id", "sub")
    return AgentResult(
        request_id=request.request_id,
        agent_role="senior",
        status="success",
        reply="Please use membership checks.",
        structured_data={
            "reply": "Please use membership checks.",
            "verdict": "changes_requested",
            "findings": ["Replace `not doc.get(field)` with `field not in doc`."],
        },
        evidence_references=[Evidence(kind="submission", reference=sub_id)],
    )


async def _qa_passed_handler(request, _services):
    sub_id = request.payload.get("submission_id", "sub")
    return AgentResult(
        request_id=request.request_id,
        agent_role="qa",
        status="success",
        reply="All acceptance criteria met.",
        structured_data={
            "reply": "All acceptance criteria met.",
            "explanation": "Static review verified key membership and unit tests.",
            "verdict": "passed",
            "evaluation_methods": ["static_code_review", "test_plan_review"],
            "findings": [
                {
                    "criterion": "setdefault(field, value) returns an in-place transform.",
                    "status": "met",
                    "evaluation_method": "static_code_review",
                    "evidence_type": "static_analysis",
                    "detail": "In-place transform verified.",
                },
                {
                    "criterion": "An existing value, including None and False, is preserved.",
                    "status": "met",
                    "evaluation_method": "static_code_review",
                    "evidence_type": "static_analysis",
                    "detail": "Uses `field not in doc` cleanly.",
                },
            ],
        },
        evidence_references=[Evidence(kind="submission", reference=sub_id)],
    )


async def _senior_approved_handler(request, _services):
    sub_id = request.payload.get("submission_id", "sub")
    return AgentResult(
        request_id=request.request_id,
        agent_role="senior",
        status="success",
        reply="Implementation looks clean and idiomatic.",
        structured_data={
            "reply": "Implementation looks clean and idiomatic.",
            "verdict": "approved",
            "findings": [],
        },
        evidence_references=[Evidence(kind="submission", reference=sub_id)],
    )


def test_submission_handoff_captures_exposes_persists_and_feeds_pm_history(handoff_env):
    optimistic_overclaim = _pm_json("Everything passed, the task is approved and completed!")
    debrief_text = (
        "Task status is changes_requested and is not completed yet. "
        "QA flagged AC2 as not_met and Senior requested replacing truthiness checks with key membership."
    )
    follow_up_reply = "Start by replacing the truthiness check noted in the review debrief, then resubmit."
    llm = _ScriptedPMLLM(
        optimistic_overclaim,
        _pm_json(debrief_text, intent="revision_guidance", mandatory_revisions=["Fix AC2 falsy key check."]),
        _pm_json(follow_up_reply, intent="progress_status"),
    )
    pm_graph.llm_factory = lambda: llm
    handoff_env["install_registry"](_qa_failed_handler, _senior_changes_handler)

    main_mod = handoff_env["main"]
    orch = handoff_env["orchestrator"]
    client = TestClient(main_mod.app)

    sub_resp = client.post(
        f"/tasks/{handoff_env['task_id']}/submissions/text",
        headers=handoff_env["headers"],
        json={"text_content": "def setdefault(field, value):\n    return lambda doc: doc"},
    )
    assert sub_resp.status_code == 201
    sub_id = sub_resp.json()["id"]

    proc_resp = client.post(f"/submissions/{sub_id}/process", headers=handoff_env["headers"])
    assert proc_resp.status_code == 200
    body = proc_resp.json()
    assert body["submission_status"] == "changes_requested"
    assert body["task_status"] == "changes_requested"
    assert body["pm_status"] == "success"
    assert body["pm_reply"] == debrief_text
    assert body["workflow_outcome"]["qa_status"] == "failed"
    assert body["workflow_outcome"]["verdict"] == "changes_requested"
    assert body["workflow_outcome"]["next_action"] == "revision_or_blocked"
    assert body["workflow_outcome"]["pm_status"] == "success"
    assert body["workflow_outcome"]["pm_reply"] == debrief_text

    # Persisted Message row matches workplace conventions and links to QA/Senior review outputs.
    with db_conn.transaction() as db:
        rows = db.scalars(
            select(Message).where(Message.session_id == handoff_env["session_id"], Message.agent_role == "pm")
        ).all()
        assert len(rows) == 1
        saved = rows[0]
        assert saved.request_id == orch._pm_debrief_request_id(UUID(sub_id))
        assert saved.conversation_id == handoff_env["session_id"]
        assert saved.agent_role == "pm"
        assert saved.sender == "assistant"
        assert saved.channel == "system"
        assert saved.delivery_status == "generated"
        assert saved.content == debrief_text
        assert db.scalar(select(TestRunRecord).where(TestRunRecord.submission_id == UUID(sub_id))) is not None
        assert db.scalar(select(Review).where(Review.submission_id == UUID(sub_id))) is not None

    # Session messages endpoint returns the PM debrief.
    msgs_resp = client.get(f"/sessions/{handoff_env['session_id']}/messages?role=pm", headers=handoff_env["headers"])
    assert msgs_resp.status_code == 200
    msgs = msgs_resp.json()
    assert len(msgs) == 1
    assert msgs[0]["sender"] == "assistant"
    assert msgs[0]["channel"] == "system"
    assert msgs[0]["conversation_id"] == str(handoff_env["session_id"])
    assert msgs[0]["content"] == debrief_text

    # Later PM chat using session conversation_id retrieves the debrief in services.history().
    chat_resp = client.post(
        "/agents/pm/chat",
        headers=handoff_env["headers"],
        json={
            "session_id": str(handoff_env["session_id"]),
            "conversation_id": str(handoff_env["session_id"]),
            "task_id": str(handoff_env["task_id"]),
            "message": "What should I fix first based on that review?",
            "channel": "text",
        },
    )
    assert chat_resp.status_code == 200
    assert chat_resp.json()["reply"] == follow_up_reply
    assert llm.calls == 3
    third_prompt_payload = json.loads(llm.prompts[2][1].content.split("\n\nReturn ONLY")[0])
    assert any(
        item["sender"] == "assistant" and debrief_text in item["text"]
        for item in third_prompt_payload["history"]
    )


def test_submission_handoff_passed_completion_and_retried_event_no_duplicate(handoff_env):
    approved_debrief = "Attempt 1 passed QA and Senior review, and the task is now completed."
    llm = _ScriptedPMLLM(_pm_json(approved_debrief, intent="review_feedback"))
    pm_graph.llm_factory = lambda: llm
    reg = handoff_env["install_registry"](_qa_passed_handler, _senior_approved_handler)

    main_mod = handoff_env["main"]
    orch = handoff_env["orchestrator"]
    process_sub = handoff_env["process_submission"]
    client = TestClient(main_mod.app)

    sub_resp = client.post(
        f"/tasks/{handoff_env['task_id']}/submissions/text",
        headers=handoff_env["headers"],
        json={"text_content": "def setdefault(field, value):\n    return lambda doc: doc"},
    )
    assert sub_resp.status_code == 201
    sub_id = sub_resp.json()["id"]

    first = client.post(f"/submissions/{sub_id}/process", headers=handoff_env["headers"]).json()
    assert first["submission_status"] == "approved"
    assert first["task_status"] == "completed"
    assert first["pm_status"] == "success"
    assert first["pm_reply"] == approved_debrief
    assert first["workflow_outcome"]["next_action"] == "complete"

    # Calling /process again hits completed Event cache without duplicating messages or re-calling PM.
    second = client.post(f"/submissions/{sub_id}/process", headers=handoff_env["headers"]).json()
    assert second["pm_reply"] == approved_debrief
    assert llm.calls == 1

    # Simulate an interrupted/retried Event re-entering process_submission & submission_graph directly.
    with db_conn.transaction() as db:
        ev = db.scalar(select(Event).where(Event.event_key == f"submission:{sub_id}"))
        ev.status = "pending"

    retried = asyncio.run(process_sub(UUID(sub_id), reg))
    direct_again = asyncio.run(orch.submission_graph(reg).ainvoke({"submission_id": sub_id}))

    assert retried["next_action"] == "complete"
    assert retried["pm_status"] == "success"
    assert retried["pm_reply"] == approved_debrief
    assert direct_again["pm_reply"] == approved_debrief
    assert llm.calls == 1

    with db_conn.transaction() as db:
        messages = db.scalars(
            select(Message).where(Message.session_id == handoff_env["session_id"], Message.agent_role == "pm")
        ).all()
        evaluation = db.scalar(select(Evaluation).where(Evaluation.submission_id == UUID(sub_id)))
        assert len(messages) == 1
        assert evaluation is not None and evaluation.assessment["critical_gate_passed"] is True


@pytest.mark.parametrize("failure_mode", ["error_result", "raised_exception"])
def test_failed_pm_invocation_preserves_qa_senior_outcome_without_false_debrief(handoff_env, failure_mode, caplog):
    if failure_mode == "error_result":
        async def _error_pm(req, _svc):
            return AgentResult(
                request_id=req.request_id,
                agent_role="pm",
                status="error",
                reply="",
                error="agent_execution_failed",
            )

        failing_pm = _make_role_entrypoint(_error_pm)
    else:
        async def _raise_secret(_req, _svc):
            raise RuntimeError("provider down gsk_SECRET_SHOULD_NOT_LEAK")

        failing_pm = _make_role_entrypoint(_raise_secret)

    reg = handoff_env["install_registry"](_qa_failed_handler, _senior_changes_handler, pm_entry=failing_pm)
    main_mod = handoff_env["main"]
    orch = handoff_env["orchestrator"]
    client = TestClient(main_mod.app)

    sub_resp = client.post(
        f"/tasks/{handoff_env['task_id']}/submissions/text",
        headers=handoff_env["headers"],
        json={"text_content": "def setdefault(field, value):\n    return lambda doc: doc"},
    )
    sub_id = sub_resp.json()["id"]

    with caplog.at_level(logging.WARNING):
        resp = client.post(f"/submissions/{sub_id}/process", headers=handoff_env["headers"])

    assert resp.status_code == 200
    body = resp.json()
    assert body["submission_status"] == "changes_requested"
    assert body["task_status"] == "changes_requested"
    assert body["workflow_outcome"]["qa_status"] == "failed"
    assert body["workflow_outcome"]["verdict"] == "changes_requested"
    assert body["workflow_outcome"]["next_action"] == "revision_or_blocked"
    assert body["pm_status"] == "error"
    assert body["pm_reply"] is None
    assert body["workflow_outcome"]["pm_status"] == "error"
    assert body["workflow_outcome"]["pm_reply"] is None
    assert "gsk_SECRET_SHOULD_NOT_LEAK" not in caplog.text
    assert "gsk_SECRET_SHOULD_NOT_LEAK" not in resp.text

    with db_conn.transaction() as db:
        assert (
            db.scalars(
                select(Message).where(Message.session_id == handoff_env["session_id"], Message.agent_role == "pm")
            ).all()
            == []
        )
        ev = db.scalar(select(Evaluation).where(Evaluation.submission_id == UUID(sub_id)))
        assert ev is not None and ev.assessment["critical_gate_passed"] is False

    # Because no debrief Message was stored on failure, a later PM recovery + retry persists cleanly once.
    recovered_reply = "Task requires fixing AC2 falsy handling before resubmission."
    llm = _ScriptedPMLLM(_pm_json(recovered_reply, intent="revision_guidance", mandatory_revisions=["Fix AC2."]))
    pm_graph.llm_factory = lambda: llm
    reg.register("pm", pm_entrypoint, replace=True)

    retried = asyncio.run(orch.submission_graph(reg).ainvoke({"submission_id": sub_id}))
    assert retried["pm_status"] == "success"
    assert retried["pm_reply"] == recovered_reply


def test_infrastructure_error_policy_and_thread_isolation_preserved(handoff_env):
    infra_debrief = "Task is blocked due to QA infrastructure failure; not completed."
    llm = _ScriptedPMLLM(_pm_json(infra_debrief, intent="review_feedback"))
    pm_graph.llm_factory = lambda: llm
    handoff_env["install_registry"](_qa_failed_handler, _senior_approved_handler)

    main_mod = handoff_env["main"]
    client = TestClient(main_mod.app)

    sub_resp = client.post(
        f"/tasks/{handoff_env['task_id']}/submissions/text",
        headers=handoff_env["headers"],
        json={"text_content": "def setdefault(field, value):\n    return lambda doc: doc"},
    )
    sub_id = sub_resp.json()["id"]

    # Seed pre-existing QA infrastructure_error TestRunRecord row so qa node skips Senior and takes blocked path.
    with db_conn.transaction() as db:
        db.add(
            TestRunRecord(
                submission_id=UUID(sub_id),
                head_sha=sub_resp.json()["head_sha"],
                status="infrastructure_error",
                result={"status": "infrastructure_error", "verdict": "infrastructure_error", "findings": []},
            )
        )

    resp = client.post(f"/submissions/{sub_id}/process", headers=handoff_env["headers"]).json()
    assert resp["task_status"] == "blocked"
    assert resp["submission_status"] == "changes_requested"
    assert resp["workflow_outcome"]["qa_status"] == "infrastructure_error"
    assert resp["workflow_outcome"]["next_action"] == "revision_or_blocked"
    assert resp["pm_reply"] == infra_debrief

    same_conv_req = AgentRequest(
        request_id=uuid4(),
        session_id=handoff_env["session_id"],
        user_id=handoff_env["user_id"],
        target_agent="pm",
        project_id=handoff_env["project_id"],
        scenario_id=handoff_env["scenario_id"],
        task_id=handoff_env["task_id"],
        conversation_id=handoff_env["session_id"],
        correlation_id=uuid4(),
        channel="text",
        event_type="user_message",
        message="What happened?",
    )
    other_conv_req = same_conv_req.model_copy(update={"conversation_id": uuid4(), "request_id": uuid4()})

    assert AgentServices(same_conv_req).history() == [
        {"sender": "assistant", "text": infra_debrief, "delivery": "generated"}
    ]
    assert AgentServices(other_conv_req).history() == []


def test_pm_receives_bounded_task_attempt_history_without_cross_task_leakage(handoff_env):
    attempt1_debrief = "Attempt 1 requires fixing AC2 falsy handling; not completed yet."
    attempt2_debrief = "Attempt 2 resolved Attempt 1 issues and both QA and Senior approved completion."
    chat_reply = "Attempt 1 failed QA on AC2, and Attempt 2 passed both QA and Senior review."
    llm = _ScriptedPMLLM(
        _pm_json(attempt1_debrief, intent="revision_guidance", mandatory_revisions=["Fix AC2 falsy check."]),
        _pm_json(attempt2_debrief, intent="review_feedback"),
        _pm_json(chat_reply, intent="progress_status"),
    )
    pm_graph.llm_factory = lambda: llm

    main_mod = handoff_env["main"]
    client = TestClient(main_mod.app)

    handoff_env["install_registry"](_qa_failed_handler, _senior_changes_handler)
    sub1_resp = client.post(
        f"/tasks/{handoff_env['task_id']}/submissions/text",
        headers=handoff_env["headers"],
        json={"text_content": "def setdefault(f, v): return lambda doc: doc.get(f)"},
    )
    assert sub1_resp.status_code == 201
    sub1_id = sub1_resp.json()["id"]
    res1 = client.post(f"/submissions/{sub1_id}/process", headers=handoff_env["headers"]).json()
    assert res1["task_status"] == "changes_requested"

    handoff_env["install_registry"](_qa_passed_handler, _senior_approved_handler)
    sub2_resp = client.post(
        f"/tasks/{handoff_env['task_id']}/submissions/text",
        headers=handoff_env["headers"],
        json={"text_content": "def setdefault(f, v): return lambda doc: doc.setdefault(f, v)"},
    )
    assert sub2_resp.status_code == 201
    sub2_id = sub2_resp.json()["id"]
    res2 = client.post(f"/submissions/{sub2_id}/process", headers=handoff_env["headers"]).json()
    assert res2["task_status"] == "completed"

    chat_resp = client.post(
        "/agents/pm/chat",
        headers=handoff_env["headers"],
        json={
            "session_id": str(handoff_env["session_id"]),
            "conversation_id": str(handoff_env["session_id"]),
            "task_id": str(handoff_env["task_id"]),
            "message": "Compare Attempt 1 and Attempt 2 outcomes.",
        },
    )
    assert chat_resp.status_code == 200
    assert chat_resp.json()["reply"] == chat_reply

    # Both the Attempt 2 submission_review debrief and follow-up user_message prompts receive bounded attempt_history.
    assert len(llm.prompts) == 3
    for prompt_idx in (1, 2):
        raw_input = llm.prompts[prompt_idx][1].content
        payload_json = json.loads(raw_input.split("\n\nReturn ONLY one valid JSON object")[0])
        history = payload_json["authorized_context"]["submission_and_reviews"]["attempt_history"]
        assert [item["attempt_number"] for item in history] == [1, 2]
        assert history[0]["submission_id"] == sub1_id
        assert history[0]["status"] == "changes_requested"
        assert history[0]["qa_status"] == "failed"
        assert history[0]["senior_verdict"] == "changes_requested"
        assert history[1]["submission_id"] == sub2_id
        assert history[1]["status"] == "approved"
        assert history[1]["qa_status"] == "passed"
        assert history[1]["senior_verdict"] == "approved"
        assert "doc.get" not in json.dumps(history)


async def _qa_empty_findings_passed_handler(request, _services):
    sub_id = request.payload.get("submission_id", "sub")
    return AgentResult(
        request_id=request.request_id,
        agent_role="qa",
        status="success",
        reply="Passed.",
        structured_data={
            "reply": "Passed.",
            "explanation": "No criteria findings returned.",
            "verdict": "passed",
            "evaluation_methods": ["document_review", "requirements_validation"],
            "findings": [],
        },
        evidence_references=[Evidence(kind="submission", reference=sub_id)],
    )


def test_pm_fails_closed_when_orchestrator_records_empty_findings_qa_pass(handoff_env):
    safe_debrief = "Task is not completed because QA returned empty findings."
    llm = _ScriptedPMLLM(
        _pm_json("QA passed and the task is completed!", intent="review_feedback"),
        _pm_json(safe_debrief, intent="review_feedback"),
    )
    pm_graph.llm_factory = lambda: llm
    handoff_env["install_registry"](_qa_empty_findings_passed_handler, _senior_approved_handler)

    main_mod = handoff_env["main"]
    client = TestClient(main_mod.app)

    sub_resp = client.post(
        f"/tasks/{handoff_env['task_id']}/submissions/text",
        headers=handoff_env["headers"],
        json={"text_content": "def setdefault(f, v): return lambda doc: doc"},
    )
    assert sub_resp.status_code == 201
    sub_id = sub_resp.json()["id"]

    res = client.post(f"/submissions/{sub_id}/process", headers=handoff_env["headers"]).json()
    assert llm.calls == 2
    assert res["pm_status"] == "success"
    assert res["pm_reply"] == safe_debrief
    raw_input = llm.prompts[0][1].content
    payload_json = json.loads(raw_input.split("\n\nReturn ONLY one valid JSON object")[0])
    sub_reviews = payload_json["authorized_context"]["submission_and_reviews"]
    assert sub_reviews["review_outcome"] == "changes_requested"  # orchestrator now fails QA closed
    assert sub_reviews["completion_gate_passed"] is False
    assert sub_reviews["qa_report"]["attempt_number"] == 1
    assert sub_reviews["qa_report"]["requirement_version"] == 1
