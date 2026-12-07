from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import User
from backend.database.session import get_session
from backend.models.schemas import (
    ActionPlanCreateRequest,
    ActionPlanRead,
    CheckpointRead,
    PlanApprovalRequest,
    RollbackCommitInput,
    RollbackResponse,
    ToolInvocationRequest,
    ToolInvocationResponse,
    ToolSpecRead,
)
from backend.security.deps import (
    ROLE_ADMIN,
    CurrentUser,
    authorize_action_plan,
    authorize_repository,
    require_roles,
)
from backend.services.phase3_service import Phase3Service

router = APIRouter(prefix="/api/v3", tags=["phase3"])


@router.get("/tools", response_model=list[ToolSpecRead])
async def list_tools(session: AsyncSession = Depends(get_session)):
    service = Phase3Service(session)
    return service.list_tools()


@router.post("/plans", response_model=ActionPlanRead)
async def create_plan(
    payload: ActionPlanCreateRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    for rid in payload.repository_ids:
        await authorize_repository(session, rid, current_user)
    service = Phase3Service(session)
    plan = await service.create_plan(payload)
    from backend.database.models import ActionPlanRecord

    rec = await session.get(ActionPlanRecord, plan.plan_id)
    if rec:
        rec.owner_id = current_user.id
        await session.commit()
    return plan


@router.get("/plans/{plan_id}", response_model=ActionPlanRead)
async def get_plan(
    plan_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    await authorize_action_plan(session, plan_id, current_user)
    service = Phase3Service(session)
    try:
        return await service.get_plan(plan_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/plans/{plan_id}/approve", response_model=ActionPlanRead)
async def approve_plan(
    plan_id: str,
    payload: PlanApprovalRequest,
    _admin: User = Depends(require_roles(ROLE_ADMIN)),
    session: AsyncSession = Depends(get_session),
):
    service = Phase3Service(session)
    try:
        return await service.approve_plan(plan_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/tools/invoke", response_model=ToolInvocationResponse)
async def invoke_tool(
    payload: ToolInvocationRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    if payload.tool_name in ("ExecuteShell", "QueryPostgres") and current_user.role != ROLE_ADMIN:
        raise HTTPException(status_code=403, detail=f"Tool {payload.tool_name} requires admin privileges")
    if payload.repository_id:
        await authorize_repository(session, payload.repository_id, current_user)
    elif current_user.role != ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="repository_id is required for non-admin tool invocation")
    if payload.plan_id:
        await authorize_action_plan(session, payload.plan_id, current_user)

    service = Phase3Service(session)
    try:
        return await service.invoke_tool(payload)
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/checkpoints", response_model=list[CheckpointRead])
async def list_checkpoints(
    current_user: CurrentUser,
    repository_id: str | None = None,
    session: AsyncSession = Depends(get_session),
):
    if repository_id:
        await authorize_repository(session, repository_id, current_user)
    elif current_user.role != ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="repository_id is required for non-admin checkpoint queries")
    service = Phase3Service(session)
    return await service.list_checkpoints(repository_id=repository_id)


@router.post("/checkpoints/{checkpoint_id}/rollback", response_model=RollbackResponse)
async def rollback_checkpoint(
    checkpoint_id: str,
    current_user: CurrentUser,
    dry_run: bool = Body(default=False),
    session: AsyncSession = Depends(get_session),
):
    from backend.database.models import ExecutionCheckpoint

    cp = await session.get(ExecutionCheckpoint, checkpoint_id)
    if cp and cp.repository_id:
        await authorize_repository(session, cp.repository_id, current_user)
    elif current_user.role != ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized to roll back this checkpoint")

    service = Phase3Service(session)
    try:
        return await service.rollback_checkpoint(RollbackCommitInput(checkpoint_id=checkpoint_id, dry_run=dry_run))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
