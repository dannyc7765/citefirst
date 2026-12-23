"""A stand-in for the Claude API that costs nothing and needs no key.

The real SDK still builds each request and parses each reply, but a local
function answers instead of the network. It cannot show how good real answers
are. It only shows that our code handles replies correctly.

Try it: python -m policy_qa.fake_model "When is the honors thesis due?"
"""

import argparse
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import anthropic
import httpx2

from policy_qa.answer import Outcome, answer_question
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import load_corpus
from policy_qa.search import SearchIndex

Json = dict[str, Any]
_NUMBERED = re.compile(r"\[(\d+\.\d+)\] (.*)")


def fake_client(reply: Callable[[Json], httpx2.Response]) -> anthropic.Anthropic:
    """A real SDK client whose requests all go to `reply`, never to the network."""

    def handle(request: httpx2.Request) -> httpx2.Response:
        return reply(json.loads(request.content))

    transport = httpx2.MockTransport(handle)
    return anthropic.Anthropic(
        api_key="fake-key", http_client=anthropic.DefaultHttpxClient(transport=transport)
    )


def message(content: list[Json], stop_reason: str = "end_turn") -> httpx2.Response:
    """An API reply in the documented format."""
    return httpx2.Response(
        200,
        json={
            "id": "msg_fake",
            "type": "message",
            "role": "assistant",
            "model": "claude-haiku-5-5",
            "content": content,
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 1000, "output_tokens": 50},
        },
    )


def cited(text: str, *sources: str) -> Json:
    """A text block that cites numbered sentences, such as "1.3"."""
    return {"type": "text", "text": text + "".join(f" [{source}]" for source in sources)}


def numbered_sentences(request: Json) -> dict[str, str]:
    """Every sentence the request sent, by its number."""
    documents = request["messages"][0]["content"][:-1]
    lines = [line for d in documents for line in d["source"]["data"].split("\n")]
    return {found[1]: found[2] for line in lines if (found := _NUMBERED.fullmatch(line))}


def quote_top_passage(request: Json) -> httpx2.Response:
    """Always "answer" with the first sentence of the top search result."""
    return message([cited(numbered_sentences(request)["1.1"], "1.1")])


def quoting(*parts: tuple[str, str]) -> Callable[[Json], httpx2.Response]:
    """A written reply: each part is some text, and the words it cites from the passages.

    Fails if search did not send those words, so it also tests search. No words means the
    text is not cited.
    """

    def reply(request: Json) -> httpx2.Response:
        sent = numbered_sentences(request)
        return message([_part(text, words, sent) for text, words in parts])

    return reply


def _part(text: str, words: str, sent: dict[str, str]) -> Json:
    if not words:
        return cited(text)
    for source, sentence in sent.items():
        if words in sentence:
            return cited(text, source)
    raise AssertionError(f"search did not send: {words!r}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask a question using the FAKE model.")
    parser.add_argument("question")
    parser.add_argument("--corpus", type=Path, default=Path("corpus/placeholder"))
    args = parser.parse_args()
    index = SearchIndex(chunk_corpus(load_corpus(args.corpus)))
    answer = answer_question(args.question, index, fake_client(quote_top_passage))
    print("[fake model: repeats the top search result, right or wrong]\n")
    print(answer.text)
    if answer.outcome is not Outcome.ANSWERED:
        print(f"({answer.outcome})")
    for quote in (quote for statement in answer.statements for quote in statement.quotes):
        document = quote.chunk.document
        print(f'\n  "{quote.text}"')
        print(f"  {document.title} > {quote.chunk.headings[-1]}")
        print(f"  {document.source_url} (saved {document.fetched})")


if __name__ == "__main__":
    main()
