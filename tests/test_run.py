import json
import shutil
from datetime import date
from pathlib import Path

import httpx2
import pytest

from policy_qa.answer import Answer, ModelUnavailableError, Outcome, answer_question
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import load_corpus
from policy_qa.evals import run, spending
from policy_qa.evals.baseline import answer_without_documents
from policy_qa.evals.metrics import EvaluationError, load_questions
from policy_qa.evals.store import read_results
from policy_qa.fake_model import Json, fake_client, message, quote_top_passage
from policy_qa.search import SearchIndex

ROOT = Path(__file__).parents[1]
CORPUS = ROOT / "corpus/placeholder"
DEV = ROOT / "eval/placeholder/dev.csv"
CHUNKS = chunk_corpus(load_corpus(CORPUS))
INDEX = SearchIndex(CHUNKS)
QUESTIONS = load_questions(DEV, CHUNKS)
SETTINGS = {"today": "2026-12-12"}


def test_interrupted_run_continues_without_asking_again(tmp_path: Path) -> None:
    calls = 0

    def fail_on_third(request: Json) -> httpx2.Response:
        nonlocal calls
        calls += 1
        return httpx2.Response(400, json={}) if calls == 3 else quote_top_passage(request)

    client = fake_client(fail_on_third)

    def ask(question: str, today: date) -> Answer:
        return answer_question(question, INDEX, client, today)

    with pytest.raises(ModelUnavailableError):
        run.run_questions(QUESTIONS, INDEX, ask, tmp_path, SETTINGS)
    assert len(read_results(tmp_path)) == 2
    results = run.run_questions(QUESTIONS, INDEX, ask, tmp_path, SETTINGS)
    assert [result.id for result in results] == [question.id for question in QUESTIONS]
    assert read_results(tmp_path) == results
    assert calls == 12  # 11 that reach the model, and the one that failed


def test_run_continued_on_another_day_keeps_its_date(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for day in (date(2027, 1, 9), date(2027, 1, 10)):
        monkeypatch.setattr(run, "today_eastern", lambda day=day: day)
        folder = run.run_file(DEV, "try", CORPUS, tmp_path)
        saved = json.loads((folder / "run.json").read_text(encoding="utf-8"))
        assert saved["settings"]["today"] == "2027-01-09"


def test_run_with_other_code_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run.run_file(DEV, "try", CORPUS, tmp_path)
    monkeypatch.setattr(run, "code_fingerprint", lambda: "changed")
    with pytest.raises(EvaluationError, match="other code"):
        run.run_file(DEV, "try", CORPUS, tmp_path)


def test_real_run_needs_a_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run, "is_real", lambda: True)
    with pytest.raises(EvaluationError, match="costs real money"):
        run.run_file(DEV, "try", CORPUS, tmp_path)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    ("status", "tags", "problem"),
    [(" M x", "frozen-1", "committed"), ("", "v1", "frozen-"), ("", "v1\nfrozen-1", None)],
)
def test_test_set_needs_frozen_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: str, tags: str, problem: str | None
) -> None:
    answers = {"status": status, "tag": tags, "rev-parse": "abc"}
    monkeypatch.setattr(run, "_git", lambda *arguments: answers[arguments[0]])
    path = tmp_path / "test-v2.csv"
    shutil.copy(DEV, path)
    if problem is None:
        assert run.run_file(path, "test-v2", CORPUS, tmp_path / "runs").name == "test-v2"
        return
    with pytest.raises(EvaluationError, match=problem):
        run.run_file(path, "test-v2", CORPUS, tmp_path / "runs")
    assert not (tmp_path / "runs").exists()


@pytest.mark.parametrize(
    ("file", "name", "baseline"),
    [
        ("test-v2.csv", "try", False),
        ("test-v2.csv", "test-v2", True),
        ("test-v2.csv", "test-v2-baseline", False),
        ("test.csv", "test-v2", False),
        ("dev.csv", "test", False),
        ("dev.csv", "test-2", False),
        ("x.csv", "x", False),
        ("dev.csv", "../x", False),
    ],
)
def test_file_and_run_names(tmp_path: Path, file: str, name: str, baseline: bool) -> None:
    shutil.copy(DEV, tmp_path / file)
    with pytest.raises(EvaluationError):
        run.run_file(tmp_path / file, name, CORPUS, tmp_path / "runs", baseline=baseline)


@pytest.mark.parametrize("old", run.PRACTICE)
def test_a_question_used_for_tuning_cannot_be_in_the_new_test(tmp_path: Path, old: str) -> None:
    shutil.copy(DEV, tmp_path / f"{old}.csv")
    shutil.copy(DEV, tmp_path / "test-v2.csv")
    with pytest.raises(EvaluationError, match="already used for tuning"):
        run.run_file(tmp_path / "test-v2.csv", "test-v2", CORPUS, tmp_path / "runs")


def test_paid_calls_stop_at_the_total_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The limit counts every earlier run, and is checked before each call."""
    calls = 0

    def count(request: Json) -> httpx2.Response:
        nonlocal calls
        calls += 1
        return quote_top_passage(request)

    monkeypatch.setattr(spending, "LEDGER", tmp_path / "spent.json")
    monkeypatch.setattr(run, "is_real", lambda: True)
    monkeypatch.setattr(run, "make_client", lambda: fake_client(count))
    most = run.cost_ceiling(CHUNKS, 1)
    spending.add(spending.TOTAL_LIMIT - most * 1.01)  # room for one call
    with pytest.raises(EvaluationError, match="is spent"):
        run.run_file(DEV, "try", CORPUS, tmp_path, max_cost=5)
    assert calls == 1 and spending.spent() <= spending.TOTAL_LIMIT


@pytest.mark.parametrize(
    ("text", "stop", "outcome"),
    [
        ("It is 20.", "end_turn", Outcome.ANSWERED),
        ("NO_ANSWER", "end_turn", Outcome.MODEL_UNSURE),
        ("It is", "max_tokens", Outcome.INCOMPLETE),
        ("", "refusal", Outcome.DECLINED),
    ],
)
def test_baseline_sends_no_documents(text: str, stop: str, outcome: Outcome) -> None:
    seen: list[Json] = []

    def reply(request: Json) -> httpx2.Response:
        seen.append(request)
        return message([{"type": "text", "text": text}], stop)

    answer = answer_without_documents("How long?", fake_client(reply), date(2027, 1, 9))
    assert answer.outcome is outcome
    assert seen[0]["messages"][0]["content"].endswith("Student's question:\nHow long?")
    assert "January 9, 2027" in seen[0]["messages"][0]["content"]
