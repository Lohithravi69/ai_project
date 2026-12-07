from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agents.orchestrator import AgentOrchestrator
from backend.database.models import ExecutionPlanRecord
from backend.database.session import get_session
from backend.models.schemas import AgentRunRequest, AgentRunResponse, AgentStatusResponse, AgentTraceEntry
from backend.security.deps import CurrentUser, authorize_plan, authorize_repository

router = APIRouter(prefix="/api/v5", tags=["agents"])


@router.post("/agents/run", response_model=AgentRunResponse)
async def run_agents(
    payload: AgentRunRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    if payload.repository_id:
        await authorize_repository(session, payload.repository_id, current_user)
    orchestrator = AgentOrchestrator(session)
    return await orchestrator.run_full_pipeline(payload, owner_id=current_user.id)


@router.get("/agents/{execution_id}/status", response_model=AgentStatusResponse)
async def get_agent_status(
    execution_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    plan = (
        await session.execute(select(ExecutionPlanRecord).where(ExecutionPlanRecord.execution_id == execution_id))
    ).scalar_one_or_none()
    if plan is not None:
        await authorize_plan(session, plan.id, current_user)
    orchestrator = AgentOrchestrator(session)
    result = await orchestrator.get_status(execution_id)
    if not result:
        raise HTTPException(status_code=404, detail="Execution not found")
    return result


@router.get("/agents/{plan_id}/trace", response_model=list[AgentTraceEntry])
async def get_agent_trace(
    plan_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    await authorize_plan(session, plan_id, current_user)
    orchestrator = AgentOrchestrator(session)
    return await orchestrator.get_trace(plan_id)
