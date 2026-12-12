"""Split documents into passages that follow the page's own headings.

Passage text is always copied exactly from the page, never rewritten, because
it is what the app quotes.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from policy_qa.documents import Document
from policy_qa.tables import repeat_column_names

MAX_WORDS = 220

_HEADING = re.compile(r"^(#{1,6})\s+(.+?)(?:\s+#+)?\s*$")
_FENCE = re.compile(r"^\s*(```|~~~)")

# Where an oversized section may be cut, best place first: between paragraphs,
# lines, sentences, then words. Each pattern cuts after the separator, so
# joining the pieces gives back the original text.
_CUTS = (r"(?<=\n\n)", r"(?<=\n)", r"(?<=[.!?] )", r"(?<=\s)")


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    document: Document
    headings: tuple[str, ...]
    text: str

    @property
    def search_text(self) -> str:
        """Title and headings are searchable too: "honors" may appear only there."""
        return "\n".join((self.document.title, *self.headings, self.text))


def split_sections(body: str) -> list[tuple[tuple[str, ...], str]]:
    """Return (heading path, text) for each section that has text of its own."""
    sections: list[tuple[tuple[str, ...], str]] = []
    path: list[tuple[int, str]] = []
    lines: list[str] = []
    fence = ""

    def close_section() -> None:
        text = "\n".join(lines).strip()
        if text:
            sections.append((tuple(title for _, title in path), text))
        lines.clear()

    for line in body.splitlines():
        marker = _FENCE.match(line)
        if marker and not fence:
            fence = marker[1]
        elif marker and marker[1] == fence:
            fence = ""
        heading = None if fence else _HEADING.match(line)
        if heading is None:
            lines.append(line)
            continue
        close_section()
        level = len(heading[1])
        path = [(depth, title) for depth, title in path if depth < level]
        path.append((level, heading[2]))
    close_section()
    return sections


def split_long(text: str, max_words: int, cuts: tuple[str, ...] = _CUTS) -> list[str]:
    """Cut text into pieces of at most max_words, at the best place available."""
    if max_words < 1:
        raise ValueError("max_words must be at least 1")
    if len(text.split()) <= max_words or not cuts:
        return [text]
    pieces: list[str] = []
    current = ""
    for part in re.split(cuts[0], text):
        if len((current + part).split()) <= max_words:
            current += part
            continue
        if current:
            pieces.append(current)
        *finished, current = split_long(part, max_words, cuts[1:])
        pieces.extend(finished)
    if current:
        pieces.append(current)
    return pieces


def chunk_document(document: Document, max_words: int = MAX_WORDS) -> list[Chunk]:
    passages = [
        (headings, piece.strip())
        for headings, text in split_sections(document.body)
        for piece in repeat_column_names(split_long(text, max_words))
        if piece.strip()
    ]
    return [
        Chunk(f"{document.doc_id}:{number}", document, headings, text)
        for number, (headings, text) in enumerate(passages)
    ]


def chunk_corpus(documents: Iterable[Document], max_words: int = MAX_WORDS) -> list[Chunk]:
    return [chunk for document in documents for chunk in chunk_document(document, max_words)]
