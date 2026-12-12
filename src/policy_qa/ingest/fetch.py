"""Save the pages listed in docs/emory-pages.md, slowly and only if robots.txt allows.

Run it: python -m policy_qa.ingest.fetch
Pages go to corpus/raw/emory-html/. A page that is already there is not fetched
again, so the file's date is the day it was saved.
"""

import re
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

PAGE_LIST = Path("docs/emory-pages.md")
SAVED_PAGES = Path("corpus/raw/emory-html")
DELAY_SECONDS = 10.0
# Generic on purpose: the request should not carry the owner's or project's name.
USER_AGENT = "python-page-saver/1.0"

_LISTED = re.compile(r"^\| `([\w-]+)` \| (https://\S+) \|$", re.MULTILINE)
_TAB = re.compile(r"^\| `([\w-]+)` \| (https://\S+) \| ([^|]+) \|$", re.MULTILINE)


class FetchError(RuntimeError):
    """A page could not be fetched as expected."""


def listed_pages() -> dict[str, str]:
    """File name to address, for every page in the list."""
    return dict(_LISTED.findall(PAGE_LIST.read_text(encoding="utf-8")))


def listed_tabs() -> dict[str, tuple[str, str]]:
    """File name to address and title, for the tabs saved by hand. Never fetched."""
    rows = _TAB.findall(PAGE_LIST.read_text(encoding="utf-8"))
    return {name: (url, title) for name, url, title in rows}


def get(url: str) -> str:
    request = Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
    with urlopen(request, timeout=30) as response:  # noqa: S310
        if urlsplit(response.url).path.rstrip("/") != urlsplit(url).path.rstrip("/"):
            raise FetchError(f"redirected to {response.url}")
        body: bytes = response.read()
    return body.decode("utf-8")


def robots_rules(host: str) -> RobotFileParser:
    """The site's rules. No robots.txt means no rules; any other failure stops."""
    rules = RobotFileParser()
    try:
        rules.parse(get(f"https://{host}/robots.txt").splitlines())
    except HTTPError as error:
        if error.code != 404:
            raise
        rules.parse([])
    return rules


def main() -> None:
    SAVED_PAGES.mkdir(parents=True, exist_ok=True)
    rules: dict[str, RobotFileParser] = {}
    for name, url in listed_pages().items():
        path = SAVED_PAGES / f"{name}.html"
        if path.exists():
            continue
        host = urlsplit(url).hostname or ""
        if host not in rules:
            rules[host] = robots_rules(host)
            time.sleep(DELAY_SECONDS)
        if not rules[host].can_fetch(USER_AGENT, url):
            print(f"NOT ALLOWED {name}: {url}", flush=True)
            continue
        try:
            path.write_text(get(url), encoding="utf-8", newline="\n")
            print(f"saved {name}", flush=True)
        except (OSError, FetchError) as error:
            print(f"FAILED {name}: {error}", flush=True)
        time.sleep(max(DELAY_SECONDS, float(rules[host].crawl_delay(USER_AGENT) or 0)))


if __name__ == "__main__":
    main()
