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


def _bootstrap_owner(raw_client) -> tuple[str, dict]:
    res = raw_client.post(
        "/api/auth/bootstrap-owner",
        json={"username": "lohith", "password": "OwnerStrongPassword!99"},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    return data["access_token"], data


class TestPasskeyStatus:
    def test_passkey_status_does_not_auto_provision_owner(self, raw_client, db):
        # IMP-02 hardening: GET status endpoints must never silently create admin accounts.
        response = raw_client.get("/api/auth/passkey/status")
        assert response.status_code == 200
        data = response.json()
        assert data["has_owner"] is False
        assert data["has_passkeys"] is False
        assert data["owner_username"] == ""
        assert data["passkeys_count"] == 0

        # After explicit owner bootstrap, status reflects the initialized owner.
        _bootstrap_owner(raw_client)
        after = raw_client.get("/api/auth/passkey/status")
        assert after.status_code == 200
        after_data = after.json()
        assert after_data["has_owner"] is True
        assert after_data["owner_username"] == "lohith"


class TestPasskeyOptions:
    def test_registration_options_require_auth_and_generate_for_owner(self, raw_client, db):
        # IMP-02 hardening: unauthenticated passkey registration options are denied.
        unauth = raw_client.post("/api/auth/passkey/register/options", json={})
        assert unauth.status_code == 401

        token, _ = _bootstrap_owner(raw_client)
        response = raw_client.post(
            "/api/auth/passkey/register/options",
            json={},
            headers={"Authorization": f"Bearer {token}"},
        )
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
        uninit = raw_client.post("/api/auth/passkey/authenticate/options")
        assert uninit.status_code == 404

        _bootstrap_owner(raw_client)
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
        token, auth_boot = _bootstrap_owner(raw_client)
        status_res = raw_client.get("/api/auth/passkey/status")
        assert status_res.status_code == 200
        assert status_res.json()["has_owner"] is True

        # Wrong pin must return 401
        fail_res = raw_client.post("/api/auth/passkey/master-login", json={"passkey": "wrong_pin_123"})
        assert fail_res.status_code == 401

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
        token, boot_data = _bootstrap_owner(raw_client)
        reg_res = raw_client.post(
            "/api/auth/passkey/register/options",
            json={},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert reg_res.status_code == 200
        session_id = reg_res.json()["session_id"]
        scoped_key = f"reg:{boot_data['user']['id']}:{session_id}"

        first_consume = challenge_store.get_and_consume(scoped_key)
        assert first_consume is not None

        second_consume = challenge_store.get_and_consume(scoped_key)
        assert second_consume is None


class TestLiveBiometrics:
    def test_biometric_enrollment_requires_auth_and_verifies(self, raw_client, db):
        # Status before owner bootstrap does not auto-provision
        status_res = raw_client.get("/api/auth/biometrics/status")
        assert status_res.status_code == 200
        assert status_res.json()["has_biometrics"] is False
        assert status_res.json()["has_owner"] is False

        # Unauthenticated enrollment must be rejected (401)
        test_template = "[0.12, 0.45, 0.88, -0.23, 0.91, 0.05]"
        unauth_enroll = raw_client.post(
            "/api/auth/biometrics/enroll",
            json={"biometric_type": "face", "template": test_template, "label": "Primary Face Scanner"},
        )
        assert unauth_enroll.status_code == 401

        token, _ = _bootstrap_owner(raw_client)

        # Attempt verification before enrollment -> 404
        fail_res = raw_client.post(
            "/api/auth/biometrics/verify",
            json={"biometric_type": "face", "template": test_template},
        )
        assert fail_res.status_code == 404

        # Enroll live face biometric (authenticated)
        enroll_res = raw_client.post(
            "/api/auth/biometrics/enroll",
            json={
                "biometric_type": "face",
                "template": test_template,
                "label": "Primary Face Scanner",
            },
            headers={"Authorization": f"Bearer {token}"},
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

        # Test Fingerprint touch biometric (authenticated)
        fp_template = "fp_sensor_token_77a9c20f1883b4e"
        fp_enroll = raw_client.post(
            "/api/auth/biometrics/enroll",
            json={
                "biometric_type": "fingerprint",
                "template": fp_template,
                "label": "Live Touch Fingerprint",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        assert fp_enroll.status_code == 200

        fp_verify = raw_client.post(
            "/api/auth/biometrics/verify",
            json={"biometric_type": "fingerprint", "template": fp_template},
        )
        assert fp_verify.status_code == 200
