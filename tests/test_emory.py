from datetime import date

import pytest

from policy_qa.documents import parse_document
from policy_qa.ingest.emory import convert, remove_personal, staff_names
from policy_qa.ingest.html_text import ConversionError

DAY = date(2026, 12, 12)
URL = "https://example.edu/cs"
CARD = """<div class="card" data-sort="Example, Ana"><h4>Major Advisor</h4><h5>Dr. Ana Example</h5>
<a href="mailto:ana@emory.edu">ana@emory.edu</a><p>Ask the advisor.</p></div>"""
PAGE = f"""<html><head><title>Made-up Page | Emory University Catalog</title></head><body>
<nav><p>Menu</p></nav><main><nav><p>Crumbs</p></nav><h1>MADE-UP PAGE</h1>
<h4>This sentence is styled as a heading.</h4>
<h3><button>Who can help?</button></h3><a class="back-to-top" href="#top">Back to top</a>
<p>Write to Ms. Example at ana@emory.edu, or to OUE.Records@emory.edu.</p>
<table><tr><td><b>Course</b></td><td><strong>Name</strong></td></tr>
<tr><td><b>CS 1</b></td><td>Intro</td></tr></table>
<h1>Second Part</h1><p>More.</p>{CARD}
<div class="structured-biography-directory"><p>Staff list 404-555-0100</p></div>
</main><footer><p>Footer</p></footer></body></html>"""


def test_keeps_rules_and_offices_but_not_people() -> None:
    names = staff_names([PAGE])
    assert names == ["Ana Example", "Example"]
    text, dropped = convert("made-up", URL, PAGE, DAY, names)
    document = parse_document("made-up", text)
    assert (document.title, document.source_url, document.fetched) == ("Made-up Page", URL, DAY)
    assert document.body == (
        "# Made-up Page\n\nThis sentence is styled as a heading.\n\n### Who can help?\n\n"
        "Write to [name removed] at [email removed], or to OUE.Records@emory.edu.\n\n"
        "Course | Name\n--- | ---\nCS 1 | Intro\n\n## Second Part\n\nMore.\n\n"
        "#### Major Advisor\n\nAsk the advisor."
    )
    assert dropped == ["##### [name removed]", "[email removed]"]


def test_a_tab_uses_its_own_title() -> None:
    text, _ = convert("tab", URL, PAGE, DAY, staff_names([PAGE]), "Made-up Page: Second Tab")
    assert parse_document("tab", text).title == "Made-up Page: Second Tab"


def test_name_in_the_title_is_refused() -> None:
    page = PAGE.replace("Made-up Page |", "Ana Example |")
    with pytest.raises(ConversionError, match="still in the text"):
        convert("made-up", URL, page, DAY, staff_names([page]))


def test_last_name_inside_another_word_is_kept() -> None:
    assert remove_personal("Examples by Dr. Example", ["Example"]) == "Examples by [name removed]"
