from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import get_settings
from backend.database.session import get_session
from backend.security.deps import CurrentUser, authorize_repository
from backend.services.knowledge_graph import KnowledgeGraphBuilder

router = APIRouter(prefix="/api/v2")


class AnalyzeRequest(BaseModel):
    repository_id: str
    repo_root: str | None = None


class AnalyzeResponse(BaseModel):
    nodes: int
    edges: int


@router.post("/repository/analyze", response_model=AnalyzeResponse)
async def analyze_repository(
    payload: AnalyzeRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    repository = await authorize_repository(session, payload.repository_id, current_user)
    settings = get_settings()
    base_root = Path(repository.local_path).resolve() if repository.local_path else Path(settings.repositories_root).resolve()
    repo_root = base_root
    if payload.repo_root:
        candidate = Path(payload.repo_root).resolve()
        if not candidate.is_relative_to(base_root):
            raise HTTPException(status_code=403, detail="repo_root escapes authorized repository root")
        repo_root = candidate

    kg = KnowledgeGraphBuilder()
    try:
        result = await kg.build_graph(session, payload.repository_id, repo_root)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return AnalyzeResponse(nodes=result.get("nodes", 0), edges=result.get("edges", 0))
