from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.database.models import User
from backend.main import app
from backend.middleware.rate_limit import RateLimitMiddleware
from backend.security.passwords import hash_password
from backend.security.tokens import create_access_token

TEST_USERNAME = "testadmin"
TEST_PASSWORD = "testpassword123"


@pytest.fixture(autouse=True)
def _reset_rate_limiter_between_tests():
    RateLimitMiddleware.reset_all()
    yield
    RateLimitMiddleware.reset_all()


@pytest.fixture
async def client(test_db):
    """TestClient that authenticates every request as a freshly-created admin user."""

    async with test_db() as session:
        existing = (
            await session.execute(select(User).where(User.username == TEST_USERNAME))
        ).scalar_one_or_none()
        if existing is not None:
            user_id = existing.id
        else:
            user = User(username=TEST_USERNAME, password_hash=hash_password(TEST_PASSWORD), role="admin")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            user_id = user.id

    token = create_access_token(user_id, "admin")

    class AuthClient(TestClient):
        def request(self, *args, **kwargs):
            headers = dict(kwargs.pop("headers", None) or {})
            headers.setdefault("Authorization", f"Bearer {token}")
            kwargs["headers"] = headers
            return super().request(*args, **kwargs)

    return AuthClient(app)
