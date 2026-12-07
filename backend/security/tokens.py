from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import jwt

from backend.config import get_settings
from backend.security.keys import get_jwt_secret

ACCESS = "access"
REFRESH = "refresh"


def _encode(payload: dict[str, Any], expires_delta: timedelta) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(payload["sub"]),
        "role": payload["role"],
        "type": payload["type"],
        "jti": payload.get("jti") or uuid4().hex,
        "tv": int(payload.get("tv", 0)),
        "iat": now,
        "exp": now + expires_delta,
    }
    if payload.get("family"):
        claims["family"] = payload["family"]
    return jwt.encode(claims, get_jwt_secret(), algorithm=settings.jwt_algorithm)


def create_access_token(
    user_id: str,
    role: str,
    *,
    token_version: int = 0,
    jti: str | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    settings = get_settings()
    return _encode(
        {"sub": user_id, "role": role, "type": ACCESS, "tv": token_version, "jti": jti},
        expires_delta if expires_delta is not None else timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(
    user_id: str,
    role: str,
    *,
    token_version: int = 0,
    jti: str | None = None,
    family: str | None = None,
) -> str:
    settings = get_settings()
    return _encode(
        {
            "sub": user_id,
            "role": role,
            "type": REFRESH,
            "tv": token_version,
            "jti": jti,
            "family": family or uuid4().hex,
        },
        timedelta(days=settings.refresh_token_expire_days),
    )


def decode_token(token: str, *, expected_type: str | None = None) -> dict[str, Any] | None:
    settings = get_settings()
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError:
        return None
    token_type = payload.get("type")
    if token_type not in (ACCESS, REFRESH):
        return None
    if expected_type is not None and token_type != expected_type:
        return None
    if not payload.get("sub"):
        return None
    return payload
