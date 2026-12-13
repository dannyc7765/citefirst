# Project: CiteFirst, a cited policy Q&A app

## Working mode (set by the owner on 2026-12-12)
The AI is the engineering lead: decide, record it in DECISIONS.md, and keep going.
Already approved: paid evaluation runs whose maximum is under $1, within the $5 credit;
prompt and search changes on dev; writing questions; deleting or replacing files in this
repo; refactors and dependencies; and, at launch, making the repo public and switching
the live site to the real model.

Fix inconsistencies between documents, code and results without asking.

Stop and ask only for:
- spending beyond the $5 credit, or any paid plan
- anything outside this repo, or in other accounts
- legal or ethical red flags
- things only the owner can do (keys, dashboards, posting the launch). Batch these.

## Always
- No co-author line or other AI attribution in commit messages.
- Never claim the owner wrote, graded or reviewed something unless they did. Label
  questions by origin.
- No question text or IP addresses in logs. Never open or print `.env`.
- Saved pages with staff names stay in `corpus/raw/` (ignored by git). Only the cleaned
  `corpus/emory/` is published.
- The test set is run once, on code tagged `frozen-...`. Do not tune on it.
- Never cut: spend cap, "I don't know", hand-checking, disclaimer.
- Push once the checks pass.

## Plan
- Launched 2026-12-13, moved up from January 11, 2027 for Emory's registration period.
  The repo is public.
- Model: Claude Haiku 5.5, $5 prepaid, auto-reload off, $5 monthly limit (kept at launch).
  App limits: 10 questions an hour per visitor and 100 a day.
- Render's $7 Starter plan from launch; the live key `citefirst-prod` expires 90 days
  after it was made.

## Checks before each commit
`ruff check src tests`, `ruff format --check src tests`, `mypy`, `pytest -q`
