"""Fixed text around an answer: starting points, follow-up questions and who to ask.

Nothing here is written by the model. Every office and the Academic Calendar note rest on
words in the saved pages, and a test checks that those words are still there.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from policy_qa.answer import Answer
from policy_qa.documents import Document

# Common problems that the pages answer. Shown before the first question.
STARTERS = (
    "What's the last day to drop a class?",
    "I failed a class. What do I do now?",
    "Can I take a class S/U?",
    "Can I retake a class for a better grade?",
    "What classes do I need for the CS major?",
    "I missed an exam. Can I make it up?",
)


@dataclass(frozen=True)
class Office:
    name: str
    help: str  # one line: what to ask, and how
    page: str  # the saved page that names the office
    evidence: str  # words on that page
    email: str = ""


OUE = Office(
    "Office for Undergraduate Education (OUE)",
    "Ask your OUE advisor, or email the office.",
    "college-student-complaints",
    "submit those to the Office for Undergraduate Education, White Hall 300, 301 Dowman Drive, "
    "Atlanta, 30322 or by e-mailing oue.advising@emory.edu",
    "oue.advising@emory.edu",
)
CS_ADVISOR = Office(
    "Your CS major or minor advisor",
    "The CS department lists its advisors and coordinators on this page.",
    "cs-advisors-contacts",
    "If you have any questions relating to our undergraduate programs, please get in touch.",
)
REGISTRAR = Office(
    "Office of the University Registrar",
    "It handles transcripts and questions about the Degree Tracker.",
    "college-degreetracker",
    "Degree Tracker team managed by the Office of the University Registrar",
)
HONOR_COUNCIL = Office(
    "Your school's Honor Council",
    "It runs the Honor Code procedures. This page explains who does what.",
    "college-honorcode",
    "are administered by the Honor Councils within their respective schools",
)
ADMISSION = Office(
    "Office of Admission",
    "It reviews credit you earned before Emory, including test scores.",
    "college-ap",
    "are reviewed and posted by the Office of Admission",
)
GRADES = Office(
    "The course's department",
    "Grade disputes go in writing to its Director of Undergraduate Studies.",
    "college-student-complaints",
    "should submit their complaint in writing to the Director of Undergraduate Studies",
)
OFFICES = (OUE, CS_ADVISOR, REGISTRAR, HONOR_COUNCIL, ADMISSION, GRADES)

_OFFICE_BY_PAGE = {
    "college-transcripts": REGISTRAR,
    "college-degreetracker": REGISTRAR,
    "college-honorcode": HONOR_COUNCIL,
    "honorcode-procedures": HONOR_COUNCIL,
    "honorcode-appendices": HONOR_COUNCIL,
    "college-ap": ADMISSION,
    "college-grading": GRADES,
}


def office_for(page: str) -> Office:
    """Who to ask about a page's topic."""
    if page in _OFFICE_BY_PAGE:
        return _OFFICE_BY_PAGE[page]
    return CS_ADVISOR if page.startswith("cs-") else OUE


# The app never works out a date. When a rule counts days, it says where dates are.
CALENDAR_PAGE = "college-changingcourses"
CALENDAR_EVIDENCE = "See Academic Calendar for specific dates."
CALENDAR_NOTE = "For the exact date, check Emory's Academic Calendar. This app doesn't guess dates."
_COUNTS_DAYS = re.compile(
    r"\b(instructional|class|calendar) days?\b|first eight days|academic calendar"
    r"|registrar.s calendar|deadline as published",
    re.IGNORECASE,
)
_ASKS_WHEN = re.compile(
    r"\bwhen\b|\b(what|which) (day|date|week|month)\b|deadline|\blast day\b|\bdue\b|how late",
    re.IGNORECASE,
)


def needs_calendar(question: str, answer: Answer) -> bool:
    if not answer.sentences:
        return bool(_ASKS_WHEN.search(question))
    shown = " ".join(
        text for s in answer.sentences for text in (s.text, *(quote.text for quote in s.quotes))
    )
    return bool(_COUNTS_DAYS.search(shown))


_DROP = "What's the last day to drop a class?"
_W_GPA = "Will a W hurt my GPA?"
_LOAD = "Can I go below 12 credits?"
_RETAKE = "Can I retake a class for a better grade?"
_EXAM = "I missed an exam. Can I make it up?"
_INCOMPLETE = "How long do I have to finish an incomplete?"
_WHOLE = "Can I withdraw from the whole semester?"
_MAJOR_SU = "Can I take a CS major class S/U?"
_BS_BA = "What's the difference between the CS BS and the CS BA?"
_DECLARE = "How do I declare a CS major?"
_WARNING = "What is academic warning?"
_APPEAL = "Can I appeal an honor code decision?"

# By page: questions that the pages answer, for after an answer that quotes the page.
FOLLOW_UPS: Mapping[str, tuple[str, ...]] = {
    "college-changingcourses": (_W_GPA, _LOAD, "Can I take a class S/U?"),
    "college-withdrawals": (_W_GPA, "Do I get a refund if I drop one class?", _WHOLE),
    "college-repeatingcourses": (
        "Does the old grade stay on my transcript?",
        "Which grade counts in my CS major GPA if I repeat a class?",
        _WARNING,
    ),
    "college-absences": (_EXAM, _INCOMPLETE, _WHOLE),
    "college-finalexams": (_EXAM, _INCOMPLETE),
    "college-incompletes": (_INCOMPLETE, _EXAM, _WHOLE),
    "college-satisfactory-unsatisfactory-courses": (
        _MAJOR_SU,
        "How many credits can I take S/U?",
        "Does an S grade count for a prerequisite?",
    ),
    "college-grading": (_W_GPA, "How do I dispute a grade?", _RETAKE),
    "college-academicstanding": (_WARNING, "Can I appeal a suspension?", _RETAKE),
    "college-courseload": (_LOAD, "Can I take more than 19 credits?", _DROP),
    "college-honorcode": ("What counts as cheating?", _APPEAL),
    "honorcode-procedures": (_APPEAL, "Can I bring an advisor to my honor council hearing?"),
    "college-graduation": ("What GPA do I need to graduate?", _DECLARE),
    "cs-bs": (_BS_BA, _MAJOR_SU, _DECLARE),
    "cs-ba": (_BS_BA, _MAJOR_SU, _DECLARE),
    "cs-faqs": (_DECLARE, _MAJOR_SU, "How do I get into a full CS class?"),
    "cs-declaring-a-major-minor": (_BS_BA, "What classes do I need for the CS major?"),
    "cs-honors-program": ("What GPA do I need for CS honors?", "What is the CS 4+1 program?"),
    "cs-4-1-program": ("What is the CS 4+1 program?", "What GPA do I need for CS honors?"),
}
MAX_FOLLOW_UPS = 3


def _bare(text: str) -> str:
    return "".join(c for c in text.casefold() if c.isalnum())


def follow_ups(question: str, pages: Iterable[str]) -> list[str]:
    """Up to three questions. Those of the page that was quoted first come first."""
    texts = dict.fromkeys(text for page in pages for text in FOLLOW_UPS.get(page, ()))
    asked = _bare(question)
    return [text for text in texts if _bare(text) != asked][:MAX_FOLLOW_UPS]


def link(page: str, documents: Mapping[str, Document]) -> dict[str, str] | None:
    """The page's own address. None if this set of pages doesn't hold it."""
    document = documents.get(page)
    return {"title": document.title, "url": document.source_url} if document else None
