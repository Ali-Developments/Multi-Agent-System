"""GitHub sign-in. The browser leaves for GitHub, comes back to the callback, and ends on the
frontend with our own bearer token in the URL fragment (a fragment is never sent to a server)."""

import hashlib
import hmac
import secrets
from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from core.config import settings
from database.connection import transaction
from database.models import User
from services.github_app import GitHubApp, GitHubAppError

router = APIRouter(prefix="/auth/github", tags=["auth"])
STATE_COOKIE = "devsim_oauth_state"


def github_app() -> GitHubApp:
    return GitHubApp()


def _to_frontend(path: str, *, clear_state: bool = True) -> RedirectResponse:
    response = RedirectResponse(settings().frontend_url.rstrip("/") + path, status_code=303)
    if clear_state:
        response.delete_cookie(STATE_COOKIE, path="/")
    return response


@router.get("/status")
def status(app: GitHubApp = Depends(github_app)):
    return {"sign_in_available": app.sign_in_configured}


@router.get("/login")
def login(app: GitHubApp = Depends(github_app)):
    state = secrets.token_urlsafe(24)
    try:
        url = app.authorize_url(state)
    except GitHubAppError as exc:
        raise HTTPException(503, str(exc))
    response = RedirectResponse(url, status_code=303)
    # Binds this sign-in attempt to this browser, so a forged callback link is rejected.
    response.set_cookie(
        STATE_COOKIE,
        state,
        max_age=600,
        httponly=True,
        samesite="lax",
        secure=settings().github_oauth_redirect_uri.startswith("https://"),
        path="/",
    )
    return response


@router.get("/callback")
async def callback(
    request: Request,
    code: str = "",
    state: str = "",
    error: str = "",
    app: GitHubApp = Depends(github_app),
):
    expected = request.cookies.get(STATE_COOKIE, "")
    if not expected or not state or not hmac.compare_digest(expected, state):
        return _to_frontend("/sign-in?error=state")
    if error or not code:
        return _to_frontend("/sign-in?error=denied")
    try:
        user_token = await app.exchange_code(code)
        profile = await app.fetch_user(user_token)
    except GitHubAppError as exc:
        reason = "github_unreachable" if exc.code == "github_unreachable" else "github"
        return _to_frontend(f"/sign-in?error={reason}")

    token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(token.encode()).hexdigest()
    with transaction() as db:
        user = db.scalar(select(User).where(User.github_id == profile["id"]))
        if user:
            user.github_login = profile["login"]
            user.token_hash = digest
        else:
            db.add(
                User(
                    name=profile["name"],
                    github_login=profile["login"],
                    github_id=profile["id"],
                    token_hash=digest,
                )
            )
    return _to_frontend(f"/auth/complete#token={quote(token)}")
