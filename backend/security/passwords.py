from __future__ import annotations

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_argon2 = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
)


def hash_password(password: str) -> str:
    """Hash a password using Argon2id."""
    return _argon2.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against Argon2id or legacy bcrypt hashes."""
    if not password_hash:
        return False
    if password_hash.startswith("$argon2"):
        try:
            return _argon2.verify(password_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except (ValueError, TypeError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """Return True if a stored hash uses a legacy algorithm or outdated Argon2 parameters."""
    if not password_hash:
        return False
    if not password_hash.startswith("$argon2id$"):
        return True
    try:
        return _argon2.check_needs_rehash(password_hash)
    except Exception:
        return True
