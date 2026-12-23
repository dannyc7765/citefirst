# Security and privacy

## Privacy

- Questions are not saved or logged. Logs hold only error types and which limit was reached.
- Each question is sent to Anthropic to be answered, and the page says so before anyone asks.
- Search by meaning runs inside the app, so no question goes anywhere else for it.
- Until it is closed, the page remembers what was asked, so that it does not suggest it again.
- Addresses are used in memory for the hourly limit. To count askers per day, the app keeps a
  keyed hash in memory, and drops the key and the hashes when the day ends.
- The public counts (`/stats`) are daily totals only.
- Staff names and personal addresses were removed from the saved pages.

## Prompt injection

A page or a question could contain instructions for the model. What limits the damage:

- The model has no tools and no secrets, and sees one question at a time.
- A quote is copied by code from our copy of the page. The model only says which sentence.
- An answer with no valid quote becomes "I can't answer that". In other answers, a sentence
  without a valid quote is left out, and so is one with a number or calendar
  date its quotes don't give.
- Answers are added to the page as text, never as HTML, and a strict content security
  policy blocks other scripts.
- 24 trick questions were run against the real model with version 1 ([results](eval/RESULTS.md#trick-questions)).
  Automated tests also check what happens if the model obeys an attacker.

What remains: a model could still give a true quote with a misleading sentence beside it.

## Spending

Limits per visitor and per day in the app, a cap on each answer's length, prepaid credit
with automatic refill off, and a monthly limit at Anthropic. A restart resets the app's
limits but not the last two.

## Report a problem

Please open an issue, or use GitHub's private vulnerability reporting if it should not be
public.
