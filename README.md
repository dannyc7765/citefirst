# CiteFirst

**Status: in progress.** A test version is at https://citefirst.onrender.com/. It
uses made-up policies and a fake model that repeats the top search result, right
or wrong. After 15 idle minutes it takes about a minute to wake.

The goal is a small web app that answers questions from a fixed set of public
policy pages. Each answer will show the passages it used. When the pages don't
contain the answer, the app should say "I don't know" instead of guessing. An
evaluation of about 100 test questions will measure how often that works.

> Unofficial student project, not affiliated with or endorsed by any
> university. Answers may be wrong or outdated. Check the linked source and
> your advisor before deciding anything. Don't enter personal information.

## What exists now

- A strict document loader
- Passages split along each page's headings, and BM25 keyword search over them
- Six **made-up** documents about a fictional university, in `corpus/placeholder/`
- Answering code with checked quotes and "I don't know"
- A web page that labels sentences without a source, with limits of 10 questions
  an hour per visitor and 100 a day in total
- An [evaluation runner](eval/README.md) with hand-check files. No results yet
- Tests, and CI that runs ruff, mypy, pytest and a secret scan

The live site does not use the real model yet. It has only answered 30 practice
questions, most of them about made-up pages. The real questions and the results are not done yet.

## Run the checks

Needs Python 3.12 or newer. No API key is needed.

```
python -m venv .venv
.venv/Scripts/activate        # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
ruff format --check src tests
mypy
pytest -q
```

## Try it

No API key is needed. The fake model only repeats the top search result.

```
python -m policy_qa.web        # then open http://127.0.0.1:8000
python -m policy_qa.fake_model "When is the honors thesis due?"
python -m policy_qa.search "When is the honors thesis due?"
```

## Authorship

AI tools (Claude Code) wrote the code and documents so far. The owner made the
project decisions. See [AI-LOG.md](AI-LOG.md) and [DECISIONS.md](DECISIONS.md).

## License

Code and placeholder documents: [MIT](LICENSE). Any real source pages added
later keep their own terms and are not covered by it.
