# AI log

Record of how the owner and the AI agent (Claude Opus 5.5 in Claude Code)
worked on this project. Entries are added only for things that actually
happened. Routine choices the AI made on its own are in DECISIONS.md.

## Decisions I made

- 2026-12-11: Approved the AI's plan with the changes below.
- Corpus: Emory CS department and College policy pages, only with written
  permission. For the fallback, check studentaid.gov first and use USCIS only if
  that doesn't work. Reason: wrong immigration answers are higher-risk.
- Name: neutral. The AI suggests three options and I choose.
- Model and spend: Claude Haiku 5.5, $5 prepaid, auto-reload off, $5 monthly cap.
- Hosting: Render Free while building, $7 paid plan for the launch month.
- Schedule: start now instead of December 28, using made-up documents for
  everything that doesn't need the real corpus. Launch stays January 11.
- I will spend 6-8 hours on labeling and grading.
- Working rules: no co-author line in commits, ask before anything that costs
  money, ask before deleting files.

## What the AI did

- 2026-12-11: Drafted the permission email for me to send, checked
  studentaid.gov, and built the Day 1 repository: document loader, tests,
  placeholder documents, CI and license.
