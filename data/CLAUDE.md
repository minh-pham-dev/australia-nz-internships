# data/

Rules for the YAML files in this folder. The field list is in the comment block at the top of each file. Read it before editing.

- `listings.yml` = checked programs only. Every entry here becomes a row in the README.
- `pending.yml` = companies not checked yet. They show in the README's "Coming soon" section, controlled by `coming_soon: waiting | adding | hidden`.
- Every `pending.yml` entry marked `waiting` or `adding` needs a `link` (the page where its new ad will appear) and a `check_hint` (how to read that page). The generator checks this and makes the company name in "Coming soon" a clickable link.
- A new company goes into `pending.yml` first. Move it to `listings.yml` (using that file's format) only after its source has been checked.
- `eligibility` is copied word for word from the source. Never reword it. It's the proof. The one exception is
  `international: unknown`: the ad has no wording to copy, so `eligibility` is a note in brackets saying so.
- In `pending.yml`, `needs_human_check` says why a company isn't in `listings.yml` yet. Each recheck or decision
  is a new line at the end of `check_log` ("2026-12-04 rechecked: ..."). Never edit or delete old lines: they're the history.
- Don't reorder existing entries. It makes the diff hard to review.

## When a program's new ad comes out

1. Set `status: open`, `apply_link` (the live ad), `posted`, and `closes` if the ad shows one.
2. Read the new ad's eligibility wording. If it's there, the new ad becomes the proof: copy the wording into `eligibility` word for word, and update `summary`, `international`, `other_requirements`, `source`, `source_note` and `last_round` (e.g. `"2027/28"`). If the new ad says nothing about work rights, keep the old quote and its `last_round`, and say so in `notes`.
3. Set `last_checked` to today.

## New round (once a year)

When most programs' next round starts (e.g. 2028/29), change `CURRENT_ROUND` in `scripts/generate_readme.py`, then the year in the README title and intro, the `-- 2027/28 round --` labels at the top of `listings.yml` and the `coming_soon` description in `pending.yml`, the round named in `.claude/skills/internship-check/SKILL.md`, the `Applications (2027/28)` row in the README's
legend table, and the `status` description in `mcp-server/server.py` (`search_listings`).
