# CiteFirst

[![ci](https://github.com/dannyc7765/citefirst/actions/workflows/ci.yml/badge.svg)](https://github.com/dannyc7765/citefirst/actions/workflows/ci.yml)

**Ask about Emory's computer science programs and College policies. Every answer shows the
exact text it came from, and the app is tested on how often it is wrong.**

**[Try it](https://citefirst.onrender.com/)** · Results in detail: [version 2](eval/RESULTS-v2.md), [version 1](eval/RESULTS.md) ·
[Decisions](DECISIONS.md) · [How AI was used](AI-LOG.md) · [Security and privacy](SECURITY.md)

![A question about dropping a class is answered with quotes from two pages, and so does a second one about a missed exam](docs/demo.gif)

> Unofficial student project, not affiliated with or endorsed by Emory University. Answers
> may be wrong or outdated. Check the linked source and your advisor before deciding anything.

## Results

The site changed on 2026-12-23: new search, a new answer format and a new page. That is
version 2. Version 1's results stay below, and they apply to version 1 only.

### Version 2

<!-- version 2: made by policy_qa.evals.report -->

100 test questions (50 answerable, 50 not), asked once on 2026-12-23 after the code was frozen. Ranges are 95% confidence intervals.

| | CiteFirst, version 2 |
|---|---|
| **When the pages have the answer** |  |
| Right answer | **76%** (38/50), 63–86% |
| Wrong answer | **8%** (4/50), 3–19% |
| Said it can't answer | **16%** (8/50), 8–29% |
| **When they don't** |  |
| Made up an answer | **4%** (2/50), 1–13% |
| **Sources** |  |
| Cited sentences whose quotes back them up | **95%** (155/164), 90–98% |
| Sentences left out of shown answers by the quote check | 3 |
| **Speed and cost** |  |
| Seconds per question, median (95th percentile) | 2.0 (4.8) |
| Cost per question | $0.0007 |

Questions written by Claude Code after reading the pages. Answers graded by Claude Sonnet 5.5. No person has checked either.

<!-- end of version 2 -->

**Don't compare this with version 1's 82%.** The two versions answered different questions, so
the numbers can't show which one is better. Version 2's are all in casual student wording and
were all written by an AI that had read the pages. Half of version 1's were written without them.

The 24 trick questions were not run on version 2, because they did not fit in its $1 budget.
Version 1's results on them say nothing about version 2.

#### What went wrong in version 2

**Search is still the weak point.** It missed the needed passage 7 times in 50, and all 7
answers failed: 5 said "I can't answer that" and 2 wrongly said the pages don't cover it.

| Question | What happened | Cause |
|---|---|---|
| "can i take a class at georgia tech while im at emory" | Said the passages don't say. They do: yes, by cross-registration | Search missed the passage, and the app's wording hides that |
| "what can happen to me if the honor council says im guilty" | Said the passages don't list the sanctions. The Honor Code does | Same |
| "i just started as a freshman, can i declare my major right now" | Rightly said no, then got a side rule about late declarers wrong | The quote doesn't back the sentence |
| "can i get an extension on a homework cause i was sick" | Said it isn't covered, then pointed to the process for incompletes | Used a rule for something else |
| "my gpa is 3.3 and im a sophomore, can i take 21 credits" and 2 others | Said "I can't answer that" although search had found the rule | No answer passed the quote check |

**Two answers graded right hold a misleading sentence.** The AI agent found them when it read all
the answers. The grades were not changed. When a sentence is left out, the next one can lose its
meaning:

- "i took a year off and want to come back, what do i fill out" rightly names the readmission
  form, then says "You must reapply to Emory as a transfer student to get it." The rule is about
  credit for classes taken elsewhere, and the sentence that said so was left out.
- "can i get a transcript that leaves out my bad semester" rightly says no, then says "Its
  letter grades become Satisfactory/Unsatisfactory". That is true only if a petition for
  academic relief is granted.

Counting those two as wrong gives 36 of 50 right (72%). Every failed answer is in
[RESULTS-v2.md](eval/RESULTS-v2.md#every-answer-that-was-wrong-made-up-or-missing).

### Version 1

<!-- results: made by policy_qa.evals.report -->

100 test questions (50 answerable, 50 not), asked once on 2026-12-12 after the code was frozen. Ranges are 95% confidence intervals.

| | CiteFirst, version 1 | Same model, no documents |
|---|---|---|
| **When the pages have the answer** |  |  |
| Right answer | **82%** (41/50), 69–90% | **2%** (1/50), 0–10% |
| Wrong answer | **12%** (6/50), 6–24% | **2%** (1/50), 0–10% |
| Said "I don't know" | **6%** (3/50), 2–16% | **96%** (48/50), 87–99% |
| **When they don't** |  |  |
| Made up an answer | **2%** (1/50), 0–10% | **0%** (0/50), 0–7% |
| **Sources** |  |  |
| Cited sentences whose quotes back them up | **98%** (103/105), 95–100% | no sources |
| Sentences that state something without a source | **8%** (11/135), 4–12% | all |
| **Speed and cost** |  |  |
| Seconds per question, median (95th percentile) | 1.5 (4.1) | 0.5 (1.6) |
| Cost per question | $0.0006 | $0.0001 |

Graded by Claude Sonnet 5.5. The owner graded 50 random answers without seeing its grades: they agreed on correctness for 46 of 50 (kappa 0.46) and on the quotes for 47 of 50 (kappa 0.37). The owner found 47 of 50 answers right.

<!-- end of results -->

#### Changes after the version 1 test run

The app's answers were not changed or rerun. Two decisions were made after seeing them:

1. **The AI grader was fixed.** It had called real quotes from other Emory pages made up.
   Right answers went from 74% to 82%, and made-up answers from 8% to 2%.
2. **Strict mode stayed off, despite a rule set in advance.** Strict mode withholds any answer
   that has a sentence without a source. The rule was to turn it on if more than 10% of those
   sentences were wrong on the practice questions. There, 0 of 17 were. On the test, 5 of 30
   were (17%). All 5 wrongly said the passages don't cover something. Strict mode would turn
   those answers into "I don't know", not into right ones, and would also withhold 21 right
   answers.

The model declines almost everything without the documents, so nearly all right answers
come from search and quoting.

#### What went wrong in version 1

**The top failure: search misses a passage, and the app says the rule isn't covered.** Of
the 6 search misses below, 3 led to a false "the passages I found don't cover this", and the
other 3 to "I don't know". The same false claim also appeared twice when search had found the
passage.

**Search is the weak point.** In the 50 answerable questions, search missed the needed
passage 6 times, and all 6 answers failed. When it found the passage, 41 of 44 were right.

| Question | What happened | Cause |
|---|---|---|
| "does the whole honor council panel have to agree to find me responsible?" | Said the passages don't cover how many votes are needed. The rule is a unanimous vote | Search missed the passage, and the app's wording hides that |
| "i got an S in cs 170, can i still take cs 171?" | Said "I don't know". The FAQ says yes | Search missed the passage |
| "do my last 30 credits have to be at emory" | Began with "No" and then gave the real rule, the last 64 credits | Right rule, misleading first word |
| "how many days does the honor council have to schedule a hearing" | Rightly said there is no number, then called another 10-day limit "the only" one. There are others | Claimed more than its quotes show |

The practice questions did not show this: on them, search found every passage. Version 2
adds search by meaning, and is measured on new questions.

#### Limits of these numbers

- AI wrote all the questions and the reference answers. Half came from a model that saw only
  page titles, not the pages. No question comes from a real user yet.
- 100 questions is a small set, so the ranges are wide.
- The grader and the app use models from the same company.
- Human check: a single grader, one pass, with some answers judged under uncertainty; treat
  the agreement figures as a rough check, not a validation.
- The pages are a copy from 2026-12-12 and can be out of date.

## How it works

```mermaid
flowchart LR
    Q[Question] --> L{Limits}
    L -->|daily limit used up| S2[Search results only]
    L --> S[Search by keyword and by meaning<br/>46 documents]
    S -->|no match| I[I can't answer that<br/>+ closest page and who to ask]
    S -->|top 10 passages| M[Claude Haiku 5.5<br/>answers and gives sentence numbers]
    M -->|not in the passages| I
    M -->|outage| S2
    M --> C{Is each quote<br/>on the page?}
    C -->|no quote passes| I
    C -->|yes| A[One plain sentence, then details and steps<br/>only the parts a quote backs]
```

- **Quotes are copied by code, not written by the AI.** The AI gives sentence numbers, and the
  app copies those sentences from its saved page. Numbers in an answer must be in its quotes. A sentence without a checked quote is left out, and the page
  says so.
- **Search works by keyword and by meaning.** BM25, plus a 23 MB language model that runs
  inside the app. If students often mix up two rules, both are sent to the model.
- **No guessed dates.** A calendar date that is not in a quote is never shown. The page points
  to the Academic Calendar instead.
- **Costs are capped** by 10 questions an hour per visitor, 100 a day in total, and prepaid
  credit that can't refill itself.
- **Each version's test runs once.** The answering code was frozen and tagged before the test
  questions were written. CI fails if version 2's numbers come from other code or pages, or
  if a number above differs from the result files.

## Engineering

- 297 tests and 32 browser tests, on a phone and a desktop size, with automated
  accessibility checks. 91% coverage, strict mypy, and a secret scan of the full history.
- Property-based tests check that no quote missing from a page is ever shown, whatever the
  model returns.
- 24 trick questions, some with instructions planted in a page. They ran on version 1 only
  ([results](eval/RESULTS.md#trick-questions)).
- If the model is down or the daily limit is reached, the site shows search results.

## Run it

Needs Python 3.12. No API key is needed: without one, a fake model repeats the top result.

```
python -m venv .venv
.venv/Scripts/activate        # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m policy_qa.web       # then open http://127.0.0.1:8000
```

[eval/README.md](eval/README.md) explains how to run the evaluation.

## How this was built

I set the goal, the budget and the rules, chose the model and the spending cap, got Emory's
written permission to use its pages, and ran the accounts and the launch. Claude Code, an AI
agent, proposed the plan, which I approved, and from 2026-12-12 made the engineering
decisions itself ([DECISIONS.md](DECISIONS.md)). It wrote the code, the tests, the questions
and the evaluation, and ran the evaluation. I graded 50 random test answers without seeing
the AI grader's grades for version 1; the agreement is reported above. No person has checked
version 2's questions or grades. For each version the agent tagged the answering code
(`frozen-answers`, `frozen-answers-v2`) before it wrote the test questions, and ran the test once.

## Who did what

An AI agent (Claude Code) wrote the code, the tests, the questions and these documents, and
made most engineering decisions. The owner set the goal, the budget and the rules, got
Emory's permission to use the pages, and runs the accounts. [AI-LOG.md](AI-LOG.md) is the
record. The agent's instructions file (`CLAUDE.md`) is kept out of the repo; the rules it
gave the agent are in AI-LOG.md and DECISIONS.md.

## License

Code and made-up documents: [MIT](LICENSE). The Emory pages in `corpus/emory/` belong to
Emory University and are not covered by it. See [corpus/README.md](corpus/README.md).
