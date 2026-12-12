"""Anonymous daily counts, so that real use can be reported honestly.

Only numbers leave this module. To count askers, it keeps a keyed hash of each
address in memory. The key is random, is never shown, and is thrown away with the
hashes when the day ends or the server restarts. No question is kept.

A restart sets the counts to zero, so each one carries a `boot` label. A scheduled job
(.github/workflows/usage.yml) saves them every hour. Counts can be too low, not too high.
"""

import hashlib
import secrets
from collections import Counter
from collections.abc import Callable
from datetime import date
from threading import Lock
from typing import Any

from policy_qa.answer import today_eastern

DAYS_KEPT = 7


class UsageCounter:
    def __init__(self, today: Callable[[], date] = today_eastern) -> None:
        self._today = today
        self._lock = Lock()
        self._boot = secrets.token_hex(4)
        self._day = today()
        self._key = secrets.token_bytes(32)
        self._askers: set[bytes] = set()
        self._days: dict[date, Counter[str]] = {}

    def add(self, visitor: str, result: str) -> None:
        with self._lock:
            day = self._today()
            if day != self._day:
                self._day, self._key, self._askers = day, secrets.token_bytes(32), set()
            self._askers.add(hashlib.blake2b(visitor.encode(), key=self._key).digest())
            counts = self._days.setdefault(day, Counter())
            counts["questions"] += 1
            counts[result] += 1
            counts["askers"] = len(self._askers)
            for old in sorted(self._days)[:-DAYS_KEPT]:
                del self._days[old]

    def report(self) -> dict[str, Any]:
        with self._lock:
            days = {day.isoformat(): dict(counts) for day, counts in sorted(self._days.items())}
            return {"boot": self._boot, "days": days}
