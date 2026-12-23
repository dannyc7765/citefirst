import re
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from pathlib import Path

import httpx2
import pytest

from policy_qa.answer import (
    I_DONT_KNOW,
    MAX_QUESTION_CHARS,
    MAX_RETRIES,
    PASSAGES,
    Answer,
    ModelUnavailableError,
    Outcome,
    QuestionError,
    answer_question,
    calendar_dates,
    numbers,
)
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import load_corpus
from policy_qa.fake_model import (
    Json,
    cited,
    fake_client,
    message,
    numbered_sentences,
    quote_top_passage,
)
from policy_qa.search import SearchIndex

INDEX = SearchIndex(chunk_corpus(load_corpus(Path(__file__).parents[1] / "corpus/placeholder")))
QUESTION = "When is the honors thesis due?"
THESIS = INDEX.search(QUESTION, 1)[0].chunk.text
DUE = "The thesis is submitted by April 8."


def source_of(words: str) -> str:
    """The number of the sentence with these words in the request."""
    found: list[str] = []

    def look(request: Json) -> httpx2.Response:
        found.extend(n for n, text in numbered_sentences(request).items() if words in text)
        return message([])

    answer_question(QUESTION, INDEX, fake_client(look), date(2027, 1, 9))
    return found[0]


def ask(reply: Callable[[Json], httpx2.Response], question: str = QUESTION) -> Answer:
    return answer_question(question, INDEX, fake_client(reply), date(2027, 1, 9))


def reply_with(*content: Json, stop_reason: str = "end_turn") -> Callable[[Json], httpx2.Response]:
    return lambda request: message(list(content), stop_reason)


SOURCE = source_of(DUE)


def never_called(request: Json) -> httpx2.Response:
    raise AssertionError("the model must not be called")


def plain(text: str) -> Json:
    return {"type": "text", "text": text}


def good(text: str = "It is due April 8.") -> Json:
    return cited(text, SOURCE)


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
    assert 1 <= len(documents) <= PASSAGES
    lines = documents[0]["source"]["data"].split("\n")
    assert [line.split(" ")[0] for line in lines] == [f"[1.{n + 1}]" for n in range(len(lines))]
    assert all(line.split(" ", 1)[1] in THESIS for line in lines)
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


@pytest.mark.parametrize("source", ["99.1", "0.1", "1.0", "1.99", "1", "1.x", "-1.1", "9.9-9.12"])
def test_numbers_we_never_sent_give_no_quote(source: str) -> None:
    assert_unknown(ask(reply_with(cited("It is due soon.", source))), Outcome.NO_CITATION)


def test_words_the_model_puts_in_quotation_marks_are_never_shown_as_a_quote() -> None:
    answer = ask(reply_with(cited('"Made-up rule."', SOURCE)))
    assert [quote.text for quote in answer.sentences[0].quotes] == [DUE]


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("Forms are due soon. [S]", [("Forms are due soon.", 1)]),
        ("Forms are due soon [S].", [("Forms are due soon.", 1)]),
        ("Forms are due soon.[S][S] Ask early.", [("Forms are due soon.", 1), ("Ask early.", 0)]),
        ("Forms are due soon.[S]Ask early.", [("Forms are due soon.", 1), ("Ask early.", 0)]),
        ("Ask early. Forms are due soon. [S]", [("Ask early.", 0), ("Forms are due soon.", 1)]),
        (
            "Ask early.\nForms are due soon [S, 99.1]\nBye",
            [("Ask early.", 0), ("Forms are due soon", 1), ("Bye", 0)],
        ),
        ("Forms are due soon [S], so ask early [S].", [("Forms are due soon, so ask early.", 1)]),
        ("No. Forms are due soon. [S]", [("No. Forms are due soon.", 1)]),
    ],
)
def test_a_source_belongs_only_to_the_sentence_before_it(
    reply: str, expected: list[tuple[str, int]]
) -> None:
    written = reply.replace("S]", f"{SOURCE}]").replace("[S,", f"[{SOURCE},")
    answer = ask(reply_with(good(), plain(f"\n{written}")))
    _, *found = replace(answer, withheld=()).sentences
    assert [(s.text, len(s.quotes)) for s in found] == expected


def test_a_sentence_that_leans_on_a_missing_one_is_left_out() -> None:
    answer = ask(
        reply_with(good(), plain("\nBefore the break it is free.\n"), good("After that, ask."))
    )
    assert answer.text == "It is due April 8."
    assert answer.withheld == ("Before the break it is free.", "After that, ask.")


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("It is due on day 8.", True),
        ("It is due on the eighth.", True),
        ("You get 9 days.", False),
        ("You get nine days.", False),
        ("You get twenty-eight days.", False),
        ("One or two of you can ask.", True),
    ],
)
def test_a_number_that_its_quote_does_not_give_is_never_shown(text: str, shown: bool) -> None:
    answer = ask(reply_with(good(), plain("\n"), good(text)))
    assert (text in answer.text) is shown


def test_a_number_already_quoted_from_the_same_page_can_be_used_again() -> None:
    other = next(n for n in ("1.1", "1.2", "1.3") if n != SOURCE)
    answer = ask(reply_with(good(), plain("\nNEXT\n"), cited("- Ask before day 8.", other)))
    assert not answer.withheld


def test_numbers_are_read_as_digits_or_words() -> None:
    assert numbers("the twenty-third day") == numbers("23rd") == {23}
    assert numbers("20%, 2.0, 1,000 and forty") == {20, 2, 1000, 40}
    assert numbers("one of the first two") == set()


def test_a_rule_without_a_quote_is_left_out_and_counted() -> None:
    answer = ask(reply_with(good(), plain(" Extensions are easy.")))
    assert answer.text == "It is due April 8."
    assert answer.withheld == ("Extensions are easy.",)


def test_saying_what_was_not_found_needs_no_quote() -> None:
    gap = "The passages I found don't cover extensions."
    answer = ask(reply_with(good(), plain(f" {gap}")))
    assert answer.text == f"It is due April 8. {gap}" and not answer.withheld


def test_details_without_the_answer_itself_are_not_shown() -> None:
    answer = ask(reply_with(plain("You need three courses.\n"), good("One is due April 8.")))
    assert_unknown(answer, Outcome.NO_CITATION)


def test_only_saying_what_is_not_covered_is_not_an_answer() -> None:
    gap = "The passages I found don't cover extensions."
    assert_unknown(ask(reply_with(good(gap))), Outcome.NO_CITATION)


def test_steps_come_after_the_marker_and_need_quotes_too() -> None:
    answer = ask(
        reply_with(good(), plain("\n\nNEXT\n- "), good("Submit it."), plain("\n- Email the dean."))
    )
    assert [(s.text, s.step) for s in answer.sentences] == [
        ("It is due April 8.", False),
        ("Submit it.", True),
    ]
    assert answer.withheld == ("Email the dean.",)


STEPS = ("this", "that", "more", "less", "it")


def test_at_most_three_steps() -> None:
    steps = [part for n in STEPS for part in (plain("\n- "), good(f"Do {n}."))]
    answer = ask(reply_with(good(), plain("\nNEXT"), *steps))
    assert [s.text for s in answer.sentences if s.step] == ["Do this.", "Do that.", "Do more."]


def test_a_step_past_the_limit_is_checked_before_it_takes_a_free_place() -> None:
    steps = [plain(f"\n- Email dean {n}.") for n in "ABCDE"]
    answer = ask(reply_with(good(), plain("\nNEXT"), *steps))
    assert answer.text == "It is due April 8."
    assert len(answer.withheld) == 5


def test_steps_without_an_answer_are_not_an_answer() -> None:
    assert_unknown(ask(reply_with(plain("NEXT\n- "), good("Submit it."))), Outcome.NO_CITATION)


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("It is due April 8.", True),
        ("It is due on the 8th of April.", True),
        ("It is due 4/8.", True),
        ("Today is January 9, so you have time.", True),
        ("It is due April 9.", False),
        ("It is due Apr. 15.", False),
        ("It is due Apr.  \n15.", False),
        ("It is due 5/8/2027.", False),
    ],
)
def test_a_date_that_its_quote_does_not_give_is_never_shown(text: str, shown: bool) -> None:
    answer = ask(reply_with(good(), plain("\n"), good(text)))
    assert (text in answer.text) is shown


def test_calendar_dates_are_found_however_they_are_written() -> None:
    text = "By Sept. 3rd, 14 October, 2/28/2027 or May 1; you may 2028 or take 12 credits."
    assert calendar_dates(text) == {(9, 3), (10, 14), (2, 28), (5, 1)}


def test_repeated_citation_is_shown_once() -> None:
    block = cited("It is due April 8.", SOURCE, SOURCE)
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
