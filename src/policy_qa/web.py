"""The web app: one page, and one endpoint that answers a question.

It uses the fake model unless the settings in `policy_qa.model` say otherwise.

Run it: python -m policy_qa.web, then open http://127.0.0.1:8000
"""

import json
import logging
import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated, Any

import anthropic
import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from policy_qa.answer import (
    Answer,
    ModelUnavailableError,
    Outcome,
    QuestionError,
    Quote,
    answer_question,
    clean_question,
)
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import load_corpus
from policy_qa.limits import LimitReachedError, QuestionLimiter, Scope, visitor_key
from policy_qa.model import is_real, make_client
from policy_qa.search import SearchIndex

STATIC = Path(__file__).parent / "static"
MAX_BODY_BYTES = 8_000
NOTICE_SLOT = "<!-- notices -->"

FAKE_MODEL_NOTICE = (
    "Test version: no AI model is connected. It repeats the top search result, right or wrong."
)
REAL_MODEL_NOTICE = (
    "Answers are written by AI. Your question is sent to Anthropic, the company that runs the "
    "Claude AI model, and handled under its own data policies."
)
PLACEHOLDER_NOTICE = "The policies here are made up, for a university that does not exist."

# Never log a question, an address or an exception's text. Only error types.
log = logging.getLogger("policy_qa.web")

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; img-src data:; script-src 'self'; style-src 'self'; "
        "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=31536000",
}


async def read_question(request: Request) -> str:
    """Read the question from a small JSON body."""
    # Other websites cannot send this type without permission, which we never give.
    # That stops them from using up a visitor's allowance.
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(415, "Send the question as JSON.")
    body = b""
    async for part in request.stream():
        body += part
        if len(body) > MAX_BODY_BYTES:
            raise HTTPException(413, "That question is too long.")
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        raise HTTPException(400, "That request could not be read.") from None
    question = data.get("question") if isinstance(data, dict) else None
    if not isinstance(question, str):
        raise HTTPException(400, "Please type a question.")
    try:
        return clean_question(question)
    except QuestionError as error:
        raise HTTPException(400, str(error)) from None


def _quote_json(quote: Quote) -> dict[str, str]:
    document = quote.chunk.document
    return {
        "text": quote.text,
        "title": document.title,
        "section": " > ".join(quote.chunk.headings),
        "url": document.source_url,
        "saved": document.fetched.isoformat(),
    }


def answer_json(answer: Answer) -> dict[str, Any]:
    return {
        "answered": answer.outcome is Outcome.ANSWERED,
        "text": answer.text,
        "sentences": [
            {"text": sentence.text, "quotes": [_quote_json(quote) for quote in sentence.quotes]}
            for sentence in answer.sentences
        ],
    }


def create_app(
    index: SearchIndex,
    client: anthropic.Anthropic,
    limiter: QuestionLimiter,
    notices: tuple[str, ...] = (),
    ip_header: str | None = None,
) -> FastAPI:
    """`ip_header` names the header where the host's proxy puts the visitor's address.

    Set it only if the proxy overwrites that header. Otherwise visitors could
    invent addresses to get around the hourly limit.
    """
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    page = page.replace(NOTICE_SLOT, "".join(f'<p class="notice">{text}</p>' for text in notices))

    @app.middleware("http")
    async def add_security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    @app.get("/", response_class=HTMLResponse)
    def home() -> str:
        return page

    @app.get("/healthz")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/ask")
    def ask(
        request: Request, response: Response, question: Annotated[str, Depends(read_question)]
    ) -> dict[str, Any]:
        response.headers["Cache-Control"] = "no-store"
        peer = request.client.host if request.client else ""
        address = request.headers.get(ip_header, "") if ip_header else peer
        try:
            limiter.take(visitor_key(address))
        except LimitReachedError as reached:
            log.warning("limit reached: %s", reached.scope)
            whose = (
                "You have reached the hourly question limit."
                if reached.scope is Scope.VISITOR
                else "The site has reached its daily question limit."
            )
            raise HTTPException(
                429,
                f"{whose} Please try again later.",
                headers={"Retry-After": str(reached.retry_after)},
            ) from None
        try:
            return answer_json(answer_question(question, index, client))
        except ModelUnavailableError as error:
            log.error("model unavailable: %s", error)
            raise HTTPException(
                503, "The answering service is not available right now. Please try again later."
            ) from None
        except Exception as error:
            # The server would log the full error, which could contain the question.
            log.error("unexpected error: %s", type(error).__name__)
            raise HTTPException(500, "Something went wrong. Please try again.") from None

    app.mount("/static", StaticFiles(directory=STATIC))
    return app


def app_from_environment() -> FastAPI:
    documents = load_corpus(Path(os.environ.get("CORPUS_DIR", "corpus/placeholder")))
    notices = [REAL_MODEL_NOTICE if is_real() else FAKE_MODEL_NOTICE]
    if documents[0].placeholder:
        notices.append(PLACEHOLDER_NOTICE)
    return create_app(
        SearchIndex(chunk_corpus(documents)),
        make_client(),
        QuestionLimiter(),
        tuple(notices),
        os.environ.get("CLIENT_IP_HEADER") or None,
    )


def main() -> None:
    uvicorn.run(
        app_from_environment(),
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        access_log=False,  # the access log would record IP addresses
        proxy_headers=False,  # the address comes only from CLIENT_IP_HEADER
        server_header=False,
    )


if __name__ == "__main__":
    main()
