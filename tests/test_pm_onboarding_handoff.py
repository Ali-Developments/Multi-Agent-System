"""Regression tests for the PM onboarding handoff across API, worker, and chat history."""

import asyncio
import hashlib
import importlib.util
import json
import secrets
import sys
from types import SimpleNamespace
from uuid import uuid4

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
from core.contracts import AgentRequest, AgentResult, AgentStreamEvent
from core.registry import AgentRegistry
from database.models import (
    Base,
    Company,
    Event,
    Message,
    Project,
    Requirement,
    Scenario,
    Session,
    Task,
    User,
)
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


def _pm_onboarding_json(
    reply: str,
    *,
    task_title: str | None = "Implement non-destructive setdefault update operation",
    intent: str = "task_assignment",
):
    return {
        "intent": intent,
        "task_title": task_title,
        "priority": "normal",
        "priority_rationale": "Standard bounded feature deliverable.",
        "blocker_type": "none",
        "recommended_coworker": "none",
        "suggested_milestones": [
            "Inspect tinydb/operations.py",
            "Implement key membership handling for None and False",
            "Write tests covering AC1-AC2 and submit",
        ],
        "mandatory_revisions": [],
        "optional_improvements": [],
        "ambiguities_for_client": [],
        "reply": reply,
    }


def _seed_project_scenario_and_user(token: str):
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

        return {
            "user_id": user.id,
            "project_id": project.id,
            "scenario_id": scenario.id,
        }


@pytest.fixture
def onboarding_env(monkeypatch):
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
    ids = _seed_project_scenario_and_user(token)

    def _install_registry(pm_entry=pm_entrypoint):
        client_calls = {"count": 0}

        async def _client_handler(req, _svc):
            client_calls["count"] += 1
            client_reply = "Business scope: fill missing keys while preserving None and False."
            return AgentResult(
                request_id=req.request_id,
                agent_role="client",
                status="success",
                reply=client_reply,
                structured_data={
                    "reply": client_reply,
                    "requirement_ids": [],
                    "clarification": None,
                },
            )

        reg = AgentRegistry()
        reg.register("client", _make_role_entrypoint(_client_handler))
        reg.register("pm", pm_entry)
        monkeypatch.setattr(main, "registry", reg)
        monkeypatch.setattr(main.agent_service, "registry", reg)
        return reg, client_calls

    yield {
        "token": token,
        "headers": {"Authorization": f"Bearer {token}"},
        "install_registry": _install_registry,
        "main": main,
        "orchestrator": orchestrator,
        **ids,
    }
    pm_graph.llm_factory = pm_graph._default_llm


def test_fresh_api_onboarding_persists_pm_kickoff_and_feeds_history(onboarding_env):
    kickoff_reply = (
        "Task assigned: Implement non-destructive setdefault update operation (Priority: normal). "
        "Scope: tinydb/operations.py supporting absent, None, and False keys. First step: inspect existing updates."
    )
    follow_up_reply = "Start by checking AC1 and AC2 from your kickoff plan before coding."
    llm = _ScriptedPMLLM(
        _pm_onboarding_json(kickoff_reply),
        _pm_onboarding_json(follow_up_reply, task_title=None, intent="progress_status"),
    )
    pm_graph.llm_factory = lambda: llm
    onboarding_env["install_registry"]()

    main_mod = onboarding_env["main"]
    orch = onboarding_env["orchestrator"]
    client = TestClient(main_mod.app)

    sess_resp = client.post(
        "/sessions",
        headers=onboarding_env["headers"],
        json={"scenario_id": str(onboarding_env["scenario_id"])},
    )
    assert sess_resp.status_code == 201
    session_id = sess_resp.json()["id"]

    onboard_resp = client.post(f"/sessions/{session_id}/onboard", headers=onboarding_env["headers"])
    assert onboard_resp.status_code == 200
    body = onboard_resp.json()
    assert body["status"] == "onboarded"
    assert body["task_id"] is not None
    assert body["task_title"] == "Implement non-destructive setdefault update operation"
    assert body["pm_reply"] == kickoff_reply

    # Persisted Task and PM Message attributes match session and workplace history conventions.
    with db_conn.transaction() as db:
        tasks = db.scalars(select(Task).where(Task.session_id == uuid_or_hex(session_id))).all()
        msgs = db.scalars(
            select(Message).where(Message.session_id == uuid_or_hex(session_id), Message.agent_role == "pm")
        ).all()
        assert len(tasks) == 1
        assert len(msgs) == 1
        saved = msgs[0]
        assert saved.request_id == orch.pm_kickoff_request_id(uuid_or_hex(session_id))
        assert saved.conversation_id == uuid_or_hex(session_id)
        assert saved.agent_role == "pm"
        assert saved.sender == "assistant"
        assert saved.channel == "system"
        assert saved.delivery_status == "generated"
        assert saved.content == kickoff_reply

    # Session messages endpoint returns the kickoff message.
    msgs_resp = client.get(f"/sessions/{session_id}/messages?role=pm", headers=onboarding_env["headers"])
    assert msgs_resp.status_code == 200
    assert [m["content"] for m in msgs_resp.json()] == [kickoff_reply]

    # Later PM chat retrieves kickoff via AgentServices.history() when using session conversation_id.
    chat_resp = client.post(
        "/agents/pm/chat",
        headers=onboarding_env["headers"],
        json={
            "session_id": session_id,
            "conversation_id": session_id,
            "task_id": body["task_id"],
            "message": "Remind me what I should do first.",
            "channel": "text",
        },
    )
    assert chat_resp.status_code == 200
    assert chat_resp.json()["reply"] == follow_up_reply
    assert llm.calls == 2
    second_payload = json.loads(llm.prompts[1][1].content.split("\n\nReturn ONLY")[0])
    assert any(
        item["sender"] == "assistant" and kickoff_reply in item["text"]
        for item in second_payload["history"]
    )


def test_retried_onboarding_and_already_onboarded_prevent_duplicates_without_fabrication(onboarding_env):
    kickoff_reply = "Assigned TINY-3 setdefault with priority normal; review AC1 and AC2 first."
    llm = _ScriptedPMLLM(_pm_onboarding_json(kickoff_reply))
    pm_graph.llm_factory = lambda: llm
    reg, client_calls = onboarding_env["install_registry"]()

    main_mod = onboarding_env["main"]
    orch = onboarding_env["orchestrator"]
    client = TestClient(main_mod.app)

    sess_id = client.post(
        "/sessions",
        headers=onboarding_env["headers"],
        json={"scenario_id": str(onboarding_env["scenario_id"])},
    ).json()["id"]
    sess_uuid = uuid_or_hex(sess_id)

    first = client.post(f"/sessions/{sess_id}/onboard", headers=onboarding_env["headers"]).json()
    assert first["status"] == "onboarded"
    assert first["pm_reply"] == kickoff_reply
    assert llm.calls == 1
    assert client_calls["count"] == 1

    # Retried Event execution + direct orchestrator.onboard() call must remain completely idempotent.
    with db_conn.transaction() as db:
        ev = db.scalar(select(Event).where(Event.event_key == f"onboarding:{sess_id}"))
        ev.status = "pending"

    retried_result = asyncio.run(
        event_service_mod.execute_event(
            f"onboarding:{sess_id}",
            lambda: _onboard_dump(orch, sess_uuid, reg),
        )
    )
    direct_result = asyncio.run(orch.onboard(sess_uuid, reg))

    assert retried_result["reply"] == kickoff_reply
    assert direct_result.reply == kickoff_reply
    assert llm.calls == 1
    assert client_calls["count"] == 1

    # Calling /onboard again returns already_onboarded with the saved real kickoff reply.
    repeat_api = client.post(f"/sessions/{sess_id}/onboard", headers=onboarding_env["headers"]).json()
    assert repeat_api["status"] == "already_onboarded"
    assert repeat_api["task_id"] == first["task_id"]
    assert repeat_api["pm_reply"] == kickoff_reply

    with db_conn.transaction() as db:
        assert len(db.scalars(select(Task).where(Task.session_id == sess_uuid)).all()) == 1
        assert len(db.scalars(select(Message).where(Message.session_id == sess_uuid)).all()) == 1

    # Already-onboarded session with NO saved kickoff message and NO done Event must NOT fabricate a reply.
    with db_conn.transaction() as db:
        orphan_sess = Session(
            user_id=onboarding_env["user_id"],
            project_id=onboarding_env["project_id"],
            scenario_id=onboarding_env["scenario_id"],
            working_repository="msiemens/tinydb",
            repository_id=None,
        )
        db.add(orphan_sess)
        db.flush()
        req = Requirement(session_id=orphan_sess.id, version=1, content={"requirements": ["R1"], "acceptance_criteria": ["AC1"]})
        db.add(req)
        db.flush()
        orphan_task = Task(
            session_id=orphan_sess.id,
            requirement_id=req.id,
            title="Pre-existing task without kickoff",
            priority="normal",
            status="assigned",
        )
        db.add(orphan_task)
        db.flush()
        orphan_id = str(orphan_sess.id)

    orphan_resp = client.post(f"/sessions/{orphan_id}/onboard", headers=onboarding_env["headers"]).json()
    assert orphan_resp["status"] == "already_onboarded"
    assert orphan_resp["task_title"] == "Pre-existing task without kickoff"
    assert orphan_resp["pm_reply"] is None


def test_background_worker_onboarding_persists_kickoff_and_surfaces_later(onboarding_env):
    kickoff_reply = "Worker kickoff: start TINY-3 setdefault and cover None/False cases in unit tests."
    llm = _ScriptedPMLLM(_pm_onboarding_json(kickoff_reply))
    pm_graph.llm_factory = lambda: llm
    reg, _ = onboarding_env["install_registry"]()

    main_mod = onboarding_env["main"]
    orch = onboarding_env["orchestrator"]
    client = TestClient(main_mod.app)

    sess_id = client.post(
        "/sessions",
        headers=onboarding_env["headers"],
        json={"scenario_id": str(onboarding_env["scenario_id"])},
    ).json()["id"]
    sess_uuid = uuid_or_hex(sess_id)

    # Execute the exact scripts/worker.py onboarding path without calling /onboard first.
    claimed = event_service_mod.claim_job()
    assert claimed is not None and claimed.kind == "onboarding"
    assert claimed.session_id == sess_uuid

    asyncio.run(
        event_service_mod.execute_event(
            claimed.event_key,
            lambda: _onboard_dump(orch, sess_uuid, reg),
        )
    )

    with db_conn.transaction() as db:
        ev = db.scalar(select(Event).where(Event.event_key == f"onboarding:{sess_id}"))
        assert ev is not None and ev.status == "done"
        msgs = db.scalars(
            select(Message).where(Message.session_id == sess_uuid, Message.agent_role == "pm")
        ).all()
        assert len(msgs) == 1
        assert msgs[0].content == kickoff_reply
        task = db.scalar(select(Task).where(Task.session_id == sess_uuid))
        assert task is not None

    # Retrievable via PM AgentServices.history() and surfaced if user hits /onboard later.
    pm_req = AgentRequest(
        request_id=uuid4(),
        session_id=sess_uuid,
        user_id=onboarding_env["user_id"],
        target_agent="pm",
        project_id=onboarding_env["project_id"],
        scenario_id=onboarding_env["scenario_id"],
        task_id=task.id,
        conversation_id=sess_uuid,
        correlation_id=uuid4(),
        channel="text",
        event_type="user_message",
        message="What task was I assigned?",
    )
    assert AgentServices(pm_req).history() == [
        {"sender": "assistant", "text": kickoff_reply, "delivery": "generated"}
    ]

    later_api = client.post(f"/sessions/{sess_id}/onboard", headers=onboarding_env["headers"]).json()
    assert later_api["status"] == "already_onboarded"
    assert later_api["pm_reply"] == kickoff_reply


@pytest.mark.parametrize("failure_mode", ["error_result", "raised_exception"])
def test_failed_pm_onboarding_writes_no_false_kickoff_and_preserves_retry_state(onboarding_env, failure_mode):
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
        async def _raise_pm(_req, _svc):
            raise RuntimeError("provider unavailable")

        failing_pm = _make_role_entrypoint(_raise_pm)

    reg, _ = onboarding_env["install_registry"](pm_entry=failing_pm)
    main_mod = onboarding_env["main"]
    client = TestClient(main_mod.app, raise_server_exceptions=False)

    sess_id = client.post(
        "/sessions",
        headers=onboarding_env["headers"],
        json={"scenario_id": str(onboarding_env["scenario_id"])},
    ).json()["id"]
    sess_uuid = uuid_or_hex(sess_id)

    fail_resp = client.post(f"/sessions/{sess_id}/onboard", headers=onboarding_env["headers"])
    assert fail_resp.status_code == 500

    with db_conn.transaction() as db:
        assert db.scalars(select(Message).where(Message.session_id == sess_uuid)).all() == []
        assert db.scalars(select(Task).where(Task.session_id == sess_uuid)).all() == []
        ev = db.scalar(select(Event).where(Event.event_key == f"onboarding:{sess_id}"))
        assert ev is not None and ev.status == "pending" and ev.attempts == 1

    # Once PM recovers, retry completes onboarding and persists a single valid kickoff Message.
    recovered_reply = "Recovered kickoff: implement setdefault covering None and False."
    pm_graph.llm_factory = lambda: _ScriptedPMLLM(_pm_onboarding_json(recovered_reply))
    reg.register("pm", pm_entrypoint, replace=True)

    retry_resp = client.post(f"/sessions/{sess_id}/onboard", headers=onboarding_env["headers"])
    assert retry_resp.status_code == 200
    body = retry_resp.json()
    assert body["status"] == "onboarded"
    assert body["pm_reply"] == recovered_reply

    with db_conn.transaction() as db:
        assert len(db.scalars(select(Task).where(Task.session_id == sess_uuid)).all()) == 1
        msgs = db.scalars(select(Message).where(Message.session_id == sess_uuid)).all()
        assert len(msgs) == 1 and msgs[0].content == recovered_reply


def test_partial_onboarding_recovers_missing_kickoff_without_duplicate_task(onboarding_env, monkeypatch):
    initial_reply = "Initial kickoff reply before simulated crash."
    recovered_reply = "Recovered kickoff: focus on AC1 and AC2 for TINY-3 without duplicate tasks."
    llm = _ScriptedPMLLM(
        _pm_onboarding_json(initial_reply),
        _pm_onboarding_json(recovered_reply, intent="onboarding_retry"),
    )
    pm_graph.llm_factory = lambda: llm
    onboarding_env["install_registry"]()

    main_mod = onboarding_env["main"]
    orch = onboarding_env["orchestrator"]
    client = TestClient(main_mod.app, raise_server_exceptions=False)

    sess_id = client.post(
        "/sessions",
        headers=onboarding_env["headers"],
        json={"scenario_id": str(onboarding_env["scenario_id"])},
    ).json()["id"]
    sess_uuid = uuid_or_hex(sess_id)

    # Simulate partial failure: Task commits inside PM graph, then persisting kickoff Message fails.
    real_save = orch._save_pm_system_message

    def _fail_save(_session_id, _request_id, _content):
        raise RuntimeError("transient db error saving kickoff")

    monkeypatch.setattr(orch, "_save_pm_system_message", _fail_save)
    crash_resp = client.post(f"/sessions/{sess_id}/onboard", headers=onboarding_env["headers"])
    assert crash_resp.status_code == 500

    with db_conn.transaction() as db:
        tasks = db.scalars(select(Task).where(Task.session_id == sess_uuid)).all()
        msgs = db.scalars(select(Message).where(Message.session_id == sess_uuid)).all()
        ev = db.scalar(select(Event).where(Event.event_key == f"onboarding:{sess_id}"))
        assert len(tasks) == 1
        assert msgs == []
        assert ev is not None and ev.status == "pending" and ev.attempts == 1
        original_task_id = tasks[0].id
        original_title = tasks[0].title

    # Restore persistence; retrying /onboard must recover kickoff Message without creating a duplicate Task.
    monkeypatch.setattr(orch, "_save_pm_system_message", real_save)
    retry_resp = client.post(f"/sessions/{sess_id}/onboard", headers=onboarding_env["headers"])
    assert retry_resp.status_code == 200
    retry_body = retry_resp.json()
    assert retry_body["status"] == "onboarded"
    assert retry_body["task_id"] == str(original_task_id)
    assert retry_body["task_title"] == original_title
    assert retry_body["pm_reply"] == recovered_reply

    with db_conn.transaction() as db:
        tasks = db.scalars(select(Task).where(Task.session_id == sess_uuid)).all()
        msgs = db.scalars(
            select(Message).where(Message.session_id == sess_uuid, Message.agent_role == "pm")
        ).all()
        ev = db.scalar(select(Event).where(Event.event_key == f"onboarding:{sess_id}"))
        assert len(tasks) == 1 and tasks[0].id == original_task_id
        assert len(msgs) == 1 and msgs[0].content == recovered_reply
        assert ev is not None and ev.status == "done" and ev.attempts == 2

    # Subsequent /onboard hits the completed fast path with zero extra LLM calls.
    calls_before = llm.calls
    repeat_resp = client.post(f"/sessions/{sess_id}/onboard", headers=onboarding_env["headers"])
    assert repeat_resp.status_code == 200
    repeat_body = repeat_resp.json()
    assert repeat_body["status"] == "already_onboarded"
    assert repeat_body["task_id"] == str(original_task_id)
    assert repeat_body["pm_reply"] == recovered_reply
    assert llm.calls == calls_before


def test_partial_onboarding_failed_event_retry_and_lock_and_pm_error_safety(onboarding_env, monkeypatch):
    main_mod = onboarding_env["main"]
    client = TestClient(main_mod.app, raise_server_exceptions=False)

    # Create session and seed partial failure: Task exists, kickoff Message missing, Event failed (attempts=3).
    sess_id = client.post(
        "/sessions",
        headers=onboarding_env["headers"],
        json={"scenario_id": str(onboarding_env["scenario_id"])},
    ).json()["id"]
    sess_uuid = uuid_or_hex(sess_id)
    with db_conn.transaction() as db:
        req = db.scalar(select(Requirement).where(Requirement.session_id == sess_uuid))
        existing_task = Task(
            session_id=sess_uuid,
            requirement_id=req.id,
            title="Existing task awaiting kickoff",
            priority="normal",
            status="assigned",
        )
        db.add(existing_task)
        ev = db.scalar(select(Event).where(Event.event_key == f"onboarding:{sess_id}"))
        ev.status = "running"
        ev.attempts = 1
        db.flush()
        task_id = existing_task.id

    # 1. Active advisory lock (e.g. concurrent worker holding lock) returns 409 WorkflowBusy, not already_onboarded.
    class _LockedConn:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def scalar(self, *_args, **_kwargs):
            return 0

    real_event_engine = event_service_mod.engine
    monkeypatch.setattr(event_service_mod, "engine", lambda: SimpleNamespace(begin=lambda: _LockedConn()))
    busy_resp = client.post(f"/sessions/{sess_id}/onboard", headers=onboarding_env["headers"])
    assert busy_resp.status_code == 409
    monkeypatch.setattr(event_service_mod, "engine", real_event_engine)

    # 2. If Event is marked failed and PM also fails on retry, API must NOT return false already_onboarded.
    with db_conn.transaction() as db:
        ev = db.scalar(select(Event).where(Event.event_key == f"onboarding:{sess_id}"))
        ev.status = "failed"
        ev.attempts = 3

    async def _error_pm(req, _svc):
        return AgentResult(
            request_id=req.request_id,
            agent_role="pm",
            status="error",
            reply="",
            error="agent_execution_failed",
        )

    reg, _ = onboarding_env["install_registry"](pm_entry=_make_role_entrypoint(_error_pm))
    fail_resp = client.post(f"/sessions/{sess_id}/onboard", headers=onboarding_env["headers"])
    assert fail_resp.status_code == 500

    with db_conn.transaction() as db:
        assert db.scalars(select(Message).where(Message.session_id == sess_uuid)).all() == []
        ev = db.scalar(select(Event).where(Event.event_key == f"onboarding:{sess_id}"))
        assert ev is not None and ev.status == "failed"

    # 3. Recovery from failed Event succeeds once PM recovers, persisting 1 Message and zero extra Tasks.
    recovered_reply = "Recovered from failed onboarding state with one bounded task."
    pm_graph.llm_factory = lambda: _ScriptedPMLLM(_pm_onboarding_json(recovered_reply, intent="onboarding_retry"))
    reg.register("pm", pm_entrypoint, replace=True)

    recover_resp = client.post(f"/sessions/{sess_id}/onboard", headers=onboarding_env["headers"])
    assert recover_resp.status_code == 200
    body = recover_resp.json()
    assert body["status"] == "onboarded"
    assert body["task_id"] == str(task_id)
    assert body["pm_reply"] == recovered_reply

    # 4. Also verify self-healing when kickoff Message exists while Event was left pending (zero LLM calls).
    with db_conn.transaction() as db:
        ev = db.scalar(select(Event).where(Event.event_key == f"onboarding:{sess_id}"))
        ev.status = "pending"

    llm_calls_fail = _ScriptedPMLLM(RuntimeError("must not invoke PM LLM when kickoff Message already exists"))
    pm_graph.llm_factory = lambda: llm_calls_fail
    heal_resp = client.post(f"/sessions/{sess_id}/onboard", headers=onboarding_env["headers"])
    assert heal_resp.status_code == 200
    heal_body = heal_resp.json()
    assert heal_body["status"] == "onboarded"
    assert heal_body["pm_reply"] == recovered_reply
    assert llm_calls_fail.calls == 0

    with db_conn.transaction() as db:
        assert len(db.scalars(select(Task).where(Task.session_id == sess_uuid)).all()) == 1
        msgs = db.scalars(select(Message).where(Message.session_id == sess_uuid)).all()
        ev = db.scalar(select(Event).where(Event.event_key == f"onboarding:{sess_id}"))
        assert len(msgs) == 1 and msgs[0].content == recovered_reply
        assert ev is not None and ev.status == "done"


def test_partial_onboarding_recovery_with_multiple_requirement_versions_does_not_duplicate_task(onboarding_env):
    main_mod = onboarding_env["main"]
    orch = onboarding_env["orchestrator"]
    reg, client_calls = onboarding_env["install_registry"]()
    client = TestClient(main_mod.app)

    sess_id = client.post(
        "/sessions",
        headers=onboarding_env["headers"],
        json={"scenario_id": str(onboarding_env["scenario_id"])},
    ).json()["id"]
    sess_uuid = uuid_or_hex(sess_id)

    # Seed partial onboarding state alongside a second approved requirement version:
    # Requirement v1 + v2 exist, one Task linked to v1 exists, kickoff Message is missing, Event is incomplete.
    with db_conn.transaction() as db:
        req_v1 = db.scalar(
            select(Requirement).where(Requirement.session_id == sess_uuid, Requirement.version == 1)
        )
        assert req_v1 is not None
        req_v2 = Requirement(
            session_id=sess_uuid,
            version=2,
            content={
                "requirements": [
                    "Fill an absent field while preserving an existing value.",
                    "Support any value including None and False.",
                    "Clarify edge behavior when key already exists with None.",
                ],
                "acceptance_criteria": [
                    "setdefault(field, value) returns an in-place transform.",
                    "Existing values including None and False remain untouched.",
                ],
            },
        )
        db.add(req_v2)
        db.flush()

        existing_task = Task(
            session_id=sess_uuid,
            requirement_id=req_v1.id,
            title="Implement initial setdefault operation",
            priority="normal",
            status="assigned",
        )
        db.add(existing_task)
        ev = db.scalar(select(Event).where(Event.event_key == f"onboarding:{sess_id}"))
        ev.status = "pending"
        ev.attempts = 1
        db.flush()
        v1_task_id = existing_task.id
        v1_req_id = req_v1.id
        v2_req_id = req_v2.id

    recovered_reply = (
        "Recovered kickoff for your existing task 'Implement initial setdefault operation' without creating a duplicate."
    )
    llm = _ScriptedPMLLM(
        # Intentionally emit task_assignment + a distinct v2 title to prove deterministic gating blocks duplication.
        _pm_onboarding_json(
            recovered_reply,
            task_title="Duplicate second task for requirement v2",
            intent="task_assignment",
        )
    )
    pm_graph.llm_factory = lambda: llm

    retry_resp = client.post(f"/sessions/{sess_id}/onboard", headers=onboarding_env["headers"])
    assert retry_resp.status_code == 200
    body = retry_resp.json()
    assert body["status"] == "onboarded"
    assert body["task_id"] == str(v1_task_id)
    assert body["task_title"] == "Implement initial setdefault operation"
    assert body["pm_reply"] == recovered_reply
    assert client_calls["count"] == 1
    assert llm.calls == 1

    # Verify the prompt context passed to PM did not permit creating a second task on session_created.
    prompt_payload = json.loads(llm.prompts[0][1].content.split("\n\nReturn ONLY")[0])
    auth_ctx = prompt_payload["authorized_context"]
    assert auth_ctx["task_state"]["task_already_exists_for_onboarding"] is True
    assert auth_ctx["task_state"]["active_task"]["id"] == str(v1_task_id)
    assert auth_ctx["system_capabilities"]["one_initial_task_per_session"] is True
    assert auth_ctx["system_capabilities"]["can_create_task_in_this_event"] is False
    assert "one_task_per_approved_requirement" not in auth_ctx["system_capabilities"]

    # Database must still contain exactly one Task (still linked to v1) and one persisted kickoff Message.
    with db_conn.transaction() as db:
        tasks = db.scalars(select(Task).where(Task.session_id == sess_uuid)).all()
        msgs = db.scalars(
            select(Message).where(Message.session_id == sess_uuid, Message.agent_role == "pm")
        ).all()
        ev = db.scalar(select(Event).where(Event.event_key == f"onboarding:{sess_id}"))
        assert len(tasks) == 1
        assert tasks[0].id == v1_task_id
        assert tasks[0].requirement_id == v1_req_id
        assert db.scalar(select(Task).where(Task.requirement_id == v2_req_id)) is None
        assert len(msgs) == 1 and msgs[0].content == recovered_reply
        assert ev is not None and ev.status == "done" and ev.attempts == 2

    # Subsequent direct orchestrator retry and /onboard call remain idempotent with zero additional LLM calls.
    direct_retry = asyncio.run(orch.onboard(sess_uuid, reg))
    repeat_api = client.post(f"/sessions/{sess_id}/onboard", headers=onboarding_env["headers"]).json()
    assert direct_retry.reply == recovered_reply
    assert repeat_api["status"] == "already_onboarded"
    assert repeat_api["task_id"] == str(v1_task_id)
    assert llm.calls == 1


def uuid_or_hex(value):
    from uuid import UUID

    return value if isinstance(value, UUID) else UUID(str(value))


async def _onboard_dump(orch, session_id, reg):
    return (await orch.onboard(session_id, reg)).model_dump(mode="json")
