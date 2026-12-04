from __future__ import annotations

import pytest

from backend.security.crypto import decrypt_secret, encrypt_secret


@pytest.mark.parametrize("secret", ["ghp_valid_token", "", "x" * 500])
def test_roundtrip(secret):
    cipher = encrypt_secret(secret)
    assert cipher != secret
    assert decrypt_secret(cipher) == secret


def test_ciphertexts_differ_per_call():
    assert encrypt_secret("same") != encrypt_secret("same")


def test_decrypt_garbage_raises():
    with pytest.raises(Exception):
        decrypt_secret("not-a-fernet-token")
