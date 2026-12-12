import math
from datetime import date
from pathlib import Path

import pytest

from policy_qa.chunking import Chunk, chunk_corpus
from policy_qa.documents import Document, load_corpus
from policy_qa.search import SearchIndex, tokenize

PLACEHOLDERS = Path(__file__).parents[1] / "corpus" / "placeholder"


def make_chunks(*texts: str) -> list[Chunk]:
    # The title is a stopword, so it adds nothing to search.
    document = Document("doc", "the", "https://example.edu/doc", date(2026, 12, 11), True, "x")
    return [Chunk(f"doc:{i}", document, (), text) for i, text in enumerate(texts)]


def test_tokenize_drops_punctuation_and_question_words_and_matches_plurals() -> None:
    assert tokenize("What are the Pass/Fail policies?") == ["pass", "fail", "policy"]
    assert tokenize("reports classes") == ["report", "class"]
    assert tokenize("thesis campus pass gas") == ["thesis", "campus", "pass", "gas"]


def test_score_matches_hand_calculation() -> None:
    hits = SearchIndex(make_chunks("fox fox", "dog"), k1=1.2, b=0.75).search("fox")
    idf = math.log(1 + 1.5 / 1.5)
    norm = 1.2 * (1 - 0.75 + 0.75 * 2 / 1.5)
    assert len(hits) == 1
    assert hits[0].score == pytest.approx(idf * 2 * 2.2 / (2 + norm))


def test_rarer_words_count_more() -> None:
    hits = SearchIndex(make_chunks("fox cat", "fox dog", "fox bird")).search("fox dog")
    assert hits[0].chunk.chunk_id == "doc:1"


def test_ties_keep_corpus_order_and_k_limits_results() -> None:
    index = SearchIndex(make_chunks("fox", "fox", "fox"))
    assert [hit.chunk.chunk_id for hit in index.search("fox", k=2)] == ["doc:0", "doc:1"]


@pytest.mark.parametrize("query", ["zebra", "", "what is the", "???"])
def test_no_shared_words_means_no_hits(query: str) -> None:
    assert SearchIndex(make_chunks("fox", "dog")).search(query) == []


def test_bad_arguments() -> None:
    with pytest.raises(ValueError, match="no passages"):
        SearchIndex([])
    with pytest.raises(ValueError, match="at least 1"):
        SearchIndex(make_chunks("fox")).search("fox", k=0)


def test_headings_are_searchable() -> None:
    document = make_chunks("x")[0].document
    chunk = Chunk("doc:0", document, ("Honors", "Deadline"), "Due April 8.")
    assert SearchIndex([chunk]).search("honors deadline")


# A smoke test on made-up documents, not an evaluation of the app.
SAMPLE_QUESTIONS = [
    ("How many courses do I need for the CS major?", "cs-major", "Required courses"),
    ("Can I take a major course pass/fail?", "cs-major", "Grades in major courses"),
    ("When do I have to declare my major?", "cs-major", "Declaring the major"),
    ("How many electives does the minor need?", "cs-minor", "Required courses"),
    (
        "Can a class count for both my minor and another major?",
        "cs-minor",
        "Overlap with other programs",
    ),
    ("What GPA do I need for honors?", "cs-honors", "Eligibility"),
    ("When is the honors thesis due?", "cs-honors", "Thesis"),
    ("How do I apply to the honors program?", "cs-honors", "Applying"),
    ("How many classes can I take pass/fail in total?", "grading", "Pass/fail option"),
    ("What happens if I don't finish an incomplete?", "grading", "Incomplete grades"),
    ("How do I appeal a grade?", "grading", "Grade appeals"),
    ("Will a dropped class show on my transcript?", "withdrawal", "Dropping a course"),
    ("Does a W hurt my GPA?", "withdrawal", "Withdrawing from a course"),
    ("What's the last week to withdraw?", "withdrawal", "Withdrawing from a course"),
    ("Can I go below 12 credits?", "withdrawal", "Minimum course load"),
    ("Can I share my code with a friend?", "honor-code", "Collaboration on programming work"),
    ("How do I report cheating?", "honor-code", "Reporting a possible violation"),
    ("What is the punishment for a second violation?", "honor-code", "Penalties"),
]


@pytest.mark.parametrize(("question", "doc_id", "heading"), SAMPLE_QUESTIONS)
def test_sample_question_finds_its_passage(question: str, doc_id: str, heading: str) -> None:
    hits = SearchIndex(chunk_corpus(load_corpus(PLACEHOLDERS))).search(question, k=5)
    found = [(hit.chunk.document.doc_id, hit.chunk.headings[-1]) for hit in hits]
    assert (doc_id, heading) in found
