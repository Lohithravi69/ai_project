from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.database.base import Base
from backend.database.models import User
from backend.main import app
from backend.security.passwords import hash_password
from backend.security.tokens import create_access_token


@pytest.fixture
async def db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async_session = async_sessionmaker(bind=engine, expire_on_commit=False, class_=AsyncSession)

    async def get_session():
        async with async_session() as session:
            yield session

    app.dependency_overrides[__import__("backend.database.session", fromlist=["get_session"]).get_session] = get_session
    yield async_session
    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.fixture
def raw_client():
    return TestClient(app)


async def _create_user(session_factory, username: str, role: str, password: str = "password123") -> str:
    async with session_factory() as session:
        user = User(username=username, password_hash=hash_password(password), role=role)
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user.id


def _token(user_id: str, role: str) -> str:
    return create_access_token(user_id, role)


class TestRegister:
    def test_register_bootstrap(self, raw_client, db):
        response = raw_client.post("/api/auth/register", json={"username": "first", "password": "password123"})
        assert response.status_code == 200
        data = response.json()
        assert data["access_token"]
        assert data["refresh_token"]
        assert data["user"]["role"] == "admin"

    def test_register_disabled_after_first_user(self, raw_client, db):
        _run(_create_user(db, "existing", "admin"))
        response = raw_client.post("/api/auth/register", json={"username": "second", "password": "password123"})
        assert response.status_code == 403

    def test_register_weak_password(self, raw_client, db):
        response = raw_client.post("/api/auth/register", json={"username": "weak", "password": "short"})
        assert response.status_code == 422


class TestLogin:
    def test_login_success(self, raw_client, db):
        _run(_create_user(db, "dev", "developer"))
        response = raw_client.post("/api/auth/login", json={"username": "dev", "password": "password123"})
        assert response.status_code == 200
        assert response.json()["user"]["role"] == "developer"

    def test_login_wrong_password(self, raw_client, db):
        _run(_create_user(db, "dev", "developer"))
        response = raw_client.post("/api/auth/login", json={"username": "dev", "password": "nope"})
        assert response.status_code == 401

    def test_login_unknown_user(self, raw_client, db):
        response = raw_client.post("/api/auth/login", json={"username": "ghost", "password": "password123"})
        assert response.status_code == 401


class TestTokens:
    def test_me_with_bearer(self, raw_client, db):
        user_id = _run(_create_user(db, "dev", "developer"))
        response = raw_client.get("/api/auth/me", headers={"Authorization": f"Bearer {_token(user_id, 'developer')}"})
        assert response.status_code == 200
        assert response.json()["username"] == "dev"

    def test_me_without_auth(self, raw_client, db):
        response = raw_client.get("/api/auth/me")
        assert response.status_code == 401

    def test_me_with_bad_token(self, raw_client, db):
        response = raw_client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
        assert response.status_code == 401

    def test_refresh_roundtrip(self, raw_client, db):
        user_id = _run(_create_user(db, "dev", "developer"))
        login = raw_client.post("/api/auth/login", json={"username": "dev", "password": "password123"})
        refresh_token = login.json()["refresh_token"]
        refreshed = raw_client.post("/api/auth/refresh", json={"refresh_token": refresh_token})
        assert refreshed.status_code == 200
        assert refreshed.json()["user"]["id"] == user_id

    def test_access_token_rejected_by_refresh(self, raw_client, db):
        user_id = _run(_create_user(db, "dev", "developer"))
        access = raw_client.post("/api/auth/login", json={"username": "dev", "password": "password123"}).json()["access_token"]
        response = raw_client.post("/api/auth/refresh", json={"refresh_token": access})
        assert response.status_code == 401


class TestApiKey:
    def test_api_key_authenticates(self, raw_client, db):
        user_id = _run(_create_user(db, "admin", "admin"))
        headers = {"Authorization": f"Bearer {_token(user_id, 'admin')}"}
        created = raw_client.post("/api/auth/api-key", json={"name": "cli"}, headers=headers)
        assert created.status_code == 200
        api_key = created.json()["api_key"]

        me = raw_client.get("/api/auth/me", headers={"X-API-Key": api_key})
        assert me.status_code == 200
        assert me.json()["username"] == "admin"

    def test_api_key_rotation(self, raw_client, db):
        user_id = _run(_create_user(db, "admin", "admin"))
        headers = {"Authorization": f"Bearer {_token(user_id, 'admin')}"}
        first = raw_client.post("/api/auth/api-key", json={"name": "cli"}, headers=headers).json()["api_key"]
        second = raw_client.post("/api/auth/api-key", json={"name": "cli2"}, headers=headers).json()["api_key"]
        assert first != second
        assert raw_client.get("/api/auth/me", headers={"X-API-Key": first}).status_code == 401
        assert raw_client.get("/api/auth/me", headers={"X-API-Key": second}).status_code == 200


class TestRBAC:
    def test_readonly_can_read(self, raw_client, db):
        user_id = _run(_create_user(db, "reader", "readonly"))
        response = raw_client.get("/api/repositories", headers={"Authorization": f"Bearer {_token(user_id, 'readonly')}"})
        assert response.status_code == 200

    def test_readonly_blocked_from_write(self, raw_client, db):
        user_id = _run(_create_user(db, "reader", "readonly"))
        response = raw_client.post(
            "/api/github/connect",
            json={"account_name": "x", "token": "ghp_x"},
            headers={"Authorization": f"Bearer {_token(user_id, 'readonly')}"},
        )
        assert response.status_code == 403

    def test_user_admin_endpoints_require_admin(self, raw_client, db):
        dev_id = _run(_create_user(db, "dev", "developer"))
        response = raw_client.get("/api/auth/users", headers={"Authorization": f"Bearer {_token(dev_id, 'developer')}"})
        assert response.status_code == 403


def _run(coro):
    return asyncio.run(coro)
