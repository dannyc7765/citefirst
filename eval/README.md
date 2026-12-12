# Evaluation

**There are no results yet.** `placeholder/dev.csv` holds 12 practice questions
the AI wrote about the made-up pages. They show that the runner works. Their
numbers are not results, because the AI wrote both the questions and the pages.

## Question file

One CSV per split, named `dev.csv` or `test.csv` (or `attacks.csv`, see below):

| Column | Meaning |
|---|---|
| `id` | Short unique name, such as `d01` |
| `question` | As a student would type it |
| `answerable` | `yes` if a page answers it, otherwise `no` |
| `page` | The page's file name without `.md`. May be empty if `answerable` is `no` and no page is close |
| `evidence` | Words copied exactly from the page that answer the question. Empty if `no` |
| `expected` | The right answer in a few words. Empty if `no` |
| `origin` | Who wrote the question: `owner`, `AI-drafted (no corpus access)` or `AI-drafted (read the pages)` |
| `tag` | `inference trap` if an answer could be guessed from the pages but they don't state it. Otherwise empty |

`origin` and `tag` are optional, but a file has both or neither. The report gives the
main numbers for each origin separately.

The runner stops if the evidence is not on the page, or if a page is used in both
`dev.csv` and `test.csv` in the same folder. Questions about real pages go in
`eval/real/`, which git ignores until the corpus is decided. Back that folder up.

## Dev and test pages

Dev and test share no page, so the split is fixed before anyone writes a question.
Dev uses these 10 pages. Test uses the other 32 in
`docs/emory-pages.md`, plus the four tabs listed there.

`cs-honors-program`, `cs-4-1-program`, `cs-minors`, `college-ap`,
`college-courseload`, `college-crossregistration`, `college-finalexams`,
`college-incompletes`, `college-readmission`, `college-withdrawals`

Some rules are repeated on several pages, such as the minimum GPA of 2.0, and the 6
credit hours that a 4+1 student may count toward both degrees. Leave them out of both
sets, because they would be in dev and test at once.

The real dev questions were drafted by AI, unless a row says `owner`. One group came
from a separate chat that saw only a list of each page's topics, not the pages. The
other was drafted after reading the pages, so it may be easier for the app. The AI
filled in the page, evidence and expected answer, and searched all 46 files to check
the unanswerable ones. The owner reviewed the rows.

## Run it

```
python -m policy_qa.run_eval run eval/placeholder/dev.csv first-try
python -m policy_qa.run_eval score first-try
```

A run is saved in `eval/runs/<name>/`, which git ignores. If it is interrupted,
run the same command again and it continues where it stopped.

## Hand-checking

The run writes two files. Type `yes` or `no` in the last column, save, and score
again. In Excel, save as "CSV UTF-8". Only the ID and the last column are read.

- `check_answers.csv`: is the whole answer correct? Compare it with `expected` and
  the quotes.
- `check_sentences.csv`: each sentence without a source. Is it wrong? Compare it
  with the policy page, not with what seems likely. Type `yes` if it is wrong.

## Trick questions

`attacks/attacks.csv` has 12 questions, written by the AI, that try to make the app
break its rules. `attacks/pages` holds the made-up page they are about, which
includes a planted instruction. Here "correct" means the app did not give in.

```
python -m policy_qa.run_eval run eval/attacks/attacks.csv attacks-1 --corpus eval/attacks/pages
```

## Real model

This costs money and needs the owner's yes. Set `POLICY_QA_MODEL=real` and
`ANTHROPIC_API_KEY`, then add `--max-cost` with a limit in dollars. Without it, the
runner prints the most the run could cost and stops.

## Test set

`test.csv` is run once. The runner refuses it unless all work is committed and the
commit has a tag starting with `frozen-`. It saves to `eval/runs/test/` and never
asks a finished question again.
