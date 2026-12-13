"""Records docs/demo.gif from a running site. Needs ffmpeg and Playwright.

python -m policy_qa.web                      (in another window, with the model you want shown)
python scripts/demo.py [http://127.0.0.1:8000]

It asks two of the page's sample questions: one with an answer, one without. On the live
site, add ?test to the address so that the recording is not counted as use.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import Page, ViewportSize, sync_playwright

SIZE: ViewportSize = {"width": 480, "height": 820}
OUT = Path(__file__).parents[1] / "docs/demo.gif"


class Frames:
    """Screenshots, each shown for a set time. Clean frames keep the GIF small."""

    def __init__(self, page: Page, folder: str) -> None:
        self.page, self.folder = page, Path(folder)
        self.shown: list[tuple[Path, float]] = []

    def take(self, seconds: float) -> None:
        path = self.folder / f"{len(self.shown):03}.png"
        self.page.screenshot(path=path)
        self.shown.append((path, seconds))

    def scroll(self, start: float, end: float, steps: int) -> None:
        for step in range(1, steps + 1):
            self.page.evaluate(f"scrollTo(0, {start + (end - start) * step / steps})")
            self.take(0.1)

    def save(self) -> None:
        lines = [f"file '{path.as_posix()}'\nduration {seconds}" for path, seconds in self.shown]
        lines.append(f"file '{self.shown[-1][0].as_posix()}'")  # ffmpeg drops the last duration
        listing = self.folder / "frames.txt"
        listing.write_text("\n".join(lines), encoding="utf-8")
        palette = (
            "split[a][b];[a]palettegen=max_colors=64:stats_mode=diff[p];"
            "[b][p]paletteuse=dither=none:diff_mode=rectangle"
        )
        command = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing)]
        subprocess.run([*command, "-vf", palette, str(OUT)], check=True)


def ask(frames: Frames, sample: str) -> None:
    page = frames.page
    button = page.get_by_role("button", name=sample)
    button.scroll_into_view_if_needed()
    page.evaluate(f"scrollTo(0, {page.evaluate('scrollY')})")
    frames.take(0.8)
    button.click()
    frames.take(0.6)  # "Looking through the pages…"
    page.get_by_role("region", name="Answer").wait_for(timeout=90_000)
    page.wait_for_timeout(300)
    here = page.evaluate("scrollY")
    top = page.evaluate("document.getElementById('answer').getBoundingClientRect().top + scrollY")
    frames.scroll(here, top - 16, 6)
    frames.take(3.5)
    bottom = page.evaluate("document.documentElement.scrollHeight - innerHeight")
    if bottom > top - 16:
        frames.scroll(top - 16, bottom, 8)
        frames.take(2.5)


def main() -> None:
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        page = browser.new_page(viewport=SIZE, color_scheme="light")
        page.goto(url)
        frames = Frames(page, folder)
        frames.take(2.5)
        ask(frames, "If I retake a class, does the old grade still count?")
        ask(frames, "What GPA do I need for cum laude?")
        browser.close()
        frames.save()
    print(f"Saved {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
