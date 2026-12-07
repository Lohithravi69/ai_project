from __future__ import annotations

import asyncio

import sqlalchemy as sa
from alembic import command
from alembic.config import Config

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
                assert {
                    "users",
                    "user_passkeys",
                    "user_biometrics",
                    "github_connections",
                    "api_keys",
                    "refresh_tokens",
                    "revoked_tokens",
                } <= tables
                gh_cols = {c["name"] for c in inspector.get_columns("github_connections")}
                assert {"token_encrypted", "owner_id"} <= gh_cols
                user_cols = {c["name"] for c in inspector.get_columns("users")}
                assert {
                    "id",
                    "username",
                    "password_hash",
                    "role",
                    "is_active",
                    "api_key_hash",
                    "master_passkey_hash",
                    "token_version",
                } <= user_cols
                approval_cols = {c["name"] for c in inspector.get_columns("approval_requests")}
                assert {"repository_id", "base_commit_sha", "diff_hash", "approved_by_user_id"} <= approval_cols
                return sync_conn.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()

            return await conn.run_sync(_inspect)

    version = _run(_check())
    _run(engine.dispose())
    get_settings.cache_clear()
    return version


def test_migrations_upgrade_head(tmp_path, monkeypatch):
    url = _apply(tmp_path, monkeypatch)
    assert _verify(url) == "0005_security_and_schema_hardening"


def test_migrations_idempotent(tmp_path, monkeypatch):
    url = _apply(tmp_path, monkeypatch)
    _apply(tmp_path, monkeypatch)
    assert _verify(url) == "0005_security_and_schema_hardening"


def test_migrations_downgrade_and_upgrade_preserves_data(tmp_path, monkeypatch):
    db_path = tmp_path / "roundtrip.db"
    url = f"sqlite+aiosqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()

    from backend.database.migrate import _config, run_migrations

    cfg: Config = _config()
    command.upgrade(cfg, "0004_user_biometrics")

    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(url)

    async def _seed():
        async with engine.begin() as conn:
            await conn.exec_driver_sql(
                "INSERT INTO users (id, username, password_hash, role, is_active, created_at) "
                "VALUES ('u-mig-1', 'mig_owner', 'hash', 'admin', 1, '2026-01-01 00:00:00')"
            )

    _run(_seed())
    command.upgrade(cfg, "head")
    assert _verify(url) == "0005_security_and_schema_hardening"

    async def _check_user():
        async with engine.connect() as conn:
            row = (await conn.exec_driver_sql("SELECT username, role FROM users WHERE id='u-mig-1'")).first()
            assert row == ("mig_owner", "admin")

    _run(_check_user())
    command.downgrade(cfg, "0004_user_biometrics")
    command.upgrade(cfg, "head")
    assert _verify(url) == "0005_security_and_schema_hardening"
    _run(_check_user())
    _run(engine.dispose())
    get_settings.cache_clear()
