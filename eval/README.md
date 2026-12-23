# Evaluation

Results: [version 2](RESULTS-v2.md), [version 1](RESULTS.md). Raw answers and grades: `results/`.

| Folder | What it is |
|---|---|
| `emory/dev.csv` | 30 questions used to tune version 1, on 10 documents |
| `emory/test.csv` | Version 1's test: 100 questions on 32 other documents, run once. Practice for version 2 |
| `emory/test-v2.csv` | Version 2's test: 100 new questions, run once |
| `emory/practice.csv` | Practice for version 2: three reported failures, the starting points and the follow-up questions |
| `emory/no-access-drafts.md` | The prompts and replies for questions written without seeing the pages |
| `emory/no-access-labels.csv` | Which of those drafts were used, and why others were not |
| `attacks/` | 24 trick questions about a made-up page that holds planted instructions |
| `placeholder/` | 12 questions about made-up pages, for tests |
| `grader-cases.json` | 16 answers with known grades, to test the AI grader |

## Where version 1's test questions come from

All were written by AI, after the answering code was frozen (tag `frozen-answers`). The
owner has not reviewed them.

- **50 without corpus access.** A model that saw only page names and titles wrote 133
  drafts. Another AI, with the pages, labelled each as answerable, not answerable or unfit
  (for example, because two pages disagree). A fixed random seed then picked 25 of each kind.
- **50 after reading the pages.** 25 ask about exceptions and details. 25 are near misses,
  which a page comes close to answering. 7 of these are "inference traps", where an answer
  could be guessed but isn't stated.

On dev, some rows were chosen or changed at the owner's request.

## Where version 2's test questions come from

Claude Code wrote all 100 after the answering code was frozen (tag `frozen-answers-v2`) and
after reading the pages: 50 answerable, 50 not, in casual student wording. The owner has not
reviewed them. Because the same AI wrote the app and the questions, they may miss what real
students ask. They cover the same pages that were used for tuning.

## Columns

`id`, `question`, `answerable` (yes/no), `page` (the document with the answer, or the
closest one), `evidence` (copied from the page), `expected`, `origin` (who wrote it) and
`tag`. The runner stops if the evidence is not on the page, or if a new test
question was already used for tuning.

## Grading

Claude Sonnet 5.5 sees the question, the expected answer, every page the answer quotes, and
the answer. It judges whether the answer is right, which quotes don't back their sentence,
and which unsourced sentences are wrong. "I don't know" needs no judging. DECISIONS V9 and
V14 have the details, including one fix after the test run.

For version 1, a person then graded 50 random answers without seeing the AI's grades. This has
not been done for version 2:
`python -m policy_qa.evals.hand_grade`, or double-click `scripts/grade.cmd`.

## Run it

```
python -m policy_qa.evals.run eval/emory/dev.csv my-run --max-cost 0.10
python -m policy_qa.evals.ai_grader eval/runs/my-run --max-cost 0.50
python -m policy_qa.evals.report        # rebuilds the tables from eval/results/
```

Real runs cost money. They need `POLICY_QA_MODEL=real` and `ANTHROPIC_API_KEY`, and stop
before they pass `--max-cost`, or $1 for all runs together. Without those settings, a free fake model is used and the
numbers mean nothing. The test set runs only on committed code with a `frozen-` tag.
