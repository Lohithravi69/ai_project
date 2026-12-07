from __future__ import annotations

import asyncio

from backend.api.files import _extract_code
from backend.config import get_settings
from backend.database.models import RepositoryRecord
from backend.services.deployment_service import (
    _free_port,
    _python_web_app,
    deploy_repository,
    detect_project_type,
    run_pre_deploy_checks,
    stop_preview,
    verify_preview,
)
from backend.services.file_workspace import resolve_repository_root


def _repo(tmp_path, name: str) -> RepositoryRecord:
    root = tmp_path / name
    root.mkdir()
    return RepositoryRecord(
        id=f"repo-{name}",
        connection_id="conn-1",
        github_id=1,
        full_name=f"owner/{name}",
        clone_url="",
        local_path=str(root),
        scan_status="pending",
    )


def test_extract_code_strips_fences():
    assert _extract_code("```python\nprint(1)\n```") == "print(1)"
    assert _extract_code("plain text") == "plain text"


def test_detect_project_type(tmp_path):
    node = _repo(tmp_path, "node")
    (resolve_repository_root(node) / "package.json").write_text("{}", encoding="utf-8")
    assert detect_project_type(resolve_repository_root(node)) == "node"

    py = _repo(tmp_path, "py")
    (resolve_repository_root(py) / "requirements.txt").write_text("fastapi\n", encoding="utf-8")
    assert detect_project_type(resolve_repository_root(py)) == "python"

    static = _repo(tmp_path, "static")
    (resolve_repository_root(static) / "index.html").write_text("<h1>hi</h1>", encoding="utf-8")
    assert detect_project_type(resolve_repository_root(static)) == "static"

    unknown = _repo(tmp_path, "unknown")
    assert detect_project_type(resolve_repository_root(unknown)) == "unknown"


def test_python_web_app_detection(tmp_path):
    py = _repo(tmp_path, "fastapi")
    root = resolve_repository_root(py)
    (root / "requirements.txt").write_text("fastapi\n", encoding="utf-8")
    (root / "main.py").write_text("from fastapi import FastAPI\napp = FastAPI()\n", encoding="utf-8")
    assert _python_web_app(root) == ("main", "app")


def test_pre_deploy_checks_node(tmp_path):
    node = _repo(tmp_path, "node")
    root = resolve_repository_root(node)
    (root / "package.json").write_text("{\"scripts\": {}}", encoding="utf-8")
    checks = run_pre_deploy_checks(root, "node")
    failed = [c for c in checks if c.status != "ok"]
    assert any(c.name == "npm_script" and c.fix_file == "package.json" for c in failed)


def test_pre_deploy_checks_static_ok(tmp_path):
    static = _repo(tmp_path, "static")
    root = resolve_repository_root(static)
    (root / "index.html").write_text("<h1>hi</h1>", encoding="utf-8")
    checks = run_pre_deploy_checks(root, "static")
    assert all(c.status == "ok" for c in checks)


def test_free_port_returns_bindable_port():
    port = _free_port(29000)
    assert 29000 <= port < 29500


def test_deploy_and_stop_static_preview(tmp_path, monkeypatch):
    monkeypatch.setenv("REPOSITORIES_ROOT", str(tmp_path))
    get_settings.cache_clear()
    try:
        static = _repo(tmp_path, "static")
        root = resolve_repository_root(static)
        (root / "index.html").write_text("<h1>hello preview</h1>", encoding="utf-8")

        async def run():
            port = _free_port(29100)
            state = await deploy_repository(static, port=port)
            return state

        state = asyncio.run(run())
        assert state.status == "running", state.message
        assert state.url
        ok, detail = asyncio.run(verify_preview(state.url))
        assert ok, detail

        stop_preview(state)
        assert state.status == "stopped"
        assert state.pid is None
    finally:
        monkeypatch.delenv("REPOSITORIES_ROOT", raising=False)
        get_settings.cache_clear()


def test_deploy_with_relative_local_path(tmp_path, monkeypatch):
    """Regression: DB stores local_path relative; deployment must resolve it to absolute."""
    monkeypatch.setenv("REPOSITORIES_ROOT", str(tmp_path))
    get_settings.cache_clear()
    monkeypatch.chdir(tmp_path)
    try:
        root = tmp_path / "relrepo"
        root.mkdir()
        (root / "index.html").write_bytes(b"<h1>relative preview</h1>")
        rel = RepositoryRecord(
            id="repo-rel",
            connection_id="conn-1",
            github_id=1,
            full_name="owner/rel",
            clone_url="",
            local_path="relrepo",
            scan_status="pending",
        )

        async def run():
            port = _free_port(29200)
            state = await deploy_repository(rel, port=port)
            return state

        state = asyncio.run(run())
        assert state.status == "running", state.message
        assert state.url
        ok, detail = asyncio.run(verify_preview(state.url))
        assert ok, detail
        stop_preview(state)
    finally:
        monkeypatch.delenv("REPOSITORIES_ROOT", raising=False)
        get_settings.cache_clear()


def test_deploy_rejects_path_outside_workspace_root(tmp_path):
    outside = _repo(tmp_path, "outside")
    (resolve_repository_root(outside) / "index.html").write_text("<h1>blocked</h1>", encoding="utf-8")
    state = asyncio.run(deploy_repository(outside, port=_free_port(29300)))
    assert state.status == "error"
    assert "outside configured workspace root" in state.message
