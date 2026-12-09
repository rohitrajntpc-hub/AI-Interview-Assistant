from collections import deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request


class RateLimiter:
    def __init__(self, limit: int, period: int):
        self.limit = limit
        self.period = period
        self.events: dict[str, deque[float]] = {}
        self.lock = Lock()
        self.last_sweep = 0.0

    def __call__(self, request: Request):
        now = monotonic()
        key = request.client.host if request.client else "unknown"
        with self.lock:
            if now - self.last_sweep >= self.period:
                self.events = {key: events for key, events in self.events.items() if events[-1] > now - self.period}
                self.last_sweep = now
            events = self.events.setdefault(key, deque())
            while events and events[0] <= now - self.period:
                events.popleft()
            if len(events) >= self.limit:
                raise HTTPException(429, "Too many requests. Try again shortly.",
                                    headers={"Retry-After": str(self.period)})
            events.append(now)
