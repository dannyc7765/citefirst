from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from policy_qa.documents import DocumentError, load_corpus, parse_document

PLACEHOLDERS = Path(__file__).parents[1] / "corpus" / "placeholder"

GOOD = """---
title: Parking: Rules
source_url: https://example.edu/parking
fetched: 2026-12-11
placeholder: true
---

# Parking

Permits cost $10.

---

Text after a divider.
"""


def test_parses_every_field() -> None:
    document = parse_document("parking", GOOD)
    assert document.doc_id == "parking"
    assert document.title == "Parking: Rules"
    assert document.source_url == "https://example.edu/parking"
    assert document.fetched == date(2026, 12, 11)
    assert document.placeholder is True
    assert document.body.startswith("# Parking")
    assert document.body.endswith("Text after a divider.")


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("---\ntitle", "title", "must start"),
        ("title: Parking: Rules\n", "", "missing or unknown fields: title"),
        ("placeholder: true", "placeholder: true\nauthor: X", "unknown fields: author"),
        ("placeholder: true", "placeholder: yes", "true or false"),
        ("fetched: 2026-12-11", "fetched: last week", "YYYY-MM-DD"),
        ("fetched: 2026-12-11", "fetched:", "bad header line"),
        ("fetched: 2026-12-11", "title: Again", "repeated field"),
        ("https://example.edu", "http://example.edu", "https link"),
        ("https://example.edu/parking", "javascript:alert(1)", "https link"),
    ],
)
def test_rejects_bad_headers(old: str, new: str, message: str) -> None:
    assert old in GOOD
    with pytest.raises(DocumentError, match=message):
        parse_document("parking", GOOD.replace(old, new, 1))


def test_rejects_unclosed_header_empty_body_and_empty_file() -> None:
    with pytest.raises(DocumentError, match="never closed"):
        parse_document("x", "---\ntitle: A\n")
    with pytest.raises(DocumentError, match="body is empty"):
        parse_document("x", GOOD.split("# Parking")[0])
    with pytest.raises(DocumentError, match="must start"):
        parse_document("x", "")


def test_load_corpus_rejects_empty_and_mixed_folders(tmp_path: Path) -> None:
    with pytest.raises(DocumentError, match="no .md documents"):
        load_corpus(tmp_path)
    (tmp_path / "a.md").write_text(GOOD, encoding="utf-8")
    real = GOOD.replace("placeholder: true", "placeholder: false")
    (tmp_path / "b.md").write_text(real, encoding="utf-8")
    with pytest.raises(DocumentError, match="mixes"):
        load_corpus(tmp_path)


def test_committed_documents_are_clearly_made_up() -> None:
    documents = load_corpus(PLACEHOLDERS)
    assert len(documents) == 6
    for document in documents:
        assert document.placeholder
        assert urlsplit(document.source_url).hostname == "example.edu"
        assert "(made-up)" in document.title
        assert "fictional" in document.body
        assert "emory" not in document.body.lower()
