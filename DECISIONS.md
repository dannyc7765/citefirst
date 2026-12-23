# Decisions log

Each entry: what was chosen, why, and the main alternative. The AI agent (Claude Opus
5.5 in Claude Code) makes them; since 2026-12-12 the owner has given it that authority
for everything except money, other accounts and legal questions. The owner's own
decisions are in AI-LOG.md. Entries are kept when they are replaced, and say so.

On 2026-12-23, after launch, the owner reviewed and approved C8, C10, A2, A3, A16, V9, V12, V14, V15 and W1.

## Corpus

**C1. Build on made-up documents first.** They describe a fictional
"Example University", use `example.edu` links and say they are made up.
Why: the real corpus depends on permission, and the code does not.
Alternative: wait for the reply.

**C2. One Markdown file per page with a strict four-field header.** A bad
header stops loading. Why: the title, link and fetch date appear beside every
answer, so a missing one should fail early. Alternative: YAML front matter,
which needs a dependency for four plain fields.

**C3. Placeholder and real documents cannot be mixed in one folder.** Why: a
made-up policy shown next to a real one could mislead a student. Alternative: a
warning, which is easy to miss.

**C4. Saved pages are ignored by git.** They still contain staff names. Only the cleaned
text in `corpus/emory/` is published. Alternative: rely on remembering.

**C5. studentaid.gov (2026-12-11): its text may be used as the fallback.**
Based on the robots.txt and notices page the owner pasted from a browser. The
notice says all information on the site "is in the public domain and may be
reproduced, published, or otherwise used without permission" unless stated
otherwise. Robots.txt blocks account, application and search pages, not the
general information pages, and asks for 7 seconds between requests. Conditions:
- Save a short, fixed list of pages by hand. Automated requests from this
  machine timed out or were reset, and we will not work around that.
- Skip anything marked as third-party, and skip logos and images.
- Link each page, show its saved date and don't imply endorsement.
Not read: the site's separate security page. Alternative: USCIS, where a wrong
answer is higher-risk.

**C6. studentaid.gov pages are converted by a small script for that site.** It
keeps the main text, drops menus and link-only lines, and prints what it dropped.
Why: a dropped rule must be noticeable. No new dependency. Alternative: a general
text extraction library, whose choices are harder to check.

**C7. Switch date (set 2026-12-12).** The owner sent the permission email to Emory
on 2026-12-11. If there is no written yes by 2026-12-19, the corpus is
studentaid.gov. Why: the evaluation questions depend on the corpus and need the
weeks before launch. Alternative: wait longer and cut the evaluation. The email
asked for a reply by December 28, so a yes may come after the switch. The owner
decided to keep December 19 anyway: if there is no reply by December 16, the owner
sends a short follow-up asking for one by December 18, and a later yes becomes an
update after launch.

**C8. The corpus is Emory's CS undergraduate pages and College policies (2026-12-12).**
The owner reports that Emory approved all three requests by email on 2026-12-12:
- Save and index the text, and send passages to Anthropic's Claude to write answers.
- Show short quotes with links to the original pages.
- Put a text snapshot of the pages in the public GitHub repository.

This is owner-reported. The AI has not seen the email, and the approver is not named
here. The approval does not cover Emory's name or logo as branding, so the name
CiteFirst and the "not affiliated with or endorsed by" notice stay. The request offered
to take content down if asked: see `corpus/README.md`. This replaces C7, and the
studentaid.gov fallback (C5, C6) and its code are gone.

**C9. A fixed list of 42 pages, fetched once, 10 seconds apart.** See
`docs/emory-pages.md`. The fetcher follows robots.txt and uses a generic browser name.
The first few test requests named the project by mistake. Two fetched pages were
dropped: one repeats the CS BS page, and one has no policies. Alternative: follow
links, which could pull in pages the permission doesn't cover.

**C10. Staff names and personal addresses are replaced by a marker.** "[name removed]"
shows the reader that something was taken out, so a quote is never silently changed.
Names come from the department's contact cards, plus a short list kept out of git.
Addresses are kept only if they are on a list of office addresses, so an unknown one
is removed. A word count comparison found no policy text missing from the pages.

Known gaps:
- Some catalog tabs load their text from a host that refused the request. We did not
  work around that. The owner saved four of them by hand, from a browser: two of the
  Honor Code page and two of Degree Requirements. They are separate documents with
  their own titles, and their links open the page's first tab. The fifth, on S/U
  grading, appears to have its own page.
- Some pages disagree. The FAQ says students can declare a major from the second
  semester of their first year and that requests are reviewed twice a month. The
  "Declaring a Major/Minor" page says sophomore year and once a week. Degree
  Requirements asks for 124 academic credit hours plus two of physical education and
  one of health, while Graduation says 126 with only one of physical education. All
  are kept as published.

## Engineering

**E1. Neutral package name, `policy_qa`.** Why: the public name was undecided
on Day 1, and it can change without renaming code. The public name is now
CiteFirst. Alternative: rename the package to match.

**E2. Runtime dependencies are added on the day they are used.** So far:
`anthropic`, `httpx2` (which it already depends on), `fastapi` and `uvicorn`.

**E3. CI needs no API key.** Why: no spend and no secret to leak from CI.
Alternative: live API tests, which cost money and can fail at random.

**E4. CI scans the full git history with gitleaks.** Same version as
`transactional-api-engine`. Alternative: rely on `.gitignore` alone.

## Search

**S1. One passage per heading section, cut only above 220 words.** Long sections
are cut between paragraphs, then lines, sentences and words. Why: policy rules
are usually complete within a section, and headings give a precise place to
cite. The 220 limit is a starting guess, to be checked on dev questions.
Alternative: fixed-size windows with overlap, which cut rules in half and
repeat text.

**S2. Passage text is copied exactly.** Why: the app quotes it. Page title and
headings are used for search but kept separate from the quote.

**S3. BM25 adapted from `llm-wrong-answers`.** Same formula, k1=1.2 and b=0.75.
No new dependency. Alternative: a search library or embeddings. Embeddings are
considered only if they clearly improve recall on dev questions.

**S4. Passages with no words in common are never returned.** Why: an empty
result lets the app say "I don't know" without paying for a model call.

**S5. Simple plural matching.** On 18 sample questions, the right passage was
in the top 5 for 17 without it and 18 with it (first place: 13 and 14). The AI
wrote both the questions and the documents, so this is a smoke test and not an
evaluation result. Known weak spots: "CS" does not match "Computer Science",
"honors" now matches "honor code", and the month
"May" is ignored because "may" is treated as a filler word. Alternative: a full stemmer.

**S6. A small map from students' words to the pages' words (2026-12-12).** "class" also
searches for "course", "gpa" for "grade point average", "dorm" for "residence hall", and
so on, at half weight. Why: the pages say "course" 333 times and "class" 49 times. On
dev it changed little: the passage with the answer was already in the top 5 for all 15
questions, and still is. So this rests on the word counts, not on a measured gain.
Alternative: embeddings, which add a second model and a bill to fix a problem dev
doesn't show.

**S7. Passage size and BM25 settings stay as they were.** Cutting at 120 words lost 2 of
15 dev passages from the top 8. Cutting at 160, 300 or 400, and four other k1/b
settings, all kept 15 of 15. With 15 questions, the small differences in rank are noise.

**S8. Search by keyword and by meaning (2026-12-23, asked for by the owner).** This replaces S3
and S6. A small model, all-MiniLM-L6-v2, runs inside the app and compares the question with each
passage. The two rankings are merged by place (reciprocal rank fusion), with meaning at half
weight. Compared on the 65 answerable questions of version 1, by where the needed passage was:

| Search | In the first 8 | First |
|---|---|---|
| Version 1: keywords and a small word map | 59 of 65 | 38 |
| Meaning only | 53 | 34 |
| Version 1 plus meaning | 62 | 43 |
| Keywords and a wider word map | 62 | 40 |
| Wider word map plus meaning | 63 | 42 |
| As built: course codes also count less | 63 | 41 |

The wider map was written after seeing which questions failed, so its gain is partly hindsight.
The fairer sign is that meaning alone lifted version 1 from 59 to 62. "I failed CS 171" used to
find the pages that list CS 171, which is why a course code now counts less. One of the two
misses left is a rule that is found on another page with the same text.

10 passages are sent instead of 8. On the 65 questions that changes nothing, but 3 of the 32
practice questions had their rule at place 9 or 10.

Memory: Render's Starter plan has 512 MB. The app used about 103 MB before and about 176 MB with
the model, measured on Windows. That needed two steps. The weights are stored in 8 bits, per
channel: 23 MB instead of 90, and it found as many passages. One scale per matrix lost 2 or 3.
And the passages' vectors are saved in the repo, because working them out at startup, 64 at a
time, peaked above 900 MB. Alternatives: an embedding API, which adds a bill and a second company
that sees the questions, or a table of word vectors, which found only 37 of 65.

**S9. Two more search rules (2026-12-23).** If one of two rules that students mix up is among the
first three results, the other is sent too. The pairs are listed in `search.py`, such as
Add/Drop/Swap and withdrawing. And when the app can't answer, it shows the closest page only if
its likeness is at least 0.3. On the 130 old questions that keeps a page for all but one at most,
and questions about parking, Wi-Fi and a poem get none. This replaces the 6.5 in W13, which was a
keyword score. The page shown is the expected one for about two in three of the old questions
that have no answer.

## Answers

**A1. Documents are sent as plain text, so quotes are single sentences.** Why:
the Claude citations feature splits plain text into sentences, and the
permission request to Emory promises short quotes. This changes the Day 1 idea
of custom content blocks, which would quote a whole section.

**A2. Every quote is checked against our own passage** (how it is checked changed in A20)**.** The app copies the quote
from the passage it sent and drops any citation whose text or position doesn't
match. Why: a student should never see a quote that isn't on the page.
Alternative: trust the API's pointers, which its documentation says are valid.

**A3. "I don't know" in five cases.** Search finds nothing (no model call), the
model replies `NO_ANSWER`, the answer has no valid quote, the safety system stops
it, or it is cut off. The reason is kept for the evaluation. Why cut-off answers
are withheld: half a rule can mislead.

**A4. An API failure is an error, not "I don't know".** Why: otherwise an outage
would look like a correct refusal in the evaluation. Only the error type is
kept, because the full error could contain the student's question.

**A5. A sentence without a source is kept but marked, if the answer has at least
one valid quote.** Why: "the pages don't cover X" has nothing to cite. Risk: a
made-up sentence could sit beside a cited one, so the page must label it and the
evaluation must count it. Alternative: withhold the whole answer. On 2026-12-12
the owner kept this, with a condition: if the dev evaluation shows these
sentences are often wrong, the app switches to withholding before launch.

**A6. Haiku 5.5 at low effort, 5 passages (now 8, see A11), 2,000 output tokens, 30-second timeout,
one retry.** Starting values, to be checked on dev questions. The token limit
includes the model's thinking.

**A7. The fake model replaces the network, not the SDK.** Why: the real SDK still
builds requests and parses replies, so format mistakes show up in tests for
free. It says nothing about real answer quality.

**A8. A sentence has a source if any words in it are cited.** The page labels and
the evaluation use the same rule. Why: the model can switch between cited and
uncited text mid-sentence. Risk: a half-cited sentence counts as supported, so
the metric can miss some made-up details. Unclear sentence ends are split, so
that an unsourced sentence is not hidden inside a sourced one.

**A9. No separate screening of questions.** Anthropic's guide suggests checking
inputs with a second model call. Why not here: the app has no tools, secrets or
private data to reach, and a screen adds cost, delay and wrong refusals. Invisible
characters are removed, because they can hide instructions. Revisit this if the
attack run shows a problem.

**A10. Prompt change after the first practice run (2026-12-12, approved by the
owner).** Now: one to three sentences instead of up to four, state each fact once,
and add an uncited sentence only when the student needs it, such as "the pages don't
cover X". Why: 23 of 52 sentences had no source. On the AI's reading, most repeated a
cited sentence or commented on the documents. This is practice on made-up pages, and
the real dev set comes later. Alternative: strict mode, which would have hidden 14 of
the 16 answers.

Result on the same 24 questions: unsourced sentences fell from 23 of 52 to 12 of 31,
and answers with at least one fell from 14 of 16 to 8 of 14. Some answers still say
the same sentence twice, first without its source.

**Found in the second practice run (AI's reading, not hand-checked).**
- A table is quoted as one long block (36 to 61 words), as feared. The right row is
  in it but hard to find.
- Five passages can be too few. For two of the six table questions, search ranked
  the needed passage 7th. One got a wrong "I don't know".
- The other got a misleading answer about dependency status, with the sentence "The
  documents don't say how a 'yes' to that question changes dependency status". The
  page does say. The model sees only the passages we send, so "the pages don't cover
  X" can be false, and these sentences must be hand-checked against the whole page.

**A11. Four changes after the second practice run (2026-12-12, approved by the
owner).** They replace parts of A1 and A6.
- Send 8 passages, not 5, because the needed passage was ranked 7th twice.
- Send a passage with a table in pieces, one per row, so one row can be quoted. The
  app adds the column names above it. Both lines are copied from the page.
- Drop an unsourced sentence if the same words appear again with a source.
- The model says "The passages I found don't cover X", never that the pages or the
  policy don't, because it sees only the passages search found.

Known limit: if a very long table is cut into two passages, rows in the second have
no column names. None of the three saved pages has this problem in a table with
column names. Check it when more pages are saved.

Result of the third practice run (AI's reading, not hand-checked): on the same 24
questions, unsourced sentences fell from 12 of 31 to 7 of 23, and answers with at
least one from 8 of 14 to 6 of 14. All five answerable table questions were answered,
and tables are now quoted by the row. Left as they are because of A12:
- One table answer copied the raw row, with its "|" marks, into the sentence. It also
  gave two years' rates when asked for the current one.
- The foster care answer gives the right rule but leaves the conclusion to an advisor.
- One answer still said "the documents don't support that figure".

**A12. Practice tuning was frozen after the third practice run (2026-12-12).** No more
prompt changes until the real dev set exists. It exists now: see A15.

**A13. Today's date is sent with each question (2026-12-12, the owner's request).**
One rule was added: for a question about now, use today's date and give only what
applies. This is an exception to the freeze in A12, made by the owner. An evaluation
run keeps the date it started with. Not yet tried on the real model.

**A14. A table cut into two passages repeats its column names.** This fixes the known
limit in A11, which affected the Academic Standing page. The repeated lines are copied
from the page.

**A15. Three prompt changes on the real dev set (2026-12-12).** Each version was run three
times on the 30 dev questions, because answers vary between runs. Grades are the AI
grader's (V9).

| Version | Right, of answerable | Made up | Claims without a source, per run |
|---|---|---|---|
| Start (1 run) | 14 of 15 | 0 of 15 | 11 of 40 sentences |
| 2: yes/no inside the cited sentence, passed deadlines named | not graded | | 6, 6, 7 |
| 3: every sentence needs a citation | 41 of 45 | 0 of 45 | 3, 2, 1 |
| 4: answer in the question's own terms, no "ask an advisor" line | 45 of 45 | 0 of 45 | 0, 2, 1 |

What went wrong on the way: version 3 told the model to end with "the passages don't
cover your own case", and it did so even when they did. Version 4 removed that. Dev
is now at its ceiling, so it can't show further gains, and tuning stopped there. The
test set is the first honest measure.

**A16. Strict mode (A5, V2) stays off, although the test passes one of its limits.** V2
looks at dev: there, none of the 17 unsourced sentences in the last three runs was wrong.
On the test, 5 of 30 were wrong (17%), and V2's limit is 10%. All 5 say "the passages I
found don't cover X" when a page does. In 3 of them search had missed the passage. In the
other 2 the model had the passage and ignored it. All 11 sentences that claim something were
right. Strict mode would withhold 28 of the 57 answers, 21 of them right. The 5 wrong ones
would become "I don't know", not right answers. So the page now says under such a sentence
that the app did not find it and the pages may still cover it. This departs from a rule the
owner had agreed to, under the authority given on 2026-12-12. The grades are the AI
grader's.

**A17. Answer first, then what to do (2026-12-23, the owner's request).** One plain sentence that
answers the question, up to three more for a limit or a second rule, then up to three steps under
"What to do next". Every sentence and step needs a checked quote.

**A18. A sentence without a quote is left out (2026-12-23).** This replaces A5 and A16, which kept
it with a label. The page says how many were left out. Only "The passages I found don't cover X"
may stand without a quote, because it states no rule. Why now: the new format puts the answer in
the first sentence, and a wrong first sentence with a small label would mislead a student in a
hurry. Risk: the sentence left out could be a useful warning.

**A19. Code checks calendar dates, not only the prompt (2026-12-23).** The pages count days ("the
43rd instructional day"), and the model could try to work out the date. A sentence with a date
that is neither in its quotes nor today's is left out. If a date still gets through, because the
sentence was cut in two, the whole answer is withheld. When a rule counts days, the page adds a
fixed note to check the Academic Calendar. The saved pages hold no address for the calendar, so
the note links to the page that refers to it.

**A20. The model cites sentence numbers, not the API's citations (2026-12-23).** This replaces how
A1 and A2 work. In the first real practice run, nearly every answer lost its plain first sentence.
With the citations feature, the model wrote that sentence without a source and then pasted the
policy text with one, and the quote check rightly dropped the first. Clearer instructions did not
change it. Now every sentence of the passages has a number, the model puts numbers behind its own
words, and code copies those sentences from our page. So a quote can't be invented or altered, and
a number we never sent gives no quote. What it can't show, as before: that the quote really backs
the sentence. The grader measures that.

**A21. Three more checks in code (2026-12-23).** (1) A number in a sentence, in digits or words,
must be in its quotes, the page's titles, the question, or a quote from the same page already
shown. "One" and "two" are not checked. (2) A sentence that leans on one left out ("After that,
...") is left out too. (3) If the first sentence is left out, the app says it can't answer,
because details without the answer can mislead. Cost: now and then a good answer is refused.
Writing the tests also showed a hole: steps past the third could be shown unchecked when earlier
ones were left out. It is fixed and tested.

## Evaluation

**V1. Unsupported sentence rate.** Two numbers: the share of sentences without a
valid quote, and the share of those found wrong when checked by hand. The second
stays empty until something is checked. What counts as "often wrong": see V2.

**V2. When to switch to strict mode (set 2026-12-12, before any results).** The AI
proposed this rule and the owner agreed. On the dev evaluation, the app switches
to withholding answers that contain an unsourced sentence if either is true:
- 20 or more unsourced sentences were checked by hand, and more than 10% are wrong.
- Fewer than 20 were checked, and any are wrong.

The runner shows a decision only once every unsourced sentence in the run has been
checked, so a few early labels cannot settle it.

**V3. Questions and hand-checks are CSV files.** Why: the owner can fill them in
with Excel. The runner checks that each question's evidence is really on the page,
that dev and test share no pages, and that labels are valid. Alternative: JSON,
which is easier to break by hand.

**V4. Each answer is saved as it arrives, and a run continues only with the same
code, pages and questions.** Why: an outage should not cost a second full run, and
one run should not mix two versions. `test.csv` also needs a commit tagged
`frozen-...`, so the test set is not used for tuning. Alternative: rely on
discipline.

**V5. A paid run must name its spending limit.** The runner works out the most the
run could cost and refuses to start unless `--max-cost` covers it. The ceiling
assumes long replies and a paid retry, so real cost should be well below it.
Alternative: rely on the $5 Console limit alone.

**V6. Trick questions are tested in two ways.** Automated tests use a fake model
that always obeys the attacker, to show what the code stops by itself: answers
without a real quote are never shown, and a false sentence beside a real quote is
labelled. `eval/attacks` then measures how often the real model obeys, and its
made-up page has a planted instruction. Limit: code cannot catch a false sentence
that the model attaches to a real quote. Only hand-checking finds that.

**V7. Every real question says who wrote it, and results are split by that.** The
first group was thought to be the owner's. The owner corrected this on 2026-12-12: a
separate AI chat drafted it, from a list of topics and without the pages. Why split:
questions written by someone who has read the pages can be easier for the app.
Alternative: one total, which would hide that the AI drafted most of the dev set.

**V8. A question whose answer could only be guessed is tagged "inference trap".** It
counts as unanswerable and is also reported on its own. The app should not estimate.
Alternative: drop such questions, which would hide a likely kind of mistake.

**V9. A stronger model grades the answers, and a person checks the grader.** Claude Sonnet
5.5 sees the question, the reference answer, the source page and the app's answer. It
judges whether the answer is right, which quotes fail to back their sentence, and which
unsourced sentences are wrong. It got 16 of 16 made-up cases with known grades right
(`eval/grader-cases.json`, rerun on 2026-12-16), including one that tries to talk it into a
good grade. The owner graded 50 random test answers without seeing its grades, and the
report gives the agreement and Cohen's kappa. Alternative: the owner grades everything, which is
hours of work. Limit: the grader and the app are from the same company and could share
blind spots.

Result on 2026-12-12: they agreed on correctness for 46 of 50 (kappa 0.46) and on quotes for
47 of 50 (kappa 0.37). Kappa is low next to the 92% because almost every answer was right, so
a few disagreements weigh a lot. The grader was stricter on 3 answers: in t072 and t073 it
counted a false "not covered" sentence as an error, and in t044 a false "only". The owner was
stricter on t009, where the answer dropped a condition. Neither set of grades was changed
afterwards, and the published rates still use the AI's grades.

**V10. Wilson intervals for questions, resampling for sentences.** Wilson still gives a
sensible range at 0% and 100%, where a bootstrap gives none. Sentences in one answer are
not independent, so whole answers are resampled. Limit: several questions can come from
one page, so the true ranges are a little wider.

**V11. The baseline is the same model without documents.** It may also decline. It shows
what search and citations add. Fixed before the test run, so it can't be picked to
flatter the app.

**V12. The test questions are written after the answering code is frozen.** First the tag
`frozen-answers`, then the questions, then the tag for the one run. Why: the same AI
writes the code and the questions, so the order is the only proof that the code was not
tuned to them. A fingerprint of the answering code and the corpus is saved with the
results, and a test fails if the site's code no longer matches what was measured.

**V13. Evaluation code was rebuilt on 2026-12-12.** Hand-check spreadsheets gave way to
one grading page. A run now continues if only evaluation code changed (V4 said any code).

**V14. The grader was fixed once after the test run.** It had seen only the expected page,
so it called true quotes from other pages made up. Our code had already matched every quote
to its page, so this was the grader's mistake. The rubric and the answers were not changed.
The grader now also gets the other pages an answer quotes, and only the 10 answers with
such quotes were graded again, whatever their first grade. 7 went from wrong to right, 1
stayed right and 2 stayed wrong. Right answers went from 74% to 82%, and made-up ones from 8% to 2%. Both are in the
README, and the first grades are in `eval/results/test/grades_ai_first.jsonl`. Why not keep
the first: it measures the grader's blind spot, not the app. Two new cases with known
grades cover this.

**V15. What the test showed that dev did not: search is the weak point.** Dev found 15 of 15
passages, so S6 and S7 concluded that keyword search was enough. The test found 44 of 50,
and all 6 misses failed. The app is not changed for launch, because any change would need
new test questions before its numbers could be trusted. Next: add search by meaning, tune
it on dev plus these 100 questions, and write a new test set.

**V16. Version 2 gets its own test (2026-12-23, the owner's rules).** Version 1's numbers stay
published, labelled version 1. Version 2 is tuned on version 1's 130 questions and on
`practice.csv`: the owner's three failures, the starting points and the follow-up questions. The
code is then frozen, 100 new questions are written (50 answerable, 50 not), and they are asked
once. Limits: the new questions are about pages that were also used for tuning, because all pages
were, so the rule in V3 that dev and test share no page is gone. The runner only refuses repeated
questions. And there is no baseline run, to stay under the budget.

**V17. One spending limit for all paid runs together (2026-12-23).** The owner set $1 in total for
version 2. Each paid call is checked first against the most it could cost, and what was spent is
kept in a file across runs (`evals/spending.py`).

**V18. Version 2's test result (2026-12-23).** 38 of 50 right, 4 wrong, 8 refused, and 2 of 50 made
up. It is published as it came out. Not a comparison with version 1: the questions differ. Search
missed 7 passages, and all 7 answers failed, so search by meaning did not remove the weak point
that V15 found. Two answers graded right hold a sentence that lost its meaning because the one
before it was left out: the check in A21 (2) only knows "After that". The app was not changed after
the test, because the numbers would then describe other code. Next: also leave out a sentence that
starts with "It", "Its" or "They", or ends in "to get it", when the one before is gone, then test on
new questions. The trick questions were skipped: $0.20 of the $1 was left and they needed about
$0.24.

## Web app

**W1. Rolling limits in memory: 10 per hour per visitor, 100 per 24 hours in
total.** An IPv6 /64 network counts as one visitor. Every accepted question
counts, even if no model call follows. Risk: a restart resets the counts, so the
Console spending limit is the real backstop. Alternative: a database. The owner
lowered the total from 200 to 100 on 2026-12-12, so the most the site could cost
is about $0.32 a day, or $10 in a 31-day month. That is above the $5 monthly limit,
so the owner was to decide before launch whether to raise it to $10. At launch on
2026-12-13 they kept $5. At that maximum the site would switch to search results only
(W7) after about 16 days.

**W2. The visitor's address comes from a proxy header only if `CLIENT_IP_HEADER`
is set.** Why: visitors can fake such headers unless the host overwrites them.
Render's docs don't name a header, so `CF-Connecting-IP` was tested on the live
site on 2026-12-12. Requests that faked it were refused before reaching the app,
faking three other common headers did not get around the limit, and a phone on
another network had its own allowance. Test again if the host changes.

**W3. Logs hold only error types and which limit was reached.** The access log is
off because it records addresses. Addresses are kept in memory until the first
accepted or refused question after they are an hour old.

**W4. `POLICY_QA_MODEL` is `auto` on the live site (2026-12-12).** It uses the real model
once `ANTHROPIC_API_KEY` is set in Render, and only searches until then. So adding the key
is the launch switch, and removing it is the off switch. On any other computer the fake
model is the default, and one mistake cannot start paid calls. The page says which is used.

**W5. Hosting settings live in `render.yaml`.** Deployed from `main` only after CI
passes. Free plan while building, $7 Starter from launch on 2026-12-13, which does not
sleep. Why: the settings are reviewed and versioned like code, and
there is less to click. The free plan sleeps after 15 idle minutes, takes about a
minute to wake, and can restart at any time, which resets the question limits.
Alternative: set everything by hand in the dashboard.

**W6. Separate API keys for development and the live site.** `citefirst-dev` stays
on the owner's computer and expires on January 11, 2027, the planned launch day. Before the
real model goes live, the owner creates `citefirst-prod` and enters it in Render
themselves. Why: the dev key expiring cannot stop the site, and either key can be
cancelled without the other. The live key's expiry date must fall after the launch
month. Alternative: one shared key.

**W7. Search results instead of an error.** If there is no key, the model is down, or the
100 daily answers are used up, the site shows the best three pages with an excerpt. That
costs nothing. The hourly limit per visitor still refuses questions. "I don't know" shows
the closest pages too. Alternative: an error message, which helps nobody.

**W8. Use is counted without identifying anyone.** `/stats` gives questions, outcomes and
askers per day. Askers are counted with a hash whose random key never leaves memory and
changes daily. An hourly job saves the counts to the `usage` branch, because a restart
clears them. Counts between the last save and a restart are lost, so totals are too low,
never too high. Someone who asks on two days counts twice, so they are "askers per day",
not unique people. The owner's checks use `/?test` and are not counted. Alternative: an
analytics service, which would see visitors' addresses.

**W9. Browser tests run with axe on a phone and a desktop size.** They found that dark mode
relied on the browser's own background, so it now sets one. Axe finds only part of all
accessibility problems. Nobody has tested the page with a screen reader.

**W10. Launch moved up to 2026-12-13.** The owner moved it from January 11, 2027 because
Emory's registration is happening now, when students ask these questions. Nothing about the
app changed for it: the same frozen code and results. `citefirst-prod` expires 90 days after
it was made, which covers the first months.

**W11. A designed page, in a color that is not Emory's (2026-12-13).** A hero with the
three steps (search, quote, "I don't know"), a card for the answer with quotes set apart,
and a separate look for "I don't know" and for search results only. The accent is teal,
unlike Emory's blue and gold, and there is no Emory logo, so the site does not look official.
The full disclaimer stays in the footer, and a short one is at the top. Only the page
changed (`static/`), not the code that answers. System fonts only: the security policy
allows no outside fonts, and none are needed. `scripts/demo.py` rebuilds the README GIF.

**W12. File addresses carry a hash of the file (2026-12-13).** After the redesign, browsers
that had visited before used their cached old `style.css` with the new page, which looked
broken. The page now asks for `style.css?v=<hash>` and `app.js?v=<hash>`, worked out at
startup. Pages are sent with `Cache-Control: no-cache`, and a file asked for with its
current hash may be kept for a year. A test checks that the hashes match the files.

**W13. Two display fixes (2026-12-13).** Only the page and `web.py` changed. The answers,
search ranking and evaluation are unchanged, so the published results still hold.
- A sentence that only repeats its quote, ignoring spacing and punctuation, is shown once:
  as the quote, with its source.
- After "I don't know", a page goes under "Closest pages" only if its best passage scores at
  least 6.5. If none does, the list is left out. The threshold was chosen on the 30 dev
  questions only. Each question's own page was among the closest pages 27 times, scoring
  6.51 to 26.0, and 6.5 is the highest half step that keeps all 27. The other 61 pages
  shown score 5.2 to 20.7, so the threshold drops only 5 of them: BM25 scores barely
  separate pages on a related topic. Its real use is for questions the pages don't cover.
  Made-up questions about parking, Wi-Fi and dining score 6.5 or less, and lose their
  list. Maximizing on-topic kept minus off-topic kept would give 9.0, but would hide 5 of
  the 27 on-topic pages. Search-only results, shown when no AI answers are left, are not
  filtered. `tests/test_closest.py` checks the rule.

**W14. The page is built around the first five seconds (2026-12-23, the owner's request).** This
replaces parts of W7, W11 and W13.
- The question box is at the top of the first screen, with one short AI notice under the button.
  The three "how it works" steps are below the tool.
- After a question the intro shrinks and the page scrolls to the answer. The first sentence is a
  heading. Source links are always visible, and the quotes open under "Show the official text".
- A quote used by two sentences is shown once, and a quote that the answer repeats word for word
  is not shown again.
- When it can't answer: one line, the closest page, and who to ask. Offices are a fixed list, and
  a test checks that each one is named on a saved page.
- Six starting points replace the examples. Follow-up questions are a fixed list by page, not
  written by the model, because it might suggest something the pages don't answer.
- "Copy answer with source" copies the answer, the links and the notice that it is unofficial
  and written by AI.
