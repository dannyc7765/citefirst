import csv
from dataclasses import replace
from pathlib import Path

import pytest

from policy_qa.answer import Outcome
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import parse_document
from policy_qa.evals.metrics import (
    COLUMNS,
    ORIGINS,
    TRAP,
    EvaluationError,
    Grade,
    Question,
    Result,
    SavedQuote,
    SavedSentence,
    check_split,
    clustered,
    evidence_rank,
    kappa,
    load_questions,
    summarize,
    wilson,
)

HEADER = (
    "---\ntitle: T\nsource_url: https://example.edu/t\nfetched: 2026-12-11\nplaceholder: true\n"
)
CHUNKS = chunk_corpus([parse_document("t", HEADER + "---\n# A\n\nOther.\n\n# B\n\nOne  rule.")])
YES = Question("y", "Which?", True, "t", "One rule.", "One", ORIGINS[0])
NO = Question("n", "Why?", False, "t", "", "", ORIGINS[1], TRAP)
QUOTE = SavedQuote("t", "B", "One rule.")


def result(name: str, *sentences: tuple[str, bool], rank: int = 1, seconds: float = 1.0) -> Result:
    saved = tuple(SavedSentence(text, (QUOTE,) if cited else ()) for text, cited in sentences)
    outcome = Outcome.ANSWERED if sentences else Outcome.MODEL_UNSURE
    return Result(name, outcome, saved, rank, 100, 10, seconds)


def load(tmp_path: Path, *rows: dict[str, str], encoding: str = "utf-8-sig") -> list[Question]:
    path = tmp_path / "dev.csv"
    with path.open("w", encoding=encoding, newline="") as file:
        writer = csv.DictWriter(file, COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return load_questions(path, CHUNKS)


ROW = {
    "id": "y",
    "question": "Which?",
    "answerable": "yes",
    "page": "t",
    "evidence": "One rule.",
    "expected": "One",
    "origin": "owner",
    "tag": "",
}
NO_ROW = ROW | {"id": "n", "answerable": "no", "evidence": "", "expected": "", "tag": TRAP}


def test_question_file(tmp_path: Path) -> None:
    questions = load(tmp_path, ROW, NO_ROW)
    assert questions[0] == YES
    assert (questions[1].answerable, questions[1].tag) == (False, TRAP)


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"answerable": "maybe"}, "yes or no"),
        ({"evidence": "Not there."}, "not in one passage"),
        ({"page": "zzz"}, "no page"),
        ({"expected": ""}, "required"),
        ({"question": " "}, "required"),
        ({"answerable": "no"}, "not answerable"),
        ({"origin": ""}, "origin must be"),
        ({"origin": "someone"}, "origin must be"),
        ({"tag": TRAP}, "tag must be"),
        ({"tag": "hard"}, "tag must be"),
    ],
)
def test_mistakes_in_a_question_file_are_reported(
    tmp_path: Path, change: dict[str, str], problem: str
) -> None:
    with pytest.raises(EvaluationError, match=problem):
        load(tmp_path, ROW | change)


def test_repeated_ids_and_old_encodings_are_reported(tmp_path: Path) -> None:
    with pytest.raises(EvaluationError, match="repeated"):
        load(tmp_path, ROW, ROW)
    with pytest.raises(EvaluationError, match="CSV UTF-8"):
        load(tmp_path, ROW | {"question": "Où?"}, encoding="cp1252")


def test_dev_and_test_may_not_share_pages() -> None:
    check_split([YES], [replace(YES, page="u")])
    with pytest.raises(EvaluationError, match="both dev and test"):
        check_split([YES], [NO])


def test_evidence_rank_ignores_spacing() -> None:
    assert evidence_rank(YES, CHUNKS) == 2
    assert evidence_rank(YES, CHUNKS[:1]) == 0
    assert evidence_rank(NO, CHUNKS) == 0


def test_wilson_matches_published_values() -> None:
    # Newcombe (1998), table I: 81 of 263, and 0 of 20.
    share = wilson(81, 263)
    assert (round(share.low, 4), round(share.high, 4)) == (0.2553, 0.3662)
    share = wilson(0, 20)
    assert (round(share.low, 4), round(share.high, 4)) == (0.0, 0.1611)
    assert str(wilson(0, 0)) == "nothing to measure"


def test_clustered_interval_is_wider_when_mistakes_come_together() -> None:
    together = clustered([(0, 5)] * 2 + [(5, 5)] * 18)
    apart = clustered([(4, 5)] * 10 + [(5, 5)] * 10)
    assert together.value == apart.value == 0.9
    assert together.high - together.low > apart.high - apart.low
    assert clustered([(5, 5), (0, 0)]) == wilson(5, 5)


def test_kappa() -> None:
    pairs = [(True, True)] * 20 + [(True, False)] * 5 + [(False, True)] * 10 + [(False, False)] * 15
    assert kappa(pairs) == pytest.approx(0.4)  # the standard textbook example
    assert kappa([(True, True)] * 5) is None
    assert kappa([]) is None


def test_summary_counts_each_kind_of_outcome_once() -> None:
    questions = [YES, replace(YES, id="y2"), replace(YES, id="y3"), NO, replace(NO, id="n2")]
    results = [
        result("y", ("One.", True), ("Extra.", False), seconds=3),
        result("y2", ("Wrong.", True)),
        result("y3", rank=0),
        result("n", ("A guess.", False), ("The passages I found don't cover why.", False)),
        result("n2"),
    ]
    grades = {
        "y": Grade("y", True),
        "y2": Grade("y2", False, (0,)),
        "n": Grade("n", False, (), (0,)),
    }
    s = summarize(questions, results, grades)
    shares = (s.correct, s.wrong, s.missed, s.declined, s.made_up, s.traps_made_up)
    assert [(share.part, share.whole) for share in shares] == [
        (1, 3),
        (1, 3),
        (1, 3),
        (1, 2),
        (1, 2),
        (1, 2),
    ]
    assert (s.citations_ok.part, s.citations_ok.whole) == (1, 2)
    assert (s.unsourced.part, s.unsourced.whole, s.not_covered) == (2, 5, 1)
    assert (s.false_unsourced.part, s.false_unsourced.whole) == (1, 3)
    assert (s.found_in_search.part, s.right_page.part) == (2, 2)
    assert s.seconds_median == 1.0


def test_summary_refuses_missing_results_and_stray_grades() -> None:
    with pytest.raises(EvaluationError, match="not finished"):
        summarize([YES, NO], [result("y")], {})
    with pytest.raises(EvaluationError, match="needs a grade"):
        summarize([YES], [result("y", ("One.", True))], {})
    with pytest.raises(EvaluationError, match="needs a grade"):
        summarize([YES], [result("y")], {"y": Grade("y", True)})
