---
name: internship-check
description: Recheck every current listing and every "Coming soon" company in the AU/NZ internships list against its source page, then show the proposed updates for approval before changing anything. Run with /internship-check, /internship-check <company> for one company, or /internship-check hidden for the hidden companies.
disable-model-invocation: true
argument-hint: "[company | hidden]"
allowed-tools: Read, Edit, Agent, WebFetch, AskUserQuestion, Bash(python3 scripts/generate_readme.py*), Bash(git diff*), Bash(git status*)
---

# Internship check

Recheck the list against the companies' own pages. **Change nothing until I approve.**

Arguments: $ARGUMENTS

| Argument | What gets checked |
|---|---|
| (empty) | Current + Coming soon |
| `hidden` | Hidden only |
| a company name | Only that company, whichever group it's in |

## What to check

| Group | File | Which entries |
|---|---|---|
| Current | `data/listings.yml` | every entry |
| Coming soon | `data/pending.yml` | `coming_soon: waiting` or `adding` |
| Hidden | `data/pending.yml` | `coming_soon: hidden` (only with the `hidden` argument or its company name) |

Hidden companies were hidden because no AU/NZ summer internship program was found. Their `notes` say why.
For these, the question is only: **does the company now run an AU/NZ internship program?** If yes, propose
changing `coming_soon` to `adding` (program found, not checked in full yet) or `waiting` (program exists but
no 2027/28 ad yet), with the proof link. Don't move a hidden company straight into `listings.yml`.

Read the field comments at the top of both files first, plus `data/CLAUDE.md`.

## Steps

### 1. Build the checklist

List each company with the links to open:
- Current: `careers_page`, `source`, `apply_link` and `interest_link` if set.
- Coming soon and Hidden: `link`. For a hidden company whose `link` is broken, also search the company's own
  careers site for a students or internships page.

Tell me in one line how many of each you will check.

### 2. Check the pages (subagents, read-only)

Split the checklist into batches of about 8 companies and start one subagent per batch, all at once
(general-purpose, model sonnet: it's reading web pages, so it keeps the main chat clean and runs in parallel).
Tell me in one line which kind and why, as my CLAUDE.md asks.

Give each subagent its companies, the links, the current values, and these instructions:

> Open each link. Do not edit any files. For each company report:
> - **Page:** loads / moved (new URL) / broken
> - **2027/28 round:** not open / open (live ad URL, date posted, closing date if shown) / closed
> - **Expected opening:** any new date or wording the page gives
> - **Register interest:** a form linked from the company's own program page (URL), or none
> - **Eligibility (current listings only):** is the `eligibility` quote still on the `source` page word for word? If it changed, copy the new wording exactly.
> - **Proof:** the exact sentence and URL for every change you report.
> Only report what the page actually says. If you can't tell, say "unclear" and why. Never guess.

### 3. Confirm the changes yourself

For every change a subagent reports, open that URL yourself and confirm the proof sentence is there.
Drop anything you can't confirm and put it under "Couldn't confirm" instead.

### 4. Show the results

Report in this order, using short tables:

1. **Proposed updates.** One row per change: company, field, old → new, proof link.
2. **New ads for Coming soon companies.** These would move from `pending.yml` to `listings.yml`.
   For a `hidden` run: **Hidden companies that now have a program**, with the proposed `coming_soon` value.
3. **Couldn't check or confirm.** Company + reason (broken link, page blocked, unclear wording).
4. **No change.** Just the count and the company names on one line.

Then ask for approval with AskUserQuestion: up to 4 questions per call, one per company with changes,
options **Approve** / **Skip**. Use more calls if needed. Add one last question:
"Set `last_checked` to today for the N rows whose source was reopened and still matches?"

### 5. Apply only what I approved

Follow the repo rules (`.claude/CLAUDE.md`, `data/CLAUDE.md`, `.claude/rules/`):
- `eligibility` is copied word for word. Never reword it.
- `summary` and `other_requirements`: plain, short sentences under 120 characters that add nothing the quote doesn't say.
- A round that opens: `status: open` + `apply_link` + `posted`, and `closes` if the ad shows one.
- `last_checked` moves only for rows whose source was actually reopened today and confirmed.
- Don't reorder entries.
- Moving a Coming soon company into `listings.yml`: do **one company at a time**, fill every field from its source,
  and show me the new entry before doing the next.

Then run `python3 scripts/generate_readme.py --check` and fix anything it reports until it passes.
Then run `python3 scripts/generate_readme.py` to rebuild the README.

### 6. Finish

Show `git diff --stat` and a short summary of what changed. **Don't commit or push.** Ask whether to commit.
