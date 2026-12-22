---
description: Review uncommitted changes to listings before committing
allowed-tools: Read, Grep, Bash(git diff*), Bash(git status*), Bash(python3 scripts/generate_readme.py --check)
---

Review my uncommitted changes in `data/` against the review checklist
in `.claude/CLAUDE.md`.

1. Run `git diff` on `data/` to see what changed.
2. For each added or changed entry in `data/listings.yml`, check:
   - the `eligibility` quote and `source`: you can't open web pages here, so write
     "Source not opened: check by hand" for this item. Never mark it as passed.
   - `summary` is 120 characters or fewer and adds nothing the quote doesn't say
   - every condition in the `eligibility` quote that could stop a student applying is in `summary` or `other_requirements`
   - `international` matches the quote, using the definitions at the top of `data/listings.yml`
   - `last_checked` is today's date
3. For each added or changed entry in `data/pending.yml`, check:
   - `coming_soon` is one of the values in the comments at the top of the file
   - a changed `coming_soon` or `link` is explained in `notes`, `needs_human_check` or a new `check_log` line
   - `check_log` only gained lines at the end: no old line was edited or deleted
4. Check the diff has no API keys, passwords or personal details, and that
   `README.md` isn't among the changed files (the GitHub Action rebuilds it).
5. Run `python3 scripts/generate_readme.py --check`.
6. Report one line per entry: PASS, or FAIL with the field and the reason,
   plus "Source not opened: check by hand" for every listings entry.
   End with an overall verdict.

Run each command on its own (don't chain commands with `&&` or `;`),
so they match the allowed tools. Don't edit any files. Only report.
