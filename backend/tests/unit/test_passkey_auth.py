from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.database.base import Base
from backend.database.models import User, UserPasskey
from backend.main import app
from backend.security.passkeys import challenge_store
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


def _token(user_id: str, role: str) -> str:
    return create_access_token(user_id, role)


class TestPasskeyStatus:
    def test_passkey_status_auto_provisions_owner(self, raw_client, db):
        response = raw_client.get("/api/auth/passkey/status")
        assert response.status_code == 200
        data = response.json()
        assert data["has_owner"] is True
        assert data["has_passkeys"] is False
        assert data["owner_username"] == "lohith"
        assert data["passkeys_count"] == 0


class TestPasskeyOptions:
    def test_registration_options_generation(self, raw_client, db):
        response = raw_client.post("/api/auth/passkey/register/options", json={})
        assert response.status_code == 200
        data = response.json()
        assert "options" in data
        assert "session_id" in data
        opts = data["options"]
        assert opts["rp"]["name"] == "AI Dev OS"
        assert opts["rp"]["id"] == "localhost"
        assert opts["user"]["name"] == "lohith"
        assert "challenge" in opts

    def test_auth_options_generation(self, raw_client, db):
        response = raw_client.post("/api/auth/passkey/authenticate/options")
        assert response.status_code == 200
        data = response.json()
        assert "options" in data
        assert "session_id" in data
        opts = data["options"]
        assert opts["rpId"] == "localhost"
        assert "challenge" in opts


class TestMasterPasskeyAuth:
    def test_master_passkey_login_and_set(self, raw_client, db):
        # Set master passkey
        status_res = raw_client.get("/api/auth/passkey/status")
        assert status_res.status_code == 200

        # Login using master-login (fail first with wrong pin)
        fail_res = raw_client.post("/api/auth/passkey/master-login", json={"passkey": "wrong_pin_123"})
        assert fail_res.status_code == 401

        # We first authenticate an admin user and set the master passkey
        async def _setup_user():
            import asyncio
            async with db() as session:
                from sqlalchemy import select
                u = (await session.execute(select(User))).scalars().first()
                return u.id

        import asyncio
        user_id = asyncio.run(_setup_user())
        token = _token(user_id, "admin")

        set_res = raw_client.post(
            "/api/auth/passkey/master-set",
            json={"passkey": "PersonalMasterPIN9988!"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert set_res.status_code == 200
        assert set_res.json()["status"] == "success"

        # Now test login with new master passkey
        login_res = raw_client.post("/api/auth/passkey/master-login", json={"passkey": "PersonalMasterPIN9988!"})
        assert login_res.status_code == 200
        auth_data = login_res.json()
        assert auth_data["access_token"]
        assert auth_data["user"]["username"] == "lohith"


class TestSecurityPatches:
    def test_challenge_replay_protection(self, raw_client, db):
        # Generate registration options
        reg_res = raw_client.post("/api/auth/passkey/register/options", json={})
        session_id = reg_res.json()["session_id"]

        # 1st attempt consumes challenge
        first_consume = challenge_store.get_and_consume(session_id)
        assert first_consume is not None

        # 2nd attempt with same session_id must fail (anti-replay)
        second_consume = challenge_store.get_and_consume(session_id)
        assert second_consume is None


class TestLiveBiometrics:
    def test_biometric_enrollment_and_verification(self, raw_client, db):
        # Status before enrollment
        status_res = raw_client.get("/api/auth/biometrics/status")
        assert status_res.status_code == 200
        assert status_res.json()["has_biometrics"] is False

        # Attempt verification before enrollment -> 404
        test_template = "[0.12, 0.45, 0.88, -0.23, 0.91, 0.05]"
        fail_res = raw_client.post(
            "/api/auth/biometrics/verify",
            json={"biometric_type": "face", "template": test_template},
        )
        assert fail_res.status_code == 404

        # Enroll live face biometric
        enroll_res = raw_client.post(
            "/api/auth/biometrics/enroll",
            json={
                "biometric_type": "face",
                "template": test_template,
                "label": "Primary Face Scanner",
            },
        )
        assert enroll_res.status_code == 200
        auth_data = enroll_res.json()
        assert auth_data["access_token"]
        assert auth_data["user"]["username"] == "lohith"

        # Verify with identical live template -> 200 OK
        verify_res = raw_client.post(
            "/api/auth/biometrics/verify",
            json={"biometric_type": "face", "template": test_template},
        )
        assert verify_res.status_code == 200
        assert verify_res.json()["access_token"]

        # Verify with different biometric template -> 401
        mismatch_res = raw_client.post(
            "/api/auth/biometrics/verify",
            json={"biometric_type": "face", "template": "[-0.99, -0.88, -0.77, 0.1, 0.2, 0.3]"},
        )
        assert mismatch_res.status_code == 401

        # Test Fingerprint touch biometric
        fp_template = "fp_sensor_token_77a9c20f1883b4e"
        fp_enroll = raw_client.post(
            "/api/auth/biometrics/enroll",
            json={
                "biometric_type": "fingerprint",
                "template": fp_template,
                "label": "Live Touch Fingerprint",
            },
        )
        assert fp_enroll.status_code == 200

        fp_verify = raw_client.post(
            "/api/auth/biometrics/verify",
            json={"biometric_type": "fingerprint", "template": fp_template},
        )
        assert fp_verify.status_code == 200
