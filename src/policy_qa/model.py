"""Choose the model: fake (free, the default) or real (costs money).

The real one needs two settings, so it cannot be switched on by one mistake:
POLICY_QA_MODEL=real and ANTHROPIC_API_KEY.
"""

import logging
import os

import anthropic

from policy_qa.answer import MAX_RETRIES, MAX_TOKENS
from policy_qa.fake_model import fake_client, quote_top_passage

# Claude Haiku 5.5, in dollars per million tokens, for prompts up to 100,000
# tokens. From Anthropic's pricing page on 2026-12-12. Update it with the model.
INPUT_PRICE = 0.10
OUTPUT_PRICE = 0.50


class ModelSettingError(RuntimeError):
    """The model settings are missing or unclear."""


def is_real() -> bool:
    choice = os.environ.get("POLICY_QA_MODEL") or "fake"
    if choice not in {"fake", "real"}:
        raise ModelSettingError("POLICY_QA_MODEL must be fake or real")
    return choice == "real"


def make_client() -> anthropic.Anthropic:
    if not is_real():
        return fake_client(quote_top_passage)
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        raise ModelSettingError("POLICY_QA_MODEL is real, but ANTHROPIC_API_KEY is not set")
    # At debug level the SDK logs whole requests, which contain the question.
    logging.getLogger("anthropic").setLevel(logging.WARNING)
    # The address is fixed so that no other setting can send questions elsewhere.
    return anthropic.Anthropic(api_key=key, base_url="https://api.anthropic.com")


def cost(input_tokens: int, output_tokens: int) -> float:
    """Dollars at the prices above."""
    return (input_tokens * INPUT_PRICE + output_tokens * OUTPUT_PRICE) / 1_000_000


def most_a_question_can_cost(longest_request: int) -> float:
    """A ceiling for one question, given the length of the longest request.

    It assumes 2 characters per token (English is nearer 4), a full-length reply,
    and that the retry is charged too.
    """
    return cost(longest_request // 2, MAX_TOKENS) * (1 + MAX_RETRIES)
