"""Load and validate corpus documents.

A document is a Markdown file that starts with a small header:

    ---
    title: Grading Policy
    source_url: https://example.edu/policies/grading
    fetched: 2026-12-11
    placeholder: true
    ---

The header is checked strictly, because the app shows the title, link and date
next to every answer.
"""

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

FIELDS = frozenset({"title", "source_url", "fetched", "placeholder"})


class DocumentError(ValueError):
    """A corpus file is missing something or is malformed."""


@dataclass(frozen=True)
class Document:
    doc_id: str
    title: str
    source_url: str
    fetched: date
    placeholder: bool
    body: str


def parse_document(doc_id: str, text: str) -> Document:
    """Parse one file's text. Raises DocumentError if anything is wrong."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise DocumentError(f"{doc_id}: must start with a '---' header")
    try:
        end = next(i for i, line in enumerate(lines[1:], start=1) if line.strip() == "---")
    except StopIteration:
        raise DocumentError(f"{doc_id}: header is never closed") from None

    header: dict[str, str] = {}
    for line in lines[1:end]:
        key, separator, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if not separator or not value:
            raise DocumentError(f"{doc_id}: bad header line {line!r}")
        if key in header:
            raise DocumentError(f"{doc_id}: repeated field {key!r}")
        header[key] = value
    if header.keys() != FIELDS:
        wrong = sorted(header.keys() ^ FIELDS)
        raise DocumentError(f"{doc_id}: missing or unknown fields: {', '.join(wrong)}")

    url = urlsplit(header["source_url"])
    if url.scheme != "https" or not url.hostname:
        raise DocumentError(f"{doc_id}: source_url must be an https link")
    try:
        fetched = date.fromisoformat(header["fetched"])
    except ValueError:
        raise DocumentError(f"{doc_id}: fetched must be YYYY-MM-DD") from None
    if header["placeholder"] not in {"true", "false"}:
        raise DocumentError(f"{doc_id}: placeholder must be true or false")

    body = "\n".join(lines[end + 1 :]).strip()
    if not body:
        raise DocumentError(f"{doc_id}: body is empty")
    return Document(
        doc_id=doc_id,
        title=header["title"],
        source_url=header["source_url"],
        fetched=fetched,
        placeholder=header["placeholder"] == "true",
        body=body,
    )


def load_corpus(folder: Path) -> list[Document]:
    """Load every .md file in a folder, sorted by name.

    Placeholder and real documents may not be mixed, so made-up policies can
    never be served next to real ones.
    """
    paths = sorted(folder.glob("*.md"))
    if not paths:
        raise DocumentError(f"no .md documents in {folder}")
    documents = [parse_document(path.stem, path.read_text(encoding="utf-8")) for path in paths]
    if len({document.placeholder for document in documents}) > 1:
        raise DocumentError(f"{folder} mixes placeholder and real documents")
    return documents
