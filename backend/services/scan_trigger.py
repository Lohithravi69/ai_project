from __future__ import annotations

from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import get_settings
from backend.database.models import RepositoryRecord
from backend.github.service import GitHubService
from backend.services.task_bus import publish_task_event
from backend.workflows.scan_workflow import ScanWorkflow


async def trigger_scan(session: AsyncSession, repository_id: str, token: str | None = None) -> dict[str, str]:
    """Clone-if-needed and queue a repository scan, returning ``{task_id, repository_id, status}``.

    Shared by the manual scan endpoint and the GitHub webhook handler so both
    paths behave identically.
    """
    settings = get_settings()
    repo_record = await session.get(RepositoryRecord, repository_id)
    if repo_record is None:
        raise ValueError("Repository not found")

    if not token and repo_record.connection_id:
        token = await GitHubService(session).get_connection_token(repo_record.connection_id)

    repo_name = repo_record.full_name
    if token and repo_record.clone_url:
        from backend.github.client import GitHubClient

        local = Path(repo_record.local_path) if repo_record.local_path else None
        if not local or not (local / ".git").exists():
            client = GitHubClient(token)
            repos_root = Path(settings.repositories_root)
            dest = repos_root / repo_record.full_name.replace("/", "__")
            dest.mkdir(parents=True, exist_ok=True)
            client.clone_or_pull(repo_record.clone_url, dest, token)
            repo_record.local_path = str(dest)
            await session.commit()

    publish_task_event(event="started", status="queued", repository_id=repository_id, repository_name=repo_name, task_id=repository_id, message="Scan queued")

    if settings.redis_url:
        from backend.execution.celery_app import scan_repository_task

        task = scan_repository_task.delay(repository_id)
        return {"task_id": task.id, "repository_id": repository_id, "status": "queued"}

    workflow = ScanWorkflow(session)
    try:
        scan_run = await workflow.run(repository_id)
        return {"task_id": scan_run.id, "repository_id": repository_id, "status": scan_run.status}
    except Exception as exc:
        publish_task_event(event="failed", status="failed", repository_id=repository_id, repository_name=repo_name, task_id=repository_id, message=str(exc))
        raise
