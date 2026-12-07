from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.router import _chroma_service, _ollama_client
from backend.config import get_settings
from backend.database.session import get_session
from backend.security.deps import CurrentUser, authorize_repository
from backend.services.memory_service import MemoryService
from backend.services.rag_orchestrator import RagOrchestrator
from backend.services.retriever import Retriever

router = APIRouter(prefix="/api/v2")


class RagRequest(BaseModel):
    session_id: str | None = None
    repository_id: str | None = None
    query: str
    top_k: int = 8


class RagResponse(BaseModel):
    answer: str
    sources: list
    debug: dict | None = None


@router.post("/chat/rag", response_model=RagResponse)
async def chat_rag(
    payload: RagRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    if payload.repository_id:
        await authorize_repository(session, payload.repository_id, current_user)
    elif current_user.role != "admin":
        raise HTTPException(status_code=403, detail="repository_id is required for non-admin RAG queries")

    ollama = _ollama_client()
    chroma = _chroma_service()
    memory = MemoryService(get_settings())
    retriever = Retriever(chroma, ollama, memory)
    orchestrator = RagOrchestrator(ollama, retriever, memory)

    try:
        res = await orchestrator.answer(
            payload.query,
            session_id=payload.session_id,
            repository_id=payload.repository_id,
            top_k=payload.top_k,
            db_session=session,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return RagResponse(answer=res["answer"], sources=res["sources"], debug=res.get("debug"))
