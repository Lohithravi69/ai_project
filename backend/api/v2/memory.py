from __future__ import annotations

import json
from typing import Any, List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import ConversationMemory
from backend.database.session import get_session
from backend.security.deps import CurrentUser, authorize_repository, scoped_repository_ids


router = APIRouter(prefix="/api/v2")


class MemoryRequest(BaseModel):
    repository_id: str | None = None
    session_id: str | None = None
    limit: int = 100


class MemoryEntry(BaseModel):
    id: str
    session_id: str | None = None
    repository_id: str | None = None
    memory_type: str = "conversation"
    content: str = ""
    embedding_id: str | None = None
    metadata_json: dict[str, Any] = {}
    created_at: str | None = None


class MemoryResponse(BaseModel):
    entries: List[MemoryEntry]
    total: int


@router.get("/memory/conversation", response_model=MemoryResponse)
@router.post("/memory/conversation", response_model=MemoryResponse)
async def get_conversation_memory(
    current_user: CurrentUser,
    payload: MemoryRequest | None = None,
    session: AsyncSession = Depends(get_session),
):
    """Fetch conversation memory (long-term) scoped by repository ownership."""
    repo_id = payload.repository_id if payload else None
    if repo_id:
        await authorize_repository(session, repo_id, current_user)
    allowed = await scoped_repository_ids(session, current_user)
    sess_id = payload.session_id if payload else None
    lim = payload.limit if payload else 100
    try:
        stmt = select(ConversationMemory).order_by(ConversationMemory.created_at.desc()).limit(lim)
        if sess_id:
            stmt = stmt.where(ConversationMemory.session_id == sess_id)

        result = await session.execute(stmt)
        memories = result.scalars().all()

        entries = []
        for mem in memories:
            meta = mem.metadata_json
            if isinstance(meta, str):
                try:
                    meta = json.loads(meta)
                except Exception:
                    meta = {}
            entry_repo = meta.get("repository_id") if isinstance(meta, dict) else None
            if repo_id and entry_repo != repo_id:
                continue
            if allowed is not None and entry_repo not in allowed:
                continue
            entries.append(
                MemoryEntry(
                    id=mem.memory_id,
                    session_id=mem.session_id,
                    repository_id=entry_repo,
                    memory_type=mem.memory_type or "conversation",
                    content=mem.content or "",
                    embedding_id=mem.embedding_ref,
                    metadata_json=meta if isinstance(meta, dict) else {},
                    created_at=mem.created_at.isoformat() if mem.created_at else None,
                )
            )

        return MemoryResponse(entries=entries, total=len(entries))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
