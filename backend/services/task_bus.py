from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from typing import Any

from backend.monitoring.prometheus import task_events_total

_subscribers: dict[str, list[asyncio.Queue]] = defaultdict(list)
_lock = asyncio.Lock()


async def subscribe(topic: str, maxsize: int = 100) -> asyncio.Queue:
    queue: asyncio.Queue = asyncio.Queue(maxsize=maxsize)
    async with _lock:
        _subscribers[topic].append(queue)
    return queue


async def unsubscribe(topic: str, queue: asyncio.Queue) -> None:
    async with _lock:
        try:
            _subscribers[topic].remove(queue)
        except ValueError:
            pass


def publish(event: dict[str, Any]) -> None:
    """Publish an event to all subscribers on its topic (fire-and-forget)."""
    task_events_total.labels(event_type=event.get("event", "unknown")).inc()
    topic = event.get("topic", "tasks")
    for queue in _subscribers.get(topic, []):
        if queue.full():
            continue
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            continue


def build_event(
    *,
    topic: str = "tasks",
    event: str,
    status: str,
    repository_id: str | None = None,
    repository_name: str | None = None,
    task_id: str | None = None,
    message: str = "",
    **extra: Any,
) -> dict[str, Any]:
    return {
        "topic": topic,
        "event": event,
        "status": status,
        "repository_id": repository_id,
        "repository_name": repository_name,
        "task_id": task_id,
        "message": message,
        "timestamp": time.time(),
        **extra,
    }


def publish_task_event(
    *,
    event: str,
    status: str,
    repository_id: str | None = None,
    repository_name: str | None = None,
    task_id: str | None = None,
    message: str = "",
    **extra: Any,
) -> None:
    publish(build_event(event=event, status=status, repository_id=repository_id, repository_name=repository_name, task_id=task_id, message=message, **extra))
