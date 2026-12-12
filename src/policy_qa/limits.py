"""Limits on how many questions are accepted.

Counts are kept in memory, so a restart resets them. The spending limit in the
Anthropic Console is the backstop that a restart cannot reset.
"""

import ipaddress
import math
import time
from collections import deque
from collections.abc import Callable
from enum import StrEnum
from threading import Lock

HOUR = 3600.0
DAY = 24 * HOUR


class Scope(StrEnum):
    VISITOR = "visitor"
    EVERYONE = "everyone"


class LimitReachedError(RuntimeError):
    def __init__(self, scope: Scope, retry_after: int) -> None:
        super().__init__(scope)
        self.scope = scope
        self.retry_after = retry_after  # seconds


def visitor_key(address: str) -> str:
    """One key per visitor. An IPv6 user controls a whole /64, so it is one key."""
    try:
        ip = ipaddress.ip_address(address.strip())
    except ValueError:
        return "unknown"  # all share one allowance
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped:
            return str(ip.ipv4_mapped)
        return str(ipaddress.IPv6Network((ip.packed, 64), strict=False))
    return str(ip)


class QuestionLimiter:
    """Rolling windows: `per_hour` for each visitor and `per_day` for everyone."""

    def __init__(
        self,
        per_hour: int = 10,
        per_day: int = 200,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._per_hour = per_hour
        self._per_day = per_day
        self._clock = clock
        self._lock = Lock()
        self._everyone: deque[float] = deque()
        self._visitors: dict[str, deque[float]] = {}

    def take(self, visitor: str) -> None:
        """Count one question, or raise LimitReachedError and count nothing."""
        with self._lock:
            now = self._clock()
            _drop_old(self._everyone, now - DAY)
            for key, times in list(self._visitors.items()):
                _drop_old(times, now - HOUR)
                if not times:
                    del self._visitors[key]  # addresses are forgotten after an hour

            mine = self._visitors.get(visitor, deque())
            if len(mine) >= self._per_hour:
                raise LimitReachedError(Scope.VISITOR, math.ceil(HOUR - (now - mine[0])))
            if len(self._everyone) >= self._per_day:
                raise LimitReachedError(Scope.EVERYONE, math.ceil(DAY - (now - self._everyone[0])))
            mine.append(now)
            self._visitors[visitor] = mine
            self._everyone.append(now)


def _drop_old(times: deque[float], cutoff: float) -> None:
    while times and times[0] <= cutoff:
        times.popleft()
