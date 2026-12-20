"""Server-Sent Events for near-real-time LAN query invalidation."""

from __future__ import annotations

from fastapi import APIRouter, Request
from starlette.responses import StreamingResponse

from app.core.live_sync import live_sync_hub

router = APIRouter(prefix="/live", tags=["live"])


@router.get(
    "/events",
    summary="Live invalidate stream (SSE)",
    response_class=StreamingResponse,
)
async def live_events(request: Request) -> StreamingResponse:
    """
    Push ``invalidate`` events after successful mutations so LAN clients
    can refetch Preferences / Faculty / Audit / Workload immediately.
    """

    async def event_stream():
        async for chunk in live_sync_hub.stream():
            if await request.is_disconnected():
                break
            yield chunk

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
