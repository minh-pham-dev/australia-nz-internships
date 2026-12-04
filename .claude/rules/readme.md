---
paths:
  - "README.md"
---

# README.md

- The listing tables between `<!-- LISTINGS:START -->` and `<!-- LISTINGS:END -->` are generated. Never edit them by hand.
- To change a listing, edit `data/listings.yml`, then run `python3 scripts/generate_readme.py`.
- Also generated: the markers `UPDATED` and `COMING`. Only the text outside every marker pair is safe to edit by hand.
- After any change, run `python3 scripts/generate_readme.py --check` and make sure it passes.
