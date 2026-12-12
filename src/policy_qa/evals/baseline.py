"""The same model answering from memory, to show what the documents add.

It may decline, with the same reply the app uses, so the comparison is fair.
"""

from datetime import date

import anthropic
from anthropic.types import TextBlock

from policy_qa.answer import (
    EFFORT,
    MAX_RETRIES,
    MAX_TOKENS,
    MODEL,
    NO_ANSWER,
    TIMEOUT_SECONDS,
    Answer,
    ModelUnavailableError,
    Outcome,
    Statement,
)

PROMPT = f"""\
You answer students' questions about the policies of Emory College and Emory's \
computer science department, from what you know.

- If you do not know the answer, reply with exactly {NO_ANSWER} and nothing else. Do \
not guess or fill gaps with what is usual at other universities.
- Be brief: one to three short sentences in plain text, with no headings or lists.
"""


def answer_without_documents(question: str, client: anthropic.Anthropic, today: date) -> Answer:
    day = f"{today:%B} {today.day}, {today.year}"
    limited = client.with_options(timeout=TIMEOUT_SECONDS, max_retries=MAX_RETRIES)
    try:
        message = limited.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            output_config={"effort": EFFORT},
            system=PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": f"Today's date: {day}\n\nStudent's question:\n{question}",
                }
            ],
        )
    except anthropic.APIError as error:
        raise ModelUnavailableError(type(error).__name__) from None
    text = "".join(block.text for block in message.content if isinstance(block, TextBlock))
    if message.stop_reason != "end_turn":
        outcome = Outcome.DECLINED if message.stop_reason == "refusal" else Outcome.INCOMPLETE
    else:
        outcome = Outcome.MODEL_UNSURE if NO_ANSWER in text else Outcome.ANSWERED
    return Answer(
        outcome,
        (Statement(text, ()),) if outcome is Outcome.ANSWERED else (),
        message.usage.input_tokens,
        message.usage.output_tokens,
    )
