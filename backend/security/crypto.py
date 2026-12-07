from __future__ import annotations

from backend.security.keys import get_fernet


def encrypt_secret(plaintext: str) -> str:
    """Encrypt a secret for at-rest storage. Returns a Fernet token string."""
    fernet = get_fernet()
    return fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt a Fernet token string produced by :func:`encrypt_secret`."""
    fernet = get_fernet()
    return fernet.decrypt(ciphertext.encode("ascii")).decode("utf-8")


def rotate_secret(ciphertext: str) -> str:
    """Re-encrypt an existing ciphertext under the current primary Fernet key."""
    fernet = get_fernet()
    return fernet.rotate(ciphertext.encode("ascii")).decode("ascii")
