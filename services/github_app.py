"""GitHub App client: learner sign-in and per-learner repositories.

Sign-in uses the App's user authorization (OAuth web flow). Repository work uses a short-lived
installation token minted from the App's private key, never a learner's token. Every method fails
closed: a missing setting raises GitHubAppError("not_configured") before any request is made.
"""

import re
import time
from urllib.parse import urlencode
import httpx
import jwt
from core.config import settings

API = "https://api.github.com"
LOGIN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


class GitHubAppError(Exception):
    """`code` is stable for callers; the message is safe to show to a learner."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def repository_name(login: str, scenario_slug: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", scenario_slug.lower()).strip("-")[:50] or "ticket"
    return f"devsim-{login.lower()}-{slug}"[:100]


class GitHubApp:
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        self._transport = transport
        self._cfg = settings()

    # --- configuration -------------------------------------------------

    @property
    def sign_in_configured(self) -> bool:
        return bool(self._cfg.github_app_client_id and self._cfg.github_app_client_secret)

    @property
    def repositories_configured(self) -> bool:
        c = self._cfg
        return bool(
            c.github_app_id
            and c.github_app_private_key
            and c.github_app_installation_id
            and c.github_learner_org
        )

    @property
    def learner_org(self) -> str:
        return self._cfg.github_learner_org

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=20, follow_redirects=False, transport=self._transport)

    async def _send(self, method: str, url: str, **kwargs) -> httpx.Response:
        try:
            async with self._client() as client:
                return await client.request(method, url, **kwargs)
        except httpx.HTTPError as exc:
            raise GitHubAppError(
                "github_unreachable", "GitHub did not respond. Try again in a minute."
            ) from exc

    # --- sign-in -------------------------------------------------------

    def authorize_url(self, state: str) -> str:
        if not self.sign_in_configured:
            raise GitHubAppError("not_configured", "GitHub sign-in is not set up on this server.")
        query = urlencode(
            {
                "client_id": self._cfg.github_app_client_id,
                "redirect_uri": self._cfg.github_oauth_redirect_uri,
                "state": state,
            }
        )
        return f"https://github.com/login/oauth/authorize?{query}"

    async def exchange_code(self, code: str) -> str:
        if not self.sign_in_configured:
            raise GitHubAppError("not_configured", "GitHub sign-in is not set up on this server.")
        response = await self._send(
            "POST",
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": self._cfg.github_app_client_id,
                "client_secret": self._cfg.github_app_client_secret,
                "code": code,
                "redirect_uri": self._cfg.github_oauth_redirect_uri,
            },
        )
        body = response.json() if response.status_code == 200 else {}
        token = body.get("access_token")
        if not token:
            raise GitHubAppError("github_rejected", "GitHub did not accept the sign-in. Start again.")
        return token

    async def fetch_user(self, user_token: str) -> dict:
        response = await self._send(
            "GET",
            f"{API}/user",
            headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {user_token}"},
        )
        data = response.json() if response.status_code == 200 else {}
        if not isinstance(data.get("id"), int) or not LOGIN.fullmatch(str(data.get("login", ""))):
            raise GitHubAppError("github_rejected", "GitHub did not return your account. Start again.")
        return {"id": data["id"], "login": data["login"], "name": (data.get("name") or data["login"])[:100]}

    # --- installation access ------------------------------------------

    def _app_jwt(self) -> str:
        now = int(time.time())
        key = self._cfg.github_app_private_key.replace("\\n", "\n")
        return jwt.encode(
            {"iat": now - 60, "exp": now + 540, "iss": self._cfg.github_app_id}, key, algorithm="RS256"
        )

    async def _installation_headers(self) -> dict:
        if not self.repositories_configured:
            raise GitHubAppError("not_configured", "Repository creation is not set up on this server.")
        try:
            app_jwt = self._app_jwt()
        except Exception as exc:
            raise GitHubAppError(
                "not_configured", "Repository creation is not set up on this server."
            ) from exc
        response = await self._send(
            "POST",
            f"{API}/app/installations/{self._cfg.github_app_installation_id}/access_tokens",
            headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {app_jwt}"},
        )
        token = response.json().get("token") if response.status_code == 201 else None
        if not token:
            raise GitHubAppError(
                "github_rejected", "GitHub refused the app's access. Ask the team to check the app install."
            )
        return {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    # --- repositories --------------------------------------------------

    async def create_from_template(self, template: str, name: str, description: str) -> dict:
        """Create a private repo in the learner org from `template`; adopt it if the name already exists."""
        if not REPOSITORY.fullmatch(template):
            raise GitHubAppError("template_invalid", "This ticket's template repository is not valid.")
        headers = await self._installation_headers()
        org = self.learner_org
        response = await self._send(
            "POST",
            f"{API}/repos/{template}/generate",
            headers=headers,
            json={"owner": org, "name": name, "description": description[:300], "private": True},
        )
        if response.status_code == 422:
            existing = await self._send("GET", f"{API}/repos/{org}/{name}", headers=headers)
            if existing.status_code == 200:
                response = existing
        if response.status_code not in (200, 201):
            raise GitHubAppError("create_failed", "GitHub could not create your repository.")
        repo = response.json()
        return {"id": repo["id"], "full_name": repo["full_name"]}

    async def invite_collaborator(self, full_name: str, login: str) -> str:
        """Returns "invited" (learner must accept) or "member" (already has access)."""
        if not REPOSITORY.fullmatch(full_name) or not LOGIN.fullmatch(login):
            raise GitHubAppError("invalid", "Repository or account name is not valid.")
        headers = await self._installation_headers()
        response = await self._send(
            "PUT",
            f"{API}/repos/{full_name}/collaborators/{login}",
            headers=headers,
            json={"permission": "push"},
        )
        if response.status_code == 201:
            return "invited"
        if response.status_code == 204:
            return "member"
        raise GitHubAppError("invite_failed", "GitHub could not invite you to your repository.")

    async def collaborator_state(self, full_name: str, login: str) -> str:
        """ "accepted", "pending" or "unknown" (GitHub unreachable or not configured)."""
        try:
            headers = await self._installation_headers()
            response = await self._send(
                "GET", f"{API}/repos/{full_name}/collaborators/{login}", headers=headers
            )
        except GitHubAppError:
            return "unknown"
        if response.status_code == 204:
            return "accepted"
        return "pending" if response.status_code == 404 else "unknown"
