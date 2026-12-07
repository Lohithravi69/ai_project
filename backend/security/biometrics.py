from __future__ import annotations

import hashlib
import hmac
import json
import logging
import math
import secrets

from backend.security.crypto import decrypt_secret, encrypt_secret

logger = logging.getLogger(__name__)


def generate_biometric_salt() -> str:
    return secrets.token_hex(16)


def hash_biometric_template(template: str, salt: str) -> str:
    """Generate a domain-separated salted PBKDF2-HMAC-SHA256 hash of a biometric template."""
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        template.encode("utf-8"),
        salt.encode("utf-8"),
        100_000,
    )
    return derived.hex()


def encrypt_biometric_vector(template: str) -> str | None:
    """Encrypt numeric vector biometric templates for at-rest storage; return None for non-vectors."""
    stripped = template.strip()
    if not stripped.startswith("["):
        return None
    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, list) and parsed and all(isinstance(x, (int, float)) for x in parsed):
            return encrypt_secret(stripped)
    except Exception:
        return None
    return None


def compute_template_similarity(template_a: str, template_b: str) -> float:
    """Compute similarity between two biometric feature vectors using cosine similarity."""
    if hmac.compare_digest(template_a, template_b):
        return 1.0

    try:
        vec_a = json.loads(template_a) if template_a.strip().startswith("[") else None
        vec_b = json.loads(template_b) if template_b.strip().startswith("[") else None
        if isinstance(vec_a, list) and isinstance(vec_b, list) and len(vec_a) == len(vec_b) and len(vec_a) > 0:
            dot = sum(float(a) * float(b) for a, b in zip(vec_a, vec_b))
            norm_a = math.sqrt(sum(float(a) * float(a) for a in vec_a))
            norm_b = math.sqrt(sum(float(b) * float(b) for b in vec_b))
            if norm_a > 0 and norm_b > 0:
                sim = dot / (norm_a * norm_b)
                return max(0.0, min(1.0, (sim + 1.0) / 2.0 if sim < 0 else sim))
    except Exception:
        pass

    return 0.0


def verify_live_biometric(
    incoming_template: str,
    stored_hash: str,
    stored_salt: str,
    stored_template_encrypted: str | None = None,
    threshold: float = 0.85,
) -> tuple[bool, float]:
    """Verify incoming biometric against salted hash and encrypted vector reference."""
    incoming_hash = hash_biometric_template(incoming_template, stored_salt)
    if hmac.compare_digest(incoming_hash, stored_hash):
        return True, 1.0

    if stored_template_encrypted:
        try:
            ref = decrypt_secret(stored_template_encrypted)
        except Exception:
            return False, 0.0
        sim = compute_template_similarity(incoming_template, ref)
        if sim >= threshold:
            return True, sim
        return False, sim

    return False, 0.0
