"""Rules that must hold for any text, checked with generated examples (Hypothesis)."""

from datetime import date
from pathlib import Path

import httpx2
from hypothesis import given, settings
from hypothesis import strategies as st

from policy_qa.answer import (
    Answer,
    Outcome,
    QuestionError,
    Quote,
    Statement,
    answer_question,
    clean_question,
)
from policy_qa.chunking import Chunk, chunk_corpus, chunk_document, split_long
from policy_qa.documents import Document, load_corpus
from policy_qa.fake_model import Json, fake_client, message
from policy_qa.search import SearchIndex, tokenize

words = st.text(alphabet="abc .\n|#-?!é", max_size=300)
EMORY = chunk_corpus(load_corpus(Path(__file__).parents[1] / "corpus/emory"))
INDEX = SearchIndex(EMORY)


def document(body: str) -> Document:
    return Document("d", "T", "https://example.edu", date(2026, 12, 12), True, body)


@given(words, st.integers(1, 30))
def test_cutting_a_text_loses_nothing(text: str, limit: int) -> None:
    pieces = split_long(text, limit)
    assert "".join(pieces) == text
    assert all(len(piece.split()) <= limit for piece in pieces)


@given(words, st.integers(1, 30))
def test_every_passage_line_is_on_the_page(text: str, limit: int) -> None:
    """The app quotes passages, so a passage may never hold words the page doesn't."""
    for chunk in chunk_document(document(text), limit):
        assert chunk.text.strip()
        assert all(line.strip() in text for line in chunk.text.split("\n"))


@given(st.lists(st.tuples(words, st.booleans()), max_size=6))
def test_no_words_of_an_answer_are_hidden(parts: list[tuple[str, bool]]) -> None:
    """Text without a source must be shown as such. It may only vanish as a repeat."""
    quote = Quote(EMORY[0], "q")
    answer = Answer(
        Outcome.ANSWERED, tuple(Statement(text, (quote,) if cited else ()) for text, cited in parts)
    )
    shown = " ".join(sentence.text for sentence in answer.sentences)
    for text, _ in parts:
        for word in text.split():
            if any(character.isalnum() for character in word):
                assert word.strip(".|#-?!") in shown


@given(st.text(max_size=600))
def test_cleaning_a_question_never_crashes_and_removes_hidden_characters(text: str) -> None:
    try:
        cleaned = clean_question(text)
    except QuestionError:
        return
    assert cleaned and len(cleaned) <= 500
    assert "​" not in cleaned and "‮" not in cleaned


@given(st.text(alphabet="abcdefghij klmnop", max_size=60), st.integers(1, 20))
def test_search_returns_at_most_k_and_only_matches(query: str, k: int) -> None:
    hits = INDEX.search(query, k)
    assert len(hits) <= k
    assert [hit.score for hit in hits] == sorted((hit.score for hit in hits), reverse=True)
    assert all(hit.score > 0 for hit in hits)
    assert tokenize(query) or not hits


citations = st.fixed_dictionaries(
    {
        "type": st.sampled_from(["char_location", "content_block_location"]),
        "document_index": st.integers(-2, 12),
        "cited_text": st.one_of(st.text(max_size=20), st.just(EMORY[0].text[:30])),
        "document_title": st.none(),
        "start_char_index": st.integers(-5, 400),
        "end_char_index": st.integers(-5, 400),
        "start_block_index": st.integers(-2, 12),
        "end_block_index": st.integers(-2, 12),
    }
)


@settings(max_examples=200, deadline=None)
@given(st.lists(citations, max_size=4))
def test_a_quote_the_page_does_not_hold_is_never_shown(cited: list[Json]) -> None:
    """Whatever positions and words the model claims, only real page text gets through."""

    def reply(_: Json) -> httpx2.Response:
        return message([{"type": "text", "text": "Rule.", "citations": cited}])

    answer = answer_question("honors program gpa", INDEX, fake_client(reply))
    for sentence in answer.sentences:
        for quote in sentence.quotes:
            assert _on_the_page(quote.text, quote.chunk)


def _on_the_page(text: str, chunk: Chunk) -> bool:
    return all(line in chunk.document.body for line in text.split("\n"))
