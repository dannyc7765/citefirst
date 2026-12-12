"""Evaluation data and metrics. `run_eval` runs the questions and prints these."""

import csv
import io
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from policy_qa.answer import Answer, Outcome
from policy_qa.chunking import Chunk

COLUMNS = ["id", "question", "answerable", "page", "evidence", "expected"]
# Two more columns, for real questions: who wrote it, and what kind of question it is.
EXTRA_COLUMNS = ["origin", "tag"]
ORIGINS = ["owner", "AI-drafted (no corpus access)", "AI-drafted (read the pages)"]
TRAP = "inference trap"  # an answer could be guessed from the pages, but they don't state it
STRICT_MIN_CHECKED = 20
STRICT_MAX_WRONG_PERCENT = 10

# A sentence is named by its question's ID and its position in that answer.
SentenceId = tuple[str, int]


class EvaluationError(ValueError):
    """A question or hand-check file has a mistake in it."""


@dataclass(frozen=True)
class Question:
    id: str
    question: str
    answerable: bool
    page: str
    evidence: str
    expected: str
    origin: str = ""  # empty if the file has no such column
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


@dataclass(frozen=True)
class Result:
    """What the app did with one question. Enough to score without rerunning."""

    id: str
    outcome: Outcome
    sentences: tuple[SavedSentence, ...]
    evidence_found: bool  # search returned a passage containing the evidence
    input_tokens: int
    output_tokens: int

    @property
    def answered(self) -> bool:
        return self.outcome is Outcome.ANSWERED


def _plain(text: str) -> str:
    return " ".join(text.split())


def has_evidence(question: Question, chunks: Iterable[Chunk]) -> bool:
    return question.answerable and any(
        chunk.document.doc_id == question.page and _plain(question.evidence) in _plain(chunk.text)
        for chunk in chunks
    )


def make_result(question: Question, answer: Answer, retrieved: Iterable[Chunk]) -> Result:
    sentences = tuple(
        SavedSentence(
            sentence.text,
            tuple(
                SavedQuote(q.chunk.document.doc_id, " > ".join(q.chunk.headings), q.text)
                for q in sentence.quotes
            ),
        )
        for sentence in answer.sentences
    )
    return Result(
        question.id,
        answer.outcome,
        sentences,
        has_evidence(question, retrieved),
        answer.input_tokens,
        answer.output_tokens,
    )


def read_csv(
    path: Path, columns: Sequence[str], optional: Sequence[str] = ()
) -> list[dict[str, str]]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise EvaluationError(f'{path}: save it as "CSV UTF-8"') from None
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if reader.fieldnames not in ([*columns], [*columns, *optional]):
        raise EvaluationError(f"{path}: the columns must be {', '.join(columns)}")
    rows: list[dict[str, str]] = []
    for row in reader:
        if None in row or None in row.values():
            raise EvaluationError(f"{path}, line {reader.line_num}: wrong number of columns")
        rows.append({name: value.strip() for name, value in row.items()})
    return rows


def read_yes_no(value: str, where: str) -> bool:
    if value.lower() not in {"yes", "no"}:
        raise EvaluationError(f"{where}: expected yes or no, found {value!r}")
    return value.lower() == "yes"


def load_questions(path: Path, chunks: Sequence[Chunk]) -> list[Question]:
    """Read a question file and check every row against the corpus."""
    pages = {chunk.document.doc_id for chunk in chunks}
    questions: list[Question] = []
    for row in read_csv(path, COLUMNS, EXTRA_COLUMNS):
        where = f"{path}, {row['id'] or 'a row without an id'}"
        answerable = read_yes_no(row["answerable"], where)
        question = Question(**{**row, "answerable": answerable})  # type: ignore[arg-type]
        if "origin" in row and question.origin not in ORIGINS:
            raise EvaluationError(f"{where}: origin must be one of {', '.join(ORIGINS)}")
        if question.tag not in {"", TRAP} or (question.tag and answerable):
            raise EvaluationError(f"{where}: tag must be empty, or {TRAP!r} if not answerable")
        if not question.id or not question.question:
            raise EvaluationError(f"{where}: id and question are required")
        if question.page and question.page not in pages:
            raise EvaluationError(f"{where}: there is no page {question.page!r}")
        if answerable and not (question.page and question.evidence and question.expected):
            raise EvaluationError(f"{where}: page, evidence and expected are required")
        if not answerable and (question.evidence or question.expected):
            raise EvaluationError(f"{where}: has evidence or an answer but is not answerable")
        if answerable and not has_evidence(question, chunks):
            raise EvaluationError(f"{where}: the evidence is not in one passage of the page")
        questions.append(question)
    if not questions:
        raise EvaluationError(f"{path}: no questions")
    repeated = [name for name, count in Counter(q.id for q in questions).items() if count > 1]
    if repeated:
        raise EvaluationError(f"{path}: repeated ids: {', '.join(repeated)}")
    return questions


def check_split(dev: Iterable[Question], test: Iterable[Question]) -> None:
    """Tuning on a page must not help with the test questions about it."""
    shared = {q.page for q in dev if q.page} & {q.page for q in test if q.page}
    if shared:
        raise EvaluationError(f"pages used in both dev and test: {', '.join(sorted(shared))}")


def unsupported_sentences(results: Iterable[Result]) -> dict[SentenceId, str]:
    """Every sentence without a valid quote, to be checked by hand."""
    return {
        (result.id, number): sentence.text
        for result in results
        for number, sentence in enumerate(result.sentences)
        if not sentence.quotes
    }


@dataclass(frozen=True)
class UnsupportedReport:
    sentences: int  # in all answers shown; "I don't know" has none
    unsupported: int
    checked: int  # unsupported sentences checked by hand
    wrong: int  # of those checked

    @property
    def strict_mode(self) -> bool | None:
        """The rule in DECISIONS V2. None until every unsupported sentence is checked."""
        if self.checked < self.unsupported:
            return None
        if self.checked < STRICT_MIN_CHECKED:
            return self.wrong > 0
        return self.wrong * 100 > self.checked * STRICT_MAX_WRONG_PERCENT


def unsupported_report(
    results: Sequence[Result], is_wrong: Mapping[SentenceId, bool]
) -> UnsupportedReport:
    """`is_wrong` holds the hand-check results. It may cover only some sentences."""
    unsupported = unsupported_sentences(results)
    unknown = is_wrong.keys() - unsupported.keys()
    if unknown:
        raise EvaluationError(f"labels for sentences that are not unsupported: {sorted(unknown)}")
    return UnsupportedReport(
        sentences=sum(len(result.sentences) for result in results),
        unsupported=len(unsupported),
        checked=len(is_wrong),
        wrong=sum(is_wrong.values()),
    )


def share(part: int, whole: int) -> str:
    """Counts beside the percentage. Nothing measured is never shown as 0%."""
    return f"{part} of {whole} ({part / whole:.0%})" if whole else "nothing to measure"


def _by_origin(
    questions: Sequence[Question], by_id: Mapping[str, Result], is_correct: Mapping[str, bool]
) -> list[str]:
    """The main numbers for each kind of author, so none is hidden in the total."""
    lines = []
    for origin in [name for name in ORIGINS if any(q.origin == name for q in questions)]:
        group = [q for q in questions if q.origin == origin]
        can = [by_id[q.id].answered for q in group if q.answerable]
        cannot = [not by_id[q.id].answered for q in group if not q.answerable]
        checked = [is_correct[q.id] for q in group if q.id in is_correct]
        lines += [
            f"Origin: {origin}",
            f"  Answerable, answered:          {share(sum(can), len(can))}",
            f'  Not, said "I don\'t know":      {share(sum(cannot), len(cannot))}',
            f"  Correct, of those checked:     {share(sum(checked), len(checked))}",
        ]
    return [*lines, ""] if lines else []


def report(
    questions: Sequence[Question],
    results: Sequence[Result],
    is_correct: Mapping[str, bool],
    is_wrong: Mapping[SentenceId, bool],
) -> str:
    by_id = {result.id: result for result in results}
    if by_id.keys() != {question.id for question in questions}:
        raise EvaluationError("the run is not finished")
    not_answered = is_correct.keys() - {result.id for result in results if result.answered}
    if not_answered:
        raise EvaluationError(f"labels for questions without an answer: {sorted(not_answered)}")

    can = [(question, by_id[question.id]) for question in questions if question.answerable]
    cannot = [by_id[question.id] for question in questions if not question.answerable]
    can_answered = [(question, result) for question, result in can if result.answered]
    found = sum(result.evidence_found for _, result in can)
    cites_page = sum(
        any(quote.page == question.page for s in result.sentences for quote in s.quotes)
        for question, result in can_answered
    )
    answered = sum(result.answered for result in results)
    unsupported = unsupported_report(results, is_wrong)
    strict = {None: "not decided until all are checked", True: "SWITCH", False: "not needed"}
    traps = [by_id[question.id] for question in questions if question.tag == TRAP]
    trap_line = (
        f"  Of these, inference traps:     {share(sum(not r.answered for r in traps), len(traps))}"
    )
    unknowns = Counter(result.outcome.value for result in results if not result.answered)

    lines = [
        f"Questions: {len(questions)} ({len(can)} answerable, {len(cannot)} not)",
        "",
        "Answerable questions",
        f"  Search found the evidence:     {share(found, len(can))}",
        f"  Answered:                      {share(len(can_answered), len(can))}",
        f"  Answers citing the right page: {share(cites_page, len(can_answered))}",
        "Questions the pages can't answer",
        f'  Said "I don\'t know":           '
        f"{share(sum(not r.answered for r in cannot), len(cannot))}",
        *([trap_line] if traps else []),
        'Reasons for "I don\'t know": '
        + (", ".join(f"{name} {count}" for name, count in sorted(unknowns.items())) or "none"),
        "",
        "Checked by hand",
        f"  Answers checked:               {share(len(is_correct), answered)}",
        f"  Correct, of those checked:     {share(sum(is_correct.values()), len(is_correct))}",
        "Unsupported sentences",
        f"  Without a valid quote:         {share(unsupported.unsupported, unsupported.sentences)}",
        f"  Checked by hand:               {share(unsupported.checked, unsupported.unsupported)}",
        f"  Wrong, of those checked:       {share(unsupported.wrong, unsupported.checked)}",
        f"  Strict mode (DECISIONS V2):    {strict[unsupported.strict_mode]}",
        "",
        *_by_origin(questions, by_id, is_correct),
        f"Tokens: {sum(r.input_tokens for r in results)} in, "
        f"{sum(r.output_tokens for r in results)} out",
    ]
    return "\n".join(lines)
