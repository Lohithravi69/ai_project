from __future__ import annotations

import os
import re
import shlex
from pathlib import Path
from typing import Any

from backend.config import get_settings

MAX_EXECUTION_TIMEOUT = 600
MAX_FILE_SIZE_BYTES = 10_000_000
MAX_CHANGED_FILES = 100
MAX_EXECUTION_DEPTH = 5

_SAFE_ENV_KEYS = (
    "PATH",
    "PATHEXT",
    "SYSTEMROOT",
    "COMSPEC",
    "WINDIR",
    "TEMP",
    "TMP",
    "HOME",
    "USERPROFILE",
    "LANG",
    "LC_ALL",
    "PYTHONIOENCODING",
    "PYTHONUTF8",
    "VIRTUAL_ENV",
    "TERM",
)

_FORBIDDEN_SQL_KEYWORDS = re.compile(
    r"\b(?:insert|update|delete|drop|alter|truncate|create|grant|revoke|copy|call|do|execute|set|vacuum|merge|replace|attach|detach|pragma)\b",
    re.IGNORECASE,
)
_FORBIDDEN_SQL_FUNCTIONS = re.compile(
    r"\b(?:pg_read_file|pg_read_binary_file|pg_ls_dir|pg_stat_file|pg_sleep|lo_import|lo_export|dblink)\b",
    re.IGNORECASE,
)
_FORBIDDEN_SQL_TABLES = re.compile(
    r"\b(?:users|user_passkeys|user_biometrics|api_keys|refresh_tokens|revoked_tokens|github_connections)\b",
    re.IGNORECASE,
)

_SHELL_META_RE = re.compile(r"[;|&`><\r\n]|\$\(")
_SAFE_BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,127}$")
_SAFE_CONTAINER_RE = re.compile(r"^ai-dev-os-[a-zA-Z0-9][a-zA-Z0-9_.-]{0,110}$")

_BLOCKED_GIT_SUBCOMMANDS = {"push", "config", "remote", "clone", "submodule", "daemon", "upload-pack"}
_BLOCKED_GIT_FLAGS = {"-c", "--config-env", "--upload-pack", "--exec-path", "--git-dir", "--work-tree"}
_ALLOWED_EXECUTABLES = {"git", "pytest", "ruff", "mypy", "black", "python", "python3", "npm", "ls", "dir"}


def build_safe_subprocess_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Return a minimal environment dictionary excluding all backend secrets."""
    env = {k: os.environ[k] for k in _SAFE_ENV_KEYS if k in os.environ}
    env.setdefault("PYTHONIOENCODING", "utf-8")
    if extra:
        for k, v in extra.items():
            env[k] = str(v)
    return env


def resolve_safe_path(root: Path | str, user_path: str | None, *, allow_root: bool = False) -> Path:
    """Resolve *user_path* strictly inside *root*, rejecting traversal, absolute paths, and symlink escapes."""
    root_path = Path(root)
    root_resolved = root_path.resolve()

    if user_path is None or user_path == "":
        if allow_root:
            return root_resolved
        raise PermissionError("Path must not be empty")

    if "\x00" in user_path:
        raise PermissionError("Path contains null byte")

    candidate_rel = Path(user_path)
    if candidate_rel.is_absolute() or (len(user_path) >= 2 and user_path[1] == ":"):
        raise PermissionError(f"Absolute path is not allowed: {user_path}")

    if any(part == ".." for part in candidate_rel.parts):
        raise PermissionError(f"Path traversal ('..') is not allowed: {user_path}")

    # Inspect every existing intermediate component for symlink escapes
    cur = root_resolved
    for part in candidate_rel.parts:
        if part in ("", "."):
            continue
        cur = cur / part
        if cur.is_symlink():
            target_resolved = cur.resolve()
            if not target_resolved.is_relative_to(root_resolved):
                raise PermissionError(f"Symlink escape rejected: {user_path}")

    resolved = (root_resolved / candidate_rel).resolve()
    if not resolved.is_relative_to(root_resolved):
        raise PermissionError(f"Path escapes repository root: {user_path}")
    return resolved


def validate_branch_name(branch_name: str) -> str:
    cleaned = (branch_name or "").strip()
    if not cleaned or ".." in cleaned or cleaned.startswith("/") or cleaned.endswith("/") or "//" in cleaned:
        raise PermissionError(f"Invalid branch name: {branch_name}")
    if not _SAFE_BRANCH_RE.match(cleaned):
        raise PermissionError(f"Unsafe branch name: {branch_name}")
    return cleaned


def validate_container_name(container_name: str) -> str:
    cleaned = (container_name or "").strip()
    if not _SAFE_CONTAINER_RE.match(cleaned):
        raise PermissionError(f"Container '{container_name}' is not an authorized ai-dev-os container")
    return cleaned


def parse_and_validate_command(command: str, allow_list: list[str] | None = None) -> list[str]:
    """Parse a shell-free command into argv and enforce executable/flag allowlists."""
    raw = (command or "").strip()
    if not raw:
        raise ValueError("Command cannot be empty")
    if _SHELL_META_RE.search(raw):
        raise ValueError("Shell metacharacters are forbidden")

    argv = shlex.split(raw, posix=os.name != "nt")
    if not argv:
        raise ValueError("Command cannot be empty")

    exe = Path(argv[0]).name.lower()
    if exe.endswith(".exe") or exe.endswith(".cmd"):
        exe = exe.rsplit(".", 1)[0]

    allowed_exes = _ALLOWED_EXECUTABLES
    if allow_list is not None:
        allowed_exes = {item.strip().split()[0].lower() for item in allow_list if item.strip()}

    if exe not in allowed_exes:
        raise ValueError(f"Executable '{exe}' is not in the allowed list")

    if exe == "git":
        if len(argv) < 2:
            raise ValueError("git subcommand required")
        for arg in argv[1:]:
            if arg in _BLOCKED_GIT_FLAGS or arg.startswith("--config-env="):
                raise ValueError(f"Blocked git flag: {arg}")
        sub = argv[1].lower()
        if sub in _BLOCKED_GIT_SUBCOMMANDS:
            raise ValueError(f"Blocked git subcommand: {sub}")

    if exe in ("python", "python3"):
        if len(argv) < 3 or argv[1] != "-m" or argv[2] not in ("pytest", "ruff", "mypy"):
            raise ValueError("python is only allowed as 'python -m <pytest|ruff|mypy>'")

    if exe == "pytest":
        for arg in argv[1:]:
            if arg in ("-o", "--override-ini", "-p", "-c") or arg.startswith(("-o=", "--override-ini=")):
                raise ValueError(f"Blocked pytest flag: {arg}")

    if exe in ("ruff", "mypy", "black"):
        for arg in argv[1:]:
            if arg == "--config" or arg.startswith("--config="):
                raise ValueError(f"Blocked {exe} flag: {arg}")

    return argv


class PermissionValidator:
    def __init__(self) -> None:
        self.settings = get_settings()

    def validate_tool_permission(self, tool_name: str, permission_level: str, user_role: str = "developer") -> None:
        if user_role == "readonly" and permission_level != "read":
            raise PermissionError(f"Read-only user cannot invoke {tool_name}")
        if permission_level == "admin" and user_role != "admin":
            raise PermissionError(f"Tool {tool_name} requires admin privileges")
        if tool_name in ("RunShellRestricted", "RestartContainer", "QueryPostgres") and user_role != "admin":
            raise PermissionError(f"Privileged tool {tool_name} requires admin privileges")

    def validate_file_size(self, size_bytes: int) -> None:
        if size_bytes > MAX_FILE_SIZE_BYTES:
            raise ValueError(f"File size {size_bytes} exceeds maximum {MAX_FILE_SIZE_BYTES}")

    def validate_changed_files(self, count: int) -> None:
        if count > MAX_CHANGED_FILES:
            raise ValueError(f"Changed file count {count} exceeds maximum {MAX_CHANGED_FILES}")

    def validate_timeout(self, timeout_seconds: int) -> None:
        if timeout_seconds > MAX_EXECUTION_TIMEOUT:
            raise ValueError(f"Timeout {timeout_seconds}s exceeds maximum {MAX_EXECUTION_TIMEOUT}s")

    def validate_execution_depth(self, current_depth: int) -> None:
        if current_depth >= MAX_EXECUTION_DEPTH:
            raise ValueError(f"Execution depth {current_depth} exceeds maximum {MAX_EXECUTION_DEPTH}")

    def validate_workspace_path(self, workspace_path: str, repositories_root: str) -> None:
        real_workspace = Path(workspace_path).resolve()
        real_repos_root = Path(repositories_root).resolve()
        if not real_workspace.is_relative_to(real_repos_root):
            raise PermissionError(f"Workspace path {workspace_path} is outside allowed root {repositories_root}")

    def validate_sql_read_only(self, sql: str) -> None:
        stripped = (sql or "").strip()
        if not stripped:
            raise ValueError("SQL query cannot be empty")
        if ";" in stripped.rstrip(";"):
            raise ValueError("Stacked SQL statements are not allowed")
        if "--" in stripped or "/*" in stripped:
            raise ValueError("SQL comments are not allowed in read-only queries")
        if not re.match(r"^(select|with)\b", stripped, flags=re.IGNORECASE):
            raise ValueError("Only read-only SELECT/WITH statements are allowed")
        if _FORBIDDEN_SQL_KEYWORDS.search(stripped):
            raise ValueError("Mutating or administrative SQL keywords are forbidden")
        if _FORBIDDEN_SQL_FUNCTIONS.search(stripped):
            raise ValueError("Restricted database function in SQL query")
        if _FORBIDDEN_SQL_TABLES.search(stripped):
            raise ValueError("Access to sensitive authentication/credential tables is forbidden")

    def validate_allowed_command(self, command: str, allow_list: list[str]) -> None:
        parse_and_validate_command(command, allow_list=allow_list)

    def validate_request(self, checks: dict[str, Any]) -> list[str]:
        errors: list[str] = []
        for key, (validator, value) in checks.items():
            try:
                validator(value)
            except (ValueError, PermissionError) as exc:
                errors.append(f"{key}: {exc}")
        return errors
