---
paths:
  - ".github/workflows/**/*.yml"
---

# GitHub Actions workflows

- Keep `permissions` as small as the job needs (today: `contents: write`, only to push the README).
- Pin each action to a version, e.g. `actions/checkout@v4`. Never use `@main` or `@latest`.
- Run `python scripts/generate_readme.py --check` before any step that writes a file.
- Only push commits on main. Pull requests must never push (`if: github.event_name != 'pull_request'`).
- Never put secrets or tokens in the file. If one is ever needed, use GitHub Secrets.
- Keep a short comment above each trigger saying why it exists.
