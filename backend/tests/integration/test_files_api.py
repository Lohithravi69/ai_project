from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.database.base import Base
from backend.database.models import RepositoryRecord
from backend.main import app


@pytest.fixture
async def test_db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async_session = async_sessionmaker(bind=engine, expire_on_commit=False, class_=AsyncSession)

    async def get_session():
        async with async_session() as session:
            yield session

    import backend.database.session

    app.dependency_overrides[backend.database.session.get_session] = get_session
    yield async_session
    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.mark.asyncio
async def test_file_content_endpoint(tmp_path, client, test_db):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "main.py").write_bytes(b"def hello():\n    return 1\n")

    async with test_db() as session:
        repo = RepositoryRecord(
            id="repo-file-1",
            connection_id="conn-1",
            github_id=1,
            full_name="owner/repo",
            clone_url="",
            local_path=str(root),
        )
        session.add(repo)
        await session.commit()

    response = client.get("/api/repositories/repo-file-1/file/main.py")
    assert response.status_code == 200
    data = response.json()
    assert data["path"] == "main.py"
    assert data["language"] == "python"
    assert data["content"] == "def hello():\n    return 1\n"


@pytest.mark.asyncio
async def test_file_content_rejects_traversal(tmp_path, client, test_db):
    root = tmp_path / "repo"
    root.mkdir()
    (tmp_path / "secret.txt").write_bytes(b"SECRET")

    async with test_db() as session:
        repo = RepositoryRecord(
            id="repo-file-2",
            connection_id="conn-1",
            github_id=1,
            full_name="owner/repo",
            clone_url="",
            local_path=str(root),
        )
        session.add(repo)
        await session.commit()

    response = client.get("/api/repositories/repo-file-2/file/..%2Fsecret.txt")
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_apply_fix_writes_and_rescans(tmp_path, client, test_db):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "main.py").write_bytes(b"def hello():\n    return 1\n")

    async with test_db() as session:
        repo = RepositoryRecord(
            id="repo-file-3",
            connection_id="conn-1",
            github_id=1,
            full_name="owner/repo",
            clone_url="",
            local_path=str(root),
        )
        session.add(repo)
        await session.commit()

    with patch("backend.api.files.trigger_scan", new_callable=AsyncMock) as mock_scan:
        mock_scan.return_value = {"status": "completed"}
        response = client.post(
            "/api/repositories/repo-file-3/file/apply",
            json={"path": "main.py", "content": "def hello():\n    return 2\n"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["applied"] is True
        assert data["rescan_status"] == "completed"
        mock_scan.assert_awaited_once()

    assert (root / "main.py").read_text(encoding="utf-8") == "def hello():\n    return 2\n"


@pytest.mark.asyncio
async def test_fix_requires_ollama_config(tmp_path, client, test_db, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "main.py").write_bytes(b"def hello():\n    return 1\n")

    async with test_db() as session:
        repo = RepositoryRecord(
            id="repo-file-4",
            connection_id="conn-1",
            github_id=1,
            full_name="owner/repo",
            clone_url="",
            local_path=str(root),
        )
        session.add(repo)
        await session.commit()

    monkeypatch.setattr("backend.api.files.get_settings", lambda: type("S", (), {"ollama_base_url": ""})())
    response = client.post(
        "/api/repositories/repo-file-4/file/fix",
        json={"path": "main.py", "instruction": "fix it"},
    )
    assert response.status_code == 400
    assert "OLLAMA_BASE_URL" in response.json()["detail"]
