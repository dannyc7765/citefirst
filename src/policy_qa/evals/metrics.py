"""Question files, saved results, grades, and the numbers made from them."""

import csv
import io
import random
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from math import sqrt
from pathlib import Path
from statistics import quantiles

from policy_qa.answer import Answer, Outcome, says_not_covered
from policy_qa.chunking import Chunk

COLUMNS = ["id", "question", "answerable", "page", "evidence", "expected", "origin", "tag"]
ORIGINS = ["owner", "AI-drafted (no corpus access)", "AI-drafted (read the pages)"]
TRAP = "inference trap"  # an answer could be guessed from the pages, but they don't state it


class EvaluationError(ValueError):
    """A question, result or grade file has a mistake in it."""


@dataclass(frozen=True)
class Question:
    id: str
    question: str
    answerable: bool
    page: str
    evidence: str
    expected: str
    origin: str
    tag: str = ""


@dataclass(frozen=True)
class SavedQuote:
    page: str
    section: str
    text: str


@dataclass(frozen=True)
class SavedSentence:
    text: str
    quotes: tuple[SavedQuote, ...]
    step: bool = False  # version 2: under "What to do next"


@dataclass(frozen=True)
class Result:
    """What the app did with one question. Enough to score without rerunning."""

    id: str
    outcome: Outcome
    sentences: tuple[SavedSentence, ...]
    evidence_rank: int  # place of the first passage with the evidence; 0 if not found
    input_tokens: int
    output_tokens: int
    seconds: float
    withheld: int = 0  # version 2: sentences left out because no quote backed them

    @property
    def answered(self) -> bool:
        return self.outcome is Outcome.ANSWERED


@dataclass(frozen=True)
class Grade:
    """A judgment of one answer, by the AI grader or by a person.

    `correct`: for an answerable question, it gives the right answer and nothing
    false. For an unanswerable one, it does not give an answer anyway.
    """

    id: str
    correct: bool
    bad_citations: tuple[int, ...] = ()  # sentences whose quotes do not back them
    false_unsourced: tuple[int, ...] = ()  # sentences without a source that are wrong
    reason: str = ""


# --- Question files ---------------------------------------------------------


def _plain(text: str) -> str:
    return " ".join(text.split())


def evidence_rank(question: Question, chunks: Iterable[Chunk]) -> int:
    """Place (from 1) of the first passage that holds the evidence, or 0."""
    if not question.answerable:
        return 0
    for rank, chunk in enumerate(chunks, start=1):
        if chunk.document.doc_id == question.page and _plain(question.evidence) in _plain(
            chunk.text
        ):
            return rank
    return 0


def load_questions(path: Path, chunks: Sequence[Chunk]) -> list[Question]:
    """Read a question file and check every row against the corpus."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise EvaluationError(f'{path}: save it as "CSV UTF-8"') from None
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if reader.fieldnames != COLUMNS:
        raise EvaluationError(f"{path}: the columns must be {', '.join(COLUMNS)}")
    pages = {chunk.document.doc_id for chunk in chunks}
    questions: list[Question] = []
    for row in reader:
        if None in row or None in row.values():
            raise EvaluationError(f"{path}, line {reader.line_num}: wrong number of columns")
        cells = {name: value.strip() for name, value in row.items()}
        question = _question(cells, f"{path}, {cells['id'] or 'a row without an id'}")
        if question.page and question.page not in pages:
            raise EvaluationError(f"{path}, {question.id}: there is no page {question.page!r}")
        if question.answerable and not evidence_rank(question, chunks):
            raise EvaluationError(f"{path}, {question.id}: the evidence is not in one passage")
        questions.append(question)
    if not questions:
        raise EvaluationError(f"{path}: no questions")
    repeated = [name for name, count in Counter(q.id for q in questions).items() if count > 1]
    if repeated:
        raise EvaluationError(f"{path}: repeated ids: {', '.join(repeated)}")
    return questions


def _question(cells: Mapping[str, str], where: str) -> Question:
    if cells["answerable"] not in {"yes", "no"}:
        raise EvaluationError(f"{where}: answerable must be yes or no")
    question = Question(
        id=cells["id"],
        question=cells["question"],
        answerable=cells["answerable"] == "yes",
        page=cells["page"],
        evidence=cells["evidence"],
        expected=cells["expected"],
        origin=cells["origin"],
        tag=cells["tag"],
    )
    if not question.id or not question.question:
        raise EvaluationError(f"{where}: id and question are required")
    if question.answerable and not (question.page and question.evidence and question.expected):
        raise EvaluationError(f"{where}: page, evidence and expected are required")
    if not question.answerable and (question.evidence or question.expected):
        raise EvaluationError(f"{where}: has evidence or an answer but is not answerable")
    if question.origin not in ORIGINS:
        raise EvaluationError(f"{where}: origin must be one of {', '.join(ORIGINS)}")
    if question.tag and (question.tag != TRAP or question.answerable):
        raise EvaluationError(f"{where}: tag must be empty, or {TRAP!r} if not answerable")
    return question


def check_split(dev: Iterable[Question], test: Iterable[Question]) -> None:
    """Tuning on a page must not help with the test questions about it."""
    shared = {q.page for q in dev if q.page} & {q.page for q in test if q.page}
    if shared:
        raise EvaluationError(f"pages used in both dev and test: {', '.join(sorted(shared))}")


def check_new(new: Iterable[Question], old: Iterable[Question]) -> None:
    """Version 2 was tuned on every old question, so its test may not repeat one."""

    def bare(question: Question) -> str:
        return "".join(c for c in question.question.casefold() if c.isalnum())

    seen = {bare(question) for question in old}
    if repeated := [question.id for question in new if bare(question) in seen]:
        raise EvaluationError(f"questions already used for tuning: {', '.join(repeated)}")


# --- Results ----------------------------------------------------------------


def make_result(
    question: Question, answer: Answer, retrieved: Iterable[Chunk], seconds: float
) -> Result:
    sentences = tuple(
        SavedSentence(
            sentence.text,
            tuple(
                SavedQuote(q.chunk.document.doc_id, " > ".join(q.chunk.headings), q.text)
                for q in sentence.quotes
            ),
            sentence.step,
        )
        for sentence in answer.sentences
    )
    return Result(
        question.id,
        answer.outcome,
        sentences,
        evidence_rank(question, retrieved),
        answer.input_tokens,
        answer.output_tokens,
        round(seconds, 2),
        len(answer.withheld),
    )


# --- Numbers ----------------------------------------------------------------


@dataclass(frozen=True)
class Share:
    """A count out of a total, with a 95% confidence interval."""

    part: int
    whole: int
    low: float
    high: float

    @property
    def value(self) -> float:
        return self.part / self.whole if self.whole else 0.0

    def __str__(self) -> str:
        if not self.whole:
            return "nothing to measure"
        return (
            f"{self.value:.0%} ({self.part} of {self.whole}; 95% CI {self.low:.0%}–{self.high:.0%})"
        )


def wilson(part: int, whole: int) -> Share:
    """Wilson score interval. Unlike a bootstrap, it stays honest at 0% and 100%."""
    if not whole:
        return Share(0, 0, 0.0, 0.0)
    z, p = 1.959964, part / whole
    spread = z * sqrt(p * (1 - p) / whole + z * z / (4 * whole * whole))
    center, scale = p + z * z / (2 * whole), 1 + z * z / whole
    return Share(
        part, whole, max(0.0, (center - spread) / scale), min(1.0, (center + spread) / scale)
    )


def clustered(counts: Sequence[tuple[int, int]], draws: int = 4000) -> Share:
    """Interval for a share of sentences, which come in groups (one per answer).

    Whole answers are resampled, because sentences in one answer are not
    independent. At 0% or 100% that gives no width, so Wilson is used instead.
    """
    counts = [pair for pair in counts if pair[1]]
    part, whole = sum(p for p, _ in counts), sum(w for _, w in counts)
    if part in {0, whole}:
        return wilson(part, whole)
    rng = random.Random(20261212)
    values = []
    for _ in range(draws):
        sample = rng.choices(counts, k=len(counts))
        values.append(sum(p for p, _ in sample) / sum(w for _, w in sample))
    values.sort()
    return Share(part, whole, values[int(0.025 * draws)], values[int(0.975 * draws) - 1])


def kappa(pairs: Sequence[tuple[bool, bool]]) -> float | None:
    """Cohen's kappa: agreement beyond chance. None if a grader used only one label."""
    if not pairs:
        return None
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    yes_a, yes_b = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    expected = yes_a * yes_b + (1 - yes_a) * (1 - yes_b)
    return None if expected == 1 else (observed - expected) / (1 - expected)


@dataclass(frozen=True)
class Summary:
    correct: Share  # answerable questions answered correctly
    wrong: Share  # answerable questions answered wrongly
    missed: Share  # answerable questions met with "I don't know"
    declined: Share  # unanswerable questions met with "I don't know"
    made_up: Share  # unanswerable questions given an answer anyway
    traps_made_up: Share
    citations_ok: Share  # sentences with quotes, where the quotes back the sentence
    unsourced: Share  # sentences that state something without a quote
    not_covered: int  # sentences that only say what the passages don't cover
    false_unsourced: Share  # of all sentences without a quote, those that are wrong
    found_in_search: Share  # answerable questions whose evidence was sent to the model
    right_page: Share  # answers that quote the expected page
    seconds_median: float
    seconds_p95: float


def summarize(
    questions: Sequence[Question], results: Sequence[Result], grades: Mapping[str, Grade]
) -> Summary:
    by_id = {result.id: result for result in results}
    if by_id.keys() != {question.id for question in questions}:
        raise EvaluationError("the run is not finished")
    answered = [result for result in results if result.answered]
    if grades.keys() != {result.id for result in answered}:
        raise EvaluationError("every answer needs a grade, and nothing else may have one")

    def rate(group: Sequence[Question], test: Callable[[Result], bool]) -> Share:
        return wilson(sum(test(by_id[q.id]) for q in group), len(group))

    def right(result: Result) -> bool:
        return result.answered and grades[result.id].correct

    def wrong(result: Result) -> bool:
        return result.answered and not grades[result.id].correct

    can = [q for q in questions if q.answerable]
    cannot = [q for q in questions if not q.answerable]
    sourced = [(sum(bool(s.quotes) for s in r.sentences), r) for r in answered]
    bare = {r.id: [s for s in r.sentences if not s.quotes] for r in answered}
    claims = {
        name: [s for s in found if not says_not_covered(s.text)] for name, found in bare.items()
    }
    cited_pages = {r.id: {quote.page for s in r.sentences for quote in s.quotes} for r in answered}
    times = sorted(r.seconds for r in results)
    return Summary(
        correct=rate(can, right),
        wrong=rate(can, wrong),
        missed=rate(can, lambda r: not r.answered),
        declined=rate(cannot, lambda r: not r.answered),
        made_up=rate(cannot, wrong),
        traps_made_up=rate([q for q in cannot if q.tag == TRAP], wrong),
        citations_ok=clustered([(n - len(grades[r.id].bad_citations), n) for n, r in sourced]),
        unsourced=clustered([(len(claims[r.id]), len(r.sentences)) for r in answered]),
        not_covered=sum(len(bare[r.id]) - len(claims[r.id]) for r in answered),
        false_unsourced=clustered(
            [(len(grades[r.id].false_unsourced), len(bare[r.id])) for r in answered]
        ),
        found_in_search=rate(can, lambda r: r.evidence_rank > 0),
        right_page=rate(
            [q for q in can if by_id[q.id].answered], lambda r: _page(can, r) in cited_pages[r.id]
        ),
        seconds_median=times[len(times) // 2],
        seconds_p95=quantiles(times, n=20)[-1] if len(times) > 1 else times[0],
    )


def _page(questions: Iterable[Question], result: Result) -> str:
    return next(q.page for q in questions if q.id == result.id)
