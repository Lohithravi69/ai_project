from __future__ import annotations

import hashlib
import hmac
import json
import logging
import math
import secrets
from typing import Any

logger = logging.getLogger(__name__)


def generate_biometric_salt() -> str:
    return secrets.token_hex(16)


def hash_biometric_template(template: str, salt: str) -> str:
    """Generate salted cryptographic hash of a biometric feature template."""
    h = hashlib.sha256()
    h.update(salt.encode("utf-8"))
    h.update(template.encode("utf-8"))
    return h.hexdigest()


def compute_template_similarity(template_a: str, template_b: str) -> float:
    """
    Compute similarity between two biometric feature descriptors.
    Supports either:
    1) Numeric array vectors (e.g., [0.12, 0.45, -0.22, ...]) -> Cosine similarity
    2) Hex/Base64 string hashes/signatures -> Hamming distance ratio
    """
    # 1. Exact match (fast path)
    if template_a == template_b:
        return 1.0

    # 2. Try JSON numeric vector comparison (e.g., face landmarks or embeddings)
    try:
        vec_a = json.loads(template_a) if template_a.startswith("[") else None
        vec_b = json.loads(template_b) if template_b.startswith("[") else None
        if isinstance(vec_a, list) and isinstance(vec_b, list) and len(vec_a) == len(vec_b) and len(vec_a) > 0:
            # Cosine similarity
            dot = sum(a * b for a, b in zip(vec_a, vec_b))
            norm_a = math.sqrt(sum(a * a for a in vec_a))
            norm_b = math.sqrt(sum(b * b for b in vec_b))
            if norm_a > 0 and norm_b > 0:
                sim = dot / (norm_a * norm_b)
                # Bound between 0.0 and 1.0
                return max(0.0, min(1.0, (sim + 1.0) / 2.0 if sim < 0 else sim))
    except Exception:
        pass

    # 3. String token / hash distance (Levenshtein or character matching)
    if len(template_a) > 0 and len(template_b) > 0:
        min_len = min(len(template_a), len(template_b))
        max_len = max(len(template_a), len(template_b))
        matches = sum(1 for i in range(min_len) if template_a[i] == template_b[i])
        return matches / max_len

    return 0.0


def verify_live_biometric(
    incoming_template: str,
    stored_hash: str,
    stored_salt: str,
    stored_template_ref: str | None = None,
    threshold: float = 0.85,
) -> tuple[bool, float]:
    """
    Verify incoming live biometric against stored template hash and reference.
    Returns (is_valid, match_score).
    """
    # Check exact hash match first
    incoming_hash = hash_biometric_template(incoming_template, stored_salt)
    if hmac.compare_digest(incoming_hash, stored_hash):
        return True, 1.0

    # If reference template is stored in encrypted/raw metadata, compute fuzzy similarity
    if stored_template_ref:
        sim = compute_template_similarity(incoming_template, stored_template_ref)
        if sim >= threshold:
            return True, sim
        return False, sim

    return False, 0.0
