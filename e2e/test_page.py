"""The page in a real browser, on a phone and a desktop size, with the fake model.

pytest e2e --browser-channel chrome     (or: playwright install chromium; pytest e2e)
"""

import os
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Locator, Page, expect

from policy_qa import guide, web
from policy_qa.answer import I_DONT_KNOW
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import load_corpus
from policy_qa.fake_model import Json, fake_client, message, quote_top_passage, quoting
from policy_qa.limits import QuestionLimiter
from policy_qa.meaning import shared
from policy_qa.model import Mode
from policy_qa.search import SearchIndex

INDEX = SearchIndex(
    chunk_corpus(load_corpus(Path(__file__).parents[1] / "corpus/emory")), meaning=shared()
)
PORT = int(os.environ.get("E2E_PORT", "8123"))  # so that two halves can run at once
NEXT = ("\nNEXT\n- ", "")
ALSO = ("\n- ", "")

# Written by hand, not by the model: they show the layout, and that search sends every rule
# the three questions need. The quotes go through the same checks as real ones.
SCRIPTED = {
    "last day to drop": quoting(
        (
            "You can drop a class in the first eight days of the semester (Add/Drop/Swap), ",
            "A student may change courses within the first eight days of the semester (the "
            "Add/Drop/Swap period).",
        ),
        (
            "and after that you can withdraw from it until the 43rd class day.",
            "Emory College of Arts and Sciences students may withdraw from one or more courses "
            "until the 43rd instructional day",
        ),
        (
            " Withdrawing later only works if you keep 12 credit hours or are a graduating senior "
            "with an approved underload.",
            "Emory College of Arts and Sciences students may withdraw from one or more courses "
            "until the 43rd instructional day of the fall and spring semesters provided that the "
            "student continues to carry a load of 12 credit hours or is in their final semester of "
            "residence as a graduating senior with an approved underload.",
        ),
        NEXT,
        (
            "To withdraw after the first eight days, fill in a withdrawal form for the Office for "
            "Undergraduate Education to approve.",
            "In order for a partial withdrawal to be processed, a student must complete a "
            "withdrawal form for approval by the Office for Undergraduate Education.",
        ),
    ),
    "failed cs 171": quoting(
        (
            "You can retake CS 171, but you get at most three attempts to pass it.",
            "A student may not attempt to pass a course any more than three times.",
        ),
        (
            " Every attempt counts in your overall GPA, and the first grade stays on your "
            "transcript.",
            "All courses repeated, whether passed or not, including the original course, will be "
            "calculated in the student’s grade-point average, and the original course grade will "
            "remain on the student’s transcript.",
        ),
        (
            " Your CS major GPA uses only the higher grade.",
            "The higher of the two grades will be used to calculate the CS major GPA.",
        ),
    ),
    "miss class if im sick": quoting(
        (
            "It depends on your instructor, who sets the attendance policy for the class.",
            "Although the College does not impose any automatic administrative penalties for a "
            "reasonable number of absences from class or laboratory, instructors may impose such "
            "penalties for their individual courses or set other specific policies about "
            "attendance and punctuality.",
        ),
        NEXT,
        (
            "If you miss an exam, give OUE documentation of your illness.",
            "Approval will be granted only for illnesses or other compelling reasons, and the "
            "student must provide documentation of the reason to OUE.",
        ),
    ),
}


def reply(request: Json):
    """Scripted replies. Anything else repeats the top result, with one unbacked sentence."""
    asked = str(request["messages"][0]["content"][-1])
    for words, scripted in SCRIPTED.items():
        if words in asked:
            return scripted(request)
    if "cum laude" in asked:
        return message([{"type": "text", "text": "NO_ANSWER"}])
    content = quote_top_passage(request).json()["content"]
    extra = " Extensions are easy. The passages I found don't cover fees."
    return message([*content, {"type": "text", "text": extra}])


def make_app(limiter: QuestionLimiter):
    return web.create_app(INDEX, fake_client(reply), limiter, (web.NOTICES[Mode.REAL],))


@pytest.fixture(scope="session")
def address() -> Iterator[str]:
    app = make_app(QuestionLimiter(per_hour=1000))
    server = uvicorn.Server(uvicorn.Config(app, port=PORT, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{PORT}"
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


def ask(site: Page, question: str) -> Locator:
    site.get_by_label("Your question").fill(question)
    site.keyboard.press("Enter")
    answer = site.get_by_role("region", name="Answer")
    expect(answer).to_be_focused()
    return answer


def test_the_question_box_and_the_ai_notice_are_on_the_first_screen(site: Page) -> None:
    expect(site.get_by_label("Your question")).to_be_in_viewport(ratio=1)
    expect(site.get_by_role("button", name="Ask", exact=True)).to_be_in_viewport(ratio=1)
    expect(site.get_by_text(web.NOTICES[Mode.REAL])).to_be_in_viewport(ratio=1)
    expect(site.get_by_text("Unofficial · not affiliated with Emory")).to_be_in_viewport()
    below = "document.querySelector('.how').getBoundingClientRect().top"
    tool = "document.getElementById('samples').getBoundingClientRect().bottom"
    assert site.evaluate(f"{below} > {tool}")
    check(site)


@pytest.mark.parametrize(
    ("question", "first", "also"),
    [
        ("when is the last day to drop a class", "first eight days", "12 credit hours"),
        ("i failed cs 171 what do i do", "at most three attempts", "only the higher grade"),
        ("can i miss class if im sick", "depends on your instructor", "documentation"),
    ],
)
def test_the_reported_failures(site: Page, question: str, first: str, also: str) -> None:
    answer = ask(site, question)
    lead = answer.get_by_role("heading", level=2)
    expect(lead).to_contain_text(first)
    expect(lead).to_be_in_viewport(ratio=1)
    expect(answer.get_by_text(also).first).to_be_visible()
    expect(site.locator(".lead")).to_be_hidden()
    assert site.get_by_role("heading", level=1).bounding_box()["height"] < 30  # shrunk
    # The link is visible at once. The quote is not, until it is asked for.
    expect(answer.locator(".sources a").first).to_be_visible()
    expect(answer.locator("blockquote").first).to_be_hidden()
    answer.get_by_text("Show the official text").click()
    expect(answer.locator("blockquote").first).to_be_visible()
    check(site)


def test_only_the_backed_sentence_is_shown(site: Page) -> None:
    answer = ask(site, "can i take a cs major class s/u?")
    expect(answer.get_by_text("Extensions are easy")).to_have_count(0)
    expect(answer.get_by_text("One sentence was left out")).to_be_visible()
    expect(answer.get_by_text("The official pages may still cover it.")).to_be_visible()
    assert answer.locator(".sources a").first.get_attribute("href").startswith("https://")
    check(site)


def test_when_it_cant_answer(site: Page) -> None:
    answer = ask(site, "What GPA do I need for cum laude?")
    expect(answer.get_by_role("heading", level=2)).to_have_text(I_DONT_KNOW)
    expect(answer.get_by_role("heading", name="Closest page")).to_be_visible()
    expect(answer.get_by_role("heading", name="Who to ask")).to_be_visible()
    expect(answer.locator(".closest a")).to_be_visible()
    check(site)


def test_search_results_are_not_shown_as_a_refusal(site: Page) -> None:
    """When the daily AI answers are used up, the passages are search results."""
    body = web.search_json(INDEX, "drop a class", "limit")
    site.route("**/api/ask", lambda route: route.fulfill(json=body))
    answer = ask(site, "drop a class")
    expect(answer.get_by_text(web.WHY_SEARCH_ONLY["limit"])).to_be_visible()
    expect(answer.get_by_text(I_DONT_KNOW)).to_have_count(0)
    expect(answer.locator(".closest a")).to_have_count(web.SEARCH_PAGES)
    check(site)


def test_starting_points_and_follow_ups_ask_by_themselves(site: Page) -> None:
    chips = site.locator("#samples .chip")
    expect(chips).to_have_text(list(guide.STARTERS))
    chips.first.click()
    answer = site.get_by_role("region", name="Answer")
    expect(answer).to_be_visible()
    next_question = answer.locator(".chips .chip").first
    text = next_question.inner_text()
    next_question.click()
    expect(answer.locator(".asked")).to_have_text(text)
    expect(answer.locator(".chips .chip", has_text=text)).to_have_count(0)
    check(site)


def test_everything_works_with_the_keyboard_alone(site: Page) -> None:
    def tab_to(what: Locator) -> None:
        for _ in range(40):
            site.keyboard.press("Tab")
            if what.evaluate("element => element === document.activeElement"):
                outline = "getComputedStyle(document.activeElement).outlineStyle"
                assert site.evaluate(outline) != "none"
                return
        raise AssertionError("the Tab key never got there")

    tab_to(site.get_by_label("Your question"))
    site.keyboard.type("can i miss class if im sick")
    tab_to(site.get_by_role("button", name="Ask", exact=True))
    site.keyboard.press("Enter")
    answer = site.get_by_role("region", name="Answer")
    expect(answer).to_be_focused()
    tab_to(answer.locator(".cite").first)
    tab_to(answer.locator(".sources a").first)
    tab_to(answer.locator("summary").first)
    site.keyboard.press("Enter")
    expect(answer.locator("blockquote").first).to_be_visible()
    tab_to(answer.get_by_role("button", name="Copy answer with source"))
    tab_to(answer.locator(".chips .chip").first)
    site.keyboard.press("Enter")
    expect(answer.locator(".asked")).not_to_have_text("can i miss class if im sick")


def test_copy_takes_the_answer_its_steps_and_the_link(site: Page, address: str) -> None:
    site.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=address)
    answer = ask(site, "can i miss class if im sick")
    answer.get_by_role("button", name="Copy answer with source").click()
    expect(site.get_by_role("status")).to_have_text("Copied.")
    copied = site.evaluate("navigator.clipboard.readText()")
    assert "It depends on your instructor" in copied and "- If you miss an exam" in copied
    assert "https://college.catalog.emory.edu/ecaspolicies/absences" in copied
    assert "unofficial" in copied and "Written by AI" in copied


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
    check(site)
    answer = ask(site, "when is the last day to drop a class")
    answer.get_by_text("Show the official text").click()
    expect(answer.locator(".calendar")).to_be_visible()
    check(site)


def test_no_sentence_is_shown_twice(site: Page) -> None:
    source = {"title": "Page", "section": "Part", "url": "https://x.edu/", "saved": "2026-12-12"}
    same, other = "All classes need a letter grade.", "Classes must be taken for a letter grade."
    body = {
        "kind": "answered",
        "answered": True,
        "text": "",
        "closest": [],
        "office": None,
        "calendar": None,
        "withheld": 0,
        "follow_ups": [],
        "sentences": [
            # Only spacing and punctuation differ from the quote.
            {"text": "All classes  need a letter grade", "kind": "sourced", "step": False,
             "quotes": [{**source, "text": same}]},
            # Two sentences share one quote.
            {"text": "Yes, for the major.", "kind": "sourced", "step": False,
             "quotes": [{**source, "text": other}]},
            {"text": "Pick a letter grade.", "kind": "sourced", "step": True,
             "quotes": [{**source, "text": other}]},
        ],
    }  # fmt: skip
    site.route("**/api/ask", lambda route: route.fulfill(json=body))
    answer = ask(site, "x")
    answer.get_by_text("Show the official text").click()
    expect(answer.locator("blockquote")).to_have_text([other])
    expect(answer.locator(".sources li")).to_have_count(1)
    check(site)


def test_a_refusal_without_a_close_page_is_one_line(site: Page) -> None:
    site.route("**/api/ask", lambda route: route.fulfill(json=NOTHING))
    answer = ask(site, "where can i park")
    expect(answer.locator("h3")).to_have_count(0)
    expect(answer.get_by_role("heading", level=2)).to_have_text(I_DONT_KNOW)


NOTHING = {
    "kind": "unknown", "answered": False, "text": I_DONT_KNOW, "sentences": [], "closest": [],
    "office": None, "calendar": None, "withheld": 0, "follow_ups": [],
}  # fmt: skip
