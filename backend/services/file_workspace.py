from __future__ import annotations

from pathlib import Path
from typing import Any

from backend.config import get_settings
from backend.database.models import RepositoryRecord
from backend.utils.files import safe_read_text


class FileWorkspaceError(Exception):
    """Raised when a file operation is rejected (missing, too large, or outside the repo)."""


def resolve_repository_root(repository: RepositoryRecord) -> Path:
    settings = get_settings()
    if repository.local_path:
        return Path(repository.local_path).resolve()
    return Path(settings.repositories_root).resolve() / repository.full_name.replace("/", "__")


def resolve_repo_file(repository: RepositoryRecord, path: str) -> Path:
    """Resolve a relative file path inside a repository, guarding against traversal.

    The repository DB stores absolute paths (root + relative), so both forms are
    accepted and normalized to a relative path under the repository root.
    """
    root = resolve_repository_root(repository)
    raw = Path(path)
    if raw.is_absolute():
        try:
            raw = raw.relative_to(root)
        except ValueError:
            pass
    resolved = (root / raw).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise FileWorkspaceError("File path escapes the repository root") from exc
    if not resolved.is_file():
        raise FileWorkspaceError(f"File not found: {path}")
    return resolved


def _relative(repo_root: Path, resolved: Path) -> str:
    return resolved.relative_to(repo_root).as_posix()


def read_repo_file(repository: RepositoryRecord, path: str) -> dict[str, Any]:
    resolved = resolve_repo_file(repository, path)
    settings = get_settings()
    content = safe_read_text(resolved, settings.max_file_size_bytes)
    if content == "" and resolved.stat().st_size > 0:
        raise FileWorkspaceError(f"File exceeds the {settings.max_file_size_bytes}-byte read limit")
    return {
        "path": _relative(resolve_repository_root(repository), resolved),
        "language": _language_for(resolved),
        "content": content,
        "size": resolved.stat().st_size,
    }


def apply_repo_file(repository: RepositoryRecord, path: str, content: str) -> dict[str, Any]:
    resolved = resolve_repo_file(repository, path)
    resolved.write_text(content, encoding="utf-8")
    return {
        "path": _relative(resolve_repository_root(repository), resolved),
        "size": resolved.stat().st_size,
    }


def _language_for(file_path: Path) -> str:
    from backend.utils.files import detect_language

    return detect_language(file_path)
