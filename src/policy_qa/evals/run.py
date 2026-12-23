"""Ask every question in a file and save the answers.

python -m policy_qa.evals.run eval/emory/dev.csv dev-1

The fake model is used, for free, unless POLICY_QA_MODEL=real. A real run must also
name its limit: --max-cost 0.15. An interrupted run continues where it stopped.
"""

import argparse
import hashlib
import json
import re
import subprocess
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

from policy_qa import answer, chunking, documents, meaning, search, tables
from policy_qa.answer import (
    EFFORT,
    MAX_QUESTION_CHARS,
    MODEL,
    PASSAGES,
    SYSTEM_PROMPT,
    Answer,
    ModelUnavailableError,
    answer_question,
    today_eastern,
)
from policy_qa.chunking import Chunk, chunk_corpus
from policy_qa.documents import DocumentError, load_corpus
from policy_qa.evals import spending
from policy_qa.evals.baseline import answer_without_documents
from policy_qa.evals.metrics import (
    EvaluationError,
    Question,
    Result,
    check_new,
    load_questions,
    make_result,
)
from policy_qa.evals.store import RUNS, append, read_results
from policy_qa.meaning import model_fingerprint, shared
from policy_qa.model import ModelSettingError, cost, is_real, make_client, most_a_question_can_cost
from policy_qa.search import SearchIndex

CORPUS = Path("corpus/emory")
# Version 1's 130 questions, dev.csv and test.csv, are practice questions now.
PRACTICE = ("dev", "test", "practice")
TEST = "test-v2"
FAKE = "fake model: numbers say nothing about real quality"
Ask = Callable[[str, date], Answer]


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


def code_fingerprint() -> str:
    """Changes when anything that can change an answer does, and only then."""
    modules = (answer, chunking, documents, meaning, search, tables)
    code = [Path(str(m.__file__)).read_text(encoding="utf-8") for m in modules]
    return _fingerprint([*code, model_fingerprint()])


def corpus_fingerprint(chunks: Sequence[Chunk]) -> str:
    return _fingerprint(chunk.search_text for chunk in chunks)


def run_questions(
    questions: Sequence[Question],
    index: SearchIndex,
    ask: Ask,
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
        run_file.write_text(
            json.dumps(run, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
    results = read_results(folder)
    done = {result.id for result in results}
    today = date.fromisoformat(settings["today"])
    for question in questions:
        if question.id in done:
            continue
        started = time.perf_counter()
        reply = ask(question.question, today)
        seconds = time.perf_counter() - started
        retrieved = [hit.chunk for hit in index.search(question.question, PASSAGES)]
        result = make_result(question, reply, retrieved, seconds)
        append(folder / "results.jsonl", result)
        results.append(result)
    return results


def cost_ceiling(chunks: Sequence[Chunk], questions: int) -> float:
    """The most a run could cost, if every question got the longest passages."""
    longest = sorted((len(chunk.search_text) for chunk in chunks), reverse=True)[:PASSAGES]
    request = len(SYSTEM_PROMPT) + sum(longest) + MAX_QUESTION_CHARS + 4_000  # API additions
    return questions * most_a_question_can_cost(request)


def run_file(
    path: Path,
    name: str,
    corpus: Path = CORPUS,
    runs: Path = RUNS,
    max_cost: float = 0.0,
    baseline: bool = False,
) -> Path:
    is_test = path.stem == TEST
    if path.stem not in {*PRACTICE, TEST, "attacks"}:
        raise EvaluationError(f"the question file must be one of {PRACTICE}, {TEST} or attacks")
    expected_name = f"{TEST}-baseline" if baseline else TEST
    if (is_test or name.startswith("test")) and (not is_test or name != expected_name):
        raise EvaluationError(f"the test set, and only the test set, is named {expected_name!r}")
    if not re.fullmatch(r"[\w-]+", name):
        raise EvaluationError("use only letters, numbers, - and _ in the run name")
    chunks = chunk_corpus(load_corpus(corpus))
    questions = load_questions(path, chunks)
    if is_test:
        for old in (path.with_name(f"{stem}.csv") for stem in PRACTICE):
            if old.exists():
                check_new(questions, load_questions(old, chunks))
    folder = runs / name
    if is_test:
        check_frozen()
    settings = {
        "model": f"{MODEL}, effort {EFFORT}" if is_real() else FAKE,
        "documents": "none (baseline)" if baseline else "search results",
        "commit": _git("rev-parse", "--short=12", "HEAD"),
        "code": code_fingerprint(),
        "corpus": corpus_fingerprint(chunks),
        "today": today_eastern().isoformat(),
    }
    if (folder / "run.json").exists():
        # A run that is continued keeps the date and commit it started with. The
        # fingerprints still have to match.
        saved = json.loads((folder / "run.json").read_text(encoding="utf-8"))["settings"]
        settings |= {"today": saved["today"], "commit": saved["commit"]}
    ceiling = cost_ceiling(chunks, len(questions))
    if is_real() and ceiling > max_cost:
        raise EvaluationError(
            f"this run costs real money, at most ${ceiling:.2f}. "
            f"To allow it, add --max-cost {ceiling + 0.005:.2f}"
        )
    index, client = SearchIndex(chunks, meaning=shared()), make_client()
    most = cost_ceiling(chunks, 1)

    def ask(question: str, today: date) -> Answer:
        if is_real():
            spending.check(most)
        if baseline:
            reply = answer_without_documents(question, client, today)
        else:
            reply = answer_question(question, index, client, today)
        if is_real():
            spending.add(cost(reply.input_tokens, reply.output_tokens))
        return reply

    run_questions(questions, index, ask, folder, settings)
    return folder


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("questions", type=Path)
    parser.add_argument("name", help="a name for this run")
    parser.add_argument("--corpus", type=Path, default=CORPUS)
    parser.add_argument("--max-cost", type=float, default=0.0, help="dollars, for the real model")
    parser.add_argument("--baseline", action="store_true", help="same model, no documents")
    args = parser.parse_args()
    try:
        folder = run_file(
            args.questions, args.name, args.corpus, max_cost=args.max_cost, baseline=args.baseline
        )
    except ModelUnavailableError as error:
        raise SystemExit(f"The model stopped answering ({error}). Run it again to go on.") from None
    except (EvaluationError, DocumentError, ModelSettingError, OSError) as error:
        raise SystemExit(f"Stopped: {error}") from None
    results = read_results(folder)
    spent = cost(sum(r.input_tokens for r in results), sum(r.output_tokens for r in results))
    answered = sum(result.answered for result in results)
    print(f"{len(results)} questions, {answered} answered, ${spent:.4f}. Saved in {folder}")


if __name__ == "__main__":
    main()
