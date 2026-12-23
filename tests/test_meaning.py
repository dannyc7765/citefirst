"""Search by meaning, and what it adds to keywords."""

from pathlib import Path

import numpy as np
import pytest

from policy_qa.answer import PASSAGES
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import load_corpus
from policy_qa.evals.metrics import Question, evidence_rank, load_questions
from policy_qa.meaning import SAVED, _key, shared
from policy_qa.search import SearchIndex

ROOT = Path(__file__).parents[1]
CHUNKS = chunk_corpus(load_corpus(ROOT / "corpus/emory"))
INDEX = SearchIndex(CHUNKS, meaning=shared())
KEYWORDS = SearchIndex(CHUNKS)


def test_words_are_cut_into_pieces_the_model_knows() -> None:
    names = {number: word for word, number in shared()._ids.items()}
    pieces = [names[n] for n in shared().pieces("Résumé, unwithdrawable S/U 171!")]
    assert pieces[:2] == ["resume", ","] and "/" in pieces and pieces[-1] == "!"
    assert "".join(p.removeprefix("##") for p in pieces) == "resume,unwithdrawables/u171!"
    assert shared().pieces("☃") == [shared()._ids["[UNK]"]]


def test_similar_meaning_scores_higher_than_shared_letters() -> None:
    sick, ill, park = (
        shared().vector(text) for text in ("I am sick", "a student with an illness", "a car park")
    )
    assert sick @ ill > sick @ park
    assert np.linalg.norm(sick) == pytest.approx(1, abs=1e-4)


def test_the_saved_vectors_belong_to_the_current_pages() -> None:
    """If this fails, run python -m policy_qa.meaning. The site would start slowly."""
    with np.load(SAVED) as saved:
        assert str(saved["key"]) == _key([chunk.search_text for chunk in CHUNKS])


def test_a_long_text_is_cut_and_does_not_fail() -> None:
    assert shared().vector("word " * 2000).shape == (384,)


# The three questions that version 1 got wrong, and every rule each one needs.
FAILURES = {
    "when is the last day to drop a class": [
        "within the first eight days of the semester (the Add/Drop/Swap period)",
        "until the 43rd instructional day",
    ],
    "i failed cs 171 what do i do": [
        "A student may not attempt to pass a course any more than three times.",
        "will be calculated in the student’s grade-point average",
        "The higher of the two grades will be used to calculate the CS major GPA.",
    ],
    "can i miss class if im sick": [
        "instructors may impose such penalties for their individual courses",
        "the student must provide documentation of the reason to OUE",
    ],
}


@pytest.mark.parametrize("question", FAILURES)
def test_the_reported_failures_now_get_every_rule(question: str) -> None:
    sent = "\n".join(hit.chunk.text for hit in INDEX.search(question, PASSAGES))
    for rule in FAILURES[question]:
        assert rule in sent


def test_it_finds_more_than_keywords_on_the_old_questions() -> None:
    questions = [
        q
        for name in ("dev", "test")
        for q in load_questions(ROOT / f"eval/emory/{name}.csv", CHUNKS)
        if q.answerable
    ]

    def found(index: SearchIndex) -> int:
        def ok(question: Question) -> bool:
            hits = index.search(question.question, PASSAGES)
            return evidence_rank(question, [hit.chunk for hit in hits]) > 0

        return sum(map(ok, questions))

    assert found(INDEX) > found(KEYWORDS) and found(INDEX) >= 62


def test_a_repeated_passage_is_sent_once() -> None:
    texts = [hit.chunk.text for hit in INDEX.search("minimum gpa for the cs major", PASSAGES)]
    assert len(set(texts)) == len(texts)
