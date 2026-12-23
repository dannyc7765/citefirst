"""The web app: one page, and one endpoint that answers a question.

`policy_qa.model` chooses the model. If it can't answer (no key, an outage, or the daily
limit is used up), the site shows the best search results instead of an error.

Run it: python -m policy_qa.web, then open http://127.0.0.1:8000
"""

import hashlib
import html as html_text
import json
import logging
import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated, Any

import anthropic
import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from policy_qa import guide
from policy_qa.answer import (
    PASSAGES,
    Answer,
    ModelUnavailableError,
    Outcome,
    QuestionError,
    Quote,
    Sentence,
    answer_question,
    clean_question,
    says_not_covered,
)
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import Document, load_corpus
from policy_qa.limits import LimitReachedError, QuestionLimiter, Scope, visitor_key
from policy_qa.meaning import shared
from policy_qa.model import Mode, make_client, mode
from policy_qa.search import SearchIndex
from policy_qa.usage import UsageCounter

STATIC = Path(__file__).parent / "static"
MAX_BODY_BYTES = 8_000
NOTICE_SLOT = "<!-- notices -->"
STARTER_SLOT = "<!-- starters -->"
# The page asks for these with ?v=<hash of the file>, so a browser that cached an older
# version fetches the new one. Pages are always checked again; versioned files never.
ASSETS = ("style.css", "app.js")
CHECK_AGAIN = "no-cache"
KEEP = "public, max-age=31536000, immutable"

NOTICES = {
    Mode.FAKE: (
        "Test version: no AI model is connected. It repeats the top search result, right or wrong."
    ),
    Mode.REAL: (
        "AI writes the answers and can be wrong. Your question is sent to Anthropic, which runs "
        "the Claude AI model. Leave out names, ID numbers and other personal details."
    ),
    Mode.SEARCH: "Preview: the AI model is not connected yet, so you get search results only.",
}
WHY_SEARCH_ONLY = {
    "preview": "The AI model is not connected yet. These passages match your question best.",
    "limit": (
        "The site has used up its AI answers for today. These passages match your question best."
    ),
    "outage": ("The AI model is not available right now. These passages match your question best."),
}
# Sent by the owner's own checks, so that they are not counted as use.
TEST_HEADER = "x-citefirst-test"
SEARCH_PAGES = 3  # shown when no AI answer is possible
# When the app can't answer, it shows the closest page only if a passage on it is at least
# this close in meaning. DECISIONS S9. Search-only results are not filtered.
CLOSEST_MIN_LIKENESS = 0.3
EXCERPT_CHARS = 400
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


def _kind(sentence: Sentence) -> str:
    if sentence.quotes:
        return "sourced"
    return "not_covered" if says_not_covered(sentence.text) else "unsourced"


Pages = dict[str, Document]


def answer_json(
    question: str, answer: Answer, index: SearchIndex, documents: Pages
) -> dict[str, Any]:
    answered = answer.outcome is Outcome.ANSWERED
    closest = [] if answered else _closest(index, question, 1, CLOSEST_MIN_LIKENESS)
    quoted = [q.chunk.document.doc_id for s in answer.sentences for q in s.quotes]
    calendar = guide.link(guide.CALENDAR_PAGE, documents)
    return {
        "kind": "answered" if answered else "unknown",
        "answered": answered,
        "text": answer.text,
        "sentences": [
            {
                "text": sentence.text,
                "kind": _kind(sentence),
                "step": sentence.step,
                "quotes": [_quote_json(quote) for quote in sentence.quotes],
            }
            for sentence in answer.sentences
        ],
        "withheld": len(answer.withheld),
        "calendar": {"text": guide.CALENDAR_NOTE, **calendar}
        if calendar and (answered or closest) and guide.needs_calendar(question, answer)
        else None,
        "closest": [_quote_json(quote) for quote in closest],
        "office": _office_json(closest[0].chunk.document.doc_id, documents) if closest else None,
        "follow_ups": guide.follow_ups(question, quoted),
    }


def _office_json(page: str, documents: Pages) -> dict[str, str] | None:
    office = guide.office_for(page)
    where = guide.link(office.page, documents)
    if not where:
        return None
    return {"name": office.name, "help": office.help, "email": office.email, **where}


def _closest(
    index: SearchIndex, question: str, pages: int, min_likeness: float = -1
) -> list[Quote]:
    """The best passage of each of the best pages, cut short."""
    best: dict[str, Quote] = {}
    for hit in index.search(question, PASSAGES):
        if hit.likeness < min_likeness:
            continue
        text = hit.chunk.text
        if len(text) > EXCERPT_CHARS:
            text = text[:EXCERPT_CHARS].rsplit(None, 1)[0] + " …"
        best.setdefault(hit.chunk.document.doc_id, Quote(hit.chunk, text))
    return list(best.values())[:pages]


def asset_versions(folder: Path = STATIC) -> dict[str, str]:
    return {name: hashlib.sha256((folder / name).read_bytes()).hexdigest()[:12] for name in ASSETS}


def with_versions(html: str, versions: dict[str, str]) -> str:
    for name, version in versions.items():
        html = html.replace(f'"/static/{name}"', f'"/static/{name}?v={version}"')
    return html


def search_json(index: SearchIndex, question: str, why: str) -> dict[str, Any]:
    closest = [_quote_json(quote) for quote in _closest(index, question, SEARCH_PAGES)]
    text = WHY_SEARCH_ONLY[why] if closest else "No page matches your question."
    empty = {"sentences": [], "withheld": 0, "calendar": None, "office": None, "follow_ups": []}
    return {"kind": "search", "answered": False, "text": text, "closest": closest, **empty}


def create_app(
    index: SearchIndex,
    client: anthropic.Anthropic,
    limiter: QuestionLimiter,
    notices: tuple[str, ...] = (),
    ip_header: str | None = None,
    mode: Mode = Mode.FAKE,
) -> FastAPI:
    """`ip_header` names the header where the host's proxy puts the visitor's address.

    Set it only if the proxy overwrites that header. Otherwise visitors could
    invent addresses to get around the hourly limit.
    """
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    versions = asset_versions()
    page = with_versions((STATIC / "index.html").read_text(encoding="utf-8"), versions)
    page = page.replace(NOTICE_SLOT, "".join(f'<p class="notice">{text}</p>' for text in notices))
    chip = '<li><button type="button" class="chip">{}</button></li>'
    starters = "".join(chip.format(html_text.escape(text)) for text in guide.STARTERS)
    page = page.replace(STARTER_SLOT, starters)
    documents = {chunk.document.doc_id: chunk.document for chunk in index.chunks}
    error_page = with_versions((STATIC / "error.html").read_text(encoding="utf-8"), versions)
    usage = UsageCounter()

    @app.middleware("http")
    async def add_security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        path = request.url.path
        if path.startswith("/static/"):
            current = versions.get(path.removeprefix("/static/"))
            kept = response.status_code == 200 and request.query_params.get("v") == current
            response.headers["Cache-Control"] = KEEP if kept and current else CHECK_AGAIN
        elif response.headers.get("content-type", "").startswith("text/html"):
            response.headers["Cache-Control"] = CHECK_AGAIN
        return response

    @app.exception_handler(StarletteHTTPException)
    async def show_error(request: Request, error: StarletteHTTPException) -> Response:
        """A readable page for people, and JSON for the page's own requests."""
        if request.url.path.startswith("/api/"):
            return await http_exception_handler(request, error)
        missing = error.status_code == 404
        text = "This page does not exist." if missing else "That did not work."
        return HTMLResponse(error_page.replace("<!-- message -->", text), error.status_code)

    @app.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
    def home() -> str:
        return page

    @app.get("/healthz")
    def health() -> dict[str, str]:
        return {"status": "ok", "mode": mode.value}

    @app.get("/stats")
    def stats() -> dict[str, Any]:
        return usage.report()

    @app.post("/api/ask")
    def ask(
        request: Request, response: Response, question: Annotated[str, Depends(read_question)]
    ) -> dict[str, Any]:
        response.headers["Cache-Control"] = "no-store"
        peer = request.client.host if request.client else ""
        address = request.headers.get(ip_header, "") if ip_header else peer
        visitor = visitor_key(address)

        def count(result: str) -> None:
            if TEST_HEADER not in request.headers:
                usage.add(visitor, result)

        try:
            limiter.take(visitor)
        except LimitReachedError as reached:
            log.warning("limit reached: %s", reached.scope)
            if reached.scope is Scope.EVERYONE:
                count("search_only")
                return search_json(index, question, "limit")
            raise HTTPException(
                429,
                "You have reached the hourly question limit. Please try again later.",
                headers={"Retry-After": str(reached.retry_after)},
            ) from None
        try:
            if mode is Mode.SEARCH:
                count("search_only")
                return search_json(index, question, "preview")
            answer = answer_question(question, index, client)
            result = answer_json(question, answer, index, documents)
            count("answered" if result["answered"] else "dont_know")
            return result
        except ModelUnavailableError as error:
            log.error("model unavailable: %s", error)
            count("search_only")
            return search_json(index, question, "outage")
        except Exception as error:
            # The server would log the full error, which could contain the question.
            log.error("unexpected error: %s", type(error).__name__)
            raise HTTPException(500, "Something went wrong. Please try again.") from None

    app.mount("/static", StaticFiles(directory=STATIC))
    return app


def app_from_environment() -> FastAPI:
    documents = load_corpus(Path(os.environ.get("CORPUS_DIR", "corpus/emory")))
    chosen = mode()
    notices = [NOTICES[chosen]]
    if documents[0].placeholder:
        notices.append(PLACEHOLDER_NOTICE)
    return create_app(
        SearchIndex(chunk_corpus(documents), meaning=shared()),
        make_client(),
        QuestionLimiter(),
        tuple(notices),
        os.environ.get("CLIENT_IP_HEADER") or None,
        chosen,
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
