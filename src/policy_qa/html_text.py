"""Turn the main area of a saved web page into Markdown blocks."""

import re
from html.parser import HTMLParser
from itertools import pairwise

from policy_qa.tables import CELL

Attributes = dict[str, str | None]

_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
_BLOCKS = _HEADINGS | {"p", "div", "section", "ul", "ol", "li", "table", "tr", "br"}
_SKIPPED = {"script", "style", "noscript", "svg", "iframe", "nav"}
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta"} | {
    "source",
    "track",
    "wbr",
}


class ConversionError(ValueError):
    """The saved page does not look the way the converter expects."""


class MainText(HTMLParser):
    """Collect a page's main area as Markdown blocks.

    Each site says where its main area is, and what to skip inside it.
    """

    drop_links = True  # leave out lines that are only a link to another page

    def starts_main(self, tag: str, attrs: Attributes) -> bool:
        raise NotImplementedError

    def is_skipped(self, tag: str, attrs: Attributes) -> bool:
        return tag in _SKIPPED

    def __init__(self) -> None:
        super().__init__()
        self.blocks: list[str] = []
        self.dropped: list[str] = []
        self._open: list[str] = []
        self._main_depth: int | None = None
        self._skip_depth: int | None = None
        self._text = ""
        self._linked = ""  # the part of _text that is inside links
        self._bullet = False
        self._in_cell = False  # inside a table cell, whose row stays on one line
        self._cells = ""  # the kinds of cell in this row: "h" for a heading, "d" for data
        self._first_row = False
        self._all_bold = True  # no plain text in this row yet

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag in _BLOCKS:
            self._end_line(tag)
        if tag == "li":
            self._bullet = True
        if tag == "table":
            self._first_row = True
        if tag == "tr":
            self._cells, self._all_bold = "", True
        if tag in {"td", "th"}:
            # A cell across several columns holds notes or a title, not a value.
            self._in_cell = values.get("colspan") in {None, "", "1"}
            self._cells += tag[1]
            if not self._in_cell:
                self._finish_block()
            elif self._text.strip():
                self._text += CELL
        if tag in _VOID:
            return
        self._open.append(tag)
        if self._main_depth is None and self.starts_main(tag, values):
            self._main_depth = len(self._open)
        if self._skip_depth is None and self.is_skipped(tag, values):
            self._skip_depth = len(self._open)

    def handle_endtag(self, tag: str) -> None:
        if tag not in self._open:
            return
        if tag in _BLOCKS:
            self._end_line(tag)
        if tag in {"td", "th"}:
            self._in_cell = False
        if tag == "tr":
            # Some pages mark column names only by making the whole first row bold.
            names = set(self._cells) == {"h"} or (self._first_row and self._all_bold)
            if names and self.blocks and self.blocks[-1].count(CELL) == len(self._cells) - 1 > 0:
                self.blocks.append(CELL.join(["---"] * len(self._cells)))
            self._cells, self._first_row = "", False
        while self._open.pop() != tag:
            pass
        if self._main_depth is not None and len(self._open) < self._main_depth:
            self._main_depth = None
        if self._skip_depth is not None and len(self._open) < self._skip_depth:
            self._skip_depth = None
        if tag == "li":
            self._bullet = False

    def handle_data(self, data: str) -> None:
        if self._main_depth is None or self._skip_depth is not None:
            return
        self._text += data
        if data.strip() and not {"b", "strong", "th"} & set(self._open):
            self._all_bold = False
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
        if self.drop_links and only_link and not {"p", "li", "tr"} & set(self._open):
            self.dropped.append(text)
        elif heading:
            self.blocks.append(f"{'#' * int(heading[1])} {text}")
        elif self._bullet:
            depth = sum(tag in {"ul", "ol"} for tag in self._open)
            self.blocks.append(f"{'  ' * max(depth - 1, 0)}- {text}")
            self._bullet = False
        else:
            self.blocks.append(text)


def drop_empty_headings(blocks: list[str], dropped: list[str]) -> list[str]:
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


def join_blocks(blocks: list[str]) -> str:
    """Keep the items of a list, and the rows of a table, on neighboring lines."""
    body = blocks[0]
    for before, block in pairwise(blocks):
        together = block.lstrip().startswith("- ") or (CELL in before and CELL in block)
        body += ("\n" if together else "\n\n") + block
    return body
