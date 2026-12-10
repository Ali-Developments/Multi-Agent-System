"""Focused tests for cloud readiness adapted onto main's integrated architecture."""

import asyncio
import importlib.util
import json
import logging
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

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
    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None, database_url=bad_url)
    assert "secret_pass" not in str(exc_info.value)


def test_cors_origins_defaults_and_production_parsing():
    assert parse_cors_origins(DEFAULT_CORS_ORIGINS) == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]
    cfg = Settings(
        _env_file=None,
        cors_origins=" https://frontend.up.railway.app/ , https://app.example.com:8443 , https://frontend.up.railway.app ",
    )
    assert cfg.cors_origin_list == [
        "https://frontend.up.railway.app",
        "https://app.example.com:8443",
    ]


@pytest.mark.parametrize(
    "bad_origins",
    [
        "",
        "   ",
        "*",
        "https://frontend.up.railway.app,*",
        "https://*.up.railway.app",
        "https://frontend.up.railway.app,,https://app.example.com",
        "ftp://frontend.up.railway.app",
        "frontend.up.railway.app",
        "https://user:pass@frontend.up.railway.app",
        "https://frontend.up.railway.app/api",
        "https://frontend.up.railway.app?foo=bar",
        "https://frontend.up.railway.app#frag",
    ],
)
def test_cors_origins_rejects_empty_wildcard_and_malformed_configs(bad_origins):
    with pytest.raises((ValueError, ValidationError)):
        Settings(_env_file=None, cors_origins=bad_origins)


def test_fastapi_cors_headers_and_env_loading(monkeypatch):
    test_app = FastAPI()
    main.apply_cors(test_app, ["https://devsim.up.railway.app"])

    @test_app.get("/health")
    def _health():
        return {"status": "alive"}

    client = TestClient(test_app)
    allowed = client.options(
        "/health",
        headers={
            "Origin": "https://devsim.up.railway.app",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "https://devsim.up.railway.app"
    assert allowed.headers.get("access-control-allow-credentials") == "true"

    disallowed = client.options(
        "/health",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in disallowed.headers

    monkeypatch.delenv("INTERACTIVE_REVIEW", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@pg.internal:5432/workplace")
    monkeypatch.setenv("CORS_ORIGINS", "https://frontend.up.railway.app")
    cfg = Settings(_env_file=Path("nonexistent.env"))
    assert cfg.database_url == "postgresql+psycopg://user:pass@pg.internal:5432/workplace"
    assert cfg.cors_origin_list == ["https://frontend.up.railway.app"]
    assert cfg.interactive_review is True


def test_backend_runtime_dependencies_and_voice_token(monkeypatch):
    pyproject = Path("pyproject.toml").read_text(encoding="utf-8")
    assert '"defusedxml>=0.7,<1"' in pyproject
    assert '"livekit-api>=1,<2"' in pyproject
    assert "voice-worker = [" in pyproject
    assert "torch" not in pyproject.lower()
    assert importlib.util.find_spec("defusedxml") is not None
    assert importlib.util.find_spec("livekit.api") is not None

    sid = uuid4()
    uid = uuid4()
    fake_user = SimpleNamespace(id=uid, name="Cloud Learner")
    fake_session = SimpleNamespace(id=sid, user_id=uid)

    @contextmanager
    def _fake_tx():
        yield object()

    monkeypatch.setattr(main, "transaction", _fake_tx)
    monkeypatch.setattr(main, "owned_session", lambda db, s, u: fake_session)
    monkeypatch.setenv("LIVEKIT_API_KEY", "devkey")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "supersecretkeysupersecretkey123456")
    monkeypatch.setenv("LIVEKIT_URL", "wss://example.livekit.cloud")

    test_app = FastAPI()
    test_app.add_api_route("/voice/token", main.voice_token, methods=["POST"])
    test_app.dependency_overrides[main.authenticated_user] = lambda: fake_user
    resp = TestClient(test_app).post("/voice/token", json={"session_id": str(sid), "role": "senior"})
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["room"] == f"workplace-{sid}-senior"
    assert payload["token"]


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

    async def no_scripted(*_args):
        return None

    monkeypatch.setattr(main.voice_interview, "reply", no_scripted)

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


@pytest.mark.anyio
async def test_worker_process_once_logs_errors_busy_and_propagates_cancel(monkeypatch, caplog):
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

    monkeypatch.setattr(worker_mod, "claim_job", lambda: fake_event)

    async def boom(_sub_id, _registry):
        raise RuntimeError("boom_from_worker_test")

    monkeypatch.setattr(worker_mod, "process_submission", boom)
    with caplog.at_level(logging.INFO, logger="workplace.worker"):
        assert await worker_mod.process_once(object()) is True
    assert "Workflow job failed" in caplog.text
    assert "boom_from_worker_test" in caplog.text

    async def busy(_sub_id, _registry):
        raise WorkflowBusy("busy")

    caplog.clear()
    monkeypatch.setattr(worker_mod, "process_submission", busy)
    with caplog.at_level(logging.INFO, logger="workplace.worker"):
        assert await worker_mod.process_once(object()) is True
    assert "Deferred workflow job busy under active lock" in caplog.text

    async def cancelled(_sub_id, _registry):
        raise asyncio.CancelledError()

    monkeypatch.setattr(worker_mod, "process_submission", cancelled)
    with pytest.raises(asyncio.CancelledError):
        await worker_mod.process_once(object())


def test_seeding_clean_db_without_artifacts_and_idempotent(monkeypatch):
    sq_engine = create_engine(
        "sqlite://",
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

    cid = seed_db.seed_company()
    seed_db.seed_projects(cid)
    seed_db.seed_scenarios()

    cid_again = seed_db.seed_company()
    seed_db.seed_projects(cid_again)
    seed_db.seed_scenarios()

    with session_factory() as db:
        assert cid == cid_again
        assert len(db.scalars(select(Company)).all()) == 1
        assert len(db.scalars(select(Project)).all()) == 3
        scenarios = db.scalars(select(Scenario)).all()
        assert len(scenarios) == 3
        assert all(s.status == "available" for s in scenarios)


def test_deployment_configs_backend_and_frontend_containers():
    dockerfile = Path("Dockerfile").read_text(encoding="utf-8")
    assert "FROM python:3.12-slim-bookworm" in dockerfile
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

    fe_docker = Path("frontend/Dockerfile").read_text(encoding="utf-8")
    assert "FROM node:22-alpine" in fe_docker
    assert "ARG VITE_API_BASE_URL=/api" in fe_docker
    assert "FROM nginx:1.27-alpine" in fe_docker

    fe_nginx = Path("frontend/nginx.conf.template").read_text(encoding="utf-8")
    assert "listen 0.0.0.0:${PORT};" in fe_nginx
    assert "try_files $uri $uri/ /index.html;" in fe_nginx
    assert "try_files $uri =404;" in fe_nginx
    assert Path("frontend/public/_redirects").read_text(encoding="utf-8").strip() == "/* /index.html 200"
    assert "/assets/*" in Path("frontend/public/_headers").read_text(encoding="utf-8")
    assert json.loads(Path("frontend/package.json").read_text(encoding="utf-8"))["scripts"]["test"] == "vitest run"


def test_huggingface_download_path_and_modal_isolation(monkeypatch, tmp_path):
    import ast
    import scripts.download_model as dm

    custom = tmp_path / "hf-weights"
    monkeypatch.setenv("TTS_MODEL_PATH", str(custom))
    assert dm.resolve_weights_dir() == custom.resolve()
    assert dm.is_complete(custom) is False

    modal_src = Path("voice_agent/modal_tts.py").read_text(encoding="utf-8")
    ast.parse(modal_src)
    assert "Header(default=None)" in modal_src
    assert 'TTS_MODEL_PATH": WEIGHTS_MOUNT' in modal_src
    pyproject = Path("pyproject.toml").read_text(encoding="utf-8").lower()
    assert "modal" not in pyproject
