"""A page for grading answers by hand, without seeing the AI grader's grades.

python -m policy_qa.evals.hand_grade eval/results/test

It picks 50 answers at random (always the same 50), shows them one at a time and
saves each grade at once, so it can be closed and continued. It runs only on this
computer. `scripts/grade.cmd` starts it with a double click.
"""

import argparse
import random
import webbrowser
from collections.abc import Callable
from pathlib import Path
from threading import Timer
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from policy_qa.documents import load_corpus
from policy_qa.evals.metrics import EvaluationError, Grade, Question, Result
from policy_qa.evals.store import HUMAN_GRADES, append, read_grades, read_results, read_run

SAMPLE = 50
SEED = 20270111
PAGE = Path(__file__).with_name("hand_grade.html")


def sample(results: list[Result], size: int = SAMPLE) -> list[Result]:
    """Only real answers need a person: "I don't know" is scored without judgment."""
    answered = sorted((r for r in results if r.answered), key=lambda r: r.id)
    return random.Random(SEED).sample(answered, min(size, len(answered)))


def item(question: Question, result: Result, url: str) -> dict[str, Any]:
    """What the person sees. Nothing here comes from the AI grader."""
    return {
        "id": question.id,
        "question": question.question,
        "answerable": question.answerable,
        "expected": question.expected,
        "evidence": question.evidence,
        "url": url,
        "sentences": [
            {"text": s.text, "quotes": [quote.text for quote in s.quotes]} for s in result.sentences
        ],
    }


def create_app(folder: Path, corpus: Path, finished: Callable[[], None] = lambda: None) -> FastAPI:
    _, questions = read_run(folder)
    by_id = {question.id: question for question in questions}
    urls = {document.doc_id: document.source_url for document in load_corpus(corpus)}
    chosen = sample(read_results(folder))
    items = [item(by_id[r.id], r, urls.get(by_id[r.id].page, "")) for r in chosen]
    sentences = {r.id: r.sentences for r in chosen}
    path = folder / HUMAN_GRADES
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/", response_class=HTMLResponse)
    def home() -> str:
        return PAGE.read_text(encoding="utf-8")

    @app.get("/items")
    def get_items() -> dict[str, Any]:
        return {"items": items, "done": sorted(read_grades(path))}

    @app.post("/grade")
    def save(grade: dict[str, Any]) -> dict[str, int]:
        name = grade.get("id")
        if name not in sentences or not all(
            isinstance(grade.get(key), bool) for key in ("correct", "quotes_ok")
        ):
            raise HTTPException(400, "bad grade")
        # The person judges the quotes of an answer together, so a "no" marks the
        # answer, not one sentence: it is stored on its first sentence with a quote.
        first = next((n for n, s in enumerate(sentences[name]) if s.quotes), None)
        bad = () if grade["quotes_ok"] or first is None else (first,)
        note = str(grade.get("note", ""))[:500]
        append(path, Grade(name, grade["correct"], bad, (), note))
        left = len(sentences.keys() - read_grades(path).keys())
        if not left:
            finished()
        return {"left": left}

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Grade answers by hand, in the browser.")
    parser.add_argument("folder", type=Path, nargs="?", default=Path("eval/results/test"))
    parser.add_argument("--corpus", type=Path, default=Path("corpus/emory"))
    parser.add_argument("--port", type=int, default=8010)
    args = parser.parse_args()
    server: list[uvicorn.Server] = []

    def finished() -> None:
        Timer(2, lambda: setattr(server[0], "should_exit", True)).start()

    try:
        app = create_app(args.folder, args.corpus, finished)
    except (EvaluationError, OSError) as error:
        raise SystemExit(f"Stopped: {error}") from None
    config = uvicorn.Config(app, host="127.0.0.1", port=args.port, log_level="warning")
    server.append(uvicorn.Server(config))
    address = f"http://127.0.0.1:{args.port}"
    print(f"Grading page: {address}  (close this window to stop; your grades are saved)")
    Timer(1, lambda: webbrowser.open(address)).start()
    server[0].run()


if __name__ == "__main__":
    main()
