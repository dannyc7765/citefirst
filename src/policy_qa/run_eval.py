"""Run the evaluation questions through the app, and score a finished run.

It uses the fake model unless the settings in `policy_qa.model` say otherwise.
How to use it is in eval/README.md.
"""

import argparse
import csv
import hashlib
import json
import re
import subprocess
from collections.abc import Iterable, Sequence
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

import anthropic

from policy_qa.answer import (
    EFFORT,
    MAX_QUESTION_CHARS,
    MODEL,
    PASSAGES,
    SYSTEM_PROMPT,
    ModelUnavailableError,
    Outcome,
    answer_question,
    today_eastern,
)
from policy_qa.chunking import Chunk, chunk_corpus
from policy_qa.documents import DocumentError, load_corpus
from policy_qa.evaluation import (
    EvaluationError,
    Question,
    Result,
    SavedQuote,
    SavedSentence,
    SentenceId,
    check_split,
    load_questions,
    make_result,
    read_csv,
    read_yes_no,
    report,
    unsupported_sentences,
)
from policy_qa.model import (
    ModelSettingError,
    cost,
    is_real,
    make_client,
    most_a_question_can_cost,
)
from policy_qa.search import SearchIndex

RUNS = Path("eval/runs")
FAKE = "fake model: numbers say nothing about real quality"
ANSWER_COLUMNS = ["id", "question", "answerable", "expected", "answer", "quotes", "correct"]
SENTENCE_COLUMNS = ["id", "sentence_number", "question", "page", "answer", "sentence", "wrong"]


def _git(*arguments: str) -> str:
    done = subprocess.run(["git", *arguments], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def check_frozen() -> None:
    """The test set may run only on committed, tagged code."""
    if _git("status", "--porcelain"):
        raise EvaluationError("the test set needs all work committed first")
    if not any(tag.startswith("frozen-") for tag in _git("tag", "--points-at", "HEAD").split()):
        raise EvaluationError("the test set needs a tag starting with 'frozen-' on this commit")


def _fingerprint(texts: Iterable[str]) -> str:
    return hashlib.sha256("\0".join(texts).encode()).hexdigest()[:16]


def _result_from_json(line: str) -> Result:
    data = json.loads(line)
    sentences = tuple(
        SavedSentence(s["text"], tuple(SavedQuote(**quote) for quote in s["quotes"]))
        for s in data.pop("sentences")
    )
    return Result(**{**data, "outcome": Outcome(data["outcome"]), "sentences": sentences})


def _read_results(folder: Path) -> list[Result]:
    path = folder / "results.jsonl"
    if not path.exists():
        return []
    return [_result_from_json(line) for line in path.read_text(encoding="utf-8").splitlines()]


def run_questions(
    questions: Sequence[Question],
    chunks: Sequence[Chunk],
    client: anthropic.Anthropic,
    folder: Path,
    settings: dict[str, Any],
) -> list[Result]:
    """Ask every question not asked yet, saving each result as it arrives."""
    run_file = folder / "run.json"
    run = {"settings": settings, "questions": [asdict(question) for question in questions]}
    if run_file.exists():
        if json.loads(run_file.read_text(encoding="utf-8")) != run:
            raise EvaluationError(f"{folder} holds a run with other code, pages or questions")
    else:
        folder.mkdir(parents=True, exist_ok=True)
        run_file.write_text(json.dumps(run, indent=1, ensure_ascii=False), encoding="utf-8")

    today = date.fromisoformat(settings["today"]) if "today" in settings else None
    index = SearchIndex(chunks)
    results = _read_results(folder)
    done = {result.id for result in results}
    with (folder / "results.jsonl").open("a", encoding="utf-8", newline="\n") as file:
        for question in questions:
            if question.id in done:
                continue
            answer = answer_question(question.question, index, client, today)
            retrieved = [hit.chunk for hit in index.search(question.question, PASSAGES)]
            result = make_result(question, answer, retrieved)
            file.write(json.dumps(asdict(result), ensure_ascii=False) + "\n")
            file.flush()
            results.append(result)
    return results


def _safe_cell(value: object) -> str:
    """Stop Excel from reading text such as "- one" or "=..." as a formula."""
    text = str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


def _write_sheet(path: Path, columns: list[str], rows: Iterable[Sequence[object]]) -> None:
    if path.exists():
        return  # it may hold hand-check labels
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(columns)
        writer.writerows([_safe_cell(value) for value in row] for row in rows)


def write_sheets(folder: Path, questions: Sequence[Question], results: Sequence[Result]) -> None:
    by_id = {question.id: question for question in questions}
    texts = {r.id: " ".join(sentence.text for sentence in r.sentences) for r in results}
    answers = []
    for result in results:
        if result.answered:
            question = by_id[result.id]
            quotes = dict.fromkeys(
                f"{quote.text} [{quote.page}: {quote.section}]"
                for sentence in result.sentences
                for quote in sentence.quotes
            )
            can = "yes" if question.answerable else "no"
            answers.append(
                (result.id, question.question, can, question.expected, texts[result.id])
                + ("\n".join(quotes), "")
            )
    _write_sheet(folder / "check_answers.csv", ANSWER_COLUMNS, answers)
    sentences = [
        (name, number, by_id[name].question, by_id[name].page, texts[name], text, "")
        for (name, number), text in unsupported_sentences(results).items()
    ]
    _write_sheet(folder / "check_sentences.csv", SENTENCE_COLUMNS, sentences)


def read_labels(folder: Path) -> tuple[dict[str, bool], dict[SentenceId, bool]]:
    """Read the filled-in rows. Rows left empty count as not checked."""
    correct: dict[str, bool] = {}
    path = folder / "check_answers.csv"
    for row in read_csv(path, ANSWER_COLUMNS):
        if row["id"] in correct:
            raise EvaluationError(f"{path}: {row['id']} is there twice")
        if row["correct"]:
            correct[row["id"]] = read_yes_no(row["correct"], f"{path}, {row['id']}")
    wrong: dict[SentenceId, bool] = {}
    path = folder / "check_sentences.csv"
    for row in read_csv(path, SENTENCE_COLUMNS):
        where = f"{path}, {row['id']} sentence {row['sentence_number']}"
        if not row["sentence_number"].isdecimal():
            raise EvaluationError(f"{where}: the sentence number was changed")
        key = (row["id"], int(row["sentence_number"]))
        if key in wrong:
            raise EvaluationError(f"{where} is there twice")
        if row["wrong"]:
            wrong[key] = read_yes_no(row["wrong"], where)
    return correct, wrong


def score(folder: Path) -> str:
    run_file = folder / "run.json"
    if not run_file.exists():
        raise EvaluationError(f"there is no run in {folder}")
    run = json.loads(run_file.read_text(encoding="utf-8"))
    questions = [Question(**question) for question in run["questions"]]
    results = _read_results(folder)
    if len(results) < len(questions):
        raise EvaluationError("the run is not finished")
    write_sheets(folder, questions, results)
    settings = ", ".join(f"{name}: {value}" for name, value in run["settings"].items())
    text = f"{settings}\n\n{report(questions, results, *read_labels(folder))}"
    if run["settings"]["model"] == FAKE:
        return text
    spent = cost(sum(r.input_tokens for r in results), sum(r.output_tokens for r in results))
    return f"{text}\nCost: ${spent:.4f}"


def cost_ceiling(chunks: Sequence[Chunk], questions: int) -> float:
    """The most a run could cost, if every question got the longest passages."""
    longest = sorted((len(chunk.search_text) for chunk in chunks), reverse=True)[:PASSAGES]
    request = len(SYSTEM_PROMPT) + sum(longest) + MAX_QUESTION_CHARS + 4_000  # API additions
    return questions * most_a_question_can_cost(request)


def run_file(path: Path, name: str, corpus: Path, runs: Path = RUNS, max_cost: float = 0.0) -> Path:
    is_test = path.stem == "test"
    if path.stem not in {"dev", "test", "attacks"}:
        raise EvaluationError("the question file must be named dev.csv, test.csv or attacks.csv")
    if is_test != (name == "test"):
        raise EvaluationError("the test set, and only the test set, uses the run name 'test'")
    if not re.fullmatch(r"[\w-]+", name):
        raise EvaluationError("use only letters, numbers, - and _ in the run name")
    chunks = chunk_corpus(load_corpus(corpus))
    questions = load_questions(path, chunks)
    other = path.with_name("dev.csv" if is_test else "test.csv")
    if other.exists() and path.stem != "attacks":
        check_split(questions, load_questions(other, chunks))
    if is_test:
        check_frozen()
    settings = {
        "model": f"{MODEL}, effort {EFFORT}" if is_real() else FAKE,
        "commit": _git("rev-parse", "--short=12", "HEAD"),
        "code": _fingerprint(
            file.read_text(encoding="utf-8") for file in sorted(Path(__file__).parent.glob("*.py"))
        ),
        "passages": _fingerprint(chunk.search_text for chunk in chunks),
    }
    folder = runs / name
    # A run that is continued on another day keeps the date it started with.
    settings["today"] = today_eastern().isoformat()
    if (folder / "run.json").exists():
        saved = json.loads((folder / "run.json").read_text(encoding="utf-8"))["settings"]
        settings["today"] = saved.get("today", settings["today"])
    ceiling = cost_ceiling(chunks, len(questions))
    if is_real() and ceiling > max_cost:
        raise EvaluationError(
            f"this run costs real money, at most ${ceiling:.2f}. "
            f"To allow it, add --max-cost {ceiling + 0.005:.2f}"
        )
    run_questions(questions, chunks, make_client(), folder, settings)
    return folder


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="ask every question")
    run.add_argument("questions", type=Path)
    run.add_argument("name", help="a name for this run")
    run.add_argument("--corpus", type=Path, default=Path("corpus/placeholder"))
    run.add_argument("--max-cost", type=float, default=0.0, help="dollars, for the real model")
    scoring = commands.add_parser("score", help="score a run, with any hand-check labels")
    scoring.add_argument("name")
    args = parser.parse_args()
    try:
        if args.command == "run":
            folder = run_file(args.questions, args.name, args.corpus, max_cost=args.max_cost)
        else:
            folder = RUNS / args.name
        print(score(folder))
    except ModelUnavailableError as error:
        raise SystemExit(f"The model stopped answering ({error}). Run it again to go on.") from None
    except (EvaluationError, DocumentError, ModelSettingError, OSError) as error:
        raise SystemExit(f"Stopped: {error}") from None
    print(f"\nHand-check files: {folder}")


if __name__ == "__main__":
    main()
