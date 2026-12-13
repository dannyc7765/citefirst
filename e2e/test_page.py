"""The page in a real browser, on a phone and a desktop size, with the fake model.

pytest e2e --browser-channel chrome     (or: playwright install chromium; pytest e2e)
"""

import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Page, expect

from policy_qa import web
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import load_corpus
from policy_qa.fake_model import Json, fake_client, message, quote_top_passage
from policy_qa.limits import QuestionLimiter
from policy_qa.model import Mode
from policy_qa.search import SearchIndex

INDEX = SearchIndex(chunk_corpus(load_corpus(Path(__file__).parents[1] / "corpus/emory")))


def reply(request: Json):
    """Scripted replies that show each kind of sentence."""
    if "cum laude" in str(request["messages"]):
        return message([{"type": "text", "text": "NO_ANSWER"}])
    content = quote_top_passage(request).json()["content"]
    extra = " Extensions are easy. The passages I found don't cover fees."
    return message([*content, {"type": "text", "text": extra}])


@pytest.fixture(scope="session")
def address() -> Iterator[str]:
    notices = (web.NOTICES[Mode.REAL],)
    app = web.create_app(INDEX, fake_client(reply), QuestionLimiter(per_hour=1000), notices)
    server = uvicorn.Server(uvicorn.Config(app, port=8123, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield "http://127.0.0.1:8123"
    server.should_exit = True
    thread.join()


@pytest.fixture(params=[(360, 740), (1280, 800)], ids=["phone", "desktop"])
def site(request: pytest.FixtureRequest, page: Page, address: str) -> Page:
    width, height = request.param
    page.set_viewport_size({"width": width, "height": height})
    page.goto(address)
    return page


def check(page: Page) -> None:
    """No accessibility problem that axe can find, and no sideways scrolling."""
    results = Axe().run(page)
    assert results.violations_count == 0, results.generate_report()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_answer_with_each_kind_of_sentence(site: Page) -> None:
    check(site)
    site.get_by_label("Your question").fill("can i take a cs major class s/u?")
    site.keyboard.press("Enter")
    answer = site.get_by_role("region", name="Answer")
    expect(answer).to_be_focused()
    expect(answer.locator("blockquote").first).to_be_visible()
    expect(answer.get_by_text("No source for this sentence.")).to_be_visible()
    expect(answer.get_by_text("The app did not find this.")).to_be_visible()
    assert answer.get_by_role("link").first.get_attribute("href").startswith("https://")
    check(site)


def test_sample_question_without_an_answer_shows_the_closest_pages(site: Page) -> None:
    site.get_by_role("button", name="What GPA do I need for cum laude?").click()
    expect(site.get_by_text("I don't know.")).to_be_visible()
    expect(site.get_by_text("Not covered by the pages")).to_be_visible()
    expect(site.get_by_role("heading", name="Closest pages")).to_be_visible()
    check(site)


def test_search_results_are_not_shown_as_i_dont_know(site: Page) -> None:
    """When the daily AI answers are used up, the passages are search results, not a refusal."""
    text = web.WHY_SEARCH_ONLY["limit"]
    body = {"answered": False, "text": text, "sentences": [], "closest": []}
    site.route("**/api/ask", lambda route: route.fulfill(json=body))
    site.get_by_role("button", name="Can I take a CS major class S/U?").click()
    expect(site.get_by_text(text)).to_be_visible()
    expect(site.get_by_text("Search results")).to_be_visible()
    expect(site.get_by_text("Not covered by the pages")).to_be_hidden()


def test_shift_enter_is_a_new_line(site: Page) -> None:
    box = site.get_by_label("Your question")
    box.fill("one")
    box.press("Shift+Enter")
    expect(box).to_have_value("one\n")
    expect(site.get_by_role("region", name="Answer")).to_be_hidden()


def test_an_error_is_shown_and_the_button_works_again(site: Page) -> None:
    site.route("**/api/ask", lambda route: route.abort())
    site.get_by_label("Your question").fill("hello")
    site.get_by_role("button", name="Ask", exact=True).click()
    expect(site.get_by_role("status")).to_have_text("Could not reach the site. Please try again.")
    expect(site.get_by_role("button", name="Ask", exact=True)).to_be_enabled()


def test_missing_page(site: Page, address: str) -> None:
    site.goto(f"{address}/nothing")
    expect(site.get_by_role("heading")).to_have_text("This page does not exist.")
    check(site)


def test_dark_mode_has_enough_contrast(site: Page, address: str) -> None:
    site.emulate_media(color_scheme="dark")
    site.goto(address)
    site.get_by_role("button", name="Can I take a CS major class S/U?").click()
    expect(site.get_by_role("region", name="Answer")).to_be_visible()
    check(site)


def test_a_sentence_that_repeats_its_quote_is_shown_once(site: Page) -> None:
    source = {"title": "Page", "section": "Part", "url": "https://x.edu/", "saved": "2026-12-12"}
    quote = "All classes must be taken for a letter grade."
    body = {
        "answered": True,
        "text": "",
        "closest": [],
        "sentences": [
            # Same words, different spacing and punctuation: shown once, as the quote.
            {"text": "All classes must be taken  for a letter grade", "kind": "sourced",
             "quotes": [{**source, "text": quote}]},
            # Different words: the sentence and its quote are both shown.
            {"text": "Yes, it needs a letter grade.", "kind": "sourced",
             "quotes": [{**source, "text": "Classes need a letter grade."}]},
        ],
    }  # fmt: skip
    site.route("**/api/ask", lambda route: route.fulfill(json=body))
    site.get_by_role("button", name="Can I take a CS major class S/U?").click()
    answer = site.get_by_role("region", name="Answer")
    expect(answer.get_by_text("letter grade", exact=False)).to_have_count(3)
    expect(answer.locator("blockquote")).to_have_count(2)
    expect(answer.get_by_text("Yes, it needs a letter grade.")).to_be_visible()
    check(site)


def test_i_dont_know_without_close_pages_shows_no_list(site: Page) -> None:
    text = "I don't know. Nothing close."
    body = {"answered": False, "text": text, "sentences": [], "closest": []}
    site.route("**/api/ask", lambda route: route.fulfill(json=body))
    site.get_by_role("button", name="What GPA do I need for cum laude?").click()
    expect(site.get_by_text("Not covered by the pages")).to_be_visible()
    expect(site.get_by_role("heading", name="Closest pages")).to_have_count(0)
