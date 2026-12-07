from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.router import _chroma_service, _ollama_client
from backend.config import get_settings
from backend.database.session import get_session
from backend.security.deps import CurrentUser, authorize_repository, scoped_repository_ids
from backend.services.hybrid_search import HybridSearch
from backend.services.memory_service import MemoryService
from backend.services.retriever import Retriever

router = APIRouter(prefix="/api/v2")


class SearchRequest(BaseModel):
    query: str
    repository_id: str | None = None
    top_k: int = 8
    chunk_type: str | None = None
    mode: str = "hybrid"


class SearchResult(BaseModel):
    id: str
    content: str
    metadata: dict
    score: float


class SearchResponse(BaseModel):
    results: list[SearchResult]
    mode: str


@router.post("/search/semantic", response_model=SearchResponse)
async def semantic_search(
    payload: SearchRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    if payload.repository_id:
        await authorize_repository(session, payload.repository_id, current_user)
    allowed_ids = await scoped_repository_ids(session, current_user)

    ollama = _ollama_client()
    chroma = _chroma_service()
    memory = MemoryService(get_settings())
    retriever = Retriever(chroma, ollama, memory)

    try:
        if payload.mode == "lexical":
            results = await HybridSearch(session, None).lexical_search(
                payload.query,
                repository_id=payload.repository_id,
                top_k=payload.top_k,
                allowed_repository_ids=allowed_ids,
            )
        elif payload.mode == "hybrid":
            results = await HybridSearch(session, retriever).hybrid_search(
                payload.query,
                repository_id=payload.repository_id,
                top_k=payload.top_k,
                chunk_type=payload.chunk_type,
                allowed_repository_ids=allowed_ids,
            )
        else:
            results = await retriever.retrieve(
                payload.query,
                repository_id=payload.repository_id,
                top_k=payload.top_k,
                chunk_type=payload.chunk_type,
                allowed_repository_ids=allowed_ids,
            )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return SearchResponse(results=[SearchResult(**r) for r in results], mode=payload.mode)
