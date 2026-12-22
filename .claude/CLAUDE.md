# Australia & NZ Internships

A list of internship programs in Australia and New Zealand, across many industries, for domestic and international students. The README tables are generated from `data/listings.yml` and `data/pending.yml` by `scripts/generate_readme.py`. The GitHub Action rebuilds and commits `README.md`; locally, only run `--check` and never commit a rebuilt README (see `.claude/rules/readme.md`).

## MCP server

`mcp-server/` holds an MCP server over `data/listings.yml` (see its README). It has its own `requirements.txt` with `mcp`; the yaml-only rule is for `scripts/`.
`server.py` imports `scripts/generate_readme.py` for loading, checking and the allowed values. Change a rule there, not in the server, so the README and the server never disagree.

## Tests

`tests/` uses the built-in `unittest`. Run `python3 -m unittest discover tests` after every change to `scripts/` or `mcp-server/` (use `.venv/bin/python` to include the MCP server tests). If you change the README layout on purpose, update the snapshot with `UPDATE_SNAPSHOT=1` (see `tests/test_snapshot.py`).

## Naming

In `.claude/rules/naming.md` (loads automatically, from any folder).

## Error handling

- Validate every listing before writing anything. Collect all errors in a list; don't stop at the first one.
- Each error message names the listing, the field, and what was expected (e.g. `Atlassian: 'status' is 'opened', expected one of [...]`).
- If there are any errors, print them all and exit with code 1. Never write a half-updated README.
- Don't silently fix or skip bad data; report it so a person corrects the YAML.

## Review checklist

Before committing a change to a listing:

- [ ] The `source` link opens and shows the `eligibility` quote word for word (for `unknown`: the page still has no work-rights wording, as the bracketed note says).
- [ ] `summary` matches the quote, adds nothing the ad doesn't say, and is 120 characters or fewer.
- [ ] `summary` and `other_requirements` leave out no condition on the page that could stop a student applying (visa, work rights, residency, where they live or study, stricter teams or offices).
- [ ] `international` (yes / no / conditional / unknown) matches what the quote says, using the definitions at the top of `data/listings.yml`.
- [ ] `last_checked` is today's date.
- [ ] `python3 scripts/generate_readme.py --check` passes.
- [ ] `README.md` isn't in the commit (the GitHub Action rebuilds it).
- [ ] No API keys, passwords or personal details in the commit.
