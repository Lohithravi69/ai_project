from __future__ import annotations

import pytest

from backend.database.models import RepositoryRecord
from backend.services.file_workspace import FileWorkspaceError, apply_repo_file, read_repo_file, resolve_repo_file


def _make_repo(tmp_path, files: dict[str, str], outside: dict[str, str] | None = None) -> RepositoryRecord:
    root = tmp_path / "repo"
    root.mkdir()
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))
    if outside:
        for rel, content in outside.items():
            path = tmp_path / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode("utf-8"))
    return RepositoryRecord(
        id="repo-1",
        connection_id="conn-1",
        github_id=1,
        full_name="owner/repo",
        clone_url="",
        local_path=str(root),
        scan_status="pending",
    )


def test_read_repo_file(tmp_path):
    repo = _make_repo(tmp_path, {"main.py": "def hello():\n    return 42\n"})
    result = read_repo_file(repo, "main.py")
    assert result["content"] == "def hello():\n    return 42\n"
    assert result["language"] == "python"
    assert result["path"] == "main.py"


def test_read_repo_file_accepts_absolute_path(tmp_path):
    repo = _make_repo(tmp_path, {"src/app.py": "app = 'x'\n"})
    absolute = str(tmp_path / "repo" / "src" / "app.py")
    result = read_repo_file(repo, absolute)
    assert result["path"] == "src/app.py"


def test_read_repo_file_rejects_traversal(tmp_path):
    repo = _make_repo(tmp_path, {"main.py": "x"}, outside={"secret.txt": "TOP-SECRET"})
    with pytest.raises(FileWorkspaceError):
        resolve_repo_file(repo, "../secret.txt")
    with pytest.raises(FileWorkspaceError):
        resolve_repo_file(repo, "nope/../../secret.txt")
    with pytest.raises(FileWorkspaceError):
        resolve_repo_file(repo, str(tmp_path / "secret.txt"))


def test_read_missing_file_raises(tmp_path):
    repo = _make_repo(tmp_path, {"main.py": "x"})
    with pytest.raises(FileWorkspaceError):
        read_repo_file(repo, "missing.py")


def test_apply_repo_file_writes_content(tmp_path):
    repo = _make_repo(tmp_path, {"main.py": "old content\n"})
    result = apply_repo_file(repo, "main.py", "new content")
    assert result["path"] == "main.py"
    assert (tmp_path / "repo" / "main.py").read_text(encoding="utf-8") == "new content"


def test_apply_repo_file_rejects_traversal(tmp_path):
    repo = _make_repo(tmp_path, {"main.py": "x"}, outside={"secret.txt": "TOP-SECRET"})
    with pytest.raises(FileWorkspaceError):
        apply_repo_file(repo, "../secret.txt", "overwrite")
    assert (tmp_path / "secret.txt").read_text(encoding="utf-8") == "TOP-SECRET"
