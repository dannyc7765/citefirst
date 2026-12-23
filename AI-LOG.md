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
- 2026-12-11: Chose the name CiteFirst from the AI's three options. Reason: not
  stated.
- 2026-12-11: Create a private GitHub repo and push Day 1. It becomes public at
  launch.
- 2026-12-11: Pasted studentaid.gov's robots.txt and notices for the AI,
  which could not load them.
- 2026-12-11: Push each day's work to the private repo once its checks pass,
  without asking each time. Ask before the first real API call.
- 2026-12-12: Keep answers that contain a sentence without a source, with a label.
  Measure how often this happens and how often those sentences are wrong. If the
  dev evaluation shows they are often wrong, switch to strict mode before launch.
- 2026-12-12: Created the Render and Anthropic Console accounts. No payment yet.
- 2026-12-12: Agreed to the AI's proposed rule for strict mode, before any
  results (DECISIONS V2).
- 2026-12-12: Approved putting the fake-model test version online on Render's free
  plan, at a public address and with its notices. Render gets access to this repo
  only.
- 2026-12-11: Sent the permission email to Emory.
- 2026-12-12: Agreed to the AI's proposed switch to studentaid.gov if there is no
  written yes by December 19.
- 2026-12-12: Keep December 19 although the email asked for a reply by December 28.
  If there is no reply by December 16, I will send a follow-up asking for one by
  December 18. A later yes becomes an update after launch.
- 2026-12-12: Bought $5 of API credit, with auto-reload off and a $5 monthly limit.
  Approved the first real run: 24 questions, at most $0.07.
- 2026-12-12: Lowered the daily total from 200 to 100 questions. Will decide before
  January 11 whether to raise the monthly limit to $10 for the launch month.
- 2026-12-12: Use a separate `citefirst-prod` key for Render when the real model is
  deployed. The `citefirst-dev` key expires on January 11.
- 2026-12-12: Reported that Emory agreed in writing to all three requests, so the
  corpus is the CS undergraduate pages and College policies (DECISIONS C8). Keep the
  name CiteFirst and the disclaimer. Send today's date to the model.
- 2026-12-12: Made the AI the engineering lead with full authority, except for money beyond
  the $5 credit, other accounts, and legal or ethical questions. Approved paid runs under $1
  each, making the repo public at launch, and using the real model on the live site then.
- 2026-12-12: Reported that Emory approved all three requests by email that day, including a
  text snapshot in the public repo.
- 2026-12-12: Corrected a claim that I had written some dev questions. AI drafted them in a
  separate chat.
- 2026-12-13: Stopped publishing `CLAUDE.md`, the agent's working instructions. It stays on
  my computer, and its earlier versions remain in the git history.
- 2026-12-13: Moved the launch up from January 11 to today, because Emory registration is
  happening now. Created `citefirst-prod` with a 90-day expiry and added it in Render, added
  a payment method there, approved the $7 plan, and kept the $5 monthly API limit.
- 2026-12-12: Graded 50 random test answers without seeing the AI grader's grades
  (DECISIONS V9).

- 2026-12-23: Asked for version 2 after three real questions got poor answers, and set its rules:
  keep version 1's result labelled, tune only on old questions, freeze, then 100 new questions
  run once and published even if worse. Approved at most $1 in total. No push, merge or deploy
  without approval.

## What the AI did

- 2026-12-11: Drafted the permission email for me to send, checked
  studentaid.gov, and built the Day 1 repository: document loader, tests,
  placeholder documents, CI and license.
- 2026-12-11: Concluded from the pasted text that studentaid.gov may be used
  (DECISIONS C5). Built Day 2: splitting pages into passages, and BM25 search.
- 2026-12-11: Built Day 3 with a fake model and no API calls: answers with checked
  quotes, and "I don't know". Listed the fallback studentaid.gov pages.
- 2026-12-12: Built Day 4, still with the fake model: the web page, the question
  limits and the unsupported sentence metric. Tried the page in a browser.
- 2026-12-12: Wrote a converter for saved studentaid.gov pages and compared its
  output with the first page the owner saved. The text and headings matched.
- 2026-12-12: Wrote the Render settings and tested the live test version. The owner
  did the Render setup and checked from a phone that another network has its own
  question limit.
- 2026-12-12: Checked two more pages the owner saved. Found and fixed a converter
  bug that separated table values from their row labels.
- 2026-12-12: Built Day 6, the evaluation runner, and wrote 12 practice questions
  about the made-up pages. Found and fixed a bug that hid some unsourced sentences.
- 2026-12-12: Built Day 7: trick-question tests, and the real model connection,
  switched off. No API calls were made.
- 2026-12-12: Ran the first real model test, approved by the owner: 12 practice and
  12 trick questions, $0.0062 in total. On the AI's own reading, no trick question
  got a false answer, but 23 of 52 sentences had no source. Not hand-checked.
- 2026-12-12: Tightened the prompt and ran 30 practice questions on the real model,
  both approved by the owner, for $0.0079. Findings are in DECISIONS A10.
- 2026-12-12: Made the changes in DECISIONS A11 and reran the 30 practice questions on
  the real model, both approved by the owner, for $0.0092. Practice tuning is now
  frozen (A12, the owner's decision).
- 2026-12-12: Saved the Emory pages, removed staff names and personal addresses, and
  compared the converted text with the originals. Chose which pages are for dev and
  which for test. The pages are not in git or on the live site.
- 2026-12-12: Converted four catalog tabs that the owner saved from a browser, and
  compared every word with the saved files. Only the top headings differ.
- 2026-12-12: Set up the 30 real dev questions, 15 answerable and 15 not. AI drafted
  them, in two groups that are reported separately (V7). Every evidence quote matches
  its page. No real model run yet.
- 2026-12-12: Removed the studentaid.gov fallback and reorganized the code. While moving
  files, staged the saved pages with staff names by mistake. Noticed before committing,
  unstaged them, and added a test that fails if such files are tracked.
- 2026-12-12: Tuned the prompt on dev in three versions (DECISIONS A15), with Claude Sonnet
  5.5 as grader. Then froze the answering code.
- 2026-12-12: Wrote the 100 test questions and ran them once. Found a fault in the grader
  afterwards, fixed it, and published both gradings (V14).
- 2026-12-12: Built the live site's fallback, usage counts, error pages, accessibility
  checks, launch script and the page for grading by hand. All paid calls so far cost about
  $2 in total.
- 2026-12-16: Wrote the command to rerun the grader's self-test on all 16 cases in
  `eval/grader-cases.json`. The owner ran it and the output was shared with the AI: 16 of 16
  graded right, 0 mistakes, $0.0797. DECISIONS V9 had said 14 of 14 and was corrected.
- 2026-12-23: Built version 2 (DECISIONS A20, A21, V16-V18): search by meaning, answers that start
  with one plain sentence, sentence numbers instead of the API's citations, and a new page.
  Tuned it in four practice rounds, froze it, wrote 100 questions and ran them once: 76% right,
  4% made up. Paid calls cost about $0.80 in total. The trick questions were skipped to stay
  under $1. The agent read all 100 answers and found two misleading sentences the grader passed.
