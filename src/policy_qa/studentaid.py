"""Convert studentaid.gov pages saved from a browser into corpus documents.

Run it: python -m policy_qa.studentaid
It reads corpus/real/studentaid-html/ and writes corpus/real/studentaid/. Text
that is left out on purpose is printed, so a missing rule can be noticed.
"""

import re
from datetime import date
from pathlib import Path

from policy_qa.documents import parse_document
from policy_qa.html_text import (
    Attributes,
    ConversionError,
    MainText,
    drop_empty_headings,
    join_blocks,
)

PAGE_LIST = Path("docs/studentaid-pages.md")
SAVED_PAGES = Path("corpus/real/studentaid-html")
OUTPUT = Path("corpus/real/studentaid")

_MAIN_ID = "fsa-main-content"
_SAVED_FROM = re.compile(r"<!-- saved from url=\(\d+\)(\S+) -->")
_LISTED = re.compile(r"^\| `([\w-]+)` \| (https://\S+) \|$", re.MULTILINE)


class _StudentAidText(MainText):
    def starts_main(self, tag: str, attrs: Attributes) -> bool:
        return attrs.get("id") == _MAIN_ID

    def is_skipped(self, tag: str, attrs: Attributes) -> bool:
        return tag in {"fsa-side-nav", "fsa-breadcrumb"} or super().is_skipped(tag, attrs)


def convert(html: str, listed: dict[str, str], saved: date) -> tuple[str, str, list[str]]:
    """Return the document's ID, its Markdown, and the text that was left out."""
    address = _SAVED_FROM.search(html[:2000])
    if not address:
        raise ConversionError("the page address is not recorded in the file")
    url = re.split(r"[?#]", address[1])[0].rstrip("/")
    if url not in listed:
        raise ConversionError(f"{url} is not in {PAGE_LIST}")
    page = _StudentAidText()
    page.feed(html)
    page.close()
    blocks = drop_empty_headings(page.blocks, page.dropped)
    titles = [block for block in blocks if block.startswith("# ")]
    if len(titles) != 1 or blocks[0] != titles[0]:
        raise ConversionError("expected the main text to start with its only top heading")
    header = f"title: {titles[0][2:]}\nsource_url: {url}\nfetched: {saved}\nplaceholder: false"
    text = f"---\n{header}\n---\n\n{join_blocks(blocks)}\n"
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
