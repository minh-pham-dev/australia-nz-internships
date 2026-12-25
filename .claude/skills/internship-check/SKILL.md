---
name: internship-check
description: Recheck every current listing and every "Coming soon" company in the AU/NZ internships list against its source page, then show the proposed updates for approval before changing anything. Run with /internship-check, /internship-check <company> for one company, or /internship-check hidden for the hidden companies.
disable-model-invocation: true
argument-hint: "[company | hidden]"
allowed-tools: Read, Edit, Agent, WebFetch, AskUserQuestion, mcp__Claude_Browser, Bash(python3 scripts/generate_readme.py*), Bash(python3 .claude/skills/internship-check/scripts/check_pages.py*), Bash(git checkout -- README.md), Bash(git diff*), Bash(git status*)
---

# Internship check

Recheck the list against the companies' own pages. **Change nothing until I approve**
(except the "rechecked" log lines, see step 4).

Arguments: $ARGUMENTS

| Argument | What gets checked |
|---|---|
| (empty) | Current + Coming soon |
| `hidden` | Hidden only |
| a company name | Only that company, whichever group it's in |

## What to check

| Group | File | Which entries | The question |
|---|---|---|---|
| Current | `data/listings.yml` | every entry | Has the round opened or closed? Is the `eligibility` quote still on the `source` page? Does what readers see leave out a condition? |
| Coming soon | `data/pending.yml` | `coming_soon: waiting` or `adding` | Is the 2027/28 ad out yet? |
| Hidden | `data/pending.yml` | `coming_soon: hidden` (only with the `hidden` argument or its company name) | Does the company now run an AU/NZ internship program at all? |

Read the field comments at the top of both files first, plus `data/CLAUDE.md`.

For every `pending.yml` company, `needs_human_check` says why it isn't in `listings.yml`, and the **last line of
`check_log`** says what the previous check found. That's the starting point: report what is new since then.

Hidden companies: if one now runs an AU/NZ program, propose changing `coming_soon` to `adding` (program found, not
checked in full yet) or `waiting` (program exists but no 2027/28 ad yet), with the proof link. Never move a hidden
company straight into `listings.yml`.

## Steps

### 1. Build the checklist

List each company with what to open and what it last showed:
- Current: `careers_page`, `source`, `apply_link` and `interest_link` if set, plus `status`, `expected_open`, `last_checked`,
  `eligibility`, `summary`, `other_requirements`, `locations` and `last_opened`.
- Coming soon and Hidden: `link`, `check_hint` (how to read that page), `needs_human_check`, and the last `check_log` line.
  Waiting and adding entries always have a `link` and `check_hint` (the data check enforces it).
  - A hidden entry with no `link` (SEEK and Woolworths Group block bots): list it under "No link, not checked" and
    don't search for it.
  - **Fallback search, one company at a time:** only if a saved `link` is broken (404) or has moved, run one web
    search for that company's own students or internships page. If you find a replacement, add a "New `link`" row
    to the proposed updates in step 4 (company, old → new URL, proof it is the right page). If you find nothing,
    put the company under "Couldn't check". Never search for companies whose link works.

Then split the list in three:
- **Feed list:** Culture Amp, Block (Afterpay), Akuna Capital, SafetyCulture, Rocket Lab and Partly. A script reads
  their public job feeds (step 2a).
- **Browser list:** companies in the table in step 2b, plus any whose notes say the site blocks automated checks
  or needs JavaScript. You check these yourself in the built-in browser (step 2b).
- **Subagent list:** everyone else.

Tell me in one line how many of each group (Current / Coming soon / Hidden) you will check, and how many are on each list.

If REA Group is being checked, ask me now whether you may open rea-group.com: the browser needs my OK each time.
Carry on with the other companies while you wait, and list it under "Couldn't check" if I say no.

### 2. Check the pages (subagents, read-only)

Split the subagent list into batches of about 8 companies and start one subagent per batch, all at once
(general-purpose, model sonnet: it's reading web pages, so it keeps the main chat clean and runs in parallel).
Tell me in one line which kind and why, as my CLAUDE.md asks.

Give each subagent today's date, its companies, the links, what each one last showed (step 1), and these instructions:

> Open each link (Coming soon and Hidden entries also have a `check_hint`: follow it to read the page). Do not edit any files.
> WebFetch summarises, so fetch the page with `curl` when you need its exact words. If a site refuses, report it as blocked; never try to get past a block. For each company report:
> - **Page:** loads / moved (new URL) / broken
> - **Current and Coming soon only. 2027/28 round:** not open / open (live ad URL, date posted, closing date if shown) / closed. Write dates as YYYY-MM-DD.
> - **Current and Coming soon only. Expected opening:** any new date or wording the page gives
> - **Current and Coming soon only. Register interest:** a form linked from the company's own program page (URL), or none
> - **Current only. Eligibility:** is the `eligibility` quote still on the `source` page word for word? (If it's a note in brackets, is there still no work-rights wording?) If it changed, copy the new wording exactly.
> - **Current only. Missing conditions:** read the whole `source` page, including any FAQ or international students section on it or linked from it. Does it state a condition that `summary` and `other_requirements` leave out? Look for: visa types, work rights and when you need them, a path to permanent residency, no sponsorship, living or studying in the country, and teams or offices with stricter rules. Copy each missing sentence exactly, and say if it might be only about graduate jobs. If nothing is missing, say "nothing missing".
> - **Current only. Other details:** do `locations` and `last_opened` still match the page? Report only what the page contradicts.
> - **Hidden only. Program:** does the company now run an AU/NZ summer or vacation internship program? yes (URL and the sentence that says so) / no / unclear
> - **New since last check:** what is different from what it last showed, or "nothing new"
> - **Proof:** the exact sentence and URL for every change you report.
> Only report what the page actually says. If you can't tell, say "unclear" and why. Never guess.

### 2a. Run the script (feeds and quotes)

While the subagents run, run both commands at the same time. They only read, and finish in under a minute:

- `python3 .claude/skills/internship-check/scripts/check_pages.py feeds` lists intern and student jobs for the feed list.
  Open any AU/NZ result and read the whole ad. A company marked "COULDN'T READ" goes to the browser list.
- `python3 .claude/skills/internship-check/scripts/check_pages.py quotes` compares every `eligibility` quote in
  `listings.yml` with its `source` page. Skip it on a `hidden` run; for one company, add its name in quotes.
  - **MATCH:** the quote is still there word for word.
  - **BROWSER:** the script couldn't open the page or didn't find the quote. That doesn't mean it changed: open the
    `source` in the browser and compare it there.
  - **NO QUOTE:** the entry is `international: unknown`, so check there is still no work-rights wording.

A match only proves the old quote is still there. Subagents still look for missing conditions and new dates.

### 2b. Check the browser list yourself (built-in browser)

While the subagents run, open the browser list in the built-in browser (`mcp__Claude_Browser__*`). These sites block
WebFetch or only show their jobs after JavaScript runs, so subagents come back with "blocked" or an empty page.
Report the same fields as the subagents.

For Coming soon and Hidden companies, open the `link` saved in `pending.yml` (it is kept up to date there, so it isn't
repeated here). The table only adds tips, plus extra pages for current listings.

| Company | Open this | Tip |
|---|---|---|
| Optiver | https://www.optiver.com/join-us/jobs/?location=sydney | Try once: it closed the connection on 25 Dec 2026. If it loads, click "Load 6 more" until it's gone, then scan titles. If not, check the quote at `source` and leave `last_checked` alone |
| Google | the `link` in `pending.yml` | "No results" means no AU intern ad |
| BNZ | the `link` in `pending.yml` | Also try `query=summer`, and add `&location=New%20Zealand` if the list mixes in Australian jobs |
| REA Group | the `link` in `pending.yml` | Only after I say yes (step 1). Short list of all open roles |
| RSM | the `link` in `pending.yml` | Workday (see below) |
| BDO | https://bdoau.wd105.myworkdayjobs.com/en-GB/BDOEarlyCareers | Workday (see below) |
| Jacobs | the `link` in `pending.yml` | Paged (`?jobRecordsPerPage=10&jobOffset=10`…); look for Australia / New Zealand. Nearly 1,000 results: read about 100 per script call, because a call stops after 45 seconds |
| Citadel Securities | the `link` in `pending.yml` | The job-list URL filters are ignored; read the Internships page |
| Aurecon | `careers_page` | Page body is built by JavaScript |
| PwC New Zealand | `source`, then https://www.pwc.co.nz/careers/studentcareers/job-search/results.html?wdcountry=NZL&wdjobsite=Global_Campus_Careers | WebFetch gets 403 |
| BHP, McKinsey | `careers_page` / `source` | WebFetch gets 403 or times out |
| Spark NZ (hidden) | the `link` in `pending.yml` | WebFetch cuts the page off; page 2 is `?jobOffset=15` |
| Amazon, Trade Me, Fletcher Building, Kami | the `link` in `pending.yml` | Job boards built with JavaScript: WebFetch sees no listings, so read them in the browser and follow the `check_hint`. Trade Me takes about 9 seconds to load |
| Xero | the `link` in `pending.yml` | WebFetch gets 403. The opening dates are inside the collapsed FAQ, so read `textContent` |
| AEMO | the `link` in `pending.yml` | WebFetch gets 403 |
| Suncorp, Qantas, Shell Australia | `source` and `careers_page` | Page body is built by JavaScript, or the site times out. Read `textContent` for collapsed FAQs |
| Goldman Sachs | `source` | The Apply button always shows: look for `applyActive` and `status` in the page's HTML |
| Rokt (hidden) | the `link` in `pending.yml` | The role list needs JavaScript |
| Employment Hero (hidden) | the `link` in `pending.yml` | The role list is a widget that shows only the first page; check every page |
| nbn | the `link` in `pending.yml` | Try once. It returned error 406 on 25 Dec 2026: if it still does, put it under "Couldn't check" |
| Bain, SEEK (hidden), Woolworths Group (hidden) | (skip) | Block the browser too (bot check or "Access Denied"). Never try to get past the check: put them under "Couldn't check" |

- **Workday boards:** from the board page, run a read-only `fetch` POST to `/wday/cxs/<tenant>/<site>/jobs` with
  `{"appliedFacets":{},"limit":20,"offset":0,"searchText":""}`, page through with `offset`, and filter the titles
  yourself. Stop once `offset` reaches the `total` from the first reply: past it, Workday repeats the same jobs.
  Workday's own search for "intern" also matches "internal" and "international".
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
For a missing condition, also check that it applies to the internship, not only to graduate jobs. If the page doesn't
make that clear, word the change carefully (e.g. "cities may vary by team") and say so in the results.
Drop anything you can't confirm and put it under "Couldn't confirm" instead.

### 4. Show the results

Report in this order, using short tables:

1. **Proposed updates.** One row per change: company, field, old → new, proof link.
2. **New ads for Coming soon companies.** These would move from `pending.yml` to `listings.yml`.
   For a `hidden` run: **Hidden companies that now have a program**, with the proposed `coming_soon` value.
3. **Couldn't check or confirm.** Company + reason (broken link, page blocked, unclear wording).
4. **No change.** Just the count and the company names on one line.
5. **Log lines.** Just the count. For every Coming soon or Hidden company you actually opened (changed or not), write one
   `check_log` line, e.g. `2026-12-10 rechecked: no AU intern ad; page still says applications open mid-2027.`
   Use `rechecked in a browser:` when only the browser could read it. Companies under "Couldn't check" get no line.

Build the updates in a temp copy first and run `--check` there, so I only see wording that passes.

Then ask for approval in **one** AskUserQuestion call:
- One question for the whole batch of updates: **Approve all** / **Skip all**. I use Other to leave some out.
- A separate question only for a real decision, e.g. a new ad that may not be a 2027/28 round.
- "Set `last_checked` to today for the N listings whose page was reopened and still matches?"

**Don't ask about the log lines.** Add the `rechecked` line, and today's `last_checked` where the entry has that field,
for every Coming soon or Hidden company you opened. A `decided:` line or any other change still needs my approval.

### 5. Apply only what I approved

Follow the repo rules (`.claude/CLAUDE.md`, `data/CLAUDE.md`, `.claude/rules/`):
- `eligibility` is copied word for word. Never reword it. Only for `international: unknown` is it a note in brackets
  (e.g. "(No work-rights wording in the ad.)"), and only then.
- `summary` and `other_requirements`: plain, short sentences of 120 characters or fewer that add nothing the quote doesn't say
  and leave out no condition that could stop a student applying. If they don't all fit, keep the strictest ones in
  `summary` and put the rest in `other_requirements`. Add the matching sentences to `eligibility` too, in page order, with … for each cut.
- Text shown in the README (company, role, locations, summary, other_requirements, expected_open and so on) can't
  contain `|`, `<` or `>`. A `pending.yml` company name can't contain `[ ] < >`.
- Dates are quoted `"YYYY-MM-DD"`, never in the future, and `closes` is on or after `posted`.
- A round that opens: `status: open` + `apply_link` + `posted`, and `closes` if the ad shows one. Then follow
  "When a program's new ad comes out" in `data/CLAUDE.md` (the new ad's eligibility wording becomes the proof).
- `last_checked` moves only for entries whose page was actually reopened today and confirmed
  (in `pending.yml` too: it's the day someone last opened `link`).
- `check_log`: add the lines at the **end** of each company's list (oldest first). Never edit or delete
  old lines, and don't put rechecks into `needs_human_check`: that field only says why the company isn't in
  `listings.yml` yet. A change of `coming_soon` (e.g. hidden → waiting) gets a `decided:` line saying why.
- Don't reorder entries.
- Moving a Coming soon company into `listings.yml`: do **one company at a time**, fill every field from its source,
  and show me the new entry before doing the next. In the same change, delete its `pending.yml` entry (the check
  rejects a company in both files). `needs_human_check` and `check_log` don't exist in `listings.yml`: git keeps
  their history, so copy only what readers still need into `notes`. Each company name may appear only once in
  `listings.yml`; two programs from one company need different names (e.g. "PwC Australia", "PwC New Zealand").

Then run `python3 scripts/generate_readme.py --check` and fix anything it reports until it passes. Its messages name
the entry, the field and what was expected; fix the YAML, never the check.
Don't commit a rebuilt `README.md`: the GitHub Action rebuilds it after the change reaches `main`. To preview the
tables, run `python3 scripts/generate_readme.py`, then undo it with `git checkout -- README.md`.

### 6. Review, then finish

Once everything I approved is applied and `--check` passes, run the `quotes` command from step 2a again for each
listing whose quote or source changed. Then run the `/review` checklist (`.claude/commands/review.md`)
on the uncommitted `data/` changes. Don't ask first.
- Its source item ("Source not opened: check by hand") is covered by steps 2–3, which opened every source today:
  say so, rather than leaving it open.
- If an entry fails, fix it and run the review again. If the fix would change something I approved (a quote, a
  value, a move between files), ask me first.

Then show `git diff --stat`, the review verdict (each FAIL, plus the overall verdict) and a short summary of what
changed. **Don't commit or push.** Ask whether to go live. Never go live while a FAIL is left.

### 7. Going live (only when I say so)

1. New branch from an up-to-date `main`, e.g. `data/check-2026-12-10`. Commit only the `data/` changes, never `README.md`.
2. Before any GitHub write (push, issue, PR, merge): note the active `gh` account (`gh auth status`). If it isn't
   `minh-pham-dev`, run `gh auth switch --hostname github.com --user minh-pham-dev`. Say so in one line.
3. Open an issue that lists what changed, push the branch, and open a PR with `Closes #<issue>`.
4. Read the PR's checks once they've finished. Merge (a normal merge commit) only if they pass; if they fail, show me why.
5. Switch `gh` back to the account noted in step 2, even if something failed. Then `git switch main` and `git pull`.
