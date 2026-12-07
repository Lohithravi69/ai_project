from __future__ import annotations

import os
from pathlib import Path
from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import get_settings
from backend.security.deps import (
    ROLE_ADMIN,
    CurrentUser,
    authorize_connection,
    authorize_repository,
    is_admin,
    require_roles,
    scoped_repository_ids,
)
from backend.database.models import FileRecord, GitHubConnection, RepositoryRecord, User
from backend.database.session import get_session
from backend.embeddings.chroma_service import ChromaService
from backend.embeddings.ollama_client import OllamaClient
from backend.github.service import GitHubService
from backend.models.schemas import (
    AISettingsPayload,
    AISettingsResponse,
    ChatRequest,
    ChatResponse,
    GitHubConnectionCreate,
    GitHubConnectionRead,
    GitHubSyncRequest,
    GitHubSyncResponse,
    GitHubTokenTestRequest,
    GitHubTokenTestResponse,
    FileSummaryRead,
    ProjectSummaryRead,
    RepositoryRead,
    RepositoryFilesResponse,
    RetrievalRequest,
    RetrievalResponse,
    ScanRequest,
    ScanResponse,
)
from backend.services.chat_service import ChatService
from backend.services.repository_service import RepositoryService
from backend.services.scan_trigger import trigger_scan

router = APIRouter(prefix="/api")


def _ollama_client() -> OllamaClient:
    settings = get_settings()
    return OllamaClient(settings.ollama_base_url, settings.ollama_chat_model, settings.ollama_embed_model)


def _chroma_service() -> ChromaService:
    return ChromaService(get_settings().chroma_persist_directory)


@router.post("/github/test-token", response_model=GitHubTokenTestResponse)
async def test_github_token(payload: GitHubTokenTestRequest):
    """Validate a GitHub PAT without creating a DB connection record."""
    from backend.github.client import GitHubClient
    try:
        client = GitHubClient(payload.token)
        login = client.get_user_login()
        return GitHubTokenTestResponse(valid=True, login=login)
    except Exception as exc:
        msg = str(exc)
        if "401" in msg or "Bad credentials" in msg:
            raise HTTPException(status_code=401, detail="Invalid GitHub token. Check your PAT and try again.")
        if "timeout" in msg.lower() or "timed out" in msg.lower():
            raise HTTPException(status_code=504, detail="Network timeout. Check your internet connection.")
        raise HTTPException(status_code=400, detail=msg)


@router.post("/github/connect", response_model=GitHubConnectionRead)
async def connect_github(
    payload: GitHubConnectionCreate,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    service = GitHubService(session)
    try:
        connection = await service.connect_account(payload.account_name, payload.token, owner_id=current_user.id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return GitHubConnectionRead(
        id=connection.id,
        account_name=connection.account_name,
        user_login=connection.user_login,
        metadata_json=connection.metadata_json,
        created_at=connection.created_at,
    )


@router.post("/github/sync", response_model=GitHubSyncResponse)
async def sync_github_repositories(
    payload: GitHubSyncRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    service = GitHubService(session)
    connection = await authorize_connection(session, payload.connection_id, current_user)
    repositories = await service.sync_repositories(connection.id, payload.token or None)
    return GitHubSyncResponse(
        repositories=[
            RepositoryRead(
                id=repository.id,
                connection_id=repository.connection_id,
                full_name=repository.full_name,
                clone_url=repository.clone_url,
                local_path=repository.local_path,
                default_branch=repository.default_branch,
                language_summary=repository.language_summary,
                framework_summary=repository.framework_summary,
                scan_status=repository.scan_status,
                summary=repository.summary,
                is_active=repository.is_active,
                created_at=repository.created_at,
                updated_at=repository.updated_at,
            )
            for repository in repositories
        ]
    )


@router.get("/repositories", response_model=list[RepositoryRead])
async def list_repositories(current_user: CurrentUser, session: AsyncSession = Depends(get_session)):
    service = RepositoryService(session)
    repositories = await service.list_repositories()
    if not is_admin(current_user):
        repositories = [r for r in repositories if r.owner_id == current_user.id]
    return [
        RepositoryRead(
            id=repository.id,
            connection_id=repository.connection_id,
            full_name=repository.full_name,
            clone_url=repository.clone_url,
            local_path=repository.local_path,
            default_branch=repository.default_branch,
            language_summary=repository.language_summary,
            framework_summary=repository.framework_summary,
            scan_status=repository.scan_status,
            summary=repository.summary,
            is_active=repository.is_active,
            created_at=repository.created_at,
            updated_at=repository.updated_at,
        )
        for repository in repositories
    ]


class SyncRepositoryPayload(BaseModel):
    token: str | None = None


@router.post("/repositories/{repository_id}/sync", response_model=RepositoryRead)
async def sync_repository(
    repository_id: str,
    current_user: CurrentUser,
    payload: SyncRepositoryPayload | str | None = Body(default=None),
    session: AsyncSession = Depends(get_session),
):
    service = RepositoryService(session)
    repository = await authorize_repository(session, repository_id, current_user)
    token = payload if isinstance(payload, str) else (payload.token if payload else None)
    if not token and repository.connection_id:
        connection = await session.get(GitHubConnection, repository.connection_id)
        if connection is not None:
            try:
                token = await GitHubService(session).get_connection_token(connection.id)
            except Exception:
                token = None
    if not token:
        settings = get_settings()
        token = settings.github_token or ""
    try:
        repository = await service.clone_or_sync_repository(repository_id, token)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return RepositoryRead(
        id=repository.id,
        connection_id=repository.connection_id,
        full_name=repository.full_name,
        clone_url=repository.clone_url,
        local_path=repository.local_path,
        default_branch=repository.default_branch,
        language_summary=repository.language_summary,
        framework_summary=repository.framework_summary,
        scan_status=repository.scan_status,
        summary=repository.summary,
        is_active=repository.is_active,
        created_at=repository.created_at,
        updated_at=repository.updated_at,
    )



@router.post("/repositories/{repository_id}/scan", response_model=ScanResponse)
async def scan_repository(
    repository_id: str,
    current_user: CurrentUser,
    payload: ScanRequest | None = None,
    session: AsyncSession = Depends(get_session),
):
    await authorize_repository(session, repository_id, current_user)
    token = payload.token if payload else None
    try:
        result = await trigger_scan(session, repository_id, token)
        return ScanResponse(**result)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/repositories/{repository_id}/summary", response_model=ProjectSummaryRead)
async def get_repository_summary(
    repository_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    repository = await authorize_repository(session, repository_id, current_user)
    result = await session.execute(select(FileRecord).where(FileRecord.repository_id == repository_id))
    files = list(result.scalars().all())
    file_count = len(files)
    function_count = sum(len(file.symbols_json.get("functions", [])) for file in files)
    class_count = sum(len(file.symbols_json.get("classes", [])) for file in files)
    route_count = sum(len(file.symbols_json.get("routes", [])) for file in files)
    return ProjectSummaryRead(
        repository_id=repository.id,
        repository_name=repository.full_name,
        summary=repository.summary,
        language_summary=repository.language_summary,
        framework_summary=repository.framework_summary,
        file_count=file_count,
        function_count=function_count,
        class_count=class_count,
        route_count=route_count,
    )


@router.get("/repositories/{repository_id}/files", response_model=RepositoryFilesResponse)
async def list_repository_files(
    repository_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    from backend.services.file_workspace import resolve_repository_root, _language_for
    repository = await authorize_repository(session, repository_id, current_user)

    root = resolve_repository_root(repository)
    result = await session.execute(select(FileRecord).where(FileRecord.repository_id == repository_id).order_by(FileRecord.path.asc()))
    all_db = result.scalars().all()
    db_files: dict[str, FileRecord] = {}
    for f in all_db:
        norm_p = f.path.replace("\\", "/")
        db_files[norm_p] = f
        if root.exists():
            try:
                db_files[Path(f.path).relative_to(root).as_posix()] = f
            except Exception:
                pass

    file_list: list[FileSummaryRead] = []
    if root.exists() and root.is_dir():
        for p in sorted(root.rglob("*")):
            if p.is_file():
                rel_parts = p.relative_to(root).parts
                if any(part.startswith(".") or part in ("node_modules", "__pycache__", "venv", ".venv", "dist", "build") for part in rel_parts):
                    continue
                rel_path = p.relative_to(root).as_posix()
                db_f = db_files.get(rel_path)
                file_list.append(
                    FileSummaryRead(
                        id=db_f.id if db_f else f"disk-{rel_path}",
                        repository_id=repository_id,
                        path=rel_path,
                        language=db_f.language if (db_f and db_f.language) else _language_for(p),
                        summary=(db_f.summary if db_f else "") or "",
                        symbols_json=(db_f.symbols_json if db_f else {}) or {},
                        created_at=db_f.created_at if db_f else repository.created_at,
                        updated_at=db_f.updated_at if db_f else repository.updated_at,
                    )
                )

    if not file_list:
        for f in db_files.values():
            file_list.append(
                FileSummaryRead(
                    id=f.id,
                    repository_id=f.repository_id,
                    path=f.path,
                    language=f.language or "text",
                    summary=f.summary or "",
                    symbols_json=f.symbols_json or {},
                    created_at=f.created_at,
                    updated_at=f.updated_at,
                )
            )

    seen_paths = set()
    unique_files: list[FileSummaryRead] = []
    for f in file_list:
        norm = f.path.replace("\\", "/").strip("/")
        if norm not in seen_paths:
            seen_paths.add(norm)
            unique_files.append(f)

    return RepositoryFilesResponse(
        repository_id=repository_id,
        files=unique_files,
    )


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    if payload.repository_id:
        await authorize_repository(session, payload.repository_id, current_user)
    service = ChatService(session)
    try:
        answer, session_id, sources = await service.send_chat(payload.repository_id, payload.question, payload.session_id, user_id=current_user.id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ChatResponse(session_id=session_id, answer=answer, sources=sources)


@router.post("/retrieval/search", response_model=RetrievalResponse)
async def retrieval_search(
    payload: RetrievalRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    await authorize_repository(session, payload.repository_id, current_user)
    allowed_ids = await scoped_repository_ids(session, current_user)
    ollama = _ollama_client()
    chroma = _chroma_service()
    query_embedding = await ollama.embed_text(payload.query)
    results = chroma.search(
        query_embedding=query_embedding,
        repository_id=payload.repository_id,
        top_k=payload.top_k,
        allowed_repository_ids=allowed_ids,
    )
    return RetrievalResponse(repository_id=payload.repository_id, query=payload.query, results=results)


@router.get("/settings/ai", response_model=AISettingsResponse)
async def get_ai_settings(_admin: User = Depends(require_roles(ROLE_ADMIN))):
    settings = get_settings()
    return AISettingsResponse(
        has_gemini=bool(settings.gemini_api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")),
        has_openai=bool(settings.openai_api_key or os.getenv("OPENAI_API_KEY")),
        has_groq=bool(settings.groq_api_key or os.getenv("GROQ_API_KEY")),
        ollama_base_url=settings.ollama_base_url or "http://localhost:11434",
        ai_provider=settings.ai_provider or "auto",
        active_engine="Google Gemini 1.5 Flash" if settings.gemini_api_key else ("Groq LLaMA 3.3" if settings.groq_api_key else ("OpenAI GPT-4o-mini" if settings.openai_api_key else "Local Ollama / Dynamic AST Engine")),
    )


@router.post("/settings/ai", response_model=AISettingsResponse)
async def update_ai_settings(
    payload: AISettingsPayload,
    _admin: User = Depends(require_roles(ROLE_ADMIN)),
):
    settings = get_settings()
    if payload.gemini_api_key is not None:
        settings.gemini_api_key = payload.gemini_api_key
        os.environ["GEMINI_API_KEY"] = payload.gemini_api_key
    if payload.openai_api_key is not None:
        settings.openai_api_key = payload.openai_api_key
        os.environ["OPENAI_API_KEY"] = payload.openai_api_key
    if payload.groq_api_key is not None:
        settings.groq_api_key = payload.groq_api_key
        os.environ["GROQ_API_KEY"] = payload.groq_api_key
    if payload.ollama_base_url is not None:
        settings.ollama_base_url = payload.ollama_base_url
    if payload.ai_provider is not None:
        settings.ai_provider = payload.ai_provider

    return await get_ai_settings()
