"""Create a developer account and return a local application bearer token.

GitHub identity lookup is optional: direct PDF and text submissions do not require GitHub authentication.
"""
import argparse
import asyncio
import hashlib
import secrets
from database.connection import transaction
from database.models import User
from services.github_service import GitHub


async def create_user(name: str = "Developer", github_token: str = "", github_login: str = ""):
    resolved_name = name
    resolved_login = github_login
    if github_token:
        profile = await GitHub(github_token).get("/user")
        resolved_name = profile.get("name") or profile["login"]
        resolved_login = profile["login"]
    token = secrets.token_urlsafe(32)
    with transaction() as db:
        user = User(
            name=resolved_name,
            github_login=resolved_login or None,
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
        )
        db.add(user)
        db.flush()
        print("User ID:", user.id)
    print("Store this application bearer token securely; it is displayed once:", token)
    return user.id, token


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create a local workplace developer user.")
    parser.add_argument("--name", default="Junior Developer", help="Developer display name")
    parser.add_argument("--github-login", default="", help="Optional GitHub username")
    parser.add_argument("--github-token", default="", help="Optional GitHub token to verify identity")
    args = parser.parse_args()
    asyncio.run(create_user(args.name, args.github_token, args.github_login))
