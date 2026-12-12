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
_FIRST_SENTENCE = re.compile(r".+?[.!?](?=\s|$)|.+", re.DOTALL)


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


def cited_text(text: str, document: int, data: str, start: int, end: int) -> Json:
    """A text block that cites data[start:end] of one document."""
    citation = {
        "type": "char_location",
        "cited_text": data[start:end],
        "document_index": document,
        "document_title": None,
        "start_char_index": start,
        "end_char_index": end,
    }
    return {"type": "text", "text": text, "citations": [citation]}


def cited_piece(text: str, document: int, pieces: list[str], start: int) -> Json:
    """A text block that cites pieces of a passage with a table, from `start` on."""
    citation = {
        "type": "content_block_location",
        "cited_text": "".join(pieces),
        "document_index": document,
        "document_title": None,
        "start_block_index": start,
        "end_block_index": start + len(pieces),
    }
    return {"type": "text", "text": text, "citations": [citation]}


def quote_top_passage(request: Json) -> httpx2.Response:
    """Always "answer" with the first sentence of the top search result."""
    source: Json = request["messages"][0]["content"][0]["source"]
    if source["type"] == "content":
        first: str = source["content"][0]["text"]
        return message([cited_piece(first, 0, [first], 0)])
    data: str = source["data"]
    found = _FIRST_SENTENCE.match(data)
    end = found.end() if found else len(data)
    return message([cited_text(data[:end], 0, data, 0, end)])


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
