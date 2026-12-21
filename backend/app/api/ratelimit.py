"""Tiny in-process sliding-window rate limiter (single instance; see jobs/scheduler.py note)."""
from __future__ import annotations

import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, limit: int, window_s: float = 60.0, clock=time.monotonic):
        self.limit, self.window_s, self.clock = limit, window_s, clock
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> float:
        """Record a hit. Returns 0 if allowed, else seconds until the next hit is allowed."""
        if self.limit <= 0:
            return 0.0
        now, q = self.clock(), self.hits[key]
        while q and now - q[0] >= self.window_s:
            q.popleft()
        if len(q) >= self.limit:
            return max(self.window_s - (now - q[0]), 0.1)
        q.append(now)
        return 0.0
