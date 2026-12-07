from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import (
    ActionPlanRecord,
    ApiKeyRecord,
    AutonomousTaskRecord,
    ExecutionPlanRecord,
    GitHubConnection,
    RepositoryRecord,
    RevokedTokenRecord,
    User,
)
from backend.database.session import get_session
from backend.security.tokens import ACCESS, decode_token

_bearer = HTTPBearer(auto_error=False)

ROLE_ADMIN = "admin"
ROLE_DEVELOPER = "developer"
ROLE_READONLY = "readonly"
VALID_ROLES = (ROLE_ADMIN, ROLE_DEVELOPER, ROLE_READONLY)
VALID_API_KEY_SCOPES = ("read", "write", "cli", "vscode", "admin")

_READONLY_METHODS = {"GET", "HEAD", "OPTIONS"}


def hash_api_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


def is_admin(user: User) -> bool:
    return user.role == ROLE_ADMIN


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> User:
    user: User | None = None
    api_key_scopes: list[str] | None = None
    now = datetime.now(timezone.utc)

    api_key = request.headers.get("X-API-Key")
    if api_key:
        key_hash = hash_api_key(api_key)
        key_rec = (
            await session.execute(select(ApiKeyRecord).where(ApiKeyRecord.key_hash == key_hash))
        ).scalar_one_or_none()
        if key_rec is not None:
            if key_rec.revoked_at is not None:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="API key has been revoked")
            if key_rec.expires_at is not None and _as_utc(key_rec.expires_at) <= now:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="API key has expired")
            user = await session.get(User, key_rec.user_id)
            api_key_scopes = list(key_rec.scopes_json or ["read"])
            key_rec.last_used_at = now
            await session.commit()
        else:
            result = await session.execute(select(User).where(User.api_key_hash == key_hash))
            user = result.scalar_one_or_none()
            if user is not None:
                api_key_scopes = ["read", "write"]

    if user is None and credentials is not None:
        payload = decode_token(credentials.credentials, expected_type=ACCESS)
        if payload is not None:
            jti = payload.get("jti")
            if jti:
                revoked = await session.get(RevokedTokenRecord, jti)
                if revoked is not None:
                    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has been revoked")
            candidate = (
                await session.execute(select(User).where(User.id == payload["sub"]))
            ).scalar_one_or_none()
            if candidate is not None and candidate.token_version == int(payload.get("tv", 0)):
                user = candidate
                request.state.auth_token_payload = payload

    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired credentials")

    if request.method not in _READONLY_METHODS and user.role == ROLE_READONLY:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Read-only users cannot perform this action")

    if api_key_scopes is not None:
        request.state.api_key_scopes = api_key_scopes
        if request.method not in _READONLY_METHODS and "write" not in api_key_scopes and "admin" not in api_key_scopes:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="API key lacks write scope")

    return user


def require_roles(*roles: str):
    """Dependency factory enforcing role membership on top of authentication."""

    async def _checker(
        request: Request,
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if current_user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        scopes = getattr(request.state, "api_key_scopes", None)
        if scopes is not None and ROLE_ADMIN in roles and len(roles) == 1 and "admin" not in scopes:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="API key lacks admin scope")
        return current_user

    return _checker


async def authorize_repository(
    session: AsyncSession,
    repository_id: str,
    current_user: User,
) -> RepositoryRecord:
    """Return repository if user is admin or owns the repository; deny by default otherwise."""
    repository = await session.get(RepositoryRecord, repository_id)
    if repository is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    if is_admin(current_user):
        return repository
    if repository.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this repository")
    return repository


async def authorize_connection(
    session: AsyncSession,
    connection_id: str,
    current_user: User,
) -> GitHubConnection:
    connection = await session.get(GitHubConnection, connection_id)
    if connection is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="GitHub connection not found")
    if is_admin(current_user):
        return connection
    if connection.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this GitHub connection")
    return connection


async def authorize_plan(
    session: AsyncSession,
    plan_id: str,
    current_user: User,
) -> ExecutionPlanRecord:
    plan = await session.get(ExecutionPlanRecord, plan_id)
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found")
    if is_admin(current_user):
        return plan
    if plan.owner_id != current_user.id and plan.created_by_user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this plan")
    return plan


async def authorize_action_plan(
    session: AsyncSession,
    plan_id: str,
    current_user: User,
) -> ActionPlanRecord:
    plan = await session.get(ActionPlanRecord, plan_id)
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found")
    if is_admin(current_user):
        return plan
    if plan.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this action plan")
    return plan


async def authorize_task(
    session: AsyncSession,
    task_id: str,
    current_user: User,
) -> AutonomousTaskRecord:
    task = await session.get(AutonomousTaskRecord, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    if is_admin(current_user):
        return task
    if task.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this task")
    return task


async def scoped_repository_ids(session: AsyncSession, current_user: User) -> list[str] | None:
    """Return None for admin (unrestricted) or list of owned repository IDs for non-admin."""
    if is_admin(current_user):
        return None
    result = await session.execute(
        select(RepositoryRecord.id).where(RepositoryRecord.owner_id == current_user.id)
    )
    return list(result.scalars().all())


CurrentUser = Annotated[User, Depends(get_current_user)]
