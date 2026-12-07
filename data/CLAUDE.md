# data/

Rules for the YAML files in this folder. The field list is in the comment block at the top of each file. Read it before editing.

- `listings.yml` = checked programs only. Every entry here becomes a row in the README.
- `pending.yml` = companies not checked yet. They show in the README's "Coming soon" section, controlled by `coming_soon: waiting | adding | hidden`.
- Every `pending.yml` entry marked `waiting` or `adding` needs a `link` (the page where its new ad will appear) and a `check_hint` (how to read that page). The generator checks this and makes the company name in "Coming soon" a clickable link.
- A new company goes into `pending.yml` first. Move it to `listings.yml` (using that file's format) only after its source has been checked.
- `eligibility` is copied word for word from the source. Never reword it. It's the proof.
- Don't reorder existing entries. It makes the diff hard to review.
