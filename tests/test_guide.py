"""The fixed text around an answer must match the pages."""

from pathlib import Path

import pytest

from policy_qa import guide, web
from policy_qa.answer import PASSAGES
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import load_corpus
from policy_qa.evals.metrics import load_questions
from policy_qa.meaning import shared
from policy_qa.search import CONFUSED, SearchIndex

ROOT = Path(__file__).parents[1]
DOCUMENTS = {document.doc_id: document for document in load_corpus(ROOT / "corpus/emory")}
CHUNKS = chunk_corpus(DOCUMENTS.values())
INDEX = SearchIndex(CHUNKS, meaning=shared())


@pytest.mark.parametrize("office", guide.OFFICES, ids=lambda office: office.name)
def test_every_office_is_named_on_its_page(office: guide.Office) -> None:
    body = DOCUMENTS[office.page].body
    assert office.evidence in body
    assert office.email in body


def test_the_calendar_note_rests_on_the_page() -> None:
    assert guide.CALENDAR_EVIDENCE in DOCUMENTS[guide.CALENDAR_PAGE].body


def test_every_confused_rule_is_on_its_page_once() -> None:
    for page, words in {rule for pair in CONFUSED for rule in pair}:
        found = [c for c in CHUNKS if c.document.doc_id == page and words in c.text]
        assert len(found) == 1, (page, words)


# Where the answer to each starting point is. Checked by reading the pages.
STARTER_RULES = {
    "What's the last day to drop a class?": [
        "within the first eight days of the semester",
        "until the 43rd instructional day",
    ],
    "I failed a class. What do I do now?": [
        "A student will be permitted to retake a course if they fail",
        "The higher of the two grades will be used",
    ],
    "Can I take a class S/U?": [
        "up to twenty of the total credit hours",
        "all classes counting toward the degree must be taken for a letter grade",
    ],
    "Can I retake a class for a better grade?": [
        "will be calculated in the student’s grade-point average",
        "The higher of the two grades will be used",
    ],
    "What classes do I need for the CS major?": [
        "Three (3) courses chosen from: | Any 400-level",
        "Two (2) courses chosen from: | Any 300-level or 400-level",
    ],
    "I missed an exam. Can I make it up?": ["must provide documentation of the reason to OUE"],
}


def test_search_finds_the_rules_behind_every_starting_point() -> None:
    assert set(STARTER_RULES) == set(guide.STARTERS)
    for question, rules in STARTER_RULES.items():
        sent = "\n".join(hit.chunk.text for hit in INDEX.search(question, PASSAGES))
        for rule in rules:
            assert rule in sent, (question, rule)


def test_follow_ups_are_about_pages_that_exist_and_find_something_close() -> None:
    assert set(guide.FOLLOW_UPS) <= set(DOCUMENTS)
    for text in {text for texts in guide.FOLLOW_UPS.values() for text in texts}:
        assert INDEX.search(text, 1)[0].likeness >= web.CLOSEST_MIN_LIKENESS, text


def test_follow_ups_leave_out_the_question_just_asked() -> None:
    shown = guide.follow_ups("i missed an exam, can i make it up", ["college-absences"])
    assert shown and "I missed an exam. Can I make it up?" not in shown
    assert len(guide.follow_ups("x", guide.FOLLOW_UPS)) == guide.MAX_FOLLOW_UPS
    assert guide.follow_ups("x", ["no-such-page"]) == []


def test_the_closest_page_threshold_keeps_on_topic_pages_and_drops_the_rest() -> None:
    def shown(question: str) -> bool:
        return any(h.likeness >= web.CLOSEST_MIN_LIKENESS for h in INDEX.search(question, PASSAGES))

    old = [
        q.question
        for name in ("dev", "test")
        for q in load_questions(ROOT / f"eval/emory/{name}.csv", CHUNKS)
    ]
    assert sum(map(shown, old)) >= len(old) - 1
    for off_topic in ("where can i park on campus", "what's the wifi password", "write me a poem"):
        assert not shown(off_topic)
