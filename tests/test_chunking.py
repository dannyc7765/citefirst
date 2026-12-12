from datetime import date
from pathlib import Path

import pytest

from policy_qa.chunking import chunk_corpus, chunk_document, split_long, split_sections
from policy_qa.documents import Document, load_corpus

PLACEHOLDERS = Path(__file__).parents[1] / "corpus" / "placeholder"


def make_document(body: str) -> Document:
    return Document("doc", "Title", "https://example.edu/doc", date(2026, 12, 11), True, body)


def test_sections_carry_their_heading_path() -> None:
    body = "before\n# A\nintro\n## B\nb text\n### C\nc text\n## D ##\nd text"
    assert split_sections(body) == [
        ((), "before"),
        (("A",), "intro"),
        (("A", "B"), "b text"),
        (("A", "B", "C"), "c text"),
        (("A", "D"), "d text"),
    ]


def test_headings_without_text_are_skipped_but_stay_in_the_path() -> None:
    assert split_sections("# A\n\n## B\ntext") == [(("A", "B"), "text")]


def test_hash_signs_that_are_not_headings_stay_in_the_text() -> None:
    body = "# A\n#hashtag\n```\n# a comment\n```\nafter"
    assert split_sections(body) == [(("A",), "#hashtag\n```\n# a comment\n```\nafter")]


@pytest.mark.parametrize(
    "text",
    [
        "one two three four\n\nfive six seven\n\neight",
        "- one two three\n- four five six\n- seven eight nine",
        "One two three. Four five six! Seven eight nine ten?",
        "one two three four five six seven eight nine ten eleven",
        "one  two\tthree four   five six seven",
    ],
)
def test_split_long_respects_the_limit_and_loses_nothing(text: str) -> None:
    pieces = split_long(text, max_words=4)
    assert len(pieces) > 1
    assert all(0 < len(piece.split()) <= 4 for piece in pieces)
    assert "".join(pieces) == text


def test_split_long_prefers_paragraph_breaks() -> None:
    assert split_long("a b c.\n\nd e f.", max_words=5) == ["a b c.\n\n", "d e f."]
    assert split_long("short text", max_words=5) == ["short text"]
    with pytest.raises(ValueError, match="at least 1"):
        split_long("a b", max_words=0)


def test_chunk_ids_are_unique_even_with_repeated_headings() -> None:
    chunks = chunk_document(make_document("# A\n## B\none two three\n## B\nfour"), max_words=2)
    assert [chunk.chunk_id for chunk in chunks] == ["doc:0", "doc:1", "doc:2"]
    assert [chunk.text for chunk in chunks] == ["one two", "three", "four"]


def test_corpus_passages_are_exact_quotes() -> None:
    chunks = chunk_corpus(load_corpus(PLACEHOLDERS))
    assert len({chunk.chunk_id for chunk in chunks}) == len(chunks)
    for chunk in chunks:
        assert chunk.text in chunk.document.body
        assert chunk.headings
