"""What the repository publishes must match what was measured, and hold nothing private."""

import json
import re
import subprocess
from pathlib import Path

import pytest

from policy_qa.chunking import chunk_corpus
from policy_qa.documents import load_corpus
from policy_qa.evals import report
from policy_qa.evals.metrics import check_split, load_questions
from policy_qa.evals.run import code_fingerprint, corpus_fingerprint
from policy_qa.evals.store import read_run

ROOT = Path(__file__).parents[1]
RESULTS = ROOT / "eval/results"
CHUNKS = chunk_corpus(load_corpus(ROOT / "corpus/emory"))


def test_the_site_runs_the_code_and_pages_that_were_measured() -> None:
    """If this fails, the published results no longer describe the app."""
    settings = json.loads((RESULTS / "test/run.json").read_text(encoding="utf-8"))["settings"]
    assert settings["code"] == code_fingerprint()
    assert settings["corpus"] == corpus_fingerprint(CHUNKS)


def test_readme_and_details_match_the_result_files(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)
    readme = report.README.read_text(encoding="utf-8")
    page = report.DETAILS.read_text(encoding="utf-8")
    assert report.update(RESULTS, readme) == (readme, page), "run: python -m policy_qa.evals.report"


def test_the_test_set_is_the_one_that_was_run() -> None:
    questions = load_questions(ROOT / "eval/emory/test.csv", CHUNKS)
    assert read_run(RESULTS / "test")[1] == questions
    assert len(questions) == 100
    check_split(load_questions(ROOT / "eval/emory/dev.csv", CHUNKS), questions)


def test_nothing_private_is_tracked() -> None:
    files = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    private = re.compile(r"^(corpus/(raw|real)/|private/|eval/runs/|\.env)")
    assert not [name for name in files if private.match(name) and name != ".env.example"]


def test_pages_hold_no_personal_addresses() -> None:
    """Offices may be named. People's own addresses were replaced by markers."""
    offices = {"admission@emory.edu", "oue.records@emory.edu", "oue.advising@emory.edu"}
    found = {
        address.lower()
        for path in (ROOT / "corpus/emory").glob("*.md")
        for address in re.findall(r"[\w.+-]+@[\w.-]+\w", path.read_text(encoding="utf-8"))
    }
    assert found <= offices, found - offices
