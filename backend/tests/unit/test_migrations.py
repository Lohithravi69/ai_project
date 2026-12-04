from __future__ import annotations

import asyncio

import sqlalchemy as sa

from backend.config import get_settings


def _run(coro):
    return asyncio.run(coro)


def _apply(tmp_path, monkeypatch):
    db_path = tmp_path / "migrate.db"
    url = f"sqlite+aiosqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()

    from backend.database.migrate import run_migrations

    run_migrations()
    return url


def _verify(url) -> str:
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(url)

    async def _check():
        async with engine.connect() as conn:
            def _inspect(sync_conn):
                inspector = sa.inspect(sync_conn)
                tables = set(inspector.get_table_names())
                assert "users" in tables
                assert "github_connections" in tables
                gh_cols = {c["name"] for c in inspector.get_columns("github_connections")}
                assert "token_encrypted" in gh_cols
                user_cols = {c["name"] for c in inspector.get_columns("users")}
                assert {"id", "username", "password_hash", "role", "is_active", "api_key_hash"} <= user_cols
                return sync_conn.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()

            return await conn.run_sync(_inspect)

    version = _run(_check())
    _run(engine.dispose())
    get_settings.cache_clear()
    return version


def test_migrations_upgrade_head(tmp_path, monkeypatch):
    url = _apply(tmp_path, monkeypatch)
    assert _verify(url) == "0002_users_and_encryption"


def test_migrations_idempotent(tmp_path, monkeypatch):
    url = _apply(tmp_path, monkeypatch)
    _apply(tmp_path, monkeypatch)
    assert _verify(url) == "0002_users_and_encryption"
