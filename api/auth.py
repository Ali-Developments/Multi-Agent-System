import hashlib
from fastapi import Header, HTTPException
from sqlalchemy import select
from database.connection import transaction
from database.models import User


def authenticated_user(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Bearer token required")
    digest = hashlib.sha256(authorization[7:].encode()).hexdigest()
    with transaction() as db:
        user = db.scalar(select(User).where(User.token_hash == digest))
        if not user:
            raise HTTPException(401, "Invalid token")
        return user
