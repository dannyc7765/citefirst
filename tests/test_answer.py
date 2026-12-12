import re
from collections.abc import Callable
from datetime import date
from pathlib import Path

import httpx2
import pytest

from policy_qa.answer import (
    I_DONT_KNOW,
    MAX_QUESTION_CHARS,
    MAX_RETRIES,
    Answer,
    ModelUnavailableError,
    Outcome,
    QuestionError,
    answer_question,
)
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import load_corpus
from policy_qa.fake_model import Json, cited_text, fake_client, message, quote_top_passage
from policy_qa.search import SearchIndex

INDEX = SearchIndex(chunk_corpus(load_corpus(Path(__file__).parents[1] / "corpus/placeholder")))
QUESTION = "When is the honors thesis due?"
THESIS = INDEX.search(QUESTION, 1)[0].chunk.text
DUE = "The thesis is submitted by April 8."
START = THESIS.index(DUE)


def ask(reply: Callable[[Json], httpx2.Response], question: str = QUESTION) -> Answer:
    return answer_question(question, INDEX, fake_client(reply), date(2027, 1, 9))


def reply_with(*content: Json, stop_reason: str = "end_turn") -> Callable[[Json], httpx2.Response]:
    return lambda request: message(list(content), stop_reason)


def never_called(request: Json) -> httpx2.Response:
    raise AssertionError("the model must not be called")


def plain(text: str) -> Json:
    return {"type": "text", "text": text}


def good(text: str = "It is due April 8.") -> Json:
    return cited_text(text, 0, THESIS, START, START + len(DUE))


def assert_unknown(answer: Answer, outcome: Outcome) -> None:
    assert answer.outcome is outcome
    assert answer.text == I_DONT_KNOW
    assert answer.statements == ()


def test_cited_answer_keeps_the_quote_and_its_source() -> None:
    thinking = {"type": "thinking", "thinking": "", "signature": "x"}
    answer = ask(reply_with(thinking, good()))
    assert answer.outcome is Outcome.ANSWERED
    assert answer.text == "It is due April 8."
    (quote,) = answer.statements[0].quotes
    assert quote.text == DUE
    assert quote.chunk.document.doc_id == "cs-honors"
    assert quote.chunk.headings[-1] == "Thesis"
    assert (answer.input_tokens, answer.output_tokens) == (1000, 50)


def test_request_sends_rules_separately_from_documents_and_question() -> None:
    seen: list[Json] = []

    def record(request: Json) -> httpx2.Response:
        seen.append(request)
        return quote_top_passage(request)

    ask(record)
    (request,) = seen
    assert request["model"] == "claude-haiku-5-5"
    assert request["max_tokens"] == 2000
    assert "tools" not in request
    assert QUESTION not in request["system"]
    assert THESIS not in request["system"]
    *documents, question = request["messages"][0]["content"]
    assert 1 <= len(documents) <= 8
    assert all(document["citations"] == {"enabled": True} for document in documents)
    assert documents[0]["source"]["data"] == THESIS
    expected = f"Today's date: January 9, 2027\n\nStudent's question:\n{QUESTION}"
    assert question == {"type": "text", "text": expected}


def test_no_matching_passage_skips_the_model() -> None:
    answer = ask(never_called, "zebra parking")
    assert_unknown(answer, Outcome.NO_MATCH)
    assert answer.input_tokens == 0


@pytest.mark.parametrize("text", ["NO_ANSWER", " NO_ANSWER.\n"])
def test_model_says_it_is_not_in_the_documents(text: str) -> None:
    assert_unknown(ask(reply_with(plain(text))), Outcome.MODEL_UNSURE)


def test_no_answer_marker_wins_over_a_cited_statement() -> None:
    assert_unknown(ask(reply_with(good(), plain("NO_ANSWER"))), Outcome.MODEL_UNSURE)


def test_answer_without_citations_is_withheld_but_tokens_are_counted() -> None:
    answer = ask(reply_with(plain("It is due May 1.")))
    assert_unknown(answer, Outcome.NO_CITATION)
    assert answer.output_tokens == 50


@pytest.mark.parametrize(
    "block",
    [
        cited_text("x", 99, THESIS, START, START + len(DUE)),
        cited_text("x", -1, THESIS, START, START + len(DUE)),
        cited_text("x", 0, THESIS + " " * 999, 0, len(THESIS) + 999),
        cited_text("x", 0, THESIS, START, START),
        cited_text("x", 0, "Made-up rule.", 0, 13),
    ],
    ids=["no such document", "negative index", "past the end", "empty", "text differs"],
)
def test_quotes_that_do_not_match_a_passage_are_rejected(block: Json) -> None:
    assert_unknown(ask(reply_with(block)), Outcome.NO_CITATION)


def test_statement_without_a_source_is_marked() -> None:
    answer = ask(reply_with(good(), plain(" Extensions are not covered.")))
    assert answer.text == "It is due April 8. Extensions are not covered."
    assert [len(statement.quotes) for statement in answer.statements] == [1, 0]


def test_repeated_citation_is_shown_once() -> None:
    block = good()
    block["citations"] *= 2
    assert len(ask(reply_with(block)).statements[0].quotes) == 1


@pytest.mark.parametrize(
    ("stop_reason", "outcome"),
    [("refusal", Outcome.DECLINED), ("max_tokens", Outcome.INCOMPLETE)],
)
def test_stopped_replies_are_withheld(stop_reason: str, outcome: Outcome) -> None:
    assert_unknown(ask(reply_with(good(), stop_reason=stop_reason)), outcome)


def test_empty_reply_is_unknown() -> None:
    assert_unknown(ask(reply_with()), Outcome.NO_CITATION)


@pytest.mark.parametrize(
    ("status", "calls"), [(400, 1), (401, 1), (429, 1 + MAX_RETRIES), (529, 1 + MAX_RETRIES)]
)
def test_api_errors_are_outages_and_hide_details(status: int, calls: int) -> None:
    count = 0

    def fail(request: Json) -> httpx2.Response:
        nonlocal count
        count += 1
        error = {"type": "error", "error": {"type": "x", "message": f"secret {QUESTION}"}}
        return httpx2.Response(status, json=error, headers={"retry-after-ms": "1"})

    with pytest.raises(ModelUnavailableError) as caught:
        ask(fail)
    assert re.fullmatch(r"\w+Error", str(caught.value))
    assert count == calls


def test_timeout_is_an_outage() -> None:
    def time_out(request: Json) -> httpx2.Response:
        raise httpx2.ReadTimeout("slow")

    with pytest.raises(ModelUnavailableError, match="APITimeoutError"):
        ask(time_out)


@pytest.mark.parametrize("question", ["", "  \n", "x" * (MAX_QUESTION_CHARS + 1)])
def test_bad_questions_are_rejected_before_the_model(question: str) -> None:
    with pytest.raises(QuestionError):
        ask(never_called, question)


def test_fake_model_quotes_the_top_passage() -> None:
    answer = ask(quote_top_passage)
    assert answer.outcome is Outcome.ANSWERED
    assert answer.text in THESIS
