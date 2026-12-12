# Project: cited policy Q&A app

## Owner's rules
- No co-author line or other AI attribution in commit messages.
- Say so before anything that costs money, and wait for a yes.
- Ask before deleting files.
- Push each day's work to the private citefirst repo once its checks pass; no need
  to ask. Making it public, or publishing anywhere else, needs an explicit yes.
- Ask before the first real API call. Until then use `policy_qa.fake_model`.
- Never claim the owner wrote, reviewed or labeled something unless they said so.

## Approved plan
- Corpus: Emory CS undergraduate + College policy pages (DECISIONS.md C8). They stay
  out of git and off the live site until the approver and date are recorded there.
- Real pages stay in `corpus/real/` (ignored by git) unless a public snapshot is
  permitted in writing. Never mix them with placeholder documents.
- Public name: CiteFirst. The Python package is `policy_qa`.
- GitHub repo `dannyc7765/citefirst` is private until launch.
- FastAPI, one HTML page, BM25 in memory, Claude Haiku 5.5 with citations.
  No citation means the app shows "I don't know".
- Spend: $5 prepaid, auto-reload off, $5 monthly Console limit, plus app limits
  of 10 questions/hour/IP and 100/day.
- Render Free while building; the $7 plan for the launch month.
- No question text or IP addresses in logs.
- Evaluation: 30 dev and 100 test questions, split by source page. Tune on dev,
  freeze and tag, then run test once.
- Launch January 11, 2027.

## Never cut
Spend cap, "I don't know" behavior, hand-checking, disclaimer.

## Checks before each commit
`ruff check src tests`, `ruff format --check src tests`, `mypy`, `pytest -q`
