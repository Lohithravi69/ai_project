from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import get_settings
from backend.database.models import RepositoryRecord
from backend.database.session import get_session
from backend.embeddings.ollama_client import OllamaClient
from backend.models.schemas import (
    DeployCheckSchema,
    DeployFixResponse,
    DeployRequest,
    DeployResponse,
    DeployVerifyResponse,
)
from backend.services.deployment_service import (
    ACTIVE_DEPLOYMENTS,
    DeployState,
    deploy_repository,
    detect_project_type,
    run_pre_deploy_checks,
    stop_preview,
    verify_preview,
)
from backend.security.deps import CurrentUser, authorize_repository, is_admin, scoped_repository_ids
from backend.utils.repository import repository_folder_name

router = APIRouter(prefix="/api/deploys", tags=["deploy"])


def _to_response(state: DeployState) -> DeployResponse:
    return DeployResponse(
        repository_id=state.repository_id,
        repository_name=state.repository_name,
        project_type=state.project_type,
        port=state.port,
        url=state.url,
        status=state.status,
        checks=[DeployCheckSchema(**c) for c in state.checks],
        message=state.message,
    )


def _reconcile_state(state: DeployState) -> DeployState:
    if state.status == "running" and state.pid:
        import os

        try:
            os.kill(state.pid, 0)
        except OSError:
            state.status = "stopped"
            state.url = None
            state.port = None
            state.message = "Preview process is no longer running"
    return state


from backend.services.file_workspace import FileWorkspaceError, apply_repo_file, read_repo_file

@router.get("", response_model=list[DeployResponse])
async def list_deployments(current_user: CurrentUser, session: AsyncSession = Depends(get_session)):
    allowed = await scoped_repository_ids(session, current_user)
    return [
        _to_response(_reconcile_state(state))
        for repo_id, state in ACTIVE_DEPLOYMENTS.items()
        if allowed is None or repo_id in allowed
    ]


@router.post("/{repository_id}", response_model=DeployResponse)
async def deploy(
    repository_id: str,
    payload: DeployRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    repository = await authorize_repository(session, repository_id, current_user)
    state = await deploy_repository(repository, payload.port)
    return _to_response(state)


@router.post("/{repository_id}/stop", response_model=DeployResponse)
async def stop_deployment(
    repository_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    await authorize_repository(session, repository_id, current_user)
    state = ACTIVE_DEPLOYMENTS.get(repository_id)
    if not state:
        state = DeployState(repository_id, "", "unknown", status="stopped", message="No active deployment")
    else:
        stop_preview(state)
    return _to_response(state)


@router.post("/{repository_id}/verify", response_model=DeployVerifyResponse)
async def verify_deployment(
    repository_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    await authorize_repository(session, repository_id, current_user)
    state = ACTIVE_DEPLOYMENTS.get(repository_id)
    if not state or not state.url:
        return DeployVerifyResponse(repository_id=repository_id, status="stopped", healthy=False, detail="No active deployment")
    healthy, detail = await verify_preview(state.url)
    state.status = "running" if healthy else "error"
    state.message = f"Verify: {detail}" if not healthy else state.message
    return DeployVerifyResponse(repository_id=repository_id, status=state.status, url=state.url, healthy=healthy, detail=detail)


@router.post("/{repository_id}/fix", response_model=DeployFixResponse)
async def fix_and_redeploy(
    repository_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    repository = await authorize_repository(session, repository_id, current_user)
    settings = get_settings()
    if repository.local_path:
        root = Path(repository.local_path).resolve()
    else:
        root = Path(settings.repositories_root).resolve() / repository_folder_name(repository.full_name)

    if not settings.ollama_base_url:
        checks = run_pre_deploy_checks(root, detect_project_type(root))
        return DeployFixResponse(
            repository_id=repository_id,
            checks=[DeployCheckSchema(**c.__dict__) for c in checks],
            message="OLLAMA_BASE_URL is not configured. Set it in .env to enable automatic fixes.",
        )

    checks = run_pre_deploy_checks(root, detect_project_type(root))
    ollama = OllamaClient(settings.ollama_base_url, settings.ollama_chat_model, settings.ollama_embed_model)
    applied: list[dict] = []

    for check in checks:
        if check.status == "ok" or not check.fix_file:
            continue
        fix_path = check.fix_file
        try:
            existing = read_repo_file(repository, fix_path)
            context = f"--- BEGIN FILE ---\n{existing['content']}\n--- END FILE ---\n"
            prompt = (
                f"Fix this file so the project passes its deployment pre-check named '{check.name}' ({check.detail}).\n"
                f"Return ONLY the corrected complete file content — no explanations, no markdown fences.\n\n{context}"
            )
            corrected = await ollama.chat([{"role": "user", "content": prompt}])
            from backend.api.files import _extract_code

            corrected = _extract_code(corrected)
            apply_repo_file(repository, fix_path, corrected)
            applied.append({"path": fix_path, "check": check.name})
        except (FileWorkspaceError, HTTPException) as exc:
            if isinstance(exc, FileWorkspaceError):
                from fastapi import HTTPException as _HTTPException

                raise _HTTPException(status_code=400, detail=str(exc)) from exc
            raise

    final_checks = run_pre_deploy_checks(root, detect_project_type(root))
    deployment: DeployResponse | None = None
    if all(c.status == "ok" for c in final_checks):
        state = await deploy_repository(repository)
        deployment = _to_response(state)
    return DeployFixResponse(
        repository_id=repository_id,
        checks=[DeployCheckSchema(**c.__dict__) for c in final_checks],
        applied_fixes=applied,
        deployment=deployment,
        message=f"Applied {len(applied)} fixes" if applied else "No fixes applied",
    )
