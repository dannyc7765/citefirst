# Decisions log

Each entry: what was chosen, why, and the main alternative. Routine choices are
made by the AI agent (Claude Opus 5.5 in Claude Code). The owner's decisions
are in AI-LOG.md.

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

**C4. `corpus/real/` is ignored by git.** Why: real pages must not be published
by accident before there is written permission for a public snapshot.
Alternative: rely on remembering.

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

## Engineering

**E1. Neutral package name, `policy_qa`.** Why: the public name was undecided
on Day 1, and it can change without renaming code. The public name is now
CiteFirst. Alternative: rename the package to match.

**E2. No runtime dependencies yet.** They are added on the day they are used.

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
