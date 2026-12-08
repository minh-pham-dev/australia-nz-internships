---
name: internship-check
description: Recheck every current listing and every "Coming soon" company in the AU/NZ internships list against its source page, then show the proposed updates for approval before changing anything. Run with /internship-check, /internship-check <company> for one company, or /internship-check hidden for the hidden companies.
disable-model-invocation: true
argument-hint: "[company | hidden]"
allowed-tools: Read, Edit, Agent, WebFetch, AskUserQuestion, mcp__Claude_Browser, Bash(python3 scripts/generate_readme.py*), Bash(git checkout -- README.md), Bash(git diff*), Bash(git status*)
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

Hidden companies were hidden because no AU/NZ summer internship program was found. Their `needs_human_check` says why.
For these, the question is only: **does the company now run an AU/NZ internship program?** If yes, propose
changing `coming_soon` to `adding` (program found, not checked in full yet) or `waiting` (program exists but
no 2027/28 ad yet), with the proof link. Don't move a hidden company straight into `listings.yml`.

Read the field comments at the top of both files first, plus `data/CLAUDE.md`.

## Steps

### 1. Build the checklist

List each company with the links to open:
- Current: `careers_page`, `source`, `apply_link` and `interest_link` if set.
- Coming soon and Hidden: `link` and `check_hint`. `link` is the page where the new ad will appear, and
  `check_hint` says how to read it. Waiting and adding entries must have both (the data check enforces it).
  - A hidden entry with no `link` (SEEK and Woolworths Group block bots): list it under "No link, not checked" and
    don't search for it.
  - **Fallback search, one company at a time:** only if a saved `link` is broken (404) or has moved, run one web
    search for that company's own students or internships page. If you find a replacement, add a "New `link`" row
    to the proposed updates in step 4 (company, old → new URL, proof it is the right page). If you find nothing,
    put the company under "Couldn't check". Never search for companies whose link works.

Then split the list in two:
- **Browser list:** companies in the table in step 2b, plus any whose notes say the site blocks automated checks
  or needs JavaScript. You check these yourself in the built-in browser (step 2b).
- **Subagent list:** everyone else.

Tell me in one line how many of each group (Current / Coming soon / Hidden) you will check, and how many are on the browser list.

### 2. Check the pages (subagents, read-only)

Split the checklist into batches of about 8 companies and start one subagent per batch, all at once
(general-purpose, model sonnet: it's reading web pages, so it keeps the main chat clean and runs in parallel).
Tell me in one line which kind and why, as my CLAUDE.md asks.

Give each subagent its companies, the links, the current values, and these instructions:

> Open each link (Coming soon and Hidden entries also have a `check_hint`: follow it to read the page). Do not edit any files. For each company report:
> - **Page:** loads / moved (new URL) / broken
> - **2027/28 round:** not open / open (live ad URL, date posted, closing date if shown) / closed
> - **Expected opening:** any new date or wording the page gives
> - **Register interest:** a form linked from the company's own program page (URL), or none
> - **Eligibility (current listings only):** is the `eligibility` quote still on the `source` page word for word? (If it's a note in brackets, is there still no work-rights wording?) If it changed, copy the new wording exactly.
> - **Proof:** the exact sentence and URL for every change you report.
> Only report what the page actually says. If you can't tell, say "unclear" and why. Never guess.

### 2b. Check the browser list yourself (built-in browser)

While the subagents run, open the browser list in the built-in browser (`mcp__Claude_Browser__*`). These sites block
WebFetch or only show their jobs after JavaScript runs, so subagents come back with "blocked" or an empty page.
Report the same fields as the subagents.

For Coming soon and Hidden companies, open the `link` saved in `pending.yml` (it is kept up to date there, so it isn't
repeated here). The table only adds tips, plus extra pages for current listings.

| Company | Open this | Tip |
|---|---|---|
| Optiver | https://www.optiver.com/join-us/jobs/?location=sydney | Click "Load 6 more" until it's gone, then scan titles |
| Google | the `link` in `pending.yml` | "No results" means no AU intern ad |
| BNZ | the `link` in `pending.yml` | Also try `query=summer`, and add `&location=New%20Zealand` if the list mixes in Australian jobs |
| REA Group | the `link` in `pending.yml` | Short list of all open roles |
| RSM | the `link` in `pending.yml` | Workday (see below) |
| BDO | https://bdoau.wd105.myworkdayjobs.com/en-GB/BDOEarlyCareers | Workday (see below) |
| Jacobs | the `link` in `pending.yml` | Paged (`?jobRecordsPerPage=10&jobOffset=10`…); look for Australia / New Zealand |
| Citadel Securities | the `link` in `pending.yml` | The job-list URL filters are ignored; read the Internships page |
| Aurecon | `careers_page` | Page body is built by JavaScript |
| PwC New Zealand | `source`, then https://www.pwc.co.nz/careers/studentcareers/job-search/results.html?wdcountry=NZL&wdjobsite=Global_Campus_Careers | WebFetch gets 403 |
| BHP, McKinsey | `careers_page` / `source` | WebFetch gets 403 or times out |
| Spark NZ | the `link` in `pending.yml` | WebFetch cuts the page off; page 2 is `?jobOffset=15` |
| Amazon, Culture Amp, Block (Afterpay), Trade Me, Akuna Capital, SafetyCulture, Fletcher Building | the `link` in `pending.yml` | Job boards built with JavaScript: WebFetch sees no listings, so read them in the browser and follow the `check_hint` |
| Bain, SEEK, Woolworths Group | (skip) | Block the browser too (bot check or "Access Denied"). Never try to get past the check: put them under "Couldn't check" |

- **Workday boards:** from the board page, run a read-only `fetch` POST to `/wday/cxs/<tenant>/<site>/jobs` with
  `{"appliedFacets":{},"limit":20,"offset":0,"searchText":""}`, page through with `offset`, and filter the titles
  yourself. Workday's own search for "intern" also matches "internal" and "international".
- Read pages with `get_page_text` or a read-only script. Decline non-essential cookies. Don't sign in, fill in forms or
  register interest.
- If the browser asks for a reason before opening a site, or refuses it, ask me or list it under "Couldn't check".
- If a subagent reports a page as blocked, empty or timed out and it isn't in this table, try it in the browser too
  before calling it "couldn't check". If it works, suggest adding it to this table.
- If the built-in browser isn't available (e.g. running in a terminal), list the browser list under
  "Couldn't check (needs the browser)".

### 3. Confirm the changes yourself

For every change a subagent reports, open that URL yourself and confirm the proof sentence is there. Use the
built-in browser when WebFetch can't read the page, and check quotes against the page's exact text: WebFetch
summarises, so its quotes can be shortened or reworded.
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
- `eligibility` is copied word for word. Never reword it. Only for `international: unknown` is it a note in brackets.
- `summary` and `other_requirements`: plain, short sentences of 120 characters or fewer that add nothing the quote doesn't say.
- A round that opens: `status: open` + `apply_link` + `posted`, and `closes` if the ad shows one. Then follow
  "When a program's new ad comes out" in `data/CLAUDE.md` (the new ad's eligibility wording becomes the proof).
- `last_checked` moves only for rows whose source was actually reopened today and confirmed.
- Each Coming soon or Hidden company you rechecked gets one new `check_log` line (format at the top of
  `pending.yml`), even when nothing changed. Don't edit or delete old lines, and don't add rechecks to
  `needs_human_check`: that field only says why the company isn't in `listings.yml` yet.
- Don't reorder entries.
- Moving a Coming soon company into `listings.yml`: do **one company at a time**, fill every field from its source,
  and show me the new entry before doing the next.

Then run `python3 scripts/generate_readme.py --check` and fix anything it reports until it passes.
Don't commit a rebuilt `README.md`: the GitHub Action rebuilds it after the change reaches `main`. To preview the
tables, run `python3 scripts/generate_readme.py`, then undo it with `git checkout -- README.md`.

### 6. Finish

Show `git diff --stat` and a short summary of what changed. **Don't commit or push.** Ask whether to commit.
