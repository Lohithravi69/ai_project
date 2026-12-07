from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from click.testing import CliRunner
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.database.base import Base
from backend.database.models import ActionPlanRecord, ExecutionCheckpoint, GitHubConnection, RepositoryRecord
from backend.execution.diff_engine import DiffEngine
from backend.main import app
from backend.services.chat_service import ChatService
from backend.services.phase3_service import Phase3Service
from backend.services.universal_llm import UniversalLLMClient
from backend.tool_registry.tools import ReadFileTool, RollbackCommitInput
from backend.utils.files import safe_read_text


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


def test_safe_read_text_default_max_bytes_and_diff_engine(tmp_path: Path):
    f1 = tmp_path / "a.py"
    f2 = tmp_path / "b.py"
    f1.write_bytes(b"x = 1\n")
    f2.write_bytes(b"x = 2\n")

    assert safe_read_text(f1) == "x = 1\n"
    diff = DiffEngine().compare_files(f1, f2)
    assert diff["file_summary"]["added_lines"] == 1
    assert diff["file_summary"]["deleted_lines"] == 1


@pytest.mark.asyncio
async def test_read_file_tool_no_typeerror(tmp_path: Path, monkeypatch):
    repo_dir = tmp_path / "repo-rft"
    repo_dir.mkdir()
    (repo_dir / "hello.py").write_bytes(b"print('hi')\n")

    from backend.config import get_settings

    monkeypatch.setattr(get_settings(), "repositories_root", str(tmp_path))
    tool = ReadFileTool()
    res = await tool.execute({"repository_id": "repo-rft", "path": "hello.py"})
    assert res.success is True
    assert res.result["content"] == "print('hi')\n"


@pytest.mark.asyncio
async def test_universal_llm_disallows_fallback_when_requested(monkeypatch):
    client = UniversalLLMClient()
    monkeypatch.setattr(client.settings, "gemini_api_key", "")
    monkeypatch.setattr(client.settings, "openai_api_key", "")
    monkeypatch.setattr(client.settings, "groq_api_key", "")
    monkeypatch.setattr(client.settings, "ollama_base_url", "")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    with patch.object(client, "_call_ollama", new=AsyncMock(return_value=None)):
        with pytest.raises(RuntimeError, match="No configured LLM provider"):
            await client.chat(
                [{"role": "user", "content": "fix bug"}],
                allow_fallback=False,
            )


@pytest.mark.asyncio
async def test_file_fix_rejects_unreachable_llm_without_simulated_fallback(tmp_path: Path, client, test_db, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "main.py").write_bytes(b"def hello():\n    return 1\n")

    async with test_db() as session:
        session.add(
            RepositoryRecord(
                id="repo-fix-reg",
                connection_id="conn-1",
                github_id=1,
                full_name="owner/repo",
                clone_url="",
                local_path=str(root),
            )
        )
        await session.commit()

    fake_settings = type(
        "S",
        (),
        {
            "ollama_base_url": "http://127.0.0.1:19999",
            "gemini_api_key": "",
            "openai_api_key": "",
            "groq_api_key": "",
        },
    )()
    monkeypatch.setattr("backend.api.files.get_settings", lambda: fake_settings)
    with patch("backend.services.universal_llm.UniversalLLMClient._call_ollama", new=AsyncMock(return_value=None)):
        response = client.post(
            "/api/repositories/repo-fix-reg/file/fix",
            json={"path": "main.py", "instruction": "refactor"},
        )
    assert response.status_code == 400
    assert "AI fix failed" in response.json()["detail"]


@pytest.mark.asyncio
async def test_sync_repository_accepts_object_payload(client, test_db):
    async with test_db() as session:
        conn = GitHubConnection(
            id="conn-sync-obj",
            account_name="acct",
            token_masked="ghp_...1234",
            user_login="tester",
        )
        repo = RepositoryRecord(
            id="repo-sync-obj",
            connection_id="conn-sync-obj",
            github_id=42,
            full_name="tester/demo",
            clone_url="https://github.com/tester/demo.git",
            local_path="/tmp/tester__demo",
        )
        session.add_all([conn, repo])
        await session.commit()

    with (
        patch("backend.services.repository_service.GitHubClient") as mock_gh_cls,
        patch("backend.services.scanner_service.ScannerService.scan_repository", new_callable=AsyncMock),
    ):
        mock_gh = MagicMock()
        mock_gh.clone_or_pull.return_value = "/tmp/tester__demo"
        mock_gh_cls.return_value = mock_gh
        response = client.post(
            "/api/repositories/repo-sync-obj/sync",
            json={"token": "ghp_test_token"},
        )
    assert response.status_code == 200
    assert response.json()["scan_status"] == "synced"


@pytest.mark.asyncio
async def test_chat_service_passes_settings_to_memory_service(test_db):
    async with test_db() as session:
        service = ChatService(session)
        assert hasattr(service.retriever.memory.settings, "redis_url")


@pytest.mark.asyncio
async def test_phase3_rollback_dry_run_no_nameerror(tmp_path: Path, test_db):
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    async with test_db() as session:
        repo = RepositoryRecord(
            id="repo-p3-rb",
            connection_id="conn-1",
            github_id=9,
            full_name="owner/p3",
            clone_url="",
            local_path=str(repo_dir),
        )
        plan = ActionPlanRecord(id="plan-p3-rb", objective="test", approval_status="approved")
        cp = ExecutionCheckpoint(
            id="cp-p3-rb",
            plan_id="plan-p3-rb",
            repository_id="repo-p3-rb",
            branch_name="main",
            git_sha="deadbeef",
        )
        session.add_all([repo, plan, cp])
        await session.commit()

        service = Phase3Service(session)
        resp = await service.rollback_checkpoint(
            RollbackCommitInput(repository_id="repo-p3-rb", checkpoint_id="cp-p3-rb", dry_run=True)
        )
        assert resp.success is True
        assert resp.dry_run is True


def test_cli_json_execute_and_evolve_no_nameerror():
    cli_root = str(Path(__file__).resolve().parents[3] / "cli")
    if cli_root not in sys.path:
        sys.path.insert(0, cli_root)

    from aidev import cli as aidev_cli

    runner = CliRunner()
    help_res = runner.invoke(aidev_cli.main, ["--help"])
    assert help_res.exit_code == 0

    with (
        patch.object(aidev_cli, "_require_backend", return_value=True),
        patch.object(aidev_cli.client, "run_agents", return_value={"execution_id": "exec-12345678", "status": "completed", "agent_trace": []}),
        patch.object(aidev_cli.client, "full_analysis", return_value={"debt_summary": {}, "arch_report": {}, "sec_summary": {}, "perf_summary": {}}),
    ):
        exec_res = runner.invoke(aidev_cli.main, ["--json", "execute", "test task"])
        assert exec_res.exit_code == 0
        assert "exec-123" in exec_res.output

        evolve_res = runner.invoke(aidev_cli.main, ["--json", "evolve"])
        assert evolve_res.exit_code == 0
        assert "Evolution Analysis" in evolve_res.output
