---
paths:
  - "data/**/*.yml"
---

# Checks after editing data

- After any change to a file in `data/`, run `python3 scripts/generate_readme.py --check`.
- If it prints errors, fix the YAML and run it again until it prints "OK: N listings and M pending entries are valid."
- Don't report the task as done until the check passes.
- Don't rebuild and commit `README.md`. The GitHub Action does that after the change reaches `main`.
