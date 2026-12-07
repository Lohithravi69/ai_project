from __future__ import annotations

import asyncio
import os
import shutil
import stat
import sys
from pathlib import Path
from typing import Any
from uuid import uuid4

from git import Repo
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import get_settings
from backend.database.models import RepositoryRecord, WorkspaceRecord
from backend.execution.security import resolve_safe_path, validate_branch_name


def _rmtree_safe(target: Path) -> None:
    """Remove directory tree cleanly including read-only .git/objects files on Windows."""
    def _on_error(func, path, _exc):
        os.chmod(path, stat.S_IWRITE)
        func(path)

    if sys.version_info >= (3, 12):
        shutil.rmtree(str(target), onexc=_on_error)
    else:
        shutil.rmtree(str(target), onerror=_on_error)


class WorkspaceManager:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()

    async def create_workspace(
        self,
        repository_id: str,
        plan_id: str | None = None,
        branch_name: str | None = None,
        base_branch: str | None = None,
        execution_id: str | None = None,
    ) -> WorkspaceRecord:
        repository = await self.session.get(RepositoryRecord, repository_id)
        if not repository:
            raise ValueError(f"Repository not found: {repository_id}")

        def _validate_repo() -> None:
            r = Repo(repository.local_path)
            r.close()

        await asyncio.to_thread(_validate_repo)
        base = validate_branch_name(base_branch or repository.default_branch)
        branch = validate_branch_name(branch_name or f"workspace/{uuid4().hex[:12]}")

        workspaces_root = Path(self.settings.repositories_root).resolve() / "workspaces"
        workspaces_root.mkdir(parents=True, exist_ok=True)
        safe_repo_dir = repository.full_name.replace("/", "__").replace("..", "_")
        workspace_dir = resolve_safe_path(workspaces_root, f"{safe_repo_dir}/{branch}")
        workspace_dir.mkdir(parents=True, exist_ok=True)

        ws = WorkspaceRecord(
            plan_id=plan_id,
            repository_id=repository_id,
            repository_full_name=repository.full_name,
            workspace_path=str(workspace_dir),
            branch_name=branch,
            base_branch=base,
            status="created",
            execution_id=execution_id,
        )
        self.session.add(ws)
        await self.session.commit()
        await self.session.refresh(ws)
        return ws

    async def prepare_isolated_workspace(self, workspace: WorkspaceRecord) -> WorkspaceRecord:
        """Populate an isolated workspace copy from the local repository without touching the live checkout."""
        repository = await self.session.get(RepositoryRecord, workspace.repository_id)
        if not repository:
            raise ValueError(f"Repository not found: {workspace.repository_id}")

        ws_path = Path(workspace.workspace_path).resolve()
        workspaces_root = (Path(self.settings.repositories_root).resolve() / "workspaces").resolve()
        if not ws_path.is_relative_to(workspaces_root):
            raise PermissionError("Workspace path escapes configured workspaces root")

        src_path = Path(repository.local_path).resolve()
        if not src_path.exists():
            raise ValueError(f"Local repository missing: {src_path}")

        def _populate() -> None:
            if (ws_path / ".git").exists():
                return
            if ws_path.exists():
                _rmtree_safe(ws_path)
            shutil.copytree(src_path, ws_path, symlinks=False)
            if (ws_path / ".git").exists():
                r = Repo(str(ws_path))
                try:
                    r.git.checkout("-B", workspace.branch_name)
                finally:
                    r.close()

        await asyncio.to_thread(_populate)
        workspace.status = "ready"
        await self.session.commit()
        await self.session.refresh(workspace)
        return workspace

    async def clone_to_workspace(self, workspace: WorkspaceRecord) -> WorkspaceRecord:
        return await self.prepare_isolated_workspace(workspace)

    async def get_workspace(self, workspace_id: str) -> WorkspaceRecord | None:
        return await self.session.get(WorkspaceRecord, workspace_id)

    async def list_workspaces(
        self,
        repository_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[WorkspaceRecord]:
        from sqlalchemy import select

        query = select(WorkspaceRecord).order_by(WorkspaceRecord.created_at.desc())
        if repository_id:
            query = query.where(WorkspaceRecord.repository_id == repository_id)
        if status:
            query = query.where(WorkspaceRecord.status == status)
        result = await self.session.execute(query.limit(limit))
        return list(result.scalars().all())

    async def commit_workspace_changes(
        self, workspace: WorkspaceRecord, message: str
    ) -> str:
        def _commit() -> str:
            repo = Repo(workspace.workspace_path)
            try:
                repo.git.add(A=True)
                if repo.is_dirty(index=True, working_tree=True, untracked_files=True):
                    repo.index.commit(message)
                return repo.head.commit.hexsha if repo.head.is_valid() else ""
            finally:
                repo.close()

        sha = await asyncio.to_thread(_commit)
        workspace.commit_sha = sha
        workspace.status = "committed"
        await self.session.commit()
        return sha

    async def push_and_create_pr(self, workspace: WorkspaceRecord, *, allow_push: bool = False) -> dict[str, Any]:
        if not allow_push:
            raise PermissionError("Unauthorized push blocked: explicit user authorization is required to push branches")
        repo = await asyncio.to_thread(Repo, workspace.workspace_path)
        try:
            origin = repo.remotes.origin
            await asyncio.to_thread(origin.push, workspace.branch_name)
        finally:
            repo.close()
        workspace.status = "pushed"
        await self.session.commit()
        return {"branch": workspace.branch_name, "status": "pushed"}

    async def destroy_workspace(self, workspace: WorkspaceRecord) -> None:
        workspace_path = Path(workspace.workspace_path).resolve()
        workspaces_root = (Path(self.settings.repositories_root).resolve() / "workspaces").resolve()
        if workspace_path.is_relative_to(workspaces_root) and workspace_path.exists():
            await asyncio.to_thread(_rmtree_safe, workspace_path)
        workspace.status = "destroyed"
        await self.session.commit()
