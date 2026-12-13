"""The relevance threshold for "Closest pages" follows its rule on the dev questions."""

import csv
from pathlib import Path

from policy_qa import web
from policy_qa.chunking import chunk_corpus
from policy_qa.documents import load_corpus
from policy_qa.search import SearchIndex

ROOT = Path(__file__).parents[1]


def on_topic_scores() -> list[float]:
    """For each dev question, the score of its own page if it is among the closest pages."""
    index = SearchIndex(chunk_corpus(load_corpus(ROOT / "corpus/emory")))
    scores = []
    with (ROOT / "eval/emory/dev.csv").open(encoding="utf-8") as file:
        for row in csv.DictReader(file):
            best: dict[str, float] = {}
            for hit in index.search(row["question"], 8):
                best.setdefault(hit.chunk.document.doc_id, hit.score)
            shown = list(best.items())[: web.CLOSEST_PAGES]
            scores += [score for page, score in shown if page == row["page"]]
    return scores


def test_threshold_is_the_highest_half_step_that_keeps_every_on_topic_dev_page() -> None:
    lowest = min(on_topic_scores())
    assert web.CLOSEST_MIN_SCORE <= lowest < web.CLOSEST_MIN_SCORE + 0.5
    assert (web.CLOSEST_MIN_SCORE * 2).is_integer()
