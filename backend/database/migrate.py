from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config

_BACKEND_DIR = Path(__file__).resolve().parent.parent
_REPO_ROOT = _BACKEND_DIR.parent
_MIGRATIONS_DIR = _BACKEND_DIR / "database" / "migrations"


def _config() -> Config:
    ini_path = _REPO_ROOT / "alembic.ini"
    cfg = Config(str(ini_path) if ini_path.exists() else str(_MIGRATIONS_DIR))
    cfg.set_main_option("script_location", str(_MIGRATIONS_DIR))
    return cfg


def run_migrations() -> None:
    """Apply pending Alembic migrations to the target database.

    Safe to call from a worker thread; Alembic's async env runs its own
    event loop.
    """
    command.upgrade(_config(), "head")
