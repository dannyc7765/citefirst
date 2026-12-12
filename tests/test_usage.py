import sys
from datetime import date
from pathlib import Path
from typing import Any

from policy_qa.usage import DAYS_KEPT, UsageCounter

sys.path.append(str(Path(__file__).parents[1] / "scripts"))
from usage import merge  # noqa: E402


def test_askers_are_counted_per_day_and_forgotten() -> None:
    today = date(2027, 1, 11)
    counter = UsageCounter(lambda: today)
    for visitor in ("a", "a", "b"):
        counter.add(visitor, "answered")
    first_key = counter._key
    today = date(2027, 1, 12)
    counter.add("a", "dont_know")
    assert counter.report()["days"] == {
        "2027-01-11": {"questions": 3, "answered": 3, "askers": 2},
        "2027-01-12": {"questions": 1, "dont_know": 1, "askers": 1},
    }
    assert counter._key != first_key and len(counter._askers) == 1


def test_old_days_are_dropped_and_each_start_has_its_own_label() -> None:
    today = date(2027, 1, 1)
    counter = UsageCounter(lambda: today)
    for day in range(1, DAYS_KEPT + 4):
        today = date(2027, 1, day)
        counter.add("a", "answered")
    assert len(counter.report()["days"]) == DAYS_KEPT
    assert counter.report()["boot"] != UsageCounter().report()["boot"]


def test_saved_counts_survive_restarts_and_repeats() -> None:
    def seen(boot: str, questions: int) -> dict[str, Any]:
        return {"boot": boot, "days": {"2027-01-11": {"questions": questions, "askers": 1}}}

    saved: dict[str, Any] = {}
    for report in (seen("a", 2), seen("a", 5), seen("a", 5), seen("b", 1)):
        saved = merge(saved, report)
    assert saved["questions"] == 6
    assert saved["days"]["2027-01-11"] == {"questions": 6, "askers": 2}
