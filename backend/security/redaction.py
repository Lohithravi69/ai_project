from __future__ import annotations

import re
from typing import Any

_SECRET_TEXT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{12,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{16,}\b"), "[REDACTED_GITHUB_PAT]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"), "[REDACTED_GEMINI_KEY]"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bgsk_[A-Za-z0-9_]{16,}\b"), "[REDACTED_GROQ_KEY]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._-]{16,}"), r"\1[REDACTED_TOKEN]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED_JWT]"),
    (re.compile(r"(?i)(https?://)[^/\s:@]+:[^/\s@]+@"), r"\1[REDACTED_CREDS]@"),
    (re.compile(r"(?i)((?:password|passwd|secret|token|api_key|apikey|private_key|authorization)\s*[:=]\s*['\"]?)([^'\"\s,}]{4,})"), r"\1[REDACTED]"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"), "[REDACTED_PRIVATE_KEY]"),
)

_SENSITIVE_KEY_SUBSTRINGS = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "private_key",
    "passkey",
    "ref_template",
    "credential",
)


def redact_secrets(text: str) -> str:
    """Mask secret tokens, credentials, and private keys in free-form text."""
    if not text:
        return text
    masked = text
    for pattern, replacement in _SECRET_TEXT_PATTERNS:
        masked = pattern.sub(replacement, masked)
    return masked


def redact_data(value: Any, *, key_hint: str = "") -> Any:
    """Recursively redact secret keys and token patterns in dicts/lists/strings."""
    lowered_hint = key_hint.lower()
    if lowered_hint and any(sub in lowered_hint for sub in _SENSITIVE_KEY_SUBSTRINGS):
        if value is None or value == "":
            return value
        return "[REDACTED]"

    if isinstance(value, str):
        return redact_secrets(value)
    if isinstance(value, dict):
        return {str(k): redact_data(v, key_hint=str(k)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_data(item, key_hint=key_hint) for item in value]
    if isinstance(value, tuple):
        return [redact_data(item, key_hint=key_hint) for item in value]
    return value
