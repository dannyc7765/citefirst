"""One limit for every paid evaluation call together, kept across runs.

The owner set it for version 2: a hard stop at 1 dollar in total. Each call is checked
before it is made, against the most that call could cost.
"""

import json
from pathlib import Path

from policy_qa.evals.metrics import EvaluationError

TOTAL_LIMIT = 1.00
LEDGER = Path("eval/runs/spent.json")


def spent(ledger: Path | None = None) -> float:
    ledger = ledger or LEDGER
    if not ledger.exists():
        return 0.0
    return float(json.loads(ledger.read_text(encoding="utf-8"))["dollars"])


def check(most: float, ledger: Path | None = None) -> None:
    """Refuse a call that could take the total past the limit."""
    used = spent(ledger)
    if used + most > TOTAL_LIMIT:
        raise EvaluationError(
            f"${used:.4f} of the ${TOTAL_LIMIT:.2f} total is spent, and the next call could pass it"
        )


def add(dollars: float, ledger: Path | None = None) -> None:
    ledger = ledger or LEDGER
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text(json.dumps({"dollars": spent(ledger) + dollars}) + "\n", encoding="utf-8")
