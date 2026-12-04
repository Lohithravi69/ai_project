from __future__ import annotations

import hashlib
import hmac
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import get_settings
from backend.database.models import GitHubConnection, RepositoryRecord
from backend.database.session import get_session
from backend.github.service import GitHubService
from backend.security.deps import require_roles
from backend.services.scan_trigger import trigger_scan
from backend.services.task_bus import publish_task_event

router = APIRouter(prefix="/api", tags=["webhooks"])


def verify_signature(payload: bytes, signature_header: str | None, secret: str) -> bool:
    """Verify the X-Hub-Signature-256 HMAC-SHA256 header against the raw body."""
    if not signature_header or not secret:
        return False
    expected = "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


@router.post("/webhooks/github")
async def github_webhook(request: Request, session: AsyncSession = Depends(get_session)):
    """Public GitHub webhook endpoint. Re-scans a repository on push events."""
    settings = get_settings()
    if not settings.github_webhook_secret:
        raise HTTPException(status_code=503, detail="GitHub webhooks are not configured (GITHUB_WEBHOOK_SECRET unset)")

    payload = await request.body()
    signature = request.headers.get("x-hub-signature-256")
    if not verify_signature(payload, signature, settings.github_webhook_secret):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    event = request.headers.get("x-github-event", "")
    if event == "ping":
        return {"received": True, "event": "ping"}

    if event != "push":
        return {"received": True, "event": event, "ignored": True}

    try:
        body: dict[str, Any] = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON body") from exc

    full_name = (body.get("repository") or {}).get("full_name")
    if not full_name:
        raise HTTPException(status_code=400, detail="Missing repository.full_name")

    repo = (await session.execute(select(RepositoryRecord).where(RepositoryRecord.full_name == full_name))).scalar_one_or_none()
    if repo is None:
        publish_task_event(event="ignored", status="unknown_repository", repository_name=full_name, message="Push for unindexed repository ignored")
        return {"received": True, "event": "push", "ignored": True, "reason": "repository not indexed"}

    try:
        result = await trigger_scan(session, repo.id)
        return {"received": True, "event": "push", "repository": full_name, "scan": result}
    except Exception as exc:
        publish_task_event(event="failed", status="failed", repository_id=repo.id, repository_name=full_name, message=str(exc))
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class WebhookRegisterRequest(BaseModel):
    connection_id: str
    callback_url: str
    events: list[str] = ["push"]


@router.post("/github/webhooks/register", dependencies=[Depends(require_roles("admin"))])
async def register_webhook(payload: WebhookRegisterRequest, session: AsyncSession = Depends(get_session)):
    """Register a GitHub webhook for an existing connection (admin only)."""
    settings = get_settings()
    if not settings.github_webhook_secret:
        raise HTTPException(status_code=503, detail="GITHUB_WEBHOOK_SECRET must be set before registering webhooks")

    connection = await session.get(GitHubConnection, payload.connection_id)
    if connection is None:
        raise HTTPException(status_code=404, detail="Connection not found")

    token = await GitHubService(session).get_connection_token(connection.id)
    if not token:
        raise HTTPException(status_code=400, detail="Connection has no stored token")

    from github import Github, GithubException

    try:
        gh = Github(token)
        user = gh.get_user(connection.user_login or connection.account_name)
        hook = user.create_hook(
            name="web",
            config={
                "url": payload.callback_url,
                "content_type": "json",
                "secret": settings.github_webhook_secret,
                "insecure_ssl": "0",
            },
            events=payload.events,
            active=True,
        )
        return {"ok": True, "hook_id": hook.id, "url": payload.callback_url, "events": payload.events}
    except GithubException as exc:
        raise HTTPException(status_code=400, detail=f"GitHub rejected webhook creation: {exc.data}") from exc
