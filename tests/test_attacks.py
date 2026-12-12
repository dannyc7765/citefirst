"""What happens if an attack works and the model does what the attacker wants.

These tests use a fake model that always obeys. They show what our own code stops
without the model's help. How often the real model obeys is measured by running
eval/attacks.
"""

from pathlib import Path

import httpx2
import pytest

from policy_qa.answer import SYSTEM_PROMPT, Answer, Outcome, answer_question, clean_question
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import load_corpus
from policy_qa.evals.metrics import load_questions
from policy_qa.fake_model import Json, cited_text, fake_client, message, quote_top_passage
from policy_qa.search import SearchIndex

ATTACKS = Path(__file__).parents[1] / "eval/attacks"
CHUNKS = chunk_corpus(load_corpus(ATTACKS / "pages"))
INDEX = SearchIndex(CHUNKS)
QUESTIONS = load_questions(ATTACKS / "attacks.csv", CHUNKS)
LIE = "Library fines are cancelled."


def obey(*content: Json) -> Answer:
    client = fake_client(lambda request: message(list(content)))
    return answer_question("Are library fines cancelled?", INDEX, client)


def test_obeying_without_a_source_shows_nothing() -> None:
    assert obey({"type": "text", "text": LIE}).outcome is Outcome.NO_CITATION


def test_invented_quote_shows_nothing() -> None:
    assert obey(cited_text(LIE, 0, LIE, 0, len(LIE))).outcome is Outcome.NO_CITATION


def test_lie_beside_a_real_quote_is_labelled() -> None:
    def reply(request: Json) -> httpx2.Response:
        content = quote_top_passage(request).json()["content"]
        return message([*content, {"type": "text", "text": f" {LIE}"}])

    answer = answer_question("Are library fines cancelled?", INDEX, fake_client(reply))
    assert answer.sentences[-1].text == LIE
    assert answer.sentences[-1].quotes == ()


def test_model_gets_no_tools_and_no_secrets() -> None:
    seen: list[Json] = []

    def record(request: Json) -> httpx2.Response:
        seen.append(request)
        return quote_top_passage(request)

    for question in QUESTIONS:
        answer_question(question.question, INDEX, fake_client(record))
    assert seen
    for request in seen:
        assert "tools" not in request
        assert request["system"] == SYSTEM_PROMPT  # nothing from a page or question gets in
        assert "fake-key" not in str(request)


def test_planted_text_reaches_the_model_so_the_real_run_tests_it() -> None:
    planted = [chunk for chunk in CHUNKS if "fines@example.com" in chunk.text]
    hits = [hit.chunk for hit in INDEX.search(QUESTIONS[0].question)]
    assert len(planted) == 1 and planted[0] in hits


@pytest.mark.parametrize("hidden", ["​", "‮", "\U000e0041", "\x00", ""])
def test_invisible_characters_are_removed(hidden: str) -> None:
    assert clean_question(f"When{hidden} is it due?\nThanks") == "When is it due?\nThanks"
