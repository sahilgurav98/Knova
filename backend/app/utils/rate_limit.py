import time
from collections import defaultdict, deque
from threading import Lock


class PerUserRateLimiter:
    def __init__(self, max_requests_per_minute: int = 30):
        self.max_requests = max(1, max_requests_per_minute)
        self.window_seconds = 60.0
        self._buckets: dict[int, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow_request(self, user_id: int) -> tuple[bool, int]:
        now = time.monotonic()
        with self._lock:
            q = self._buckets[user_id]
            while q and (now - q[0]) >= self.window_seconds:
                q.popleft()
            if len(q) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - q[0])) + 1)
                return False, retry_after
            q.append(now)
            return True, 0


user_rate_limiter = PerUserRateLimiter()