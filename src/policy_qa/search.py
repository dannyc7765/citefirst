"""BM25 (Okapi) search over passages, held in memory.

The scoring is adapted from the owner's llm-wrong-answers project.

Try it: python -m policy_qa.search "When is the honors thesis due?"
"""

import argparse
import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from policy_qa.chunking import Chunk, chunk_corpus
from policy_qa.documents import load_corpus

_TOKEN = re.compile(r"[a-z0-9]+")

# Question words are dropped because they say nothing about the topic.
STOPWORDS = frozenset(
    """a an the of in on at to for from by with and or but is are was were be been
    being it its this that these those as do does did what which who whom whose when
    where why how there their they them he she his her i my me you we our your not no
    has have had into than then so if can could may should would will am""".split()  # noqa: SIM905
)

# Students and policy pages use different words for the same thing. A word in a
# question also searches for the page's words, at a lower weight.
_ALSO_WEIGHT = 0.5
_ALSO = {
    "class": ("course",),
    "course": ("class",),
    "professor": ("instructor", "faculty"),
    "prof": ("professor", "instructor", "faculty"),
    "teacher": ("instructor", "faculty"),
    "gpa": ("grade", "point", "average"),
    "ger": ("general", "education", "requirement"),
    "oue": ("office", "undergraduate", "education"),
    "prereq": ("prerequisite",),
    "retake": ("repeat", "repeated", "repeating"),
    "drop": ("withdraw", "withdrawal"),
    "freshman": ("first", "year"),
    "dorm": ("residence", "hall"),
    "cs": ("computer", "science"),
    "computer": ("cs",),
    "cheating": ("honor", "misconduct"),
}


def _singular(token: str) -> str:
    """Drop a plural ending, so "report" finds "reports". Crude on purpose."""
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if token.endswith("sses"):
        return token[:-2]
    if len(token) > 3 and token.endswith("s") and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


def tokenize(text: str) -> list[str]:
    tokens = _TOKEN.findall(text.lower())
    return [_singular(token) for token in tokens if token not in STOPWORDS]


def query_weights(query: str) -> dict[str, float]:
    """The words to look for, and how much each counts."""
    asked = tokenize(query)
    weights = dict.fromkeys(
        (other for term in asked for other in _ALSO.get(term, ())), _ALSO_WEIGHT
    )
    return weights | {term: float(count) for term, count in Counter(asked).items()}


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float


class SearchIndex:
    def __init__(self, chunks: Sequence[Chunk], k1: float = 1.2, b: float = 0.75) -> None:
        if not chunks:
            raise ValueError("no passages to index")
        self._chunks = tuple(chunks)
        self._k1 = k1
        self._counts = [Counter(tokenize(chunk.search_text)) for chunk in chunks]
        lengths = [counts.total() for counts in self._counts]
        average = sum(lengths) / len(lengths) or 1.0
        self._norms = [k1 * (1 - b + b * length / average) for length in lengths]
        seen_in: Counter[str] = Counter()
        for counts in self._counts:
            seen_in.update(counts.keys())
        total = len(chunks)
        self._idf = {
            term: math.log(1 + (total - n + 0.5) / (n + 0.5)) for term, n in seen_in.items()
        }

    def search(self, query: str, k: int = 5) -> list[Hit]:
        """Best passages first. Passages sharing no words with the query are left out."""
        if k < 1:
            raise ValueError("k must be at least 1")
        terms = query_weights(query)
        hits = [
            Hit(chunk, self._score(terms, counts, norm))
            for chunk, counts, norm in zip(self._chunks, self._counts, self._norms, strict=True)
        ]
        matched = [hit for hit in hits if hit.score > 0]
        return sorted(matched, key=lambda hit: -hit.score)[:k]

    def _score(self, terms: dict[str, float], counts: Counter[str], norm: float) -> float:
        return sum(
            weight * self._idf[term] * counts[term] * (self._k1 + 1) / (counts[term] + norm)
            for term, weight in terms.items()
            if counts[term]
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Search the corpus from the command line.")
    parser.add_argument("question")
    parser.add_argument("--corpus", type=Path, default=Path("corpus/placeholder"))
    parser.add_argument("-k", type=int, default=3)
    args = parser.parse_args()
    hits = SearchIndex(chunk_corpus(load_corpus(args.corpus))).search(args.question, args.k)
    if not hits:
        print("No matching passages.")
    for hit in hits:
        print(f"{hit.score:.2f}  {hit.chunk.chunk_id}  {' > '.join(hit.chunk.headings)}")
        print(f"      {hit.chunk.text}\n")


if __name__ == "__main__":
    main()
