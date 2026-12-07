from __future__ import annotations

import logging
import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet, MultiFernet

from backend.config import get_settings

logger = logging.getLogger(__name__)

_jwt_secret: str | None = None
_fernet_key: bytes | None = None


def _is_test_runtime(app_env: str) -> bool:
    return app_env == "test" or "PYTEST_CURRENT_TEST" in os.environ


def _read_or_create_persisted_key(filename: str, generator) -> str:
    settings = get_settings()
    key_dir = Path(settings.secrets_dir)
    key_path = key_dir / filename
    if key_path.exists():
        val = key_path.read_text(encoding="utf-8").strip()
        if val:
            return val
    key_dir.mkdir(parents=True, exist_ok=True)
    generated = generator()
    key_path.write_text(generated, encoding="ascii")
    try:
        os.chmod(key_path, 0o600)
    except OSError:
        pass
    logger.warning("Persisted generated local key to %s because env var was unset.", key_path)
    return generated


def get_jwt_secret() -> str:
    """Return the JWT signing secret.

    Uses ``JWT_SECRET_KEY`` when configured. In non-test local runs without
    an env key, persists a generated secret in ``secrets_dir`` so sessions
    survive restarts across workers.
    """
    global _jwt_secret
    settings = get_settings()
    if settings.jwt_secret_key:
        return settings.jwt_secret_key
    if _is_test_runtime(settings.app_env):
        if _jwt_secret is None:
            _jwt_secret = secrets.token_urlsafe(48)
        return _jwt_secret
    return _read_or_create_persisted_key("jwt.key", lambda: secrets.token_urlsafe(48))


def get_fernet() -> MultiFernet:
    """Return a MultiFernet cipher supporting primary + rotated encryption keys."""
    global _fernet_key
    settings = get_settings()

    keys: list[Fernet] = []
    if settings.token_encryption_key:
        keys.append(Fernet(settings.token_encryption_key.encode("ascii")))
    if getattr(settings, "token_encryption_keys", ""):
        for raw_key in settings.token_encryption_keys.split(","):
            cleaned = raw_key.strip()
            if cleaned and cleaned != settings.token_encryption_key:
                keys.append(Fernet(cleaned.encode("ascii")))

    if keys:
        return MultiFernet(keys)

    if _is_test_runtime(settings.app_env):
        if _fernet_key is None:
            _fernet_key = Fernet.generate_key()
        return MultiFernet([Fernet(_fernet_key)])

    persisted = _read_or_create_persisted_key("fernet.key", lambda: Fernet.generate_key().decode("ascii"))
    return MultiFernet([Fernet(persisted.encode("ascii"))])
