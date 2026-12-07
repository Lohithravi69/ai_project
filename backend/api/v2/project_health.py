from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import get_settings
from backend.database.session import get_session
from backend.execution.security import resolve_safe_path
from backend.security.deps import CurrentUser, authorize_repository
from backend.services.project_health import ProjectHealth

router = APIRouter(prefix="/api/v2")


class HealthRequest(BaseModel):
    repository_id: str
    repo_root: str | None = None


class HealthResponse(BaseModel):
    report: dict


@router.post("/project/health", response_model=HealthResponse)
async def project_health(
    payload: HealthRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    repository = await authorize_repository(session, payload.repository_id, current_user)
    settings = get_settings()
    repo_root: Path | None = None
    if payload.repo_root:
        try:
            allowed_base = Path(repository.local_path).resolve() if repository.local_path else Path(settings.repositories_root).resolve()
            candidate = Path(payload.repo_root).resolve()
            if not candidate.is_relative_to(allowed_base):
                raise ValueError("repo_root escapes authorized repository root")
            repo_root = candidate
        except Exception as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    service = ProjectHealth()
    try:
        report = await service.analyze(session, payload.repository_id, repo_root)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return HealthResponse(report=report)
