from __future__ import annotations

import asyncio
import os
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from backend.config import get_settings
from backend.database.models import RepositoryRecord
from backend.execution.security import build_safe_subprocess_env
from backend.utils.repository import repository_folder_name


@dataclass
class DeployCheck:
    name: str
    status: str  # "ok" | "failed" | "skipped"
    detail: str = ""
    fix_file: str | None = None


@dataclass
class DeployState:
    repository_id: str
    repository_name: str
    project_type: str
    port: int | None = None
    url: str | None = None
    pid: int | None = None
    status: str = "stopped"  # "running" | "stopped" | "error" | "verifying"
    checks: list[dict] = field(default_factory=list)
    message: str = ""


ACTIVE_DEPLOYMENTS: dict[str, DeployState] = {}


def _free_port(base: int) -> int:
    port = base
    while port < base + 500:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                port += 1
    raise RuntimeError("No free preview port found")


def _pid_file(repository: RepositoryRecord) -> Path:
    settings = get_settings()
    dir_path = Path(settings.repositories_root) / ".deploys" / repository_folder_name(repository.full_name)
    dir_path.mkdir(parents=True, exist_ok=True)
    return dir_path / "preview.pid"


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def detect_project_type(root: Path) -> str:
    if (root / "package.json").exists():
        return "node"
    if (root / "manage.py").exists():
        return "django"
    if (root / "requirements.txt").exists() or (root / "pyproject.toml").exists():
        return "python"
    if (root / "index.html").exists():
        return "static"
    return "unknown"


def _python_web_app(root: Path) -> tuple[str, str] | None:
    """Return ``(module_name, app_variable)`` for a FastAPI or Flask entry module."""
    import re

    for file_path in sorted(root.glob("*.py")):
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        if "FastAPI(" in text:
            var = "app"
            match = re.search(r"\b(app|application)\s*=\s*FastAPI\(", text)
            if match:
                var = match.group(1)
            return file_path.stem, var
    for file_path in sorted(root.glob("*.py")):
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        if "Flask(" in text:
            var = "app"
            match = re.search(r"\b(app|application)\s*=\s*Flask\(", text)
            if match:
                var = match.group(1)
            return file_path.stem, var
    return None


def run_pre_deploy_checks(root: Path, project_type: str) -> list[DeployCheck]:
    checks: list[DeployCheck] = []
    if project_type == "unknown":
        checks.append(DeployCheck("project_type", "failed", "No recognizable project (package.json, requirements.txt, index.html)"))
        return checks
    checks.append(DeployCheck("project_type", "ok", project_type))

    if project_type == "node":
        pkg = root / "package.json"
        if not pkg.exists():
            checks.append(DeployCheck("package_json", "failed", "package.json not found", "package.json"))
        else:
            try:
                import json

                data = json.loads(pkg.read_text(encoding="utf-8"))
                scripts = data.get("scripts", {})
                if not (scripts.get("start") or scripts.get("dev")):
                    checks.append(DeployCheck("npm_script", "failed", "package.json has no start or dev script", "package.json"))
                else:
                    checks.append(DeployCheck("npm_script", "ok", "start/dev script present"))
            except (ValueError, OSError) as exc:
                checks.append(DeployCheck("package_json", "failed", f"package.json unreadable: {exc}", "package.json"))

    elif project_type in {"python", "django"}:
        entry = _python_web_app(root)
        if project_type == "django":
            if not (root / "manage.py").exists():
                checks.append(DeployCheck("entrypoint", "failed", "manage.py not found", "manage.py"))
            else:
                checks.append(DeployCheck("entrypoint", "ok", "manage.py present"))
        elif entry:
            checks.append(DeployCheck("entrypoint", "ok", f"{entry[0]}.py exports {entry[1]}"))
        else:
            checks.append(DeployCheck("entrypoint", "failed", "No FastAPI/Flask app module found in *.py", None))
        deps = root / "requirements.txt" if (root / "requirements.txt").exists() else root / "pyproject.toml"
        if deps.exists():
            checks.append(DeployCheck("dependencies", "ok", deps.name))
        else:
            checks.append(DeployCheck("dependencies", "failed", "requirements.txt or pyproject.toml not found", "requirements.txt"))

    elif project_type == "static":
        if (root / "index.html").exists():
            checks.append(DeployCheck("index", "ok", "index.html present"))
        else:
            checks.append(DeployCheck("index", "failed", "index.html not found", "index.html"))

    return checks


def _start_command(root: Path, project_type: str, port: int) -> tuple[list[str], dict[str, str]]:
    env = build_safe_subprocess_env({"PORT": str(port)})
    npm_bin = "npm.cmd" if os.name == "nt" else "npm"
    npx_bin = "npx.cmd" if os.name == "nt" else "npx"
    if project_type == "node":
        import json

        data = json.loads((root / "package.json").read_text(encoding="utf-8"))
        scripts = data.get("scripts", {})
        if scripts.get("dev"):
            return [npm_bin, "run", "dev", "--", "-p", str(port)], env
        if scripts.get("start"):
            return [npm_bin, "start", "--", "-p", str(port)], env
        return [npx_bin, "serve", ".", "-l", str(port)], env
    if project_type == "django":
        return [sys.executable, "manage.py", "runserver", f"127.0.0.1:{port}"], env
    if project_type == "python":
        entry = _python_web_app(root)
        if entry:
            module, var = entry
            return [sys.executable, "-m", "uvicorn", f"{module}:{var}", "--host", "127.0.0.1", "--port", str(port)], env
    return [sys.executable, "-m", "http.server", str(port), "--directory", str(root)], env


def _creation_flags() -> int:
    if os.name == "nt":
        return subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
    return 0


def stop_preview(state: DeployState) -> None:
    if state.pid:
        _kill_tree(state.pid)
        state.pid = None
    state.status = "stopped"
    state.url = None
    state.port = None
    state.message = "Preview stopped"


def _kill_tree(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
    else:
        try:
            os.killpg(pid, 9)
        except ProcessLookupError:
            pass
        except OSError:
            try:
                os.kill(pid, 9)
            except OSError:
                pass


async def verify_preview(url: str, timeout: float = 5.0) -> tuple[bool, str]:
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            response = await client.get(url)
        if 200 <= response.status_code < 400:
            return True, f"HTTP {response.status_code}"
        return False, f"HTTP {response.status_code}"
    except Exception as exc:
        return False, str(exc)


async def deploy_repository(repository: RepositoryRecord, port: int | None = None) -> DeployState:
    settings = get_settings()
    repos_root = Path(settings.repositories_root).resolve()
    if repository.local_path:
        root = Path(repository.local_path).resolve()
        if not root.is_relative_to(repos_root):
            state = DeployState(repository.id, repository.full_name, "unknown", status="error", message="Repository path outside configured workspace root")
            ACTIVE_DEPLOYMENTS[repository.id] = state
            return state
    else:
        root = (repos_root / repository_folder_name(repository.full_name)).resolve()
    if not root.exists():
        state = DeployState(repository.id, repository.full_name, "unknown", status="error", message=f"Repository directory missing: {root}")
        ACTIVE_DEPLOYMENTS[repository.id] = state
        return state

    project_type = detect_project_type(root)
    checks = run_pre_deploy_checks(root, project_type)

    state = ACTIVE_DEPLOYMENTS.get(repository.id)
    if state and state.pid:
        stop_preview(state)

    if any(check.status != "ok" for check in checks):
        state = DeployState(
            repository.id,
            repository.full_name,
            project_type,
            status="error",
            checks=[c.__dict__ for c in checks],
            message="Pre-deploy checks failed",
        )
        ACTIVE_DEPLOYMENTS[repository.id] = state
        return state

    target_port = port or _free_port(settings.preview_base_port)
    command, env = _start_command(root, project_type, target_port)
    state = DeployState(repository.id, repository.full_name, project_type, port=target_port, status="verifying", checks=[c.__dict__ for c in checks])

    try:
        proc = subprocess.Popen(command, cwd=str(root), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_creation_flags())
    except OSError as exc:
        state.status = "error"
        state.message = f"Failed to start preview: {exc}"
        ACTIVE_DEPLOYMENTS[repository.id] = state
        return state

    state.pid = proc.pid
    state.url = f"http://127.0.0.1:{target_port}"
    _pid_file(repository).write_text(str(proc.pid), encoding="utf-8")

    for _attempt in range(10):
        if proc.poll() is not None:
            state.status = "error"
            state.message = f"Preview process exited with code {proc.returncode}"
            ACTIVE_DEPLOYMENTS[repository.id] = state
            return state
        ok, detail = await verify_preview(state.url, timeout=2.0)
        if ok:
            state.status = "running"
            state.message = f"Preview running ({detail})"
            ACTIVE_DEPLOYMENTS[repository.id] = state
            return state
        await _sleep(1.0)

    state.status = "error"
    state.message = "Preview did not respond in time"
    ACTIVE_DEPLOYMENTS[repository.id] = state
    return state


async def _sleep(seconds: float) -> None:
    await asyncio.sleep(seconds)
