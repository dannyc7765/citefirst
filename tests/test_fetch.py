from pathlib import Path
from urllib.error import HTTPError

import pytest

from policy_qa.ingest import fetch


@pytest.fixture
def site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    (tmp_path / "list.md").write_text(
        "| `one` | https://example.edu/one |\n| `two` | https://example.edu/private/two |\n"
        "| `tab` | https://example.edu/one | One: Tab |\n",
        encoding="utf-8",
    )
    pages = {"https://example.edu/one": "1", "https://example.edu/private/two": "2"}

    def get(url: str) -> str:
        if url not in pages:
            raise HTTPError(url, 404, "Not Found", None, None)  # type: ignore[arg-type]
        return pages[url]

    monkeypatch.setattr(fetch, "PAGE_LIST", tmp_path / "list.md")
    monkeypatch.setattr(fetch, "SAVED_PAGES", tmp_path / "saved")
    monkeypatch.setattr(fetch, "DELAY_SECONDS", 0.0)
    monkeypatch.setattr(fetch, "get", get)
    return pages


def saved() -> set[str]:
    return {path.stem for path in fetch.SAVED_PAGES.iterdir()}


def test_blocked_pages_are_not_fetched(site: dict[str, str]) -> None:
    site["https://example.edu/robots.txt"] = "User-agent: *\nDisallow: /private/"
    fetch.main()
    assert saved() == {"one"}


def test_no_robots_file_means_no_rules(site: dict[str, str]) -> None:
    fetch.main()
    assert saved() == {"one", "two"}


def test_tabs_are_listed_but_never_fetched(site: dict[str, str]) -> None:
    assert fetch.listed_tabs() == {"tab": ("https://example.edu/one", "One: Tab")}
    assert "tab" not in fetch.listed_pages()


def test_other_robots_errors_stop_everything(monkeypatch: pytest.MonkeyPatch) -> None:
    def get(url: str) -> str:
        raise HTTPError(url, 503, "Unavailable", None, None)  # type: ignore[arg-type]

    monkeypatch.setattr(fetch, "get", get)
    with pytest.raises(HTTPError):
        fetch.robots_rules("example.edu")
