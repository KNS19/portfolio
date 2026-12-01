import time
from collections import defaultdict, deque

# Counts live in memory, so they reset on restart and are per process. Move to Redis for several instances.


class RateLimiter:
    def __init__(self, per_hour: int, per_day_global: int, clock=time.monotonic):
        self.per_hour = per_hour
        self.per_day_global = per_day_global
        self.clock = clock
        self._hits: dict[str, deque] = defaultdict(deque)
        self._day_start = clock()
        self._day_count = 0

    def check(self, ip: str) -> str | None:
        now = self.clock()
        if now - self._day_start >= 86400:
            self._day_start, self._day_count = now, 0
        if self._day_count >= self.per_day_global:
            return "global"
        hits = self._hits[ip]
        while hits and now - hits[0] >= 3600:
            hits.popleft()
        if len(hits) >= self.per_hour:
            return "ip"
        hits.append(now)
        self._day_count += 1
        return None


def client_ip(request, trust_proxy: bool) -> str:
    if trust_proxy:
        fwd = request.headers.get("x-forwarded-for", "")
        if fwd:
            # right-most entry is appended by our own proxy; entries to its left are client-controlled
            return fwd.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"
