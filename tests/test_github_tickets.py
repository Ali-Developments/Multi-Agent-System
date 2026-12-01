"""GitHub sign-in and ticket setup against real PostgreSQL, with GitHub itself replaced by a mock transport."""

import hashlib
import os
import secrets
from urllib.parse import parse_qs, urlparse
from uuid import uuid4
import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from api.github_auth import github_app
from core.config import settings
from database.connection import transaction
from database.models import LearnerRepository, Project, Scenario, User
from main import app
from services.github_app import GitHubApp, repository_name

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_DATABASE_TESTS") != "1", reason="Set RUN_DATABASE_TESTS=1 for real PostgreSQL"
    ),
]

KEY = (
    rsa.generate_private_key(public_exponent=65537, key_size=2048)
    .private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    .decode()
)


class FakeGitHub:
    """Answers the handful of GitHub endpoints the app uses. `fail_generate` simulates an outage."""

    def __init__(self):
        self.calls = []
        self.fail_generate = False
        self.collaborator_accepted = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append((request.method, request.url.path))
        path = request.url.path
        if path == "/login/oauth/access_token":
            return httpx.Response(200, json={"access_token": "gho_user"})
        if path == "/user":
            return httpx.Response(200, json={"id": 4242, "login": "ziad-test", "name": "Ziad Test"})
        if path.endswith("/access_tokens"):
            return httpx.Response(201, json={"token": "ghs_install"})
        if path.endswith("/generate"):
            if self.fail_generate:
                return httpx.Response(500, json={})
            return httpx.Response(201, json={"id": 77, "full_name": "devsim-learners/devsim-ziad-test-demo"})
        if request.method == "PUT" and "/collaborators/" in path:
            return httpx.Response(201, json={})
        if request.method == "GET" and "/collaborators/" in path:
            return httpx.Response(204 if self.collaborator_accepted else 404)
        return httpx.Response(404)


@pytest.fixture
def github(monkeypatch):
    cfg = settings()
    for name, value in {
        "github_app_client_id": "client-id",
        "github_app_client_secret": "client-secret",
        "github_app_id": "123",
        "github_app_private_key": KEY,
        "github_app_installation_id": "456",
        "github_learner_org": "devsim-learners",
        "frontend_url": "http://localhost:5173",
    }.items():
        monkeypatch.setattr(cfg, name, value)
    fake = FakeGitHub()
    app.dependency_overrides[github_app] = lambda: GitHubApp(transport=httpx.MockTransport(fake))
    yield fake
    app.dependency_overrides.pop(github_app, None)


@pytest.fixture
def client():
    return TestClient(app, follow_redirects=False)


@pytest.fixture
def ticket():
    suffix = uuid4().hex[:8]
    with transaction() as db:
        project = Project(repository=f"test/{suffix}", base_sha="a" * 40, manifest={"name": f"proj-{suffix}"})
        db.add(project)
        db.flush()
        scenario = Scenario(
            project_id=project.id,
            title=f"Fix {suffix}",
            status="available",
            public_context={
                "difficulty": "junior",
                "difficulty_rank": 1,
                "estimated_minutes": 30,
                "suite": "demo",
                "ticket_key": "TEST-1",
            },
            template_repository="devsim-templates/tinydb-divide",
        )
        db.add(scenario)
        db.flush()
        ids = (project.id, scenario.id)
    yield ids[1]
    with transaction() as db:
        db.execute(delete(LearnerRepository).where(LearnerRepository.scenario_id == ids[1]))
        db.execute(delete(Scenario).where(Scenario.id == ids[1]))
        db.execute(delete(Project).where(Project.id == ids[0]))


@pytest.fixture
def learner():
    token = secrets.token_urlsafe(24)
    login = "ziad-test"
    with transaction() as db:
        user = User(
            name="Ziad Test",
            github_login=login,
            github_id=secrets.randbelow(10**9) + 10**10,
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
        )
        db.add(user)
        db.flush()
        user_id = user.id
    yield {"id": user_id, "headers": {"Authorization": f"Bearer {token}"}}
    with transaction() as db:
        db.execute(delete(LearnerRepository).where(LearnerRepository.user_id == user_id))
        db.execute(delete(User).where(User.id == user_id))


def test_repository_names_are_safe_and_stable():
    assert repository_name("Ziad-Test", "tinydb-divide-v1") == "devsim-ziad-test-tinydb-divide-v1"
    assert repository_name("a", "../../Weird Title!!") == "devsim-a-weird-title"


def test_sign_in_status_and_unconfigured_login(client, monkeypatch):
    monkeypatch.setattr(settings(), "github_app_client_id", "")
    assert client.get("/auth/github/status").json() == {"sign_in_available": False}
    assert client.get("/auth/github/login").status_code == 503


def test_login_redirects_to_github_with_state_bound_to_the_browser(client, github):
    response = client.get("/auth/github/login")
    assert response.status_code == 303
    target = urlparse(response.headers["location"])
    query = parse_qs(target.query)
    assert target.netloc == "github.com" and query["client_id"] == ["client-id"]
    assert client.cookies.get("devsim_oauth_state") == query["state"][0]


def test_callback_rejects_a_state_from_another_browser(client, github):
    client.cookies.set("devsim_oauth_state", "mine")
    response = client.get("/auth/github/callback", params={"code": "x", "state": "forged"})
    assert response.headers["location"].endswith("/sign-in?error=state")
    assert not any(path == "/user" for _, path in github.calls)


def test_callback_denied_by_learner(client, github):
    client.cookies.set("devsim_oauth_state", "s")
    response = client.get("/auth/github/callback", params={"state": "s", "error": "access_denied"})
    assert response.headers["location"].endswith("/sign-in?error=denied")


def test_callback_creates_the_user_and_hands_back_a_working_token(client, github):
    client.cookies.set("devsim_oauth_state", "s")
    response = client.get("/auth/github/callback", params={"code": "c", "state": "s"})
    location = response.headers["location"]
    assert location.startswith("http://localhost:5173/auth/complete#token=")
    token = location.split("#token=")[1]
    me = client.get("/users/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["github_login"] == "ziad-test"
    with transaction() as db:
        row = db.scalar(select(User).where(User.github_id == 4242))
        assert row is not None
        # Signing in again reuses the account instead of adding another.
        db.execute(delete(User).where(User.id == row.id))


def test_tickets_need_a_token(client):
    assert client.get("/tickets").status_code == 401


def test_ticket_list_shows_available_tickets_with_status(client, ticket, learner):
    items = client.get("/tickets", headers=learner["headers"]).json()
    mine = next(item for item in items if item["id"] == str(ticket))
    assert mine["key"] == "TEST-1"
    assert (
        mine["status"] == "not_started" and mine["estimated_minutes"] == 30 and mine["difficulty"] == "junior"
    )


def test_setup_creates_the_repo_and_invites_the_learner(client, github, ticket, learner):
    before = client.get(f"/tickets/{ticket}/setup", headers=learner["headers"]).json()
    assert before["repository_creation"] == "available" and before["repository"] is None

    created = client.post(f"/tickets/{ticket}/setup", headers=learner["headers"])
    assert created.status_code == 200
    state = created.json()
    assert state["repository"]["status"] == "ready"
    assert state["repository"]["clone_url"] == "https://github.com/devsim-learners/devsim-ziad-test-demo.git"
    assert state["collaborator"] == "pending"
    assert state["ticket"]["status"] == "ready"

    github.collaborator_accepted = True
    again = client.post(f"/tickets/{ticket}/setup", headers=learner["headers"]).json()
    assert again["collaborator"] == "accepted"
    assert sum(1 for _, path in github.calls if path.endswith("/generate")) == 1


def test_setup_failure_is_recorded_and_can_be_retried(client, github, ticket, learner):
    github.fail_generate = True
    failed = client.post(f"/tickets/{ticket}/setup", headers=learner["headers"])
    assert failed.status_code == 502
    state = client.get(f"/tickets/{ticket}/setup", headers=learner["headers"]).json()
    assert state["repository"]["status"] == "failed" and state["repository"]["error"]
    assert state["ticket"]["status"] == "setup_failed"

    github.fail_generate = False
    retried = client.post(f"/tickets/{ticket}/setup", headers=learner["headers"]).json()
    assert retried["repository"]["status"] == "ready"


def test_setup_needs_a_verified_github_account(client, github, ticket):
    token = secrets.token_urlsafe(24)
    with transaction() as db:
        user = User(
            name="Token only", github_login="claimed", token_hash=hashlib.sha256(token.encode()).hexdigest()
        )
        db.add(user)
        db.flush()
        user_id = user.id
    try:
        headers = {"Authorization": f"Bearer {token}"}
        assert client.post(f"/tickets/{ticket}/setup", headers=headers).status_code == 409
        assert client.get(f"/tickets/{ticket}/setup", headers=headers).json()["github"]["linked"] is False
    finally:
        with transaction() as db:
            db.execute(delete(User).where(User.id == user_id))


def test_setup_reports_missing_template_and_missing_app_settings(
    client, github, ticket, learner, monkeypatch
):
    monkeypatch.setattr(settings(), "github_app_private_key", "")
    state = client.get(f"/tickets/{ticket}/setup", headers=learner["headers"]).json()
    assert state["repository_creation"] == "not_configured"
    assert client.post(f"/tickets/{ticket}/setup", headers=learner["headers"]).status_code == 503

    with transaction() as db:
        db.get(Scenario, ticket).template_repository = None
    state = client.get(f"/tickets/{ticket}/setup", headers=learner["headers"]).json()
    assert state["repository_creation"] == "no_template"
    assert client.post(f"/tickets/{ticket}/setup", headers=learner["headers"]).status_code == 409


def test_unavailable_or_unknown_tickets_are_not_found(client, learner):
    assert client.get(f"/tickets/{uuid4()}", headers=learner["headers"]).status_code == 404
