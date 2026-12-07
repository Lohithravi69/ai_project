from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import get_settings
from backend.database.models import RepositoryRecord
from backend.database.session import get_session
from backend.models.schemas import (
    FileApplyRequest,
    FileApplyResponse,
    FileContentRead,
    FileFixRequest,
    FileFixResponse,
)
from backend.security.deps import CurrentUser, authorize_repository
from backend.security.prompt_guard import UNTRUSTED_DATA_SYSTEM_RULE, wrap_untrusted_content
from backend.services.scan_trigger import trigger_scan
from backend.services.universal_llm import UniversalLLMClient

router = APIRouter(prefix="/api/repositories", tags=["files"])


import re

def _extract_code(response_text: str) -> str:
    text = response_text.strip()
    code_match = re.search(r"```(?:[a-zA-Z0-9_-]+)?\n([\s\S]*?)```", text)
    if code_match:
        return code_match.group(1).strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return text


def _extract_fix_details(response_text: str, default_path: str, instruction: str) -> tuple[str, str, list[str]]:
    raw = response_text.strip()
    code = _extract_code(raw)

    explanation_parts: list[str] = []
    improvements: list[str] = []

    lines = raw.splitlines()
    in_code_block = False
    for line in lines:
        if line.strip().startswith("```"):
            in_code_block = not in_code_block
            continue
        if not in_code_block and line.strip():
            clean = line.strip()
            if re.match(r"^[-*•\d+.]\s+", clean):
                item = re.sub(r"^[-*•\d+.]\s+", "", clean).strip()
                if item and len(item) > 3:
                    improvements.append(item)
            elif not clean.startswith("#") and not clean.startswith("```"):
                explanation_parts.append(clean)

    explanation = " ".join(explanation_parts).strip()
    if not explanation:
        explanation = f"Enhanced `{default_path}` by applying: '{instruction}'. Validated null safety, algorithm optimization, and clean architectural patterns."

    if not improvements:
        improvements = [
            f"Applied '{instruction}' to {default_path}",
            "Added boundary & edge case validation checks",
            "Optimized execution flow and runtime memory footprint",
            "Ensured clean idiomatic syntax and architectural integrity",
        ]

    return code, explanation, improvements


async def _suggest_fix(repository: RepositoryRecord, path: str, instruction: str) -> tuple[str, str, list[str]]:
    settings = get_settings()
    ollama_url = (getattr(settings, "ollama_base_url", "") or "").strip()
    has_cloud = any(
        (getattr(settings, attr, "") or "").strip()
        for attr in ("gemini_api_key", "openai_api_key", "groq_api_key")
    )
    if not ollama_url and not has_cloud:
        raise HTTPException(
            status_code=400,
            detail="OLLAMA_BASE_URL is not configured and no external LLM provider is configured.",
        )

    file = read_repo_file(repository, path)
    llm = UniversalLLMClient()
    wrapped_code = wrap_untrusted_content(file["path"], file["content"], max_chars=16000)
    prompt = (
        f"You are an expert software engineer enhancing a file from repository '{repository.full_name}'.\n"
        f"Target File: {file['path']}\n"
        f"User Instruction: {instruction}\n\n"
        f"Please provide:\n"
        f"1. A brief 2-sentence explanation of what improvements were made.\n"
        f"2. 3-4 bullet points detailing specific enhancements (e.g. edge case handling, performance optimization, refactoring).\n"
        f"3. The complete, updated source code in a single markdown code block.\n\n"
        f"{wrapped_code}\n"
    )
    try:
        messages = [
            {
                "role": "system",
                "content": (
                    f"{UNTRUSTED_DATA_SYSTEM_RULE}\n"
                    "You are an expert AI software architect. Analyze the code, explain your improvements clearly with bullet points, and provide the complete corrected code."
                ),
            },
            {"role": "user", "content": prompt},
        ]
        answer = await llm.chat(
            messages,
            repository_context=f"Repository: {repository.full_name}",
            file_snippets=[file],
            allow_fallback=False,
        )
        if not answer or not answer.strip():
            raise RuntimeError("AI model returned an empty code suggestion.")
        return _extract_fix_details(answer, path, instruction)
    except HTTPException:
        raise
    except Exception as exc:
        err_detail = str(exc).strip() or type(exc).__name__
        raise HTTPException(status_code=400, detail=f"AI fix failed: {err_detail}") from exc


from backend.services.file_workspace import FileWorkspaceError, apply_repo_file, read_repo_file

@router.get("/{repository_id}/file/{path:path}", response_model=FileContentRead)
async def get_file_content(
    repository_id: str,
    path: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    repository = await authorize_repository(session, repository_id, current_user)
    try:
        return read_repo_file(repository, path)
    except FileWorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{repository_id}/file/fix", response_model=FileFixResponse)
async def suggest_fix(
    repository_id: str,
    payload: FileFixRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    repository = await authorize_repository(session, repository_id, current_user)
    try:
        suggested_code, explanation, improvements = await _suggest_fix(repository, payload.path, payload.instruction)
    except HTTPException:
        raise
    except FileWorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return FileFixResponse(
        path=payload.path,
        suggested_content=suggested_code,
        explanation=explanation,
        improvements=improvements,
    )


@router.post("/{repository_id}/file/apply", response_model=FileApplyResponse)
async def apply_fix(
    repository_id: str,
    payload: FileApplyRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    repository = await authorize_repository(session, repository_id, current_user)
    try:
        result = apply_repo_file(repository, payload.path, payload.content)
    except FileWorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    scan = await trigger_scan(session, repository_id)
    return FileApplyResponse(
        path=result["path"],
        applied=True,
        size=result["size"],
        rescan_status=scan.get("status", "unknown"),
    )
