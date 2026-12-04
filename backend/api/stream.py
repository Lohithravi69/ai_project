from __future__ import annotations

import asyncio
import json
from typing import AsyncGenerator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from backend.security.deps import get_current_user
from backend.services.task_bus import subscribe, unsubscribe

router = APIRouter(prefix="/api", tags=["stream"])

HEARTBEAT_SECONDS = 15.0


async def event_stream() -> AsyncGenerator[str, None]:
    queue = await subscribe("tasks")
    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=HEARTBEAT_SECONDS)
                yield f"data: {json.dumps(event, default=str)}\n\n"
            except asyncio.TimeoutError:
                yield ": ping\n\n"
    finally:
        await unsubscribe("tasks", queue)


@router.get("/tasks/stream", dependencies=[Depends(get_current_user)])
async def tasks_stream():
    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
