from dataclasses import replace
from pathlib import Path

import pytest

from policy_qa.answer import Answer, Outcome, Quote, Statement
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import parse_document
from policy_qa.evaluation import (
    COLUMNS,
    EXTRA_COLUMNS,
    ORIGINS,
    TRAP,
    EvaluationError,
    Question,
    Result,
    UnsupportedReport,
    check_split,
    load_questions,
    make_result,
    report,
    unsupported_report,
    unsupported_sentences,
)

HEADER = (
    "---\ntitle: T\nsource_url: https://example.edu/t\nfetched: 2026-12-11\nplaceholder: true\n"
)
CHUNK = chunk_corpus([parse_document("t", HEADER + "---\nOne rule. Two rule.")])[0]
ONE, TWO = Quote(CHUNK, "One rule."), Quote(CHUNK, "Two rule.")


def answered(*parts: tuple[str, tuple[Quote, ...]]) -> Answer:
    return Answer(Outcome.ANSWERED, tuple(Statement(text, quotes) for text, quotes in parts))


def sentences(answer: Answer) -> list[tuple[str, int]]:
    return [(sentence.text, len(sentence.quotes)) for sentence in answer.sentences]


def test_sentence_partly_cited_counts_as_supported() -> None:
    answer = answered(("Per the page, ", ()), ("it is due April 8", (ONE,)), (". Ask them.", ()))
    assert sentences(answer) == [("Per the page, it is due April 8.", 1), ("Ask them.", 0)]


def test_uncited_text_is_split_and_spacing_is_not_a_sentence() -> None:
    answer = answered(("Due May 1.", (ONE,)), (" ", ()), ("Fees apply! 20 is the max.\nOk", ()))
    assert sentences(answer) == [
        ("Due May 1.", 1),
        ("Fees apply!", 0),
        ("20 is the max.", 0),
        ("Ok", 0),
    ]


def test_a_shared_full_stop_does_not_lend_its_source() -> None:
    answer = answered(("Made up", ()), (". It is due.", (ONE,)))
    assert sentences(answer) == [("Made up.", 0), ("It is due.", 1)]


def test_sentence_keeps_all_its_quotes_once() -> None:
    answer = answered(("Both ", (ONE,)), ("apply ", (ONE, TWO)), ("here.", (TWO,)))
    assert answer.sentences[0].quotes == (ONE, TWO)


def test_abbreviations() -> None:
    answer = answered(("The U.S. Department decides by 5 p.m. on Friday.", ()))
    assert len(answer.sentences) == 1
    # Must split: a missed split here would hide an unsupported sentence.
    answer = answered(("You must live in the U.S.", (ONE,)), (" Students pay $5.", ()))
    assert [count for _, count in sentences(answer)] == [1, 0]


@pytest.mark.parametrize("extra", ["$50 is charged.", "“Fees” apply.", "- Fees apply.", "École."])
def test_unsupported_sentence_starting_with_a_symbol_is_not_hidden(extra: str) -> None:
    answer = answered(("It is due May 1.", (ONE,)), (f" {extra}", ()))
    assert sentences(answer) == [("It is due May 1.", 1), (extra, 0)]


def question(name: str, answerable: bool = True, page: str = "t") -> Question:
    evidence, expected = ("One rule.", "One") if answerable else ("", "")
    return Question(name, "What is the rule?", answerable, page, evidence, expected)


def result(name: str, answer: Answer) -> Result:
    return make_result(question(name), answer, [CHUNK])


MIXED = result("q1", answered(("A rule.", (ONE,)), (" Extra one. Extra two.", ())))
CITED = result("q2", answered(("Another rule.", (TWO,))))
UNKNOWN = result("q3", Answer(Outcome.NO_MATCH))


def test_unsupported_counts() -> None:
    results = [MIXED, CITED, UNKNOWN]
    assert unsupported_sentences(results) == {("q1", 1): "Extra one.", ("q1", 2): "Extra two."}
    assert unsupported_report(results, {("q1", 1): True}) == UnsupportedReport(4, 2, 1, 1)


def test_label_for_a_supported_sentence_is_an_error() -> None:
    with pytest.raises(EvaluationError, match="not unsupported"):
        unsupported_report([CITED], {("q2", 0): True})


@pytest.mark.parametrize(
    ("unsupported", "checked", "wrong", "strict"),
    [
        (0, 0, 0, False),
        (19, 19, 0, False),
        (19, 19, 1, True),
        (20, 20, 2, False),
        (20, 20, 3, True),
        (21, 20, 3, None),
    ],
)
def test_strict_mode_rule(unsupported: int, checked: int, wrong: int, strict: bool | None) -> None:
    assert UnsupportedReport(99, unsupported, checked, wrong).strict_mode is strict


def test_report_counts_each_group_separately() -> None:
    questions = [question("q1"), question("q2", page="other"), question("q3", answerable=False)]
    text = report(questions, [MIXED, CITED, UNKNOWN], {"q1": False}, {})
    assert "Search found the evidence:     2 of 2 (100%)" in text
    assert "Answers citing the right page: 1 of 2 (50%)" in text
    assert 'Said "I don\'t know":           1 of 1 (100%)' in text
    assert "Answers checked:               1 of 2 (50%)" in text
    assert "Correct, of those checked:     0 of 1 (0%)" in text
    assert "Wrong, of those checked:       nothing to measure" in text
    assert "not decided until all are checked" in text


def test_report_refuses_missing_results_and_stray_labels() -> None:
    with pytest.raises(EvaluationError, match="not finished"):
        report([question("q1"), question("q2")], [MIXED], {}, {})
    with pytest.raises(EvaluationError, match="without an answer"):
        report([question("q3")], [UNKNOWN], {"q3": True}, {})


def load(tmp_path: Path, *rows: str, encoding: str = "utf-8-sig") -> list[Question]:
    path = tmp_path / "dev.csv"
    path.write_text("\n".join([",".join(COLUMNS), *rows]), encoding=encoding)
    return load_questions(path, [CHUNK])


def test_question_file(tmp_path: Path) -> None:
    rows = load(tmp_path, "a,Which?,Yes,t,One rule.,One", "b,Parking?,no,,,")
    assert rows[0] == Question("a", "Which?", True, "t", "One rule.", "One")
    assert rows[1].answerable is False


@pytest.mark.parametrize(
    ("row", "problem"),
    [
        ("a,Q,yes,t,Three rule.,x", "not in one passage"),
        ("a,Q,yes,u,One rule.,x", "no page 'u'"),
        ("a,Q,yes,t,,x", "are required"),
        ("a,Q,no,t,One rule.,", "not answerable"),
        ("a,Q,maybe,t,,", "yes or no"),
        (",Q,no,,,", "id and question"),
        ("a,Q,no", "number of columns"),
        ("a,Q,no,,,\na,Q,no,,,", "repeated ids: a"),
        ("", "no questions"),
    ],
)
def test_mistakes_in_a_question_file_are_reported(tmp_path: Path, row: str, problem: str) -> None:
    with pytest.raises(EvaluationError, match=problem):
        load(tmp_path, row)


@pytest.mark.parametrize(
    ("end", "problem"),
    [
        (",no,,,,,", "origin must be"),
        (",no,,,,me,", "origin must be"),
        (",no,,,,owner,hard", "tag must be"),
        (",yes,t,One rule.,One,owner,inference trap", "tag must be"),
    ],
)
def test_origin_and_tag_are_checked(tmp_path: Path, end: str, problem: str) -> None:
    path = tmp_path / "dev.csv"
    header = ",".join([*COLUMNS, *EXTRA_COLUMNS])
    path.write_text(f"{header}\na,Which?,no,,,,owner,inference trap", encoding="utf-8")
    question = load_questions(path, [CHUNK])[0]
    assert (question.origin, question.tag) == ("owner", "inference trap")
    path.write_text(f"{header}\na,Which?{end}", encoding="utf-8")
    with pytest.raises(EvaluationError, match=problem):
        load_questions(path, [CHUNK])


def test_report_splits_by_origin_and_counts_traps() -> None:
    answer = answered(("One rule.", (ONE,)))
    questions = [
        replace(question("a"), origin=ORIGINS[0]),
        replace(question("b", answerable=False), origin=ORIGINS[2], tag=TRAP),
    ]
    text = report(questions, [result("a", answer), result("b", answer)], {"a": True}, {})
    owner, ai = text.split("Origin: ")[1:]
    assert owner.startswith("owner\n") and "Correct, of those checked:     1 of 1" in owner
    assert 'Not, said "I don\'t know":      0 of 1' in ai
    assert "Of these, inference traps:     0 of 1" in text


def test_file_saved_in_an_old_encoding_is_reported(tmp_path: Path) -> None:
    with pytest.raises(EvaluationError, match="CSV UTF-8"):
        load(tmp_path, "a,What\u2019s due?,no,,,", encoding="cp1252")


def test_dev_and_test_may_not_share_pages() -> None:
    no_page = question("q", answerable=False, page="")
    check_split([question("a"), no_page], [question("b", page="u"), no_page])
    with pytest.raises(EvaluationError, match="both dev and test: t"):
        check_split([question("a")], [question("b", answerable=False)])
