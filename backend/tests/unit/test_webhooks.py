from __future__ import annotations

import hashlib
import hmac
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import select

from backend.api.webhooks import verify_signature
from backend.database.models import GitHubConnection, RepositoryRecord
from backend.main import app

TEST_SECRET = "test_secret"


def _sign(payload: bytes, secret: str = TEST_SECRET) -> str:
    return "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


def _webhook_secret_settings():
    return SimpleNamespace(github_webhook_secret=TEST_SECRET)


class TestVerifySignature:
    def test_valid_signature(self):
        payload = b'{"repository": {"full_name": "a/b"}}'
        assert verify_signature(payload, _sign(payload, "secret123"), "secret123")

    def test_invalid_signature(self):
        payload = b'{"repository": {"full_name": "a/b"}}'
        assert not verify_signature(payload, "sha256=deadbeef", "secret123")

    def test_missing_secret_or_header(self):
        assert not verify_signature(b"x", None, "secret123")
        assert not verify_signature(b"x", _sign(b"x", "s"), "")


@pytest.fixture
async def webhook_db():
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    from backend.database.base import Base
    from backend.database.session import get_session

    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async_session = async_sessionmaker(bind=engine, expire_on_commit=False, class_=AsyncSession)

    async def _get_session():
        async with async_session() as session:
            yield session

    app.dependency_overrides[get_session] = _get_session
    async with async_session() as session:
        connection = GitHubConnection(account_name="acct", token_masked="ghp_...x", user_login="testuser")
        session.add(connection)
        await session.commit()
        await session.refresh(connection)
        repo = RepositoryRecord(
            connection_id=connection.id,
            github_id=1,
            full_name="testuser/repo1",
            clone_url="https://github.com/testuser/repo1.git",
            local_path="/tmp/repos/testuser__repo1",
            default_branch="main",
            scan_status="pending",
        )
        session.add(repo)
        await session.commit()
    yield async_session
    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.mark.asyncio
async def test_webhook_push_triggers_scan(webhook_db):
    from fastapi.testclient import TestClient

    payload = json.dumps({"repository": {"full_name": "testuser/repo1"}}).encode()
    with patch("backend.api.webhooks.get_settings", return_value=_webhook_secret_settings()):
        mock_trigger = patch(
            "backend.api.webhooks.trigger_scan",
            new=AsyncMock(return_value={"task_id": "t1", "repository_id": "r1", "status": "queued"}),
        )
        with mock_trigger as trigger_mock:
            client = TestClient(app)
            resp = client.post(
                "/api/webhooks/github",
                headers={"X-GitHub-Event": "push", "X-Hub-Signature-256": _sign(payload)},
                content=payload,
            )
    assert resp.status_code == 200
    assert resp.json()["scan"]["status"] == "queued"
    trigger_mock.assert_awaited_once()


def test_webhook_rejects_bad_signature(webhook_db):
    from fastapi.testclient import TestClient

    payload = json.dumps({"repository": {"full_name": "testuser/repo1"}}).encode()
    with patch("backend.api.webhooks.get_settings", return_value=_webhook_secret_settings()):
        client = TestClient(app)
        resp = client.post(
            "/api/webhooks/github",
            headers={"X-GitHub-Event": "push", "X-Hub-Signature-256": "sha256=bad"},
            content=payload,
        )
    assert resp.status_code == 401


def test_webhook_ping_returns_ok(webhook_db):
    from fastapi.testclient import TestClient

    payload = b'{"zen": "test"}'
    with patch("backend.api.webhooks.get_settings", return_value=_webhook_secret_settings()):
        client = TestClient(app)
        resp = client.post(
            "/api/webhooks/github",
            headers={"X-GitHub-Event": "ping", "X-Hub-Signature-256": _sign(payload)},
            content=payload,
        )
    assert resp.status_code == 200
    assert resp.json() == {"received": True, "event": "ping"}
