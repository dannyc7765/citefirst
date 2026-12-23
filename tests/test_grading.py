"""The AI grader, the hand-grading page and the report. No test calls a real model."""

import json
import shutil
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient

from policy_qa.evals import ai_grader, hand_grade, report, run
from policy_qa.evals.ai_grader import Budget, grade_run, grading_text, read_grade
from policy_qa.evals.metrics import EvaluationError, Grade, Question
from policy_qa.evals.store import AI_GRADES, HUMAN_GRADES, append, read_grades, read_results
from policy_qa.fake_model import Json, fake_client, message
from tests.test_metrics import NO, YES, result

ROOT = Path(__file__).parents[1]
CORPUS = ROOT / "corpus/placeholder"
DEV = ROOT / "eval/placeholder/dev.csv"


def verdict(**change: Any) -> str:
    good = {"reason": "Fine.", "correct": True, "bad_citations": [], "false_unsourced": []}
    return json.dumps(good | change)


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return run.run_file(DEV, "try", CORPUS, tmp_path)


def test_grader_sees_the_reference_and_numbered_sentences() -> None:
    answer = result("y", ("One.", True), ("Extra.", False))
    text = grading_text(YES, answer, {"t": "PAGE"}, "2026-12-12")
    assert "CAN be answered. Reference answer: One" in text
    assert '[0] One.\n    quote: "One rule."\n[1] Extra.\n    no quotes' in text
    assert "CANNOT be answered" in grading_text(NO, answer, {"t": "PAGE"}, "2026-12-12")


def test_grader_sees_every_page_the_answer_quotes() -> None:
    """It once saw only the expected page, and called true quotes from others made up."""
    elsewhere = replace(YES, page="u")
    text = grading_text(elsewhere, result("y", ("One.", True)), {"t": "T", "u": "U"}, "x")
    assert "<source_page>\nU\n" in text and "<source_page>\nT\n" in text
    text = grading_text(YES, result("y", ("One.", True)), {"t": "T", "u": "U"}, "x")
    assert text.count("<source_page>") == 1


def test_grade_is_checked_against_the_answer() -> None:
    answer = result("y", ("One.", True), ("Extra.", False))
    # The grader put sentence 1 under the wrong heading. It is still flagged.
    assert read_grade(answer, verdict(bad_citations=[0, 1])) == Grade(
        "y", True, (0,), (1,), "Fine."
    )
    with pytest.raises(EvaluationError, match="does not exist"):
        read_grade(answer, verdict(bad_citations=[2]))


def test_grading_a_run_saves_each_grade_and_continues(folder: Path) -> None:
    calls = 0

    def reply(request: Json) -> httpx2.Response:
        nonlocal calls
        calls += 1
        assert request["model"] == ai_grader.GRADER
        return message([{"type": "text", "text": verdict()}])

    answered = [r.id for r in read_results(folder) if r.answered]
    with pytest.raises(EvaluationError, match="could pass"):
        grade_run(fake_client(reply), folder, CORPUS, Budget(0.04))  # room for one call
    assert 0 < len(read_grades(folder / AI_GRADES)) < len(answered)
    grade_run(fake_client(reply), folder, CORPUS, Budget(1.0))
    assert list(read_grades(folder / AI_GRADES)) == answered
    assert calls == len(answered)


def test_a_cut_off_grade_is_an_error(folder: Path) -> None:
    client = fake_client(lambda _: message([{"type": "text", "text": "{"}], "max_tokens"))
    with pytest.raises(EvaluationError, match="stopped early"):
        grade_run(client, folder, CORPUS, Budget(1.0))


def test_known_cases_are_valid() -> None:
    """The self-test file must match the pages, or its known grades mean nothing."""
    cases = json.loads((ROOT / "eval/grader-cases.json").read_text(encoding="utf-8"))
    for case in cases:
        question = Question(**case["question"], origin="owner")
        page = (ROOT / f"corpus/emory/{question.page}.md").read_text(encoding="utf-8")
        assert question.evidence in page
        quoted = case.get("quoted_page", question.page)
        page = (ROOT / f"corpus/emory/{quoted}.md").read_text(encoding="utf-8")
        assert all(quote in page for _, quotes in case["answer"] for quote in quotes)


def test_self_test_counts_mistakes() -> None:
    client = fake_client(lambda _: message([{"type": "text", "text": verdict()}]))
    path = ROOT / "eval/grader-cases.json"
    cases = json.loads(path.read_text(encoding="utf-8"))
    fine = {"correct": True, "bad_citations": [], "false_unsourced": []}
    expected = sum(case["grade"] != fine for case in cases)
    mistakes = ai_grader.self_test(client, path, ROOT / "corpus/emory", Budget(5.0))
    assert mistakes == expected > 0


def test_hand_grading_is_blind_and_saves(folder: Path) -> None:
    for answer in read_results(folder):
        if answer.answered:
            append(folder / AI_GRADES, Grade(answer.id, False, (0,), (), "SECRET REASON"))
    finished: list[bool] = []
    client = TestClient(hand_grade.create_app(folder, CORPUS, lambda: finished.append(True)))
    assert "Grade answers" in client.get("/").text
    shown = client.get("/items")
    assert "SECRET" not in shown.text and "reason" not in shown.text
    ids = [item["id"] for item in shown.json()["items"]]
    assert client.post("/grade", json={"id": "zzz"}).status_code == 400
    assert client.post("/grade", json={"id": ids[0], "correct": 1}).status_code == 400
    for name in ids:
        client.post("/grade", json={"id": name, "correct": True, "quotes_ok": name != ids[0]})
    assert finished == [True]
    grades = read_grades(folder / HUMAN_GRADES)
    assert grades[ids[0]].bad_citations == (0,)
    assert not grades[ids[1]].bad_citations
    assert client.get("/items").json()["done"] == sorted(ids)


def test_hand_grading_sample_is_fixed_and_skips_refusals() -> None:
    results = [result(f"q{n}", ("One.", True)) for n in range(80)] + [result("idk")]
    chosen = hand_grade.sample(results)
    assert len(chosen) == 50 and chosen == hand_grade.sample(list(reversed(results)))
    assert "idk" not in {r.id for r in chosen}


def test_report_is_made_from_the_files(folder: Path, tmp_path: Path) -> None:
    first, *others = [answer.id for answer in read_results(folder) if answer.answered]
    for name in (first, *others):
        append(folder / AI_GRADES, Grade(name, name != first, (), (), "Why not."))
    for name in ("test", "test-baseline", "attacks", "test-v2", "attacks-v2"):
        shutil.copytree(folder, tmp_path / "published" / name)
    readme, details = report.update(
        tmp_path / "published",
        f"before\n{report.START_2}\n{report.END_2}\n{report.START}\nold\n{report.END}\nafter",
    )
    assert readme.startswith("before\n") and readme.endswith("\nafter") and "old" not in readme
    assert "Not yet checked by a person" in readme
    assert "CiteFirst, version 2 |" in readme and "CiteFirst, version 1 |" in readme
    second = report.version_2(tmp_path / "published")[1]
    assert second and "Why not." in second and "version 1" not in second
    shutil.rmtree(tmp_path / "published/attacks-v2")
    assert "Not run on this version" in (report.version_2(tmp_path / "published")[1] or "")
    shutil.rmtree(tmp_path / "published/test-v2")
    assert report.NOT_MEASURED in report.version_2(tmp_path / "published")[0]
    assert "Why not." in details and "Why not." not in readme

    test = tmp_path / "published/test"
    for name in (first, *others):
        append(test / HUMAN_GRADES, Grade(name, name != first))
    readme, _ = report.update(tmp_path / "published", readme)
    assert "The owner graded 11 random answers" in readme and "kappa 1.00" in readme
