"""Focused tests for Phase 1 backend cloud readiness: DATABASE_URL, CORS, deps, and seeding."""

import asyncio
import importlib.util
import json
import logging
import os
import re
import shutil
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import database.connection as db_conn
import main
import scripts.seed_database as seed_db
import scripts.worker as worker_mod
from core.config import DEFAULT_CORS_ORIGINS, Settings, normalize_database_url, parse_cors_origins, settings
from core.contracts import AgentResult, AgentStreamEvent
from database.models import Base, Company, Project, Scenario
from services.event_service import WorkflowBusy
from services.submission_service import ensure_submission_storage_dir


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(element, compiler, **kw):
    return compiler.visit_JSON(element, **kw)


@pytest.mark.parametrize(
    ("raw_url", "expected"),
    [
        (
            "postgres://user:pass@pg.railway.internal:5432/railway?sslmode=require",
            "postgresql+psycopg://user:pass@pg.railway.internal:5432/railway?sslmode=require",
        ),
        (
            "postgresql://user:pass@db.example.com:5432/workplace?sslmode=require&connect_timeout=10",
            "postgresql+psycopg://user:pass@db.example.com:5432/workplace?sslmode=require&connect_timeout=10",
        ),
        (
            "  POSTGRES://workplace:secret@127.0.0.1:5432/workplace  ",
            "postgresql+psycopg://workplace:secret@127.0.0.1:5432/workplace",
        ),
        (
            "Postgresql://workplace:secret@[::1]:5432/workplace",
            "postgresql+psycopg://workplace:secret@[::1]:5432/workplace",
        ),
        (
            "postgresql+psycopg://workplace:workplace@127.0.0.1:55432/workplace",
            "postgresql+psycopg://workplace:workplace@127.0.0.1:55432/workplace",
        ),
        (
            "postgres://u:postgres%3A%2F%2Fp@host:5432/db?next=postgresql://other&sslmode=verify-full",
            "postgresql+psycopg://u:postgres%3A%2F%2Fp@host:5432/db?next=postgresql://other&sslmode=verify-full",
        ),
    ],
)
def test_database_url_normalization_preserves_credentials_and_query(raw_url, expected):
    assert normalize_database_url(raw_url) == expected
    cfg = Settings(_env_file=None, database_url=raw_url)
    assert cfg.database_url == expected


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "   ",
        "sqlite:///:memory:",
        "mysql://user:secret_pass@localhost:3306/app",
        "postgresql+asyncpg://user:secret_pass@localhost:5432/app",
        "postgres://",
        "postgresql://",
        "postgresql://user:secret_pass@host:notaport/db",
    ],
)
def test_database_url_rejects_invalid_urls_without_leaking_credentials(bad_url):
    with pytest.raises(ValueError) as exc_info:
        Settings(_env_file=None, database_url=bad_url)
    msg = str(exc_info.value)
    assert "secret_pass" not in msg
    assert bad_url.strip() not in msg or not bad_url.strip()


def test_cors_origins_defaults_and_production_parsing():
    default_cfg = Settings(_env_file=None)
    assert default_cfg.cors_origins == DEFAULT_CORS_ORIGINS
    assert default_cfg.cors_origin_list == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]

    prod_cfg = Settings(
        _env_file=None,
        cors_origins=" https://devsim.vercel.app/ , https://app.example.com:8443 , https://devsim.vercel.app ",
    )
    assert prod_cfg.cors_origin_list == [
        "https://devsim.vercel.app",
        "https://app.example.com:8443",
    ]


@pytest.mark.parametrize(
    "bad_cors",
    [
        "",
        "   ",
        "*",
        "https://devsim.vercel.app,*",
        "https://*.vercel.app",
        "https://devsim.vercel.app,,https://app.example.com",
        "ftp://devsim.vercel.app",
        "devsim.vercel.app",
        "https://user:pass@devsim.vercel.app",
        "https://devsim.vercel.app/api",
        "https://devsim.vercel.app?foo=bar",
        "https://devsim.vercel.app#frag",
    ],
)
def test_cors_origins_rejects_empty_wildcard_and_malformed_configs(bad_cors):
    with pytest.raises(ValueError):
        parse_cors_origins(bad_cors)
    with pytest.raises(ValueError):
        Settings(_env_file=None, cors_origins=bad_cors)


def test_fastapi_cors_headers_for_dev_and_production():
    dev_client = TestClient(main.app)
    dev_res = dev_client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert dev_res.status_code == 200
    assert dev_res.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert dev_res.headers.get("access-control-allow-credentials") == "true"

    prod_app = FastAPI()
    main.apply_cors(prod_app, Settings(_env_file=None, cors_origins="https://devsim.vercel.app").cors_origin_list)

    @prod_app.get("/ping")
    def _ping():
        return {"ok": True}

    prod_client = TestClient(prod_app)
    allowed = prod_client.get("/ping", headers={"Origin": "https://devsim.vercel.app"})
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "https://devsim.vercel.app"
    assert allowed.headers.get("access-control-allow-credentials") == "true"

    blocked = prod_client.get("/ping", headers={"Origin": "http://localhost:5173"})
    assert blocked.status_code == 200
    assert "access-control-allow-origin" not in blocked.headers


def test_settings_load_from_os_environ_without_dotenv(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert not (tmp_path / ".env").exists()
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@db.internal:5432/workplace?sslmode=require")
    monkeypatch.setenv("CORS_ORIGINS", "https://devsim.vercel.app")
    settings.cache_clear()
    try:
        cfg = settings()
        assert cfg.database_url == "postgresql+psycopg://u:p@db.internal:5432/workplace?sslmode=require"
        assert cfg.cors_origin_list == ["https://devsim.vercel.app"]
    finally:
        settings.cache_clear()


def test_backend_runtime_dependencies_exclude_gpu_and_worker_packages():
    assert importlib.util.find_spec("defusedxml") is not None
    assert importlib.util.find_spec("livekit.api") is not None
    assert importlib.util.find_spec("torch") is None
    assert importlib.util.find_spec("livekit.agents") is None


def test_voice_token_endpoint_uses_installed_livekit_api(monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4

    fake_user = SimpleNamespace(id=uuid4(), name="Cloud Readiness User")
    fake_session = SimpleNamespace(id=uuid4(), user_id=fake_user.id)

    main.app.dependency_overrides[main.authenticated_user] = lambda: fake_user
    monkeypatch.setattr(main, "owned_session", lambda db, sid, uid: fake_session)
    monkeypatch.setenv("LIVEKIT_URL", "wss://demo.livekit.cloud")
    monkeypatch.setenv("LIVEKIT_API_KEY", "APIdevkey123")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "dev-secret-key-must-be-long-enough-for-hs256")
    try:
        client = TestClient(main.app)
        resp = client.post("/voice/token", json={"session_id": str(fake_session.id), "role": "pm"})
        assert resp.status_code == 200, resp.text
        payload = resp.json()
        assert payload["url"] == "wss://demo.livekit.cloud"
        assert payload["room"] == f"workplace-{fake_session.id}-pm"
        assert payload["token"]
    finally:
        main.app.dependency_overrides.pop(main.authenticated_user, None)


def _sqlite_transaction_patch(monkeypatch):
    sq_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(sq_engine)
    session_factory = sessionmaker(sq_engine, expire_on_commit=False)

    @contextmanager
    def _tx():
        with session_factory.begin() as session:
            yield session

    monkeypatch.setattr(seed_db, "transaction", _tx)
    return session_factory


def test_production_seeding_clean_db_without_local_artifacts_and_idempotent(monkeypatch, tmp_path):
    session_factory = _sqlite_transaction_patch(monkeypatch)
    empty_artifacts = tmp_path / "artifacts"
    empty_artifacts.mkdir()

    cid = seed_db.seed_company()
    seed_db.seed_projects(cid, manifests_dir=Path("data/manifests"))
    seed_db.seed_scenarios(scenarios_dir=Path("data/scenarios"), artifacts_dir=empty_artifacts)

    with session_factory() as db:
        companies = db.scalars(select(Company)).all()
        projects = db.scalars(select(Project)).all()
        scenarios = db.scalars(select(Scenario)).all()
        assert len(companies) == 1
        assert len(projects) == 3
        assert len(scenarios) == 3
        assert all(s.status == "available" for s in scenarios)
        expected_ids = {
            UUID("f1c0ec03-2223-5454-8e41-15e876b92d65"),
            UUID("dda092a8-d484-5cc7-a52f-445fcfee81a8"),
            UUID("344c3c04-b91e-57bd-b2fd-cbd530f6467f"),
        }
        assert {s.id for s in scenarios} == expected_ids
        tinydb_id = UUID("5c266f38-f9d3-532a-8cdf-ef459dce4c76")
        assert all(s.project_id == tinydb_id for s in scenarios)

        # Customize one scenario and company in DB to verify re-seeding never overwrites customizations.
        customized_id = UUID("344c3c04-b91e-57bd-b2fd-cbd530f6467f")
        row = db.get(Scenario, customized_id)
        row.title = "Custom DB Title"
        row.status = "draft"
        row.template_repository = "custom-org/custom-tinydb"
        row.public_context = {**row.public_context, "custom_flag": True}
        row.validation = {"custom_validation": True}
        company = db.get(Company, cid)
        company.name = "Custom Company Name"
        db.commit()

    # Repeated / idempotent run must keep counts, relationships, and custom fields intact.
    cid_2 = seed_db.seed_company()
    assert cid_2 == cid
    seed_db.seed_projects(cid_2, manifests_dir=Path("data/manifests"))
    seed_db.seed_scenarios(scenarios_dir=Path("data/scenarios"), artifacts_dir=empty_artifacts)

    with session_factory() as db:
        assert len(db.scalars(select(Company)).all()) == 1
        assert len(db.scalars(select(Project)).all()) == 3
        assert len(db.scalars(select(Scenario)).all()) == 3
        assert db.get(Company, cid).name == "Custom Company Name"
        row = db.get(Scenario, UUID("344c3c04-b91e-57bd-b2fd-cbd530f6467f"))
        assert row.title == "Custom DB Title"
        assert row.status == "draft"
        assert row.template_repository == "custom-org/custom-tinydb"
        assert row.public_context.get("custom_flag") is True
        assert row.validation == {"custom_validation": True}


def test_seed_scenarios_keeps_pending_project_scenario_in_draft_without_artifacts(monkeypatch, tmp_path):
    session_factory = _sqlite_transaction_patch(monkeypatch)
    manifests_dir = tmp_path / "manifests"
    scenarios_dir = tmp_path / "scenarios"
    artifacts_dir = tmp_path / "artifacts"
    manifests_dir.mkdir()
    scenarios_dir.mkdir()
    artifacts_dir.mkdir()

    shutil.copy("data/manifests/miguelgrinberg--microblog.json", manifests_dir / "microblog.json")
    pending_scenario = {
        "scenario_id": "11111111-2222-3333-4444-555555555555",
        "project_id": "f5eced0a-df1c-5e6e-9df4-4e16e72676e0",
        "base_commit_sha": "a975ef64864354867c88e0ed3a17ba7d17dca752",
        "scenario_version": 1,
        "task_title": "Pending candidate scenario",
        "client_requirements": ["Req 1"],
        "acceptance_criteria": ["AC 1"],
    }
    (scenarios_dir / "pending.json").write_text(json.dumps(pending_scenario), encoding="utf-8")

    cid = seed_db.seed_company()
    seed_db.seed_projects(cid, manifests_dir=manifests_dir)
    seed_db.seed_scenarios(scenarios_dir=scenarios_dir, artifacts_dir=artifacts_dir)

    with session_factory() as db:
        row = db.get(Scenario, UUID("11111111-2222-3333-4444-555555555555"))
        assert row is not None
        assert row.status == "draft"


@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("RUN_DATABASE_TESTS") != "1",
    reason="Set RUN_DATABASE_TESTS=1 for real PostgreSQL",
)
def test_seed_database_idempotent_against_real_postgresql():
    from database.connection import transaction

    with transaction() as db:
        before_scenarios = {row.id: (row.status, row.title, row.template_repository) for row in db.scalars(select(Scenario)).all()}

    seed_db.seed_all(overwrite=False)

    with transaction() as db:
        after_scenarios = {row.id: (row.status, row.title, row.template_repository) for row in db.scalars(select(Scenario)).all()}
        assert before_scenarios == after_scenarios
        available = db.scalars(select(Scenario).where(Scenario.status == "available")).all()
        assert len(available) >= 3


def test_db_pool_settings_defaults_overrides_validation_and_single_engine(monkeypatch):
    default_cfg = Settings(_env_file=None, database_url="postgresql+psycopg://u:p@localhost:5432/db")
    assert default_cfg.db_pool_size == 5
    assert default_cfg.db_max_overflow == 10
    assert default_cfg.db_pool_timeout == 30

    for invalid_kwargs in (
        {"db_pool_size": 0},
        {"db_max_overflow": -1},
        {"db_pool_timeout": 0},
        {"submission_storage_dir": "   "},
    ):
        with pytest.raises(ValidationError):
            Settings(
                _env_file=None,
                database_url="postgresql+psycopg://u:p@localhost:5432/db",
                **invalid_kwargs,
            )

    captured = {}

    def fake_create_engine(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return object()

    settings.cache_clear()
    db_conn.engine.cache_clear()
    try:
        monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@localhost:5432/workplace")
        monkeypatch.setenv("DB_POOL_SIZE", "3")
        monkeypatch.setenv("DB_MAX_OVERFLOW", "7")
        monkeypatch.setenv("DB_POOL_TIMEOUT", "12")
        monkeypatch.setattr(db_conn, "create_engine", fake_create_engine)

        eng1 = db_conn.engine()
        eng2 = db_conn.engine()
        assert eng1 is eng2
        assert captured["url"] == "postgresql+psycopg://user:pass@localhost:5432/workplace"
        assert captured["kwargs"]["pool_size"] == 3
        assert captured["kwargs"]["max_overflow"] == 7
        assert captured["kwargs"]["pool_timeout"] == 12
        assert captured["kwargs"]["pool_pre_ping"] is True
    finally:
        db_conn.engine.cache_clear()
        settings.cache_clear()


def test_ensure_submission_storage_dir_creates_nested_directory(tmp_path):
    target = tmp_path / "railway-volume" / "submissions"
    resolved = ensure_submission_storage_dir(str(target))
    assert resolved == target.resolve()
    assert resolved.is_dir()

    with pytest.raises(ValueError, match="SUBMISSION_STORAGE_DIR"):
        ensure_submission_storage_dir("   ")


def test_sse_headers_on_agent_and_voice_stream_endpoints(monkeypatch):
    sid = uuid4()
    fake_user = SimpleNamespace(id=uuid4(), name="Learner")
    fake_req = SimpleNamespace(
        request_id=uuid4(),
        session_id=sid,
        user_id=fake_user.id,
        target_agent="pm",
        project_id=uuid4(),
        scenario_id=uuid4(),
        task_id=None,
        conversation_id=sid,
        channel="text",
        event_type="user_message",
        message="Check progress",
        correlation_id=uuid4(),
    )

    async def fake_stream(_req):
        result = AgentResult(
            request_id=fake_req.request_id,
            agent_role="pm",
            status="success",
            reply="Working on onboarding check.",
            structured_data={"reply": "Working on onboarding check."},
        )
        yield AgentStreamEvent(type="text_delta", text=result.reply)
        yield AgentStreamEvent(type="final", result=result)

    monkeypatch.setattr(main, "agent_request", lambda role, body, user: fake_req)
    monkeypatch.setattr(main.agent_service, "stream", fake_stream)
    monkeypatch.setattr(main, "_verify_voice_worker_hmac", lambda _auth: None)

    @contextmanager
    def _voice_tx():
        fake_session = SimpleNamespace(id=sid, project_id=uuid4(), scenario_id=uuid4(), user_id=fake_user.id)

        class _DB:
            def get(self, _model, _key):
                return fake_session

        yield _DB()

    monkeypatch.setattr(main, "transaction", _voice_tx)
    monkeypatch.setattr(main, "_resolve_primary_task_id", lambda _db, _sid: None)

    app = FastAPI()
    app.add_api_route("/agents/{role}/stream", main.stream, methods=["POST"])
    app.add_api_route("/voice/internal/stream", main.voice_internal_stream, methods=["POST"])
    app.dependency_overrides[main.authenticated_user] = lambda: fake_user

    client = TestClient(app)
    resp = client.post(
        "/agents/pm/stream",
        json={"session_id": str(sid), "conversation_id": str(sid), "message": "Hi"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")
    assert "no-cache" in resp.headers["cache-control"]
    assert resp.headers["x-accel-buffering"] == "no"
    assert '"type":"text_delta"' in resp.text
    assert '"type":"final"' in resp.text

    voice_resp = client.post(
        "/voice/internal/stream",
        json={
            "session_id": str(sid),
            "conversation_id": str(sid),
            "role": "pm",
            "message": "Hi",
        },
    )
    assert voice_resp.status_code == 200
    assert voice_resp.headers["content-type"].startswith("text/event-stream")
    assert "no-cache" in voice_resp.headers["cache-control"]
    assert voice_resp.headers["x-accel-buffering"] == "no"


@pytest.mark.anyio
async def test_sse_event_stream_heartbeats_and_cancellation():
    rid = uuid4()
    cancelled = False

    async def slow_stream():
        nonlocal cancelled
        try:
            await asyncio.sleep(0.06)
            result = AgentResult(
                request_id=rid,
                agent_role="senior",
                status="success",
                reply="Look at setdefault carefully.",
                structured_data={"reply": "Look at setdefault carefully."},
            )
            yield AgentStreamEvent(type="text_delta", text=result.reply)
            yield AgentStreamEvent(type="final", result=result)
        except asyncio.CancelledError:
            cancelled = True
            raise

    chunks = []
    async for chunk in main.sse_event_stream(slow_stream(), heartbeat_interval=0.015):
        chunks.append(chunk)

    heartbeats = [c for c in chunks if c == ": keepalive\n\n"]
    data_chunks = [c for c in chunks if c.startswith("data: ")]
    assert len(heartbeats) >= 1
    assert len(data_chunks) == 2
    assert '"text_delta"' in data_chunks[0]
    assert '"final"' in data_chunks[1]

    # Client cancellation / disconnect must cancel the active task and propagate CancelledError.
    async def stalled_stream():
        nonlocal cancelled
        cancelled = False
        try:
            await asyncio.sleep(10)
            yield AgentStreamEvent(type="text_delta", text="unreachable")
        except asyncio.CancelledError:
            cancelled = True
            raise

    agen = main.sse_event_stream(stalled_stream(), heartbeat_interval=0.015)
    first = await agen.__anext__()
    assert first == ": keepalive\n\n"
    await agen.aclose()
    assert cancelled is True

    # Disconnect hook exits cleanly without fabricating extra data events.
    checks = 0

    async def disconnect_soon():
        nonlocal checks
        checks += 1
        return checks >= 2

    chunks_after_disconnect = []
    async for chunk in main.sse_event_stream(
        stalled_stream(),
        heartbeat_interval=0.015,
        is_disconnected=disconnect_soon,
    ):
        chunks_after_disconnect.append(chunk)
    assert chunks_after_disconnect == [": keepalive\n\n"]
    assert cancelled is True


@pytest.mark.anyio
async def test_worker_process_once_logs_errors_busy_and_propagates_cancel(monkeypatch, caplog):
    # Empty queue returns False cleanly.
    monkeypatch.setattr(worker_mod, "claim_job", lambda: None)
    assert await worker_mod.process_once(object()) is False

    fake_event = SimpleNamespace(
        id=uuid4(),
        event_key="submission:123",
        kind="submission",
        session_id=uuid4(),
        attempts=1,
        payload={"submission_id": str(uuid4())},
    )

    # Unexpected failure logs structured traceback instead of silent continue.
    monkeypatch.setattr(worker_mod, "claim_job", lambda: fake_event)

    async def boom(_sub_id, _registry):
        raise RuntimeError("boom_from_worker_test")

    monkeypatch.setattr(worker_mod, "process_submission", boom)
    with caplog.at_level(logging.INFO, logger="workplace.worker"):
        assert await worker_mod.process_once(object()) is True
    assert "Workflow job failed" in caplog.text
    assert "boom_from_worker_test" in caplog.text

    # WorkflowBusy logs deferral cleanly.
    async def busy(_sub_id, _registry):
        raise WorkflowBusy("busy")

    caplog.clear()
    monkeypatch.setattr(worker_mod, "process_submission", busy)
    with caplog.at_level(logging.INFO, logger="workplace.worker"):
        assert await worker_mod.process_once(object()) is True
    assert "Deferred workflow job busy under active lock" in caplog.text

    # CancelledError must never be swallowed.
    async def cancelled(_sub_id, _registry):
        raise asyncio.CancelledError()

    monkeypatch.setattr(worker_mod, "process_submission", cancelled)
    with pytest.raises(asyncio.CancelledError):
        await worker_mod.process_once(object())


def test_deployment_configs_dockerfile_railway_and_vercel_spa():
    dockerfile = Path("Dockerfile").read_text(encoding="utf-8")
    assert "uv sync --locked --no-dev" in dockerfile
    assert "USER appuser" in dockerfile
    assert "--host 0.0.0.0" in dockerfile
    assert "${PORT:-8000}" in dockerfile
    assert "alembic upgrade" not in dockerfile

    dockerignore = Path(".dockerignore").read_text(encoding="utf-8")
    for ignored in (".env", ".venv", "frontend", "models", "artifacts", "tests"):
        assert ignored in dockerignore

    railway = Path("railway.toml").read_text(encoding="utf-8")
    assert 'dockerfilePath = "Dockerfile"' in railway
    assert 'healthcheckPath = "/ready"' in railway

    vercel = json.loads(Path("frontend/vercel.json").read_text(encoding="utf-8"))
    rewrites = vercel["rewrites"]
    assert len(rewrites) == 1
    assert rewrites[0]["destination"] == "/index.html"
    # Extract inner negative lookahead pattern and test matching on SPA routes vs assets.
    pattern = rewrites[0]["source"]
    regex = re.compile(f"^{pattern}$")
    for app_route in (
        "/",
        "/sign-in",
        "/auth/complete",
        "/tickets",
        "/tickets/344c3c04-b91e-57bd-b2fd-cbd530f6467f",
        "/tickets/344c3c04-b91e-57bd-b2fd-cbd530f6467f/setup",
        "/sessions/377fea31-f16a-411a-aeca-f6fb2948fd22",
        "/home",
        "/performance",
        "/profile",
        "/unknown/page",
    ):
        assert regex.match(app_route) is not None, app_route
    assert regex.match("/assets/index-BtZNbde_.js") is None
    assert regex.match("/favicon.ico") is None
