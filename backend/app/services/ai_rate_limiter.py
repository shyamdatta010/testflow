"""In-process sliding-window rate limiter protecting AI endpoints from abuse/cost spikes."""

from __future__ import annotations

import math
import time
from collections import defaultdict, deque


class SlidingWindowRateLimiter:
    """Thread/async-loop-local per-key sliding-window rate limiter."""

    def __init__(self, *, max_requests: int, window_seconds: int) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check_and_record(self, key: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self._window_seconds
        bucket = self._buckets[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self._max_requests:
            retry_after = max(1, math.ceil((bucket[0] + self._window_seconds) - now))
            return False, retry_after
        bucket.append(now)
        return True, 0

    def reset(self) -> None:
        self._buckets.clear()

