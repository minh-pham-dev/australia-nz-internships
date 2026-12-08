---
paths:
  - "README.md"
---

# README.md

- The listing tables between `<!-- LISTINGS:START -->` and `<!-- LISTINGS:END -->` are generated. Never edit them by hand.
- Also generated: the markers `UPDATED` and `COMING`. Only the text outside every marker pair is safe to edit by hand.
- To change a listing, edit `data/listings.yml` or `data/pending.yml`, then run `python3 scripts/generate_readme.py --check` and make sure it passes.
- Don't commit a rebuilt README. The GitHub Action rebuilds and commits it after the change reaches `main`. Committing it yourself causes merge conflicts between pull requests.
- To preview the tables locally, run `python3 scripts/generate_readme.py`, look, then undo it with `git checkout -- README.md`.
- Hand edits to text outside the markers are committed as normal.
