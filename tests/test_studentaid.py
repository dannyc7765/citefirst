from datetime import date

import pytest

from policy_qa.documents import parse_document
from policy_qa.studentaid import ConversionError, convert

URL = "https://studentaid.gov/made-up"
LISTED = {URL: "99-made-up"}
DAY = date(2026, 12, 12)
BODY = """
<header><p>Menu</p></header>
<div id="fsa-main-content"><fsa-breadcrumb><span>Home</span></fsa-breadcrumb>
<h1><span>Made-up: Aid</span></h1>
<fsa-side-nav><h3>On This Page</h3><a href="#x">Rules</a></fsa-side-nav>
<p>Read <em>the <a href="/r">rules</a></em>
 first.<br> <ul><li>one,</li><li><div><p><a href="/t">two</a></p></div></li></ul></p>
<h2>Amounts</h2><table><tr><th>Year</th><th>Limit</th></tr><tr><td>1</td><td>$5</td></tr></table>
<div>Loose text.</div>
<h4><a href="/more">Learn More</a></h4>
<h3>Additional Links</h3><div><a href="/z">Elsewhere</a></div></div>
<footer><p>Footer</p></footer><script>var x = "<p>code</p>";</script>
"""


def page(body: str = BODY, url: str = URL) -> str:
    return f"<!DOCTYPE html>\n<!-- saved from url=(0030){url} -->\n<html><body>{body}</body></html>"


def test_keeps_the_rules_and_reports_what_it_leaves_out() -> None:
    name, text, dropped = convert(page(), LISTED, DAY)
    document = parse_document(name, text)
    assert (name, document.title, document.source_url) == ("99-made-up", "Made-up: Aid", URL)
    assert document.fetched == DAY
    assert document.placeholder is False
    assert document.body == (
        "# Made-up: Aid\n\nRead the rules first.\n- one,\n- two\n\n"
        "## Amounts\n\nYear | Limit\n--- | ---\n1 | $5\n\nLoose text."
    )
    assert dropped == ["Learn More", "Elsewhere", "### Additional Links"]


def test_address_details_are_ignored() -> None:
    assert convert(page(url=f"{URL}/?a=b#c"), LISTED, DAY)[0] == "99-made-up"


@pytest.mark.parametrize(
    ("html", "problem"),
    [
        ("<html></html>", "address is not recorded"),
        (page(url="https://studentaid.gov/other"), "is not in"),
        (page("<h1>Outside the main area</h1><p>x</p>"), "top heading"),
        (page('<div id="fsa-main-content"><h1>A</h1><p>x</p><h1>B</h1><p>y</p></div>'), "top"),
    ],
)
def test_unexpected_pages_are_refused(html: str, problem: str) -> None:
    with pytest.raises(ConversionError, match=problem):
        convert(html, LISTED, DAY)


def test_table_rows_stay_together_and_wide_cells_are_normal_text() -> None:
    body = """<div id="fsa-main-content"><h1>Rates</h1><table>
    <tr><th colspan="1"><div>Who</div></th><th><div>Rate</div></th></tr>
    <tr><td><div>Under<b>grads</b></div></td><td><p><a href="/r">6%</a></p></td></tr>
    <tr><td><a href="/x">Linked row</a></td></tr>
    <tr><td colspan="2"><p>*Both:</p><ol><li>Served</li><ul><li>on duty</li></ul><li>Left</li></ol>
    </td></tr></table><p>After.</p></div>"""
    _, text, dropped = convert(page(body), LISTED, DAY)
    assert text.split("# Rates\n\n")[1] == (
        "Who | Rate\n--- | ---\nUndergrads | 6%\n\nLinked row\n\n"
        "*Both:\n- Served\n  - on duty\n- Left\n\nAfter.\n"
    )
    assert dropped == []
