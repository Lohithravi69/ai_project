from __future__ import annotations

import logging
import secrets

from cryptography.fernet import Fernet

from backend.config import get_settings

logger = logging.getLogger(__name__)

_jwt_secret: str | None = None
_fernet_key: bytes | None = None


def get_jwt_secret() -> str:
    """Return the JWT signing secret.

    Uses JWT_SECRET_KEY from settings when provided. Falls back to an
    ephemeral random secret (tokens become invalid after a restart) with a
    warning so local development keeps working without a configured key.
    """
    global _jwt_secret
    settings = get_settings()
    if settings.jwt_secret_key:
        return settings.jwt_secret_key
    if _jwt_secret is None:
        _jwt_secret = secrets.token_urlsafe(48)
        logger.warning("JWT_SECRET_KEY not set; using an ephemeral random key. Tokens will be invalidated on restart.")
    return _jwt_secret


def get_fernet() -> Fernet:
    """Return a Fernet cipher for at-rest credential encryption."""
    global _fernet_key
    settings = get_settings()
    if settings.token_encryption_key:
        return Fernet(settings.token_encryption_key.encode("ascii"))
    if _fernet_key is None:
        _fernet_key = Fernet.generate_key()
        logger.warning("TOKEN_ENCRYPTION_KEY not set; using an ephemeral key. Encrypted secrets will be unrecoverable after restart.")
    return Fernet(_fernet_key)
