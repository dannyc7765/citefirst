"""How an answer is cut into sentences, and which of them count as having a source."""

import pytest

from policy_qa.answer import Answer, Outcome, Quote, Statement, says_not_covered
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import parse_document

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


@pytest.mark.parametrize("extra", ["$50 is charged.", "“Fees” apply.", "École."])
def test_unsupported_sentence_starting_with_a_symbol_is_not_hidden(extra: str) -> None:
    answer = answered(("It is due May 1.", (ONE,)), (f" {extra}", ()))
    assert sentences(answer) == [("It is due May 1.", 1), (extra, 0)]


@pytest.mark.parametrize("marker", ["NEXT", "Next steps:", "**What to do next**"])
def test_steps_lose_their_bullets_and_the_marker_is_not_shown(marker: str) -> None:
    answer = answered(("Yes.", (ONE,)), (f"\n{marker}\n- Ask first.\n2) Then go.", (TWO,)))
    assert [(s.text, s.step) for s in answer.sentences] == [
        ("Yes.", False),
        ("Ask first.", True),
        ("Then go.", True),
    ]


def test_a_sentence_is_never_shown_twice() -> None:
    answer = answered(("Ask first.", (ONE,)), ("\nNEXT\n- Ask first.", (TWO,)))
    assert sentences(answer) == [("Ask first.", 1)]


@pytest.mark.parametrize(
    ("sentence", "expected"),
    [
        ("The passages I found don't cover fees.", True),
        ("However, the passages I found don’t cover fees.", True),
        ("The fee is $5.", False),
        ("The passages I found say the fee is $5.", False),
    ],
)
def test_not_covered_wording(sentence: str, expected: bool) -> None:
    assert says_not_covered(sentence) is expected
