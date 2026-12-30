"""A tiny in-memory sliding-window rate limiter.

Free and dependency-free. Limits live in the API process, so they reset when it
restarts and aren't shared between processes. That's fine for one server; if we
ever run several, move this to Redis or the database.
"""

import time
from collections import defaultdict, deque

_all: list["RateLimiter"] = []


class RateLimiter:
    def __init__(self, limit: int, window_seconds: float) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        _all.append(self)

    def _trim(self, key: str, now: float) -> deque[float]:
        hits = self._hits[key]
        while hits and now - hits[0] > self.window:
            hits.popleft()
        return hits

    def hit(self, key: str, now: float | None = None) -> bool:
        """Record one attempt. False means the key is over its limit (and nothing is recorded)."""
        now = time.monotonic() if now is None else now
        hits = self._trim(key, now)
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        return True

    def blocked(self, key: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        return len(self._trim(key, now)) >= self.limit

    def clear(self, key: str) -> None:
        self._hits.pop(key, None)

    def reset(self) -> None:
        self._hits.clear()


def reset_all() -> None:
    """For tests."""
    for limiter in _all:
        limiter.reset()
