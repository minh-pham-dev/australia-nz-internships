# Contributing

Thanks for helping other students! Accuracy is the whole point of this list, so every program needs a source anyone can open.

## Option 1: Open an issue (easiest)

Use the **"New role"** issue template and paste the link to the ad. A maintainer will check it and add it.

## Option 2: Edit the data yourself

The fields are explained at the top of each data file, and the data rules are in [`data/CLAUDE.md`](data/CLAUDE.md).

**A new company**

1. If you haven't checked its eligibility wording yet, add it to [`data/pending.yml`](data/pending.yml). It then shows in the README's "Coming soon" list.
2. Once you've checked the source, add a full entry to [`data/listings.yml`](data/listings.yml) (and remove it from `pending.yml`):
   - Copy the eligibility sentence **word for word** into `eligibility`, then write a plain-English `summary` of it.
     If the ad says nothing about citizenship, residency or work rights, use `international: unknown` and write a
     note in brackets instead, e.g. `"(No work-rights wording in the ad.)"`.
     The summary is what readers see, so it must say the same thing as the quote and nothing more, in **120 characters or fewer**.
   - Choose `international` using the definitions at the top of `listings.yml`.
   - Put the link where that sentence can be read **right now** into `source`, and say what it is in `source_note`.
     If the company took the ad down, an exact copy on a job board is fine. Say so in `source_note`.
   - Set `last_checked` to today's date.

**A program's new ad comes out**

Set `status: open`, `apply_link` and `posted` (the date the ad went up), then update the eligibility fields from the new ad. The steps are under "When a program's new ad comes out" in [`data/CLAUDE.md`](data/CLAUDE.md).

**Then**

1. Optional: check your change locally before opening a pull request:

   ```bash
   pip install pyyaml
   python3 scripts/generate_readme.py --check
   ```

2. Open a pull request with only your data change. Don't include `README.md`: a GitHub Action checks your data automatically and rebuilds the README after it's merged.

You don't need quotes around `yes` or `no`: the generator reads `international: no` as the word "no". Do put dates in quotes, e.g. `last_checked: "2026-12-08"`.

## Changing the code

- Run the tests with `python3 -m unittest discover tests` (Python's built-in test runner, nothing to install beyond `pyyaml`).
- The optional MCP server lets Claude Code answer questions about the list. Setup is in [`mcp-server/README.md`](mcp-server/README.md). To include its tests, run them with `.venv/bin/python` instead.

## Rules

- **Quote, don't guess.** If the ad doesn't mention work rights, use `unknown`.
- **Before you submit, open your `source` link and find the quote on that page.**
- Australia and New Zealand internship and vacation programs only.
- Don't add personal details of recruiters or staff.
