import pytest

from policy_qa.answer import Answer, Outcome, Quote, Sentence, Statement, answer_question
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import parse_document
from policy_qa.fake_model import Json, cited_piece, cited_text, fake_client, message
from policy_qa.search import SearchIndex
from policy_qa.tables import repeat_column_names

TABLE = (
    "Rates changed. See below.\n\nYear | Rate\n--- | ---\n2025 | 6%\n2026 | 7%\n\nRates are fixed."
)
HEADER = (
    "---\ntitle: T\nsource_url: https://example.edu/t\nfetched: 2026-12-11\nplaceholder: true\n"
)
CHUNKS = chunk_corpus([parse_document("t", f"{HEADER}---\n# Rates\n{TABLE}")])
PIECES = [
    "Rates changed.",
    "See below.",
    "Year | Rate",
    "2025 | 6%",
    "2026 | 7%",
    "Rates are fixed.",
]


def ask(*content: Json, seen: list[Json] | None = None) -> Answer:
    def reply(request: Json) -> object:
        if seen is not None:
            seen.append(request)
        return message(list(content))

    return answer_question("What is the rate?", SearchIndex(CHUNKS), fake_client(reply))  # type: ignore[arg-type]


def test_cut_table_repeats_its_column_names() -> None:
    parts = ["Intro.\n\nA | B\n--- | ---\n1 | 2\n", "3 | 4\n\nText.", "5 | 6"]
    parts.append("C | D\n--- | ---\n7 | 8")
    assert repeat_column_names(parts) == [
        parts[0],
        "A | B\n--- | ---\n3 | 4\n\nText.",
        "5 | 6",
        parts[3],
    ]


def test_table_passage_is_sent_row_by_row() -> None:
    seen: list[Json] = []
    ask(seen=seen)
    source = seen[0]["messages"][0]["content"][0]["source"]
    assert source["type"] == "content"
    assert [block["text"] for block in source["content"]] == PIECES


@pytest.mark.parametrize(
    ("start", "end", "quote"),
    [
        (4, 5, "Year | Rate\n2026 | 7%"),
        (3, 5, "Year | Rate\n2025 | 6%\n2026 | 7%"),
        (2, 4, "Year | Rate\n2025 | 6%"),
        (4, 6, "Year | Rate\n2026 | 7%\nRates are fixed."),
        (5, 6, "Rates are fixed."),
    ],
)
def test_quoted_row_shows_its_column_names(start: int, end: int, quote: str) -> None:
    answer = ask(cited_piece("It is 7%.", 0, PIECES[start:end], start))
    assert [q.text for q in answer.sentences[0].quotes] == [quote]


@pytest.mark.parametrize(
    "block",
    [
        cited_piece("x", 0, ["2026 | 9%"], 4),
        cited_piece("x", 0, ["2026 | 7%"], 3),
        cited_piece("x", 0, ["2026 | 7%"], 99),
        cited_piece("x", 0, ["2026 | 7%"], -2),
        cited_piece("x", 0, [], 4),
        cited_text("x", 0, TABLE, 0, 14),
    ],
    ids=["changed value", "other row", "past the end", "negative", "empty", "wrong kind"],
)
def test_row_quotes_that_do_not_match_are_rejected(block: Json) -> None:
    assert ask(block).outcome is Outcome.NO_CITATION


def test_unsourced_copy_of_a_sourced_sentence_is_dropped() -> None:
    quote = Quote(CHUNKS[0], "2026 | 7%")
    answer = Answer(
        Outcome.ANSWERED,
        (
            Statement("The rate is 7%. ", ()),
            Statement("The rate is 7%", (quote,)),
            Statement(". The rate is 8%.", ()),
        ),
    )
    assert answer.sentences == (
        Sentence("The rate is 7%.", (quote,)),
        Sentence("The rate is 8%.", ()),
    )
    assert answer.text == "The rate is 7%. The rate is 8%."
