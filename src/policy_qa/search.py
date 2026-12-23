"""Search over passages, held in memory: by keyword, and by meaning.

Keyword scoring is BM25 (Okapi), adapted from the owner's llm-wrong-answers project. Search
by meaning uses `policy_qa.meaning`. The two rankings are merged by place, not by score,
because the scores are on different scales.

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
from policy_qa.meaning import Meaning, shared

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
    "freshman": ("first", "year"),
    "dorm": ("residence", "hall"),
    "cs": ("computer", "science"),
    "computer": ("cs",),
    "semester": ("term",),
    "credit": ("hour",),
    "school": ("college", "institution"),
    "abroad": ("international",),
    # failing and repeating
    "retake": ("repeat", "repeated", "repeating"),
    "redo": ("repeat", "retake"),
    "again": ("repeat",),
    "fail": ("repeat", "retake", "unsatisfactory"),
    "failed": ("repeat", "retake", "fail"),
    "failing": ("repeat", "retake", "fail"),
    "flunk": ("fail", "repeat", "retake"),
    "flunked": ("fail", "repeat", "retake"),
    "bombed": ("fail", "repeat", "retake"),
    "kicked": ("suspension", "dismissal"),
    "expelled": ("dismissal", "suspension"),
    # leaving and joining classes
    "drop": ("withdraw", "withdrawal", "change"),
    "quit": ("withdraw", "withdrawal"),
    "switch": ("change",),
    "swap": ("change",),
    "add": ("enroll",),
    "full": ("waitlist", "overload"),
    "join": ("declare",),
    "pick": ("declare",),
    # being away
    "sick": ("illness", "medical", "absence", "documentation"),
    "ill": ("illness", "medical", "absence"),
    "miss": ("absence", "missed"),
    "missed": ("absence", "miss"),
    "missing": ("absence", "missed"),
    "skip": ("absence", "attend", "attendance"),
    "skipped": ("absence", "attend", "attendance"),
    "skipping": ("absence", "attend", "attendance"),
    "attendance": ("attend", "absence"),
    "makeup": ("exam",),
    "final": ("exam",),
    "midterm": ("exam",),
    "test": ("exam",),
    "exam": ("test",),
    "late": ("deadline", "after"),
    # honor code
    "cheating": ("honor", "misconduct"),
    "cheat": ("honor", "misconduct", "plagiarism"),
    "cheated": ("honor", "misconduct"),
    "copied": ("plagiarism", "honor"),
    "copy": ("plagiarism",),
    "agree": ("unanimous", "vote"),
}
# Phrases whose words mislead one by one: "pass" and "fail" are not about failing here.
_PHRASES = (
    (
        re.compile(r"pass[ /-]*(or )?(no[ -]?pass|fail)|\bp/?f\b|\bs/?u\b|credit/no credit", re.I),
        "satisfactory unsatisfactory basis",
    ),
    (re.compile(r"\b(got|get|getting|have) an? [su]\b", re.I), "satisfactory"),
    (
        re.compile(r"(time|semester|term|year) off|take a break", re.I),
        "leave absence readmission withdraw",
    ),
)

# "I failed CS 171" is about failing. Without this, the pages that list CS 171 win.
_COURSE_CODE = re.compile(r"\b(cs|math|econ|qtm|ling)[ -]?(\d{3}[a-z]{0,2})\b", re.I)
_CODE_WEIGHT = 0.4

# A passage that shares no word with the question must be at least this close in meaning.
# Below it, a question is about something else, such as parking. DECISIONS S9.
RELATED = 0.35

# How the two rankings are merged. DECISIONS S8 has the comparison these came from.
_PLACE_OFFSET = 20
_MEANING_WEIGHT = 0.5

# Rules that students mix up. Each is named by its page and words that only it holds. If one
# is among the first results, the other is sent to the model too.
_CONFUSED_WITHIN = 3
Rule = tuple[str, str]
CONFUSED: tuple[tuple[Rule, Rule], ...] = (
    (
        ("college-changingcourses", "within the first eight days of the semester"),
        ("college-withdrawals", "may withdraw from one or more courses until the 43rd"),
    ),
    (
        ("college-withdrawals", "may withdraw from one or more courses until the 43rd"),
        ("college-withdrawals", "may completely withdraw from a semester"),
    ),
    (
        ("college-repeatingcourses", "attempt to pass a course any more than three times"),
        ("cs-faqs", "The higher of the two grades will be used"),
    ),
    (
        ("college-satisfactory-unsatisfactory-courses", "up to twenty of the total credit hours"),
        ("cs-faqs", "No, all classes counting toward the degree must be taken for a letter grade"),
    ),
    (
        ("college-satisfactory-unsatisfactory-courses", "up to twenty of the total credit hours"),
        ("cs-faqs", "Yes, an S grade can be used as a prerequisite"),
    ),
    (
        ("cs-bs", "Three (3) courses chosen from: | Any 400-level CS classroom course"),
        ("cs-ba", "Two (2) courses chosen from: | Any 300-level or 400-level CS classroom course"),
    ),
    (
        ("college-absences", "Students are expected to attend classes regularly"),
        ("college-absences", "unable to take an exam at the regularly scheduled time"),
    ),
    (
        ("college-residency", "must complete their last sixty-four credit hours"),
        ("college-graduation", "The four semesters of residence immediately prior"),
    ),
)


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
    weights |= {term: float(count) for term, count in Counter(asked).items()}
    for phrase, words in _PHRASES:
        if phrase.search(query):
            weights = dict.fromkeys(tokenize(words), 1.0) | weights
    for department, number in _COURSE_CODE.findall(query):
        for term in {*tokenize(f"{department} {number}"), *_ALSO.get(department.lower(), ())}:
            if term in weights:
                weights[term] *= _CODE_WEIGHT
        weights.setdefault("course", _ALSO_WEIGHT)
    return weights


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float  # only for ordering
    likeness: float = 0.0  # how close in meaning, from -1 to 1; 0 without search by meaning


class SearchIndex:
    """Without `meaning` this is keyword search only."""

    def __init__(
        self,
        chunks: Sequence[Chunk],
        k1: float = 1.2,
        b: float = 0.75,
        meaning: Meaning | None = None,
    ) -> None:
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
        self._meaning = meaning
        if meaning:
            self._vectors = meaning.vectors([chunk.search_text for chunk in chunks])
        self._partners = self._find_partners()

    @property
    def chunks(self) -> tuple[Chunk, ...]:
        return self._chunks

    def search(self, query: str, k: int = 5) -> list[Hit]:
        """Best passages first. Passages with nothing in common with the query are left out."""
        if k < 1:
            raise ValueError("k must be at least 1")
        terms = query_weights(query)
        scores = [
            self._score(terms, counts, norm)
            for counts, norm in zip(self._counts, self._norms, strict=True)
        ]
        order = sorted((n for n, s in enumerate(scores) if s > 0), key=lambda n: -scores[n])
        if not self._meaning:
            return [Hit(self._chunks[n], scores[n]) for n in order[:k]]
        likeness = self._likeness(query, self._meaning)
        close = sorted(range(len(likeness)), key=lambda n: -likeness[n])
        merged: dict[int, float] = {}
        for place, n in enumerate(order):
            merged[n] = 1 / (_PLACE_OFFSET + place)
        for place, n in enumerate(close):
            if n in merged or likeness[n] >= RELATED:
                merged[n] = merged.get(n, 0.0) + _MEANING_WEIGHT / (_PLACE_OFFSET + place)
        ranked = sorted(merged, key=lambda n: -merged[n])
        chosen = self._with_partners(self._without_copies(ranked), k)
        # A partner takes the score of the passage that brought it in.
        return [Hit(self._chunks[n], merged[source], likeness[n]) for n, source in chosen]

    def _likeness(self, query: str, meaning: Meaning) -> list[float]:
        vector = meaning.vector(query)
        if _COURSE_CODE.search(query):
            vector = vector + meaning.vector(_COURSE_CODE.sub("a course", query))
            vector = vector / float((vector @ vector) ** 0.5)
        return [float(value) for value in self._vectors @ vector]

    def _without_copies(self, ranked: Sequence[int]) -> list[int]:
        """The CS program pages repeat some rules word for word. One copy is enough."""
        best: dict[str, int] = {}
        for n in ranked:
            best.setdefault(self._chunks[n].text, n)
        return list(best.values())

    def _find_partners(self) -> dict[int, list[int]]:
        def find(rule: Rule) -> int | None:
            page, words = rule
            for n, chunk in enumerate(self._chunks):
                if chunk.document.doc_id == page and words in chunk.text:
                    return n
            return None

        partners: dict[int, list[int]] = {}
        for one, other in CONFUSED:
            a, b = find(one), find(other)
            if a is not None and b is not None:
                partners.setdefault(a, []).append(b)
                partners.setdefault(b, []).append(a)
        return partners

    def _with_partners(self, ranked: Sequence[int], k: int) -> list[tuple[int, int]]:
        """The first k passages, each with the passage its place comes from."""
        chosen: dict[int, int] = {}
        for place, n in enumerate(ranked):
            chosen.setdefault(n, n)
            if place < _CONFUSED_WITHIN:
                for partner in self._partners.get(n, ()):
                    chosen.setdefault(partner, n)
        return list(chosen.items())[:k]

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
    index = SearchIndex(chunk_corpus(load_corpus(args.corpus)), meaning=shared())
    hits = index.search(args.question, args.k)
    if not hits:
        print("No matching passages.")
    for hit in hits:
        print(f"{hit.likeness:.2f}  {hit.chunk.chunk_id}  {' > '.join(hit.chunk.headings)}")
        print(f"      {hit.chunk.text}\n")


if __name__ == "__main__":
    main()
