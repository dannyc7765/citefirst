import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient

from policy_qa import web
from policy_qa.answer import I_DONT_KNOW
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import load_corpus
from policy_qa.fake_model import Json, fake_client, message, quote_top_passage
from policy_qa.limits import QuestionLimiter
from policy_qa.search import SearchIndex

CORPUS = Path(__file__).parents[1] / "corpus/placeholder"
INDEX = SearchIndex(chunk_corpus(load_corpus(CORPUS)))
QUESTION = "When is the honors thesis due?"


def site(
    reply: Callable[[Json], httpx2.Response] = quote_top_passage,
    limiter: QuestionLimiter | None = None,
    ip_header: str | None = None,
) -> TestClient:
    app = web.create_app(INDEX, fake_client(reply), limiter or QuestionLimiter(), (), ip_header)
    return TestClient(app)


def ask(client: TestClient, question: Any = QUESTION, **headers: str) -> httpx2.Response:
    return client.post("/api/ask", json={"question": question}, headers=headers)


def test_answer_has_quotes_with_their_source() -> None:
    response = ask(site())
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    result = response.json()
    assert result["answered"] is True
    quote = result["sentences"][0]["quotes"][0]
    assert quote["url"].startswith("https://example.edu/")
    assert quote["title"] and quote["section"] and quote["saved"] == "2026-12-11"


def test_sentence_without_a_source_has_no_quotes() -> None:
    def add_unsourced(request: Json) -> httpx2.Response:
        content = quote_top_passage(request).json()["content"]
        return message([*content, {"type": "text", "text": " Extensions are easy."}])

    last = ask(site(add_unsourced)).json()["sentences"][-1]
    assert last == {"text": "Extensions are easy.", "quotes": []}


def test_unknown_answer() -> None:
    result = ask(site(), "zebra parking").json()
    assert result == {"answered": False, "text": I_DONT_KNOW, "sentences": []}


@pytest.mark.parametrize("question", ["", "   ", "x" * 501, None, 5])
def test_bad_questions_do_not_use_the_allowance(question: Any) -> None:
    client = site(limiter=QuestionLimiter(per_hour=1))
    assert ask(client, question).status_code == 400
    assert ask(client).status_code == 200


@pytest.mark.parametrize(
    ("body", "content_type", "status"),
    [
        ("{", "application/json", 400),
        ("[]", "application/json", 400),
        ("[" * 7000, "application/json", 400),
        (b"\xff", "application/json", 400),
        ("x" * 8001, "application/json", 413),
        ('{"question": "honors"}', "text/plain", 415),
    ],
)
def test_bad_bodies(body: str | bytes, content_type: str, status: int) -> None:
    response = site().post("/api/ask", content=body, headers={"content-type": content_type})
    assert response.status_code == status


def test_hourly_limit() -> None:
    client = site(limiter=QuestionLimiter(per_hour=1))
    ask(client)
    response = ask(client)
    assert response.status_code == 429
    assert "hourly" in response.json()["detail"]
    assert 0 < int(response.headers["retry-after"]) <= 3600


def test_daily_limit() -> None:
    client = site(limiter=QuestionLimiter(per_day=1))
    ask(client)
    response = ask(client)
    assert response.status_code == 429
    assert "daily" in response.json()["detail"]


def test_proxy_header_separates_visitors_only_when_configured() -> None:
    trusting = site(limiter=QuestionLimiter(per_hour=1), ip_header="x-visitor")
    assert ask(trusting, **{"x-visitor": "203.0.113.1"}).status_code == 200
    assert ask(trusting, **{"x-visitor": "203.0.113.2"}).status_code == 200
    assert ask(trusting, **{"x-visitor": "203.0.113.1"}).status_code == 429

    default = site(limiter=QuestionLimiter(per_hour=1))
    assert ask(default, **{"x-forwarded-for": "203.0.113.1"}).status_code == 200
    assert ask(default, **{"x-forwarded-for": "203.0.113.2"}).status_code == 429


def test_outages_and_bugs_never_log_the_question(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    caplog.set_level(logging.DEBUG, logger="policy_qa")
    secret = "honors xyzzy"
    outage = ask(site(lambda request: httpx2.Response(400, json={"error": secret})), secret)
    assert outage.status_code == 503

    def crash(question: str, *_: object) -> None:
        raise RuntimeError(question)

    monkeypatch.setattr(web, "answer_question", crash)
    bug = ask(site(), secret)
    assert bug.status_code == 500
    assert "xyzzy" not in outage.text + bug.text + caplog.text
    assert "testclient" not in caplog.text
    assert "BadRequestError" in caplog.text and "RuntimeError" in caplog.text


def test_page_shows_notices_disclaimer_and_security_headers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CORPUS_DIR", str(CORPUS))
    client = TestClient(web.app_from_environment())
    page = client.get("/")
    assert web.FAKE_MODEL_NOTICE in page.text
    assert web.PLACEHOLDER_NOTICE in page.text
    assert "not affiliated with or endorsed by" in page.text
    assert "default-src 'none'" in page.headers["content-security-policy"]
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/style.css").status_code == 200
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 404


def test_access_log_is_off(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}
    monkeypatch.setenv("CORPUS_DIR", str(CORPUS))
    monkeypatch.setattr(web.uvicorn, "run", lambda app, **options: seen.update(options))
    web.main()
    assert seen["access_log"] is False
    assert seen["proxy_headers"] is False
