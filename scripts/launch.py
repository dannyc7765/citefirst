"""The last checks before launch. With --go it also makes the repository public.

python scripts/launch.py          checks only
python scripts/launch.py --go     checks, then publishes the repository
"""

import argparse
import json
import subprocess
import sys
import urllib.request
from typing import Any

SITE = "https://citefirst.onrender.com"
REPO = "dannyc7765/citefirst"


def fetch(path: str, body: dict[str, str] | None = None) -> dict[str, Any]:
    # The test header keeps this check out of the usage counts.
    headers = {"Content-Type": "application/json", "X-CiteFirst-Test": "1"}
    data = json.dumps(body).encode() if body else None
    request = urllib.request.Request(SITE + path, data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=120) as response:
        result: dict[str, Any] = json.load(response)
        return result


def run(*command: str) -> str:
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--go", action="store_true", help="make the repository public")
    go = parser.parse_args().go
    answer = fetch("/api/ask", {"question": "can i take a cs major class s/u?"})
    run("git", "fetch", "origin")
    ci = json.loads(
        run("gh", "run", "list", "--workflow", "ci", "--branch", "main", "--limit", "1",
            "--json", "conclusion,headSha")
    )  # fmt: skip
    checks = {
        "the live site uses the real model": fetch("/healthz")["mode"] == "real",
        "it answers a question with a source": bool(
            answer["answered"] and answer["sentences"][0]["quotes"]
        ),
        "all work is committed": not run("git", "status", "--porcelain"),
        "main is pushed": run("git", "rev-parse", "main") == run("git", "rev-parse", "origin/main"),
        "CI passed on the newest commit": ci[0]["conclusion"] == "success"
        and ci[0]["headSha"] == run("git", "rev-parse", "main"),
    }
    for name, ok in checks.items():
        print("ok  " if ok else "FAIL", name)
    if not all(checks.values()):
        sys.exit("Not ready.")
    if go:
        run("gh", "repo", "edit", REPO, "--visibility", "public",
            "--accept-visibility-change-consequences")  # fmt: skip
        print(f"Public: https://github.com/{REPO}")


if __name__ == "__main__":
    main()
