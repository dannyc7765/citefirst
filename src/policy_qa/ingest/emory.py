"""Convert the saved Emory pages into corpus documents.

Run it: python -m policy_qa.ingest.emory
It reads corpus/raw/emory-html/ and writes corpus/emory/. Staff names and
personal contact details are replaced by a marker, and office addresses stay. A
page is refused if a name or a personal address would still be in it.
"""

import html
import re
from collections.abc import Iterable
from datetime import date
from pathlib import Path

from policy_qa.documents import parse_document
from policy_qa.ingest.fetch import SAVED_PAGES, listed_pages, listed_tabs
from policy_qa.ingest.html_text import (
    Attributes,
    ConversionError,
    MainText,
    drop_empty_headings,
    join_blocks,
)

OUTPUT = Path("corpus/emory")
# Names found in the text that have no contact card, one per line. Kept out of git.
EXTRA_NAMES = Path("corpus/raw/emory-extra-names.txt")
NAME_REMOVED = "[name removed]"
EMAIL_REMOVED = "[email removed]"

# Addresses that belong to an office, not a person. Any other address is removed.
ROLE_EMAILS = frozenset(
    {
        "admission@emory.edu",
        "cs@emory.edu",
        "college@emory.edu",
        "cs-ms-admins@listserv.cc.emory.edu",
        "oue.advising@emory.edu",
        "oue.records@emory.edu",
    }
)

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_TITLE = re.compile(r"<title>(.*?)</title>", re.DOTALL)
# The department's contact cards store names as "Last, First".
_CARD_NAME = re.compile(r'data-sort="([^",]+), ([^"]+)"')
_ADDRESS_TITLE = r"(?:(?:Dr|Ms|Mrs|Mr|Prof|Professor)\.?\s+)?"
_SKIPPED_IDS = {"subnav-heading", "main"}
_SKIPPED_CLASSES = {
    "back-to-top",  # links inside the page
    "card-link",
    "sr-only",
    "structured-biography-directory",  # the staff list, with personal contact details
}


class _EmoryText(MainText):
    drop_links = False

    def starts_main(self, tag: str, attrs: Attributes) -> bool:
        return tag in {"main", "article"}

    def is_skipped(self, tag: str, attrs: Attributes) -> bool:
        classes = set((attrs.get("class") or "").split())
        return (
            bool(classes & _SKIPPED_CLASSES and "card-informational" not in classes)
            or attrs.get("id") in _SKIPPED_IDS
            or super().is_skipped(tag, attrs)
        )


def staff_names(pages: Iterable[str]) -> list[str]:
    """Full names and last names from the contact cards, longest first."""
    names: set[str] = set()
    for page in pages:
        for last, first in _CARD_NAME.findall(html.unescape(page)):
            names |= {f"{first} {last}", last}
    return sorted(names, key=lambda name: (-len(name), name))


def remove_personal(text: str, names: Iterable[str]) -> str:
    text = _EMAIL.sub(lambda m: m[0] if m[0].lower() in ROLE_EMAILS else EMAIL_REMOVED, text)
    for name in names:
        text = re.sub(rf"\b{_ADDRESS_TITLE}{re.escape(name)}\b", NAME_REMOVED, text)
    return text


def _is_only_markers(block: str) -> bool:
    rest = block.replace(NAME_REMOVED, "").replace(EMAIL_REMOVED, "")
    return rest != block and not any(character.isalnum() for character in rest)


def _fix_heading(block: str) -> str:
    """Text in a heading can't be quoted, so a sentence styled as one becomes text."""
    marks, _, text = block.partition(" ")
    if set(marks) != {"#"}:
        return block
    if text.endswith(".") or (text.endswith(":") and len(text.split()) > 6):
        return text
    return f"## {text}" if marks == "#" else block


def convert(
    name: str, url: str, page: str, saved: date, names: list[str], tab_title: str | None = None
) -> tuple[str, list[str]]:
    """Return the document's Markdown and the blocks that were left out.

    Every tab of a page has the same page title, so a tab brings its own.
    """
    title = _TITLE.search(page)
    if not title:
        raise ConversionError("the page has no title")
    shown = tab_title or " ".join(html.unescape(title[1]).split("|")[0].split())
    parser = _EmoryText()
    parser.feed(page)
    parser.close()
    if not parser.blocks or not parser.blocks[0].startswith("# "):
        raise ConversionError("expected the main text to start with its top heading")
    dropped: list[str] = []
    blocks: list[str] = []
    for block in parser.blocks[1:]:
        cleaned = remove_personal(block, names)
        if _is_only_markers(cleaned):
            dropped.append(cleaned)
        else:
            blocks.append(_fix_heading(cleaned))
    blocks = drop_empty_headings([f"# {shown}", *blocks], dropped)
    header = f"title: {shown}\nsource_url: {url}\nfetched: {saved}\nplaceholder: false"
    text = f"---\n{header}\n---\n\n{join_blocks(blocks)}\n"
    if remove_personal(text, names) != text:
        raise ConversionError("a name or a personal address is still in the text")
    parse_document(name, text)  # fails here if the app could not load it
    return text, dropped


def main() -> None:
    tabs = listed_tabs()
    listed = listed_pages() | {name: url for name, (url, _) in tabs.items()}
    pages = {}
    for name in listed:
        path = SAVED_PAGES / (f"{name}.htm" if name in tabs else f"{name}.html")
        if path.exists():
            pages[name] = path
        else:
            print(f"MISSING {name}")
    sources = {name: path.read_text(encoding="utf-8") for name, path in pages.items()}
    names = staff_names(sources.values())
    if not names:
        raise SystemExit("no staff names found on the contact cards, so nothing was written")
    names += [line.strip() for line in EXTRA_NAMES.read_text("utf-8").splitlines() if line.strip()]
    OUTPUT.mkdir(exist_ok=True)
    for name, source in sources.items():
        saved = date.fromtimestamp(pages[name].stat().st_mtime)
        tab_title = tabs[name][1] if name in tabs else None
        text, dropped = convert(name, listed[name], source, saved, names, tab_title)
        (OUTPUT / f"{name}.md").write_text(text, encoding="utf-8", newline="\n")
        print(f"{name}: {len(text.split())} words. Left out: {' / '.join(dropped) or 'nothing'}")


if __name__ == "__main__":
    main()
