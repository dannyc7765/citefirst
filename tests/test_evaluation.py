import pytest

from policy_qa.answer import Answer, Outcome, Quote, Statement
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import parse_document
from policy_qa.evaluation import unsupported_report, unsupported_sentences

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


def test_report_rates() -> None:
    answers = {
        "q1": answered(("A rule.", (ONE,)), (" Extra one. Extra two.", ())),
        "q2": answered(("Another rule.", (TWO,))),
        "q3": Answer(Outcome.NO_MATCH),
    }
    assert unsupported_sentences(answers) == {("q1", 1): "Extra one.", ("q1", 2): "Extra two."}
    report = unsupported_report(answers, {("q1", 1): True})
    assert (report.sentences, report.unsupported) == (4, 2)
    assert (report.checked, report.wrong) == (1, 1)
    assert report.unsupported_rate == 0.5
    assert report.wrong_rate == 1.0


def test_rates_are_missing_rather_than_zero_without_data() -> None:
    assert unsupported_report({}, {}).unsupported_rate is None
    assert unsupported_report({"q": answered(("X.", ()))}, {}).wrong_rate is None


def test_label_for_a_supported_sentence_is_an_error() -> None:
    with pytest.raises(ValueError, match="not unsupported"):
        unsupported_report({"q": answered(("A rule.", (ONE,)))}, {("q", 0): True})
