"""Keep the highest count seen for each day and each start of the site, then add them up.

python scripts/usage.py now.json usage.json

Someone who asks before and after a restart on one day counts as two askers, so the
total is given as "askers per day", not as unique people.
"""

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any


def merge(saved: dict[str, Any], now: dict[str, Any]) -> dict[str, Any]:
    starts: dict[str, Any] = saved.get("starts", {})
    for day, counts in now["days"].items():
        old = starts.setdefault(day, {}).get(now["boot"], {})
        starts[day][now["boot"]] = {
            key: max(old.get(key, 0), counts.get(key, 0)) for key in sorted({*old, *counts})
        }
    days: dict[str, dict[str, int]] = {}
    for day, boots in sorted(starts.items()):
        total: Counter[str] = Counter()
        for counts in boots.values():
            total.update(counts)
        days[day] = dict(sorted(total.items()))
    return {"questions": sum(d["questions"] for d in days.values()), "days": days, "starts": starts}


if __name__ == "__main__":
    new, path = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2])
    before = json.loads(path.read_text()) if path.exists() else {}
    path.write_text(json.dumps(merge(before, new), indent=1) + "\n")
