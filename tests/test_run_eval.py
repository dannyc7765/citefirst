import csv
import json
import shutil
from datetime import date
from pathlib import Path

import httpx2
import pytest

from policy_qa import run_eval
from policy_qa.answer import ModelUnavailableError
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import load_corpus
from policy_qa.evaluation import EvaluationError, load_questions
from policy_qa.fake_model import Json, fake_client, message, quote_top_passage

ROOT = Path(__file__).parents[1]
CORPUS = ROOT / "corpus/placeholder"
DEV = ROOT / "eval/placeholder/dev.csv"
CHUNKS = chunk_corpus(load_corpus(CORPUS))
QUESTIONS = load_questions(DEV, CHUNKS)


def with_unsourced(request: Json) -> httpx2.Response:
    content = quote_top_passage(request).json()["content"]
    return message([*content, {"type": "text", "text": " =Made up."}])


def fill(path: Path, column: str, value: str) -> None:
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    rows[0][column] = value
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def test_run_then_hand_check_then_score(tmp_path: Path) -> None:
    folder = tmp_path / "try"
    run_eval.run_questions(QUESTIONS, CHUNKS, fake_client(with_unsourced), folder, {"model": "x"})
    first = run_eval.score(folder)
    assert "Answers checked:               0 of 11" in first
    assert "'=Made up." in (folder / "check_sentences.csv").read_text(encoding="utf-8-sig")

    fill(folder / "check_answers.csv", "correct", "Yes")
    fill(folder / "check_sentences.csv", "wrong", "yes")
    second = run_eval.score(folder)  # must keep the labels, not write the files again
    assert "Correct, of those checked:     1 of 1 (100%)" in second
    assert "Wrong, of those checked:       1 of 1 (100%)" in second

    fill(folder / "check_sentences.csv", "wrong", "maybe")
    with pytest.raises(EvaluationError, match="yes or no"):
        run_eval.score(folder)


def test_interrupted_run_continues_without_asking_again(tmp_path: Path) -> None:
    calls = 0

    def fail_on_third(request: Json) -> httpx2.Response:
        nonlocal calls
        calls += 1
        return httpx2.Response(400, json={}) if calls == 3 else quote_top_passage(request)

    client = fake_client(fail_on_third)
    with pytest.raises(ModelUnavailableError):
        run_eval.run_questions(QUESTIONS, CHUNKS, client, tmp_path, {})
    with pytest.raises(EvaluationError, match="not finished"):
        run_eval.score(tmp_path)
    results = run_eval.run_questions(QUESTIONS, CHUNKS, client, tmp_path, {})
    assert [result.id for result in results] == [question.id for question in QUESTIONS]
    assert calls == 12  # 11 that reach the model, and the one that failed


def test_run_continued_on_another_day_keeps_its_date(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for day in (date(2027, 1, 9), date(2027, 1, 10)):
        monkeypatch.setattr(run_eval, "today_eastern", lambda day=day: day)
        folder = run_eval.run_file(DEV, "try", CORPUS, tmp_path)
        run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
        assert run["settings"]["today"] == "2027-01-09"


def test_run_with_other_settings_is_refused(tmp_path: Path) -> None:
    client = fake_client(quote_top_passage)
    run_eval.run_questions(QUESTIONS, CHUNKS, client, tmp_path, {"code": "1"})
    with pytest.raises(EvaluationError, match="other code"):
        run_eval.run_questions(QUESTIONS, CHUNKS, client, tmp_path, {"code": "2"})


@pytest.mark.parametrize(
    ("status", "tags", "problem"),
    [(" M x", "frozen-1", "committed"), ("", "v1", "frozen-"), ("", "v1\nfrozen-1", None)],
)
def test_test_set_needs_frozen_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: str, tags: str, problem: str | None
) -> None:
    answers = {"status": status, "tag": tags, "rev-parse": "abc"}
    monkeypatch.setattr(run_eval, "_git", lambda *arguments: answers[arguments[0]])
    path = tmp_path / "test.csv"
    shutil.copy(DEV, path)
    if problem is None:
        assert run_eval.run_file(path, "test", CORPUS, tmp_path / "runs").name == "test"
        return
    with pytest.raises(EvaluationError, match=problem):
        run_eval.run_file(path, "test", CORPUS, tmp_path / "runs")
    assert not (tmp_path / "runs").exists()


@pytest.mark.parametrize(
    ("file", "name"),
    [("test.csv", "try"), ("dev.csv", "test"), ("x.csv", "x"), ("dev.csv", "../x")],
)
def test_file_and_run_names(tmp_path: Path, file: str, name: str) -> None:
    shutil.copy(DEV, tmp_path / file)
    with pytest.raises(EvaluationError):
        run_eval.run_file(tmp_path / file, name, CORPUS, tmp_path / "runs")


def test_shared_pages_stop_the_run(tmp_path: Path) -> None:
    shutil.copy(DEV, tmp_path / "dev.csv")
    shutil.copy(DEV, tmp_path / "test.csv")
    with pytest.raises(EvaluationError, match="both dev and test"):
        run_eval.run_file(tmp_path / "dev.csv", "try", CORPUS, tmp_path / "runs")
