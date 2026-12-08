---
paths:
  - ".github/workflows/**/*.yml"
---

# GitHub Actions workflows

- Keep `permissions` as small as the job needs: `contents: read` at the top, and `contents: write` only on
  the `update` job, which pushes the README.
- Pin each action to a version, e.g. `actions/checkout@v4`. Never use `@main` or `@latest`.
- Run the tests (`python -m unittest discover tests`) and `python scripts/generate_readme.py --check`
  before any step that writes a file.
- Keep the `concurrency` group so two runs never push to main at the same time.
- Run `git pull --rebase origin main` right before `git push`, so a push from someone else doesn't fail the run.
- Only push commits on main. Pull requests must never push (`if: github.event_name != 'pull_request'`).
- Never put secrets or tokens in the file. If one is ever needed, use GitHub Secrets.
- Keep a short comment above each trigger saying why it exists.
