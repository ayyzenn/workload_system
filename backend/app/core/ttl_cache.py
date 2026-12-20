"""Tiny process-local TTL cache for expensive read endpoints."""

from __future__ import annotations

import threading
import time
from typing import Any, Hashable


class TtlCache:
    """Thread-safe in-memory cache with per-entry TTL."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: dict[Hashable, tuple[float, Any]] = {}

    def get(self, key: Hashable) -> Any | None:
        now = time.monotonic()
        with self._lock:
            item = self._items.get(key)
            if item is None:
                return None
            expires_at, value = item
            if expires_at <= now:
                self._items.pop(key, None)
                return None
            return value

    def set(self, key: Hashable, value: Any, *, ttl_s: float) -> None:
        if ttl_s <= 0:
            return
        with self._lock:
            self._items[key] = (time.monotonic() + ttl_s, value)

    def invalidate(self, key: Hashable) -> None:
        with self._lock:
            self._items.pop(key, None)

    def invalidate_prefix(self, prefix: str) -> None:
        """Drop keys whose string form starts with ``prefix``."""
        with self._lock:
            dead = [
                key
                for key in self._items
                if str(key).startswith(prefix)
            ]
            for key in dead:
                self._items.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


# Shared caches for hot read paths under multi-user LAN load.
preference_board_cache = TtlCache()
workload_generate_cache = TtlCache()

BOARD_CACHE_TTL_S = 12.0
GENERATE_CACHE_TTL_S = 20.0


def invalidate_preference_derived_caches() -> None:
    """Clear caches that must refresh after Preferences mutations."""
    preference_board_cache.clear()
    workload_generate_cache.clear()
