"""Evaluation metrics. So far: how often the answer has sentences with no source.

The questions, the runner and the other metrics come later.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from policy_qa.answer import Answer

# A sentence is named by its question's ID and its position in that answer.
SentenceId = tuple[str, int]


def unsupported_sentences(answers: Mapping[str, Answer]) -> dict[SentenceId, str]:
    """Every sentence without a valid quote, to be checked by hand."""
    return {
        (question_id, number): sentence.text
        for question_id, answer in answers.items()
        for number, sentence in enumerate(answer.sentences)
        if not sentence.quotes
    }


@dataclass(frozen=True)
class UnsupportedReport:
    sentences: int  # in all answers shown; "I don't know" has none
    unsupported: int
    checked: int  # unsupported sentences checked by hand
    wrong: int  # of those checked

    @property
    def unsupported_rate(self) -> float | None:
        return self.unsupported / self.sentences if self.sentences else None

    @property
    def wrong_rate(self) -> float | None:
        """None until something has been checked, so "not checked" never reads as 0%."""
        return self.wrong / self.checked if self.checked else None


def unsupported_report(
    answers: Mapping[str, Answer], is_wrong: Mapping[SentenceId, bool]
) -> UnsupportedReport:
    """`is_wrong` holds the hand-check results. It may cover only some sentences."""
    unsupported = unsupported_sentences(answers)
    unknown = is_wrong.keys() - unsupported.keys()
    if unknown:
        raise ValueError(f"labels for sentences that are not unsupported: {sorted(unknown)}")
    return UnsupportedReport(
        sentences=sum(len(answer.sentences) for answer in answers.values()),
        unsupported=len(unsupported),
        checked=len(is_wrong),
        wrong=sum(is_wrong.values()),
    )
