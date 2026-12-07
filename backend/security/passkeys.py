from __future__ import annotations

import json
import logging
import os
import time
from threading import Lock
from typing import Any

from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import (
    base64url_to_bytes,
    bytes_to_base64url,
    options_to_json,
    parse_authentication_credential_json,
    parse_registration_credential_json,
)
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from backend.config import get_settings

logger = logging.getLogger(__name__)

RP_ID = os.getenv("WEBAUTHN_RP_ID", "localhost")
RP_NAME = os.getenv("WEBAUTHN_RP_NAME", "AI Dev OS")
EXPECTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "WEBAUTHN_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000,http://127.0.0.1:8000",
    ).split(",")
    if origin.strip()
]


class ChallengeStore:
    """Thread-safe challenge store with optional Redis persistence and TTL expiration."""

    def __init__(self, ttl_seconds: int = 300) -> None:
        self.ttl = ttl_seconds
        self._challenges: dict[str, tuple[bytes, float]] = {}
        self._lock = Lock()

    def _redis_client(self):
        settings = get_settings()
        if not settings.redis_url or "PYTEST_CURRENT_TEST" in os.environ:
            return None
        try:
            import redis

            client = redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)
            client.ping()
            return client
        except Exception:
            return None

    def set(self, key: str, challenge: bytes) -> None:
        r = self._redis_client()
        if r is not None:
            try:
                r.setex(f"webauthn:challenge:{key}", self.ttl, challenge)
                return
            except Exception:
                pass
        with self._lock:
            self._cleanup_expired()
            self._challenges[key] = (challenge, time.time() + self.ttl)

    def get_and_consume(self, key: str) -> bytes | None:
        r = self._redis_client()
        if r is not None:
            try:
                val = r.getdel(f"webauthn:challenge:{key}")
                if val is not None:
                    return bytes(val)
            except Exception:
                pass
        with self._lock:
            self._cleanup_expired()
            item = self._challenges.pop(key, None)
            if item is None:
                return None
            challenge, expires_at = item
            if time.time() > expires_at:
                return None
            return challenge

    def _cleanup_expired(self) -> None:
        now = time.time()
        expired = [k for k, (_, exp) in self._challenges.items() if now > exp]
        for k in expired:
            self._challenges.pop(k, None)


challenge_store = ChallengeStore(ttl_seconds=300)


def _validate_origin(origin: str | None) -> str:
    if not origin:
        return EXPECTED_ORIGINS[0]
    cleaned = origin.strip().rstrip("/")
    if cleaned not in EXPECTED_ORIGINS:
        raise ValueError(f"Untrusted WebAuthn origin: {cleaned}")
    return cleaned


def create_passkey_registration_options(
    user_id: str,
    user_name: str,
    user_display_name: str,
    existing_credentials: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], bytes]:
    """Generate PublicKeyCredentialCreationOptions for Passkey / Windows Hello registration."""
    exclude_credentials = []
    if existing_credentials:
        for cred in existing_credentials:
            cred_id_bytes = base64url_to_bytes(cred["credential_id"])
            exclude_credentials.append(PublicKeyCredentialDescriptor(id=cred_id_bytes))

    options = generate_registration_options(
        rp_name=RP_NAME,
        rp_id=RP_ID,
        user_id=user_id.encode("utf-8"),
        user_name=user_name,
        user_display_name=user_display_name,
        exclude_credentials=exclude_credentials or None,
        authenticator_selection=AuthenticatorSelectionCriteria(
            user_verification=UserVerificationRequirement.REQUIRED,
            resident_key=ResidentKeyRequirement.PREFERRED,
        ),
    )
    return json.loads(options_to_json(options)), options.challenge


def verify_passkey_registration(
    credential_json: str,
    expected_challenge: bytes,
    origin: str | None = None,
) -> Any:
    """Verify WebAuthn attestation response against strict configured origins."""
    validated_origin = _validate_origin(origin)
    credential = parse_registration_credential_json(credential_json)
    require_uv = bool(get_settings().webauthn_require_uv)

    return verify_registration_response(
        credential=credential,
        expected_challenge=expected_challenge,
        expected_rp_id=RP_ID,
        expected_origin=[validated_origin],
        require_user_verification=require_uv,
    )


def create_passkey_auth_options(
    credentials: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], bytes]:
    """Generate PublicKeyCredentialRequestOptions for Passkey / Windows Hello authentication."""
    allow_credentials = []
    if credentials:
        for cred in credentials:
            cred_id_bytes = base64url_to_bytes(cred["credential_id"])
            allow_credentials.append(PublicKeyCredentialDescriptor(id=cred_id_bytes))

    options = generate_authentication_options(
        rp_id=RP_ID,
        allow_credentials=allow_credentials or None,
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    return json.loads(options_to_json(options)), options.challenge


def verify_passkey_auth(
    credential_json: str,
    expected_challenge: bytes,
    credential_public_key: bytes,
    credential_current_sign_count: int,
    origin: str | None = None,
) -> Any:
    """Verify WebAuthn assertion signature against strict configured origins and counter."""
    validated_origin = _validate_origin(origin)
    credential = parse_authentication_credential_json(credential_json)
    require_uv = bool(get_settings().webauthn_require_uv)

    return verify_authentication_response(
        credential=credential,
        expected_challenge=expected_challenge,
        expected_rp_id=RP_ID,
        expected_origin=[validated_origin],
        credential_public_key=credential_public_key,
        credential_current_sign_count=credential_current_sign_count,
        require_user_verification=require_uv,
    )


def b64url_encode(data: bytes) -> str:
    return bytes_to_base64url(data)


def b64url_decode(data: str) -> bytes:
    return base64url_to_bytes(data)
