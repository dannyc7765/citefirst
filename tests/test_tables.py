import pytest

from policy_qa.answer import Answer, Outcome, Quote, Sentence, Statement, answer_question
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import parse_document
from policy_qa.fake_model import Json, cited, fake_client, message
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
    lines = seen[0]["messages"][0]["content"][0]["source"]["data"].split("\n")
    assert lines == [f"[1.{number}] {piece}" for number, piece in enumerate(PIECES, start=1)]


@pytest.mark.parametrize(
    ("source", "quotes"),
    [
        ("1.5", ["Year | Rate\n2026 | 7%"]),
        ("1.4-1.5", ["Year | Rate\n2025 | 6%\n2026 | 7%"]),
        ("1.4-5", ["Year | Rate\n2025 | 6%\n2026 | 7%"]),
        ("1.3, 1.4", ["Year | Rate\n2025 | 6%"]),
        ("1.5-1.99", ["Rates are fixed.", "Year | Rate\n2026 | 7%"]),
        ("1.6", ["Rates are fixed."]),
        ("1.9", []),
        ("1.5-1.4", []),
    ],
)
def test_quoted_row_shows_its_column_names(source: str, quotes: list[str]) -> None:
    answer = ask(cited("Rates are set.", source))
    assert [q.text for s in answer.sentences for q in s.quotes] == quotes


def test_a_value_from_another_row_is_left_out() -> None:
    assert ask(cited("It is 7%.", "1.4")).outcome is Outcome.NO_CITATION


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
