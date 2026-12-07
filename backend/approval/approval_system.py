from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import ApprovalRequestRecord, ExecutionPlanRecord
from backend.models.schemas import ApprovalAction, ApprovalRequestRead


def compute_diff_hash(diff_preview: str | None) -> str:
    return hashlib.sha256((diff_preview or "").encode("utf-8")).hexdigest()


class ApprovalSystem:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_approval_request(
        self,
        plan_id: str,
        diff_preview: str = "",
        explanation: str = "",
        execution_id: str | None = None,
        repository_id: str | None = None,
        base_commit_sha: str | None = None,
    ) -> ApprovalRequestRead:
        plan_record = await self.session.get(ExecutionPlanRecord, plan_id)
        resolved_repo_id = repository_id
        if resolved_repo_id is None and plan_record and plan_record.repository_ids_json:
            resolved_repo_id = plan_record.repository_ids_json[0]

        record = ApprovalRequestRecord(
            plan_id=plan_id,
            repository_id=resolved_repo_id,
            base_commit_sha=base_commit_sha,
            diff_hash=compute_diff_hash(diff_preview),
            diff_preview=diff_preview,
            explanation=explanation,
            status="pending",
            execution_id=execution_id,
        )
        self.session.add(record)
        await self.session.commit()
        await self.session.refresh(record)
        return self._record_to_read(record)

    async def get_approval_request(self, approval_id: str) -> ApprovalRequestRead | None:
        record = await self.session.get(ApprovalRequestRecord, approval_id)
        if not record:
            return None
        return self._record_to_read(record)

    async def list_approval_requests(
        self, plan_id: str | None = None, status: str | None = None, limit: int = 50
    ) -> list[ApprovalRequestRead]:
        query = select(ApprovalRequestRecord).order_by(ApprovalRequestRecord.created_at.desc())
        if plan_id:
            query = query.where(ApprovalRequestRecord.plan_id == plan_id)
        if status:
            query = query.where(ApprovalRequestRecord.status == status)
        result = await self.session.execute(query.limit(limit))
        return [self._record_to_read(r) for r in result.scalars().all()]

    async def approve(
        self,
        approval_id: str,
        action: ApprovalAction,
        *,
        reviewer_user_id: str | None = None,
        reviewer_username: str | None = None,
    ) -> ApprovalRequestRead:
        record = await self.session.get(ApprovalRequestRecord, approval_id)
        if not record:
            raise ValueError(f"Approval request not found: {approval_id}")
        if record.status != "pending":
            raise ValueError(f"Approval request is already {record.status}")

        plan_record = await self.session.get(ExecutionPlanRecord, record.plan_id)
        if (
            action.approved
            and reviewer_user_id
            and plan_record is not None
            and plan_record.created_by_user_id
            and plan_record.created_by_user_id == reviewer_user_id
        ):
            raise PermissionError("Self-approval of your own execution plan is forbidden")

        record.status = "approved" if action.approved else "rejected"
        record.reviewer = reviewer_username or action.reviewer or ""
        record.approved_by_user_id = reviewer_user_id
        record.reviewed_at = datetime.now(timezone.utc)
        if not record.diff_hash:
            record.diff_hash = compute_diff_hash(record.diff_preview)
        if not action.approved:
            record.rejection_reason = action.rejection_reason or ""

        if plan_record:
            plan_record.approval_status = record.status

        await self.session.commit()
        await self.session.refresh(record)
        return self._record_to_read(record)

    async def reject(
        self,
        approval_id: str,
        reason: str = "",
        reviewer: str = "",
        *,
        reviewer_user_id: str | None = None,
    ) -> ApprovalRequestRead:
        return await self.approve(
            approval_id,
            ApprovalAction(approved=False, rejection_reason=reason, reviewer=reviewer),
            reviewer_user_id=reviewer_user_id,
            reviewer_username=reviewer,
        )

    async def verify_plan_approval(
        self,
        plan_id: str,
        *,
        repository_id: str | None = None,
        diff_preview: str = "",
        base_commit_sha: str | None = None,
    ) -> tuple[bool, str]:
        """Verify plan approval and invalidate if repository, base commit, or diff changed post-approval."""
        plan_record = await self.session.get(ExecutionPlanRecord, plan_id)
        if plan_record is None:
            return False, f"Execution plan not found: {plan_id}"
        if plan_record.approval_status != "approved":
            return False, "Execution plan has not been approved"

        result = await self.session.execute(
            select(ApprovalRequestRecord)
            .where(ApprovalRequestRecord.plan_id == plan_id)
            .order_by(ApprovalRequestRecord.created_at.desc())
        )
        records = list(result.scalars().all())
        if not records:
            return True, "ok"

        latest = records[0]
        if latest.status != "approved":
            return False, f"Approval status is '{latest.status}', not 'approved'"

        if latest.repository_id and repository_id and latest.repository_id != repository_id:
            latest.status = "invalidated"
            plan_record.approval_status = "pending"
            await self.session.commit()
            return False, "Approval invalidated: target repository mismatch"

        if latest.base_commit_sha and base_commit_sha and latest.base_commit_sha != base_commit_sha:
            latest.status = "invalidated"
            plan_record.approval_status = "pending"
            await self.session.commit()
            return False, "Approval invalidated: base commit changed since approval"

        if latest.diff_hash and diff_preview:
            current_hash = compute_diff_hash(diff_preview)
            if latest.diff_hash != current_hash:
                latest.status = "invalidated"
                plan_record.approval_status = "pending"
                await self.session.commit()
                return False, "Approval invalidated: proposed diff was modified after approval"

        return True, "ok"

    def _record_to_read(self, record: ApprovalRequestRecord) -> ApprovalRequestRead:
        return ApprovalRequestRead(
            id=record.id,
            plan_id=record.plan_id,
            diff_preview=record.diff_preview,
            explanation=record.explanation,
            status=record.status,
            reviewer=record.reviewer,
            reviewed_at=record.reviewed_at,
            rejection_reason=record.rejection_reason,
            created_at=record.created_at,
            execution_id=record.execution_id,
        )
