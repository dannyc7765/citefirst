"""Convert studentaid.gov pages saved from a browser into corpus documents.

Run it: python -m policy_qa.studentaid
It reads corpus/real/studentaid-html/ and writes corpus/real/studentaid/. Text
that is left out on purpose is printed, so a missing rule can be noticed.
"""

import re
from datetime import date
from html.parser import HTMLParser
from itertools import pairwise
from pathlib import Path

from policy_qa.documents import parse_document
from policy_qa.tables import CELL

PAGE_LIST = Path("docs/studentaid-pages.md")
SAVED_PAGES = Path("corpus/real/studentaid-html")
OUTPUT = Path("corpus/real/studentaid")

_MAIN_ID = "fsa-main-content"
_SAVED_FROM = re.compile(r"<!-- saved from url=\(\d+\)(\S+) -->")
_LISTED = re.compile(r"^\| `([\w-]+)` \| (https://\S+) \|$", re.MULTILINE)
_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
_BLOCKS = _HEADINGS | {"p", "div", "section", "ul", "ol", "li", "table", "tr", "br"}
_SKIPPED = {"script", "style", "noscript", "svg", "iframe", "fsa-side-nav", "fsa-breadcrumb"}
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta"} | {
    "source",
    "track",
    "wbr",
}


class ConversionError(ValueError):
    """The saved page does not look the way the converter expects."""


class _MainText(HTMLParser):
    """Collect the main area as Markdown blocks."""

    def __init__(self) -> None:
        super().__init__()
        self.blocks: list[str] = []
        self.dropped: list[str] = []
        self._open: list[str] = []
        self._main_depth: int | None = None
        self._text = ""
        self._linked = ""  # the part of _text that is inside links
        self._bullet = False
        self._in_cell = False  # inside a table cell, whose row stays on one line
        self._cells = ""  # the kinds of cell in this row: "h" for a heading, "d" for data

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _BLOCKS:
            self._end_line(tag)
        if tag == "li":
            self._bullet = True
        if tag in {"td", "th"}:
            # A cell across several columns holds notes or a title, not a value.
            self._in_cell = dict(attrs).get("colspan") in {None, "", "1"}
            self._cells += tag[1]
            if not self._in_cell:
                self._finish_block()
            elif self._text.strip():
                self._text += CELL
        if tag in _VOID:
            return
        self._open.append(tag)
        if dict(attrs).get("id") == _MAIN_ID:
            self._main_depth = len(self._open)

    def handle_endtag(self, tag: str) -> None:
        if tag not in self._open:
            return
        if tag in _BLOCKS:
            self._end_line(tag)
        if tag in {"td", "th"}:
            self._in_cell = False
        if tag == "tr":
            if set(self._cells) == {"h"} and self.blocks and CELL in self.blocks[-1]:
                self.blocks.append(CELL.join(["---"] * len(self._cells)))
            self._cells = ""
        while self._open.pop() != tag:
            pass
        if self._main_depth is not None and len(self._open) < self._main_depth:
            self._main_depth = None
        if tag == "li":
            self._bullet = False

    def handle_data(self, data: str) -> None:
        if self._main_depth is None or _SKIPPED & set(self._open):
            return
        self._text += data
        if "a" in self._open:
            self._linked += data

    def _end_line(self, tag: str) -> None:
        if self._in_cell and tag != "tr":
            self._text += " "
        else:
            self._finish_block()

    def _finish_block(self) -> None:
        text = " ".join(self._text.split())
        only_link = text == " ".join(self._linked.split())
        self._text = self._linked = ""
        if not text:
            return
        heading = next((tag for tag in reversed(self._open) if tag in _HEADINGS), None)
        # A heading or loose line that is only a link points to another page. A
        # link inside a paragraph or list item is part of the rules, so it stays.
        if only_link and not {"p", "li", "tr"} & set(self._open):
            self.dropped.append(text)
        elif heading:
            self.blocks.append(f"{'#' * int(heading[1])} {text}")
        elif self._bullet:
            depth = sum(tag in {"ul", "ol"} for tag in self._open)
            self.blocks.append(f"{'  ' * max(depth - 1, 0)}- {text}")
            self._bullet = False
        else:
            self.blocks.append(text)


def _drop_empty_headings(blocks: list[str], dropped: list[str]) -> list[str]:
    """Remove headings with nothing under them, such as "Additional Links"."""
    kept: list[str] = []
    level_below = 0  # level of the next heading kept; 0 means text comes next
    for block in reversed(blocks):
        marks = re.match(r"#+(?= )", block)
        level = len(marks[0]) if marks else 0
        if marks and (not kept or 0 < level_below <= level):
            dropped.append(block)
            continue
        kept.append(block)
        level_below = level
    return kept[::-1]


def _join(blocks: list[str]) -> str:
    """Keep the items of a list, and the rows of a table, on neighboring lines."""
    body = blocks[0]
    for before, block in pairwise(blocks):
        together = block.lstrip().startswith("- ") or (CELL in before and CELL in block)
        body += ("\n" if together else "\n\n") + block
    return body


def convert(html: str, listed: dict[str, str], saved: date) -> tuple[str, str, list[str]]:
    """Return the document's ID, its Markdown, and the text that was left out."""
    address = _SAVED_FROM.search(html[:2000])
    if not address:
        raise ConversionError("the page address is not recorded in the file")
    url = re.split(r"[?#]", address[1])[0].rstrip("/")
    if url not in listed:
        raise ConversionError(f"{url} is not in {PAGE_LIST}")
    page = _MainText()
    page.feed(html)
    page.close()
    blocks = _drop_empty_headings(page.blocks, page.dropped)
    titles = [block for block in blocks if block.startswith("# ")]
    if len(titles) != 1 or blocks[0] != titles[0]:
        raise ConversionError("expected the main text to start with its only top heading")
    header = f"title: {titles[0][2:]}\nsource_url: {url}\nfetched: {saved}\nplaceholder: false"
    text = f"---\n{header}\n---\n\n{_join(blocks)}\n"
    parse_document(listed[url], text)  # fails here if the app could not load it
    return listed[url], text, page.dropped


def main() -> None:
    listed = {url: name for name, url in _LISTED.findall(PAGE_LIST.read_text(encoding="utf-8"))}
    paths = sorted(SAVED_PAGES.glob("*.html"))
    if not paths:
        raise SystemExit(f"no .html files in {SAVED_PAGES}")
    OUTPUT.mkdir(exist_ok=True)
    for path in paths:
        saved = date.fromtimestamp(path.stat().st_mtime)
        try:
            name, text, dropped = convert(path.read_text(encoding="utf-8"), listed, saved)
        except ConversionError as error:
            print(f"FAILED {path.name}: {error}")
            continue
        (OUTPUT / f"{name}.md").write_text(text, encoding="utf-8", newline="\n")
        print(f"{name}: {len(text.split())} words. Left out: {' / '.join(dropped) or 'nothing'}")


if __name__ == "__main__":
    main()
