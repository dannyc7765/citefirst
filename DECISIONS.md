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

**C5. studentaid.gov check (2026-12-11): not cleared.** Automated requests from
this machine timed out or were reset, including robots.txt, so its current
rules and terms are unread. An archived 2019 notice says the site's
information is in the public domain unless stated otherwise. We did not disguise
the client to get through. Next: the owner reads robots.txt and the terms in a
browser.

## Engineering

**E1. Neutral package name, `policy_qa`.** Why: the public name is undecided,
and choosing it should not mean renaming code. Alternative: wait for the name.

**E2. No runtime dependencies yet.** They are added on the day they are used.

**E3. CI needs no API key.** Why: no spend and no secret to leak from CI.
Alternative: live API tests, which cost money and can fail at random.

**E4. CI scans the full git history with gitleaks.** Same version as
`transactional-api-engine`. Alternative: rely on `.gitignore` alone.
