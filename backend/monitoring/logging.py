import logging
import os
import sys

from loguru import logger

from backend.config import get_settings
from backend.security.redaction import redact_data, redact_secrets


class _RedactingFilter(logging.Filter):
    """Sanitize secrets from standard library log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = redact_data(record.args)
            elif isinstance(record.args, tuple):
                record.args = tuple(redact_secrets(a) if isinstance(a, str) else a for a in record.args)
        return True


def _loguru_patcher(record: dict) -> None:
    record["message"] = redact_secrets(record.get("message", ""))
    if record.get("extra"):
        record["extra"] = redact_data(record["extra"])


def configure_logging() -> None:
    """Configure application-wide logging with secret redaction once at startup."""
    settings = get_settings()
    os.makedirs("logs", exist_ok=True)
    logger.remove()
    logger.configure(patcher=_loguru_patcher)
    logger.add(
        sys.stdout,
        level="INFO" if settings.app_env == "local" else "WARNING",
        backtrace=True,
        diagnose=False,
        serialize=settings.app_env != "local",
        enqueue=True,
    )
    logger.add(
        "logs/backend.log",
        level="INFO",
        rotation="10 MB",
        retention="7 days",
        compression="zip",
        backtrace=True,
        diagnose=False,
        serialize=True,
        enqueue=True,
    )
    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(_RedactingFilter())
    logging.basicConfig(handlers=[handler], level=logging.INFO, force=True)
