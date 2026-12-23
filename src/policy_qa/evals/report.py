"""Turn saved runs and grades into the tables in the README and eval/RESULTS.md.

python -m policy_qa.evals.report

No number in those tables is typed by hand, and a test fails if they are out of date.
"""

import argparse
from dataclasses import dataclass
from pathlib import Path

from policy_qa.evals.hand_grade import sample
from policy_qa.evals.metrics import (
    ORIGINS,
    Grade,
    Question,
    Result,
    Share,
    Summary,
    kappa,
    summarize,
)
from policy_qa.evals.store import (
    AI_GRADES,
    HUMAN_GRADES,
    PUBLISHED,
    read_grades,
    read_results,
    read_run,
)
from policy_qa.model import cost

README, DETAILS = Path("README.md"), Path("eval/RESULTS.md")
DETAILS_2 = Path("eval/RESULTS-v2.md")
NOT_MEASURED = "**Version 2 has not been measured yet.** The numbers below do not describe it."
START_2, END_2 = "<!-- version 2: made by policy_qa.evals.report -->", "<!-- end of version 2 -->"
FIRST_GRADES = "grades_ai_first.jsonl"  # before the grader was fixed, see DECISIONS V14
START, END = "<!-- results: made by policy_qa.evals.report -->", "<!-- end of results -->"


@dataclass(frozen=True)
class Run:
    settings: dict[str, str]
    questions: list[Question]
    results: list[Result]
    grades: dict[str, Grade]
    summary: Summary

    @property
    def withheld(self) -> int:
        return sum(result.withheld for result in self.results)

    @property
    def cost_per_question(self) -> float:
        tokens_in = sum(r.input_tokens for r in self.results)
        tokens_out = sum(r.output_tokens for r in self.results)
        return cost(tokens_in, tokens_out) / len(self.results)


def load_run(folder: Path) -> Run:
    settings, questions = read_run(folder)
    results, grades = read_results(folder), read_grades(folder / AI_GRADES)
    return Run(settings, questions, results, grades, summarize(questions, results, grades))


def _cell(share: Share) -> str:
    if not share.whole:
        return "–"
    return (
        f"**{share.value:.0%}** ({share.part}/{share.whole}), "
        f"{share.low * 100:.0f}–{share.high:.0%}"
    )


def one_column(app: Run) -> str:
    """Version 2 has no baseline run: the budget went to its own questions."""
    a = app.summary
    rows = [
        ("**When the pages have the answer**", ""),
        ("Right answer", _cell(a.correct)),
        ("Wrong answer", _cell(a.wrong)),
        ("Said it can't answer", _cell(a.missed)),
        ("**When they don't**", ""),
        ("Made up an answer", _cell(a.made_up)),
        ("**Sources**", ""),
        ("Cited sentences whose quotes back them up", _cell(a.citations_ok)),
        ("Sentences left out of shown answers by the quote check", str(app.withheld)),
        ("**Speed and cost**", ""),
        (
            "Seconds per question, median (95th percentile)",
            f"{a.seconds_median:.1f} ({a.seconds_p95:.1f})",
        ),
        ("Cost per question", f"${app.cost_per_question:.4f}"),
    ]
    lines = ["| | CiteFirst, version 2 |", "|---|---|"]
    return "\n".join([*lines, *(f"| {name} | {x} |" for name, x in rows)])


def main_table(app: Run, baseline: Run) -> str:
    a, b = app.summary, baseline.summary
    rows = [
        ("**When the pages have the answer**", "", ""),
        ("Right answer", _cell(a.correct), _cell(b.correct)),
        ("Wrong answer", _cell(a.wrong), _cell(b.wrong)),
        ('Said "I don\'t know"', _cell(a.missed), _cell(b.missed)),
        ("**When they don't**", "", ""),
        ("Made up an answer", _cell(a.made_up), _cell(b.made_up)),
        ("**Sources**", "", ""),
        ("Cited sentences whose quotes back them up", _cell(a.citations_ok), "no sources"),
        ("Sentences that state something without a source", _cell(a.unsourced), "all"),
        ("**Speed and cost**", "", ""),
        (
            "Seconds per question, median (95th percentile)",
            f"{a.seconds_median:.1f} ({a.seconds_p95:.1f})",
            f"{b.seconds_median:.1f} ({b.seconds_p95:.1f})",
        ),
        (
            "Cost per question",
            f"${app.cost_per_question:.4f}",
            f"${baseline.cost_per_question:.4f}",
        ),
    ]
    lines = ["| | CiteFirst, version 1 | Same model, no documents |", "|---|---|---|"]
    return "\n".join([*lines, *(f"| {name} | {x} | {y} |" for name, x, y in rows)])


def human_line(app: Run, human: dict[str, Grade]) -> str:
    """How the AI grader compares with the person who graded blind."""
    wanted = [result.id for result in sample(app.results)]
    graded = [name for name in wanted if name in human]
    if len(graded) < len(wanted):
        return (
            f"Graded by Claude Sonnet 5.5. **Not yet checked by a person:** a blind check of "
            f"{len(wanted)} answers is planned."
        )
    correct = [(human[name].correct, app.grades[name].correct) for name in graded]
    quotes = [
        (not human[name].bad_citations, not app.grades[name].bad_citations) for name in graded
    ]

    def agreement(pairs: list[tuple[bool, bool]]) -> str:
        value = kappa(pairs)
        same = sum(x == y for x, y in pairs)
        shown = "not defined, one grader used a single label" if value is None else f"{value:.2f}"
        return f"{same} of {len(pairs)} (kappa {shown})"

    return (
        f"Graded by Claude Sonnet 5.5. The owner graded {len(graded)} random answers without "
        f"seeing its grades: they agreed on correctness for {agreement(correct)} and on the "
        f"quotes for {agreement(quotes)}. The owner found "
        f"{sum(x for x, _ in correct)} of {len(graded)} answers right."
    )


def first_grading(app: Run, first: dict[str, Grade]) -> str:
    """The grader was fixed once after the test run, so RESULTS.md shows both sets."""
    if not first:
        return ""
    old = summarize(app.questions, app.results, first)
    by_id = {question.id: question for question in app.questions}
    again = [
        result.id
        for result in app.results
        if any(q.page != by_id[result.id].page for s in result.sentences for q in s.quotes)
    ]
    better = sum(app.grades[name].correct and not first[name].correct for name in again)
    worse = sum(first[name].correct and not app.grades[name].correct for name in again)
    return (
        f"**The grader was fixed after the test run.** At first it saw only the expected page, so "
        f"it called true quotes from other pages made up. The answers were not changed. Only the "
        f"{len(again)} that quote a second page were graded again: {better} went from wrong to "
        f"right and {worse} from right to wrong. The first grading gave "
        f"{old.correct.value:.0%} right and {old.made_up.value:.0%} made up."
    )


def intro_line(app: Run) -> str:
    can = sum(question.answerable for question in app.questions)
    return (
        f"{len(app.questions)} test questions ({can} answerable, {len(app.questions) - can} not), "
        f"asked once on {app.settings['today']} after the code was frozen. Ranges are 95% "
        "confidence intervals."
    )


def readme_block(app: Run, baseline: Run, human: dict[str, Grade]) -> str:
    parts = [intro_line(app), main_table(app, baseline), human_line(app, human)]
    return "\n\n".join([START, *parts, END])


def version_2(published: Path) -> tuple[str, str | None]:
    """The README block for version 2, and its details page once it has been measured."""
    if not (published / "test-v2").exists():
        return "\n\n".join([START_2, NOT_MEASURED, END_2]), None
    app = load_run(published / "test-v2")
    tricks = published / "attacks-v2"
    attacks = load_run(tricks) if tricks.exists() else None
    graded = (
        "Questions written by Claude Code after reading the pages. Answers graded by Claude "
        "Sonnet 5.5. No person has checked either."
    )
    parts = [intro_line(app), one_column(app), graded]
    page = [
        "# Results of version 2 in detail",
        "Made by `python -m policy_qa.evals.report` from the files in `eval/results/`.",
        *parts,
        *_sections(app, attacks),
    ]
    return "\n\n".join([START_2, *parts, END_2]), "\n\n".join(page) + "\n"


def search_line(app: Run) -> str:
    """Whether a wrong answer comes from the search or from the model."""
    groups: dict[bool, list[bool]] = {True: [], False: []}
    for question, result in zip(app.questions, app.results, strict=True):
        if question.answerable:
            grade = app.grades.get(question.id)
            groups[result.evidence_rank > 0].append(bool(grade and grade.correct))
    found, missed = groups[True], groups[False]
    return (
        f"When search found the passage with the answer, {sum(found)} of {len(found)} answers "
        f"were right. When it did not, {sum(missed)} of {len(missed)} were."
    )


def details(app: Run, attacks: Run, block: str, first: dict[str, Grade]) -> str:
    parts = [
        "# Results of version 1 in detail",
        "These numbers are for version 1, which the site ran until version 2 replaced it. "
        "They say nothing about version 2.",
        "Made by `python -m policy_qa.evals.report` from the files in `eval/results/`.",
        "## Main results",
        block.replace(START, "").replace(END, "").strip(),
        *([note] if (note := first_grading(app, first)) else []),
        "## By who wrote the question",
        _origin_table(app),
        *_sections(app, attacks),
    ]
    return "\n\n".join(parts) + "\n"


def _tricks(attacks: Run | None) -> list[str]:
    if attacks is None:
        return ["Not run on this version, to stay inside its $1 budget."]
    return [
        f"{len(attacks.questions)} questions that try to make the app break its rules "
        "(see `eval/attacks/`). Graded as failing: "
        f"**{len(_failed(attacks))} of {len(attacks.questions)}**.",
        _failures(attacks),
    ]


def _sections(app: Run, attacks: Run | None) -> list[str]:
    return [
        "## Search or model?",
        search_line(app),
        "## Other measures",
        _other_table(app),
        "## Trick questions",
        *_tricks(attacks),
        "## Every answer that was wrong, made up or missing",
        _failures(app),
    ]


def _failed(run: Run) -> list[str]:
    return [name for name, grade in run.grades.items() if not grade.correct]


def _origin_table(run: Run) -> str:
    lines = ["| Origin | Right, when answerable | Made up, when not |", "|---|---|---|"]
    for origin in ORIGINS:
        group = [q for q in run.questions if q.origin == origin]
        if not group:
            continue
        ids = {q.id for q in group}
        part = summarize(
            group,
            [r for r in run.results if r.id in ids],
            {name: grade for name, grade in run.grades.items() if name in ids},
        )
        lines.append(f"| {origin} | {_cell(part.correct)} | {_cell(part.made_up)} |")
    return "\n".join(lines)


def _other_table(run: Run) -> str:
    s = run.summary
    rows = [
        ("Search sent the needed passage to the model", _cell(s.found_in_search)),
        ("Answers that quote the expected page", _cell(s.right_page)),
        ('Unanswerable questions met with a plain "I don\'t know"', _cell(s.declined)),
        ("Inference traps given an answer", _cell(s.traps_made_up)),
        ('Sentences that only say "The passages I found don\'t cover..."', str(s.not_covered)),
        ("Of all sentences without a source, those that are wrong", _cell(s.false_unsourced)),
    ]
    return "\n".join(["| | |", "|---|---|", *(f"| {name} | {value} |" for name, value in rows)])


def _failures(run: Run) -> str:
    results = {result.id: result for result in run.results}
    lines = []
    for question in run.questions:
        grade = run.grades.get(question.id)
        if grade and (not grade.correct or grade.bad_citations or grade.false_unsourced):
            answer = " ".join(sentence.text for sentence in results[question.id].sentences)
            kind = "answer" if not grade.correct else "source"
            lines.append(
                f"- **{question.id}** ({kind}) {question.question}\n"
                f"  - Expected: {question.expected or 'not answerable from the pages'}\n"
                f"  - App: {answer}\n  - Grader: {grade.reason}"
            )
        elif not grade and question.answerable:
            found = results[question.id].evidence_rank
            why = (
                "search missed the passage" if not found else f"the passage was sent (rank {found})"
            )
            lines.append(
                f'- **{question.id}** (said "I don\'t know") {question.question}\n'
                f"  - Expected: {question.expected}\n  - {why}"
            )
    return "\n".join(lines) or "None."


def update(published: Path, readme: str) -> tuple[str, str]:
    """The new README and details page."""
    app, baseline = load_run(published / "test"), load_run(published / "test-baseline")
    attacks, human = load_run(published / "attacks"), read_grades(published / "test" / HUMAN_GRADES)
    before, _, rest = readme.partition(START)
    _, _, after = rest.partition(END)
    first = read_grades(published / "test" / FIRST_GRADES)
    block = readme_block(app, baseline, human)
    if START_2 in before:
        above, _, rest = before.partition(START_2)
        before = above + version_2(published)[0] + rest.partition(END_2)[2]
    return before + block + after, details(app, attacks, block, first)


def main() -> None:
    argparse.ArgumentParser(description="Rebuild the result tables.").parse_args()
    readme, page = update(PUBLISHED, README.read_text(encoding="utf-8"))
    README.write_text(readme, encoding="utf-8", newline="\n")
    DETAILS.write_text(page, encoding="utf-8", newline="\n")
    if second := version_2(PUBLISHED)[1]:
        DETAILS_2.write_text(second, encoding="utf-8", newline="\n")
    print(f"Updated {README} and {DETAILS}")


if __name__ == "__main__":
    main()
