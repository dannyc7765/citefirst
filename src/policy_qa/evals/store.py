"""Where runs and grades are saved, and how they are read back."""

import json
from collections.abc import Iterable
from dataclasses import asdict
from pathlib import Path
from typing import Any

from policy_qa.answer import Outcome
from policy_qa.evals.metrics import Grade, Question, Result, SavedQuote, SavedSentence

RUNS = Path("eval/runs")  # ignored by git
PUBLISHED = Path("eval/results")  # the runs the README reports
AI_GRADES = "grades_ai.jsonl"
HUMAN_GRADES = "grades_human.jsonl"


def append(path: Path, item: Any) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(asdict(item), ensure_ascii=False) + "\n")


def _rows(path: Path) -> Iterable[dict[str, Any]]:
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            yield json.loads(line)


def read_run(folder: Path) -> tuple[dict[str, Any], list[Question]]:
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    return run["settings"], [Question(**question) for question in run["questions"]]


def read_results(folder: Path) -> list[Result]:
    results = []
    for row in _rows(folder / "results.jsonl"):
        sentences = tuple(
            SavedSentence(
                s["text"],
                tuple(SavedQuote(**quote) for quote in s["quotes"]),
                s.get("step", False),
            )
            for s in row["sentences"]
        )
        results.append(
            Result(**{**row, "outcome": Outcome(row["outcome"]), "sentences": sentences})
        )
    return results


def read_grades(path: Path) -> dict[str, Grade]:
    """Grades by question. A later line for the same question replaces the earlier one."""
    return {
        row["id"]: Grade(
            **{
                **row,
                "bad_citations": tuple(row["bad_citations"]),
                "false_unsourced": tuple(row["false_unsourced"]),
            }
        )
        for row in _rows(path)
    }
