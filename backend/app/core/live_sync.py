"""In-process SSE hub for near-real-time LAN query invalidation."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

# Mirrors frontend CROSS_TAB_DOMAIN_KEYS — receivers invalidate these React Query prefixes.
LIVE_DOMAIN_KEYS: tuple[list[str], ...] = (
    ["preferences"],
    ["workload"],
    ["dashboard"],
    ["teachers"],
    ["courses"],
    ["programs"],
    ["batches"],
    ["sections"],
    ["course-type-tags"],
    ["terms"],
    ["batch-advisors"],
    ["electives"],
    ["departments"],
    ["ranks"],
    ["audit"],
)

_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

# Paths that should not trigger a broadcast (SSE itself, health, docs).
_SKIP_PATH_SUFFIXES = (
    "/live/events",
    "/auth/login",
    "/health",
    "/docs",
    "/redoc",
    "/openapi.json",
)


class LiveSyncHub:
    """Fan-out invalidate messages to connected EventSource clients."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self._lock = asyncio.Lock()

    async def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=64)
        async with self._lock:
            self._subscribers.add(queue)
        return queue

    async def unsubscribe(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        async with self._lock:
            self._subscribers.discard(queue)

    def publish(self, keys: list[list[str]] | None = None) -> None:
        """Non-blocking publish; safe to call from sync request handlers."""
        payload = {
            "type": "invalidate",
            "keys": keys if keys is not None else [list(k) for k in LIVE_DOMAIN_KEYS],
        }
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        loop.call_soon_threadsafe(self._broadcast, payload)

    def _broadcast(self, payload: dict[str, Any]) -> None:
        dead: list[asyncio.Queue[dict[str, Any]]] = []
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                # Drop oldest then retry once so slow clients don't stall the hub.
                try:
                    queue.get_nowait()
                    queue.put_nowait(payload)
                except Exception:
                    dead.append(queue)
        for queue in dead:
            self._subscribers.discard(queue)

    async def stream(self, *, keepalive_s: float = 25.0) -> AsyncIterator[str]:
        queue = await self.subscribe()
        try:
            yield _sse_data({"type": "connected"})
            while True:
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=keepalive_s)
                    yield _sse_data(message)
                except TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            await self.unsubscribe(queue)


def _sse_data(payload: dict[str, Any]) -> str:
    return f"data: {json.dumps(payload, separators=(',', ':'))}\n\n"


live_sync_hub = LiveSyncHub()


def should_broadcast_mutation(method: str, path: str) -> bool:
    if method.upper() not in _MUTATING_METHODS:
        return False
    normalized = path.rstrip("/") or "/"
    for suffix in _SKIP_PATH_SUFFIXES:
        if normalized.endswith(suffix.rstrip("/")) or suffix in normalized:
            return False
    return True


def keys_for_api_path(path: str) -> list[list[str]]:
    """Narrow invalidate keys from the request path when possible."""
    lower = path.lower()
    mapping: list[tuple[str, list[list[str]]]] = [
        ("/preferences", [["preferences"], ["workload"], ["audit"], ["dashboard"]]),
        ("/workload", [["workload"], ["audit"], ["dashboard"]]),
        ("/teachers", [["teachers"], ["audit"], ["dashboard"]]),
        ("/faculty", [["teachers"], ["audit"]]),
        ("/audit", [["audit"]]),
        ("/departments", [["departments"], ["teachers"], ["audit"]]),
        ("/courses", [["courses"], ["preferences"], ["audit"]]),
        ("/programs", [["programs"], ["batches"], ["sections"], ["audit"]]),
        ("/batches", [["batches"], ["sections"], ["audit"]]),
        ("/sections", [["sections"], ["preferences"], ["audit"]]),
        (
            "/course-type-tags",
            [["course-type-tags"], ["preferences"], ["audit"]],
        ),
        ("/terms", [["terms"], ["preferences"], ["workload"], ["audit"]]),
        ("/batch-advisors", [["batch-advisors"], ["audit"]]),
        ("/electives", [["electives"], ["audit"]]),
        ("/ranks", [["ranks"], ["teachers"], ["audit"]]),
        ("/imports", [list(k) for k in LIVE_DOMAIN_KEYS]),
        ("/system", [list(k) for k in LIVE_DOMAIN_KEYS]),
    ]
    for needle, keys in mapping:
        if needle in lower:
            return keys
    return [list(k) for k in LIVE_DOMAIN_KEYS]
