from __future__ import annotations

import hashlib
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import User
from backend.database.session import get_session
from backend.security.tokens import decode_token

_bearer = HTTPBearer(auto_error=False)

ROLE_ADMIN = "admin"
ROLE_DEVELOPER = "developer"
ROLE_READONLY = "readonly"
VALID_ROLES = (ROLE_ADMIN, ROLE_DEVELOPER, ROLE_READONLY)

_READONLY_ROUTES = {"GET", "HEAD", "OPTIONS"}


def hash_api_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> User:
    user: User | None = None

    api_key = request.headers.get("X-API-Key")
    if api_key:
        key_hash = hash_api_key(api_key)
        result = await session.execute(select(User).where(User.api_key_hash == key_hash))
        user = result.scalar_one_or_none()

    if user is None and credentials is not None:
        payload = decode_token(credentials.credentials)
        if payload is not None:
            result = await session.execute(select(User).where(User.id == payload["sub"]))
            user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired credentials")

    if request.method not in _READONLY_ROUTES and user.role == ROLE_READONLY:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Read-only users cannot perform this action")

    return user


def require_roles(*roles: str):
    """Dependency factory enforcing role membership on top of authentication."""

    async def _checker(current_user: Annotated[User, Depends(get_current_user)]) -> User:
        if current_user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return current_user

    return _checker


CurrentUser = Annotated[User, Depends(get_current_user)]
