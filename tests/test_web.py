import hashlib
import logging
import re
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
from policy_qa.model import Mode
from policy_qa.search import SearchIndex

CORPUS = Path(__file__).parents[1] / "corpus/placeholder"
INDEX = SearchIndex(chunk_corpus(load_corpus(CORPUS)))
QUESTION = "When is the honors thesis due?"


def site(
    reply: Callable[[Json], httpx2.Response] = quote_top_passage,
    limiter: QuestionLimiter | None = None,
    ip_header: str | None = None,
    mode: Mode = Mode.FAKE,
) -> TestClient:
    limiter = limiter or QuestionLimiter()
    app = web.create_app(INDEX, fake_client(reply), limiter, (), ip_header, mode)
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
    assert last == {"text": "Extensions are easy.", "kind": "unsourced", "quotes": []}


def test_a_gap_is_not_labelled_as_a_claim() -> None:
    def add_gap(request: Json) -> httpx2.Response:
        content = quote_top_passage(request).json()["content"]
        gap = " The passages I found don't cover extensions."
        return message([*content, {"type": "text", "text": gap}])

    kinds = [s["kind"] for s in ask(site(add_gap)).json()["sentences"]]
    assert kinds[0] == "sourced" and kinds[-1] == "not_covered"


def test_unknown_answer() -> None:
    result = ask(site(), "zebra parking").json()
    assert result == {"answered": False, "text": I_DONT_KNOW, "sentences": [], "closest": []}


def unsure(_: Json) -> httpx2.Response:
    return message([{"type": "text", "text": "NO_ANSWER"}])


def test_i_dont_know_points_to_the_closest_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(web, "CLOSEST_MIN_SCORE", 0)  # the made-up pages score low
    result = ask(site(unsure)).json()
    assert result["answered"] is False and result["text"] == I_DONT_KNOW
    assert 1 <= len(result["closest"]) <= web.CLOSEST_PAGES
    urls = [page["url"] for page in result["closest"]]
    assert len(set(urls)) == len(urls)
    assert all(len(page["text"]) <= web.EXCERPT_CHARS + 2 for page in result["closest"])


def test_i_dont_know_leaves_out_pages_below_the_threshold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scores = [hit.score for hit in INDEX.search(QUESTION, 8)]
    monkeypatch.setattr(web, "CLOSEST_MIN_SCORE", max(scores) + 1)
    assert ask(site(unsure)).json()["closest"] == []
    # Search-only results, when no AI answers are left, are not filtered.
    client = site(unsure, limiter=QuestionLimiter(per_day=1))
    ask(client)
    assert ask(client).json()["closest"]
    # Between the scores: only the pages that clear it.
    middle = sorted(set(scores))[-2]
    monkeypatch.setattr(web, "CLOSEST_MIN_SCORE", middle + 1e-9)
    shown = ask(site(unsure)).json()["closest"]
    assert len(shown) == 1


def test_without_a_key_the_site_only_searches() -> None:
    def never(_: Json) -> httpx2.Response:
        raise AssertionError("the model was called")

    client = site(never, mode=Mode.SEARCH)
    result = ask(client).json()
    assert result["text"] == web.WHY_SEARCH_ONLY["preview"]
    assert result["closest"] and not result["sentences"]
    assert ask(client, "zebra parking").json()["text"] == "No page matches your question."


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


def test_after_the_daily_limit_the_site_only_searches() -> None:
    calls = 0

    def reply(request: Json) -> httpx2.Response:
        nonlocal calls
        calls += 1
        return quote_top_passage(request)

    client = site(reply, limiter=QuestionLimiter(per_day=1))
    assert ask(client).json()["answered"] is True
    result = ask(client).json()
    assert result["text"] == web.WHY_SEARCH_ONLY["limit"] and result["closest"]
    assert calls == 1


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
    assert outage.status_code == 200
    assert outage.json()["text"] == web.WHY_SEARCH_ONLY["outage"] and outage.json()["closest"]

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
    assert web.NOTICES[Mode.FAKE] in page.text
    assert web.PLACEHOLDER_NOTICE in page.text
    assert "not affiliated with or endorsed by Emory University" in page.text
    assert "default-src 'none'" in page.headers["content-security-policy"]
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/style.css").status_code == 200
    assert client.get("/healthz").json() == {"status": "ok", "mode": "fake"}
    assert client.head("/").status_code == 200


STATIC = Path(web.__file__).parent / "static"


def test_pages_ask_for_the_current_version_of_each_file() -> None:
    """A browser that cached an older style.css must not use it with a newer page."""
    client = site()
    for response in (client.get("/"), client.get("/nothing")):
        assert response.headers["cache-control"] == "no-cache"
        wanted = re.findall(r'"/static/([^"?]+)(?:\?v=([0-9a-f]+))?"', response.text)
        assert wanted, "the page asks for no files"
        for name, version in wanted:
            digest = hashlib.sha256((STATIC / name).read_bytes()).hexdigest()
            assert version and digest.startswith(version), f"{name} is not versioned"
            kept = client.get(f"/static/{name}?v={version}")
            assert kept.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert client.get("/static/app.js").headers["cache-control"] == "no-cache"
    assert client.get("/static/app.js?v=old").headers["cache-control"] == "no-cache"
    assert client.get("/static/none.js?v=x").headers["cache-control"] == "no-cache"
    assert ask(site()).headers["cache-control"] == "no-store"


def test_error_pages_are_readable_and_never_repeat_the_address() -> None:
    missing = site().get("/docs/xyzzy")
    assert missing.status_code == 404
    assert "This page does not exist." in missing.text and 'href="/"' in missing.text
    assert "xyzzy" not in missing.text
    assert "content-security-policy" in missing.headers
    wrong = site().get("/api/ask")
    assert wrong.status_code == 405 and wrong.json() == {"detail": "Method Not Allowed"}


def test_usage_counts_people_but_not_the_owners_checks() -> None:
    client = site(ip_header="x-visitor")
    ask(client, **{"x-visitor": "203.0.113.1"})
    ask(client, "zebra parking", **{"x-visitor": "203.0.113.1"})
    ask(client, **{"x-visitor": "203.0.113.2"})
    ask(client, **{"x-visitor": "203.0.113.3", web.TEST_HEADER: "1"})
    ask(client, "", **{"x-visitor": "203.0.113.4"})
    stats = client.get("/stats")
    (counts,) = stats.json()["days"].values()
    assert counts == {"questions": 3, "askers": 2, "answered": 2, "dont_know": 1}
    assert "203.0.113" not in stats.text


def test_access_log_is_off(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}
    monkeypatch.setenv("CORPUS_DIR", str(CORPUS))
    monkeypatch.setattr(web.uvicorn, "run", lambda app, **options: seen.update(options))
    web.main()
    assert seen["access_log"] is False
    assert seen["proxy_headers"] is False
