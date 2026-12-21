"""Simple in-memory sliding-window rate limiter and secret-redacting log filter."""

from __future__ import annotations

import logging
import re
import threading
import time
from collections import defaultdict, deque


class SlidingWindowRateLimiter:
    """Thread-safe per-key sliding-window rate limiter (requests per 60 seconds)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit_per_minute: int) -> bool:
        if limit_per_minute <= 0:
            return True
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            bucket = self._events[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= limit_per_minute:
                return False
            bucket.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


rate_limiter = SlidingWindowRateLimiter()

_SECRET_PATTERN = re.compile(
    r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*|"
    r"(AIza[0-9A-Za-z\-_]{20,})|"
    r"(conf_[A-Za-z0-9\-_]{16,})|"
    r"(password[\"']?\s*[:=]\s*[\"']?)([^\"',\s}]+)",
    re.IGNORECASE,
)


class SecretRedactingFilter(logging.Filter):
    """Ensure bearer tokens, API keys, passwords, and confirmation IDs aren't logged."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _redact(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {
                    k: _redact(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
            elif isinstance(record.args, tuple):
                record.args = tuple(
                    _redact(a) if isinstance(a, str) else a for a in record.args
                )
        return True


def _redact(text: str) -> str:
    def _sub(match: re.Match[str]) -> str:
        if match.group(1):
            return f"{match.group(1)}[REDACTED]"
        if match.group(2):
            return "[REDACTED_API_KEY]"
        if match.group(3):
            return "conf_[REDACTED]"
        if match.group(4):
            return f"{match.group(4)}[REDACTED]"
        return "[REDACTED]"

    return _SECRET_PATTERN.sub(_sub, text)
