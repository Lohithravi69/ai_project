from __future__ import annotations

import asyncio

import pytest

from backend.services.task_bus import build_event, publish, subscribe, unsubscribe


@pytest.mark.asyncio
async def test_publish_delivers_event_to_subscriber():
    queue = await subscribe("tasks")
    try:
        publish(build_event(event="started", status="scanning", repository_id="r1", repository_name="a/b"))
        event = await asyncio.wait_for(queue.get(), timeout=1.0)
        assert event["event"] == "started"
        assert event["status"] == "scanning"
        assert event["repository_id"] == "r1"
        assert event["repository_name"] == "a/b"
        assert "timestamp" in event
    finally:
        await unsubscribe("tasks", queue)


@pytest.mark.asyncio
async def test_unsubscribe_stops_delivery():
    queue = await subscribe("tasks")
    await unsubscribe("tasks", queue)
    publish(build_event(event="progress", status="scanning", message="x"))
    assert queue.empty()
