"""Read-only helper for the internship check. It prints results and never edits a file.

Run from the repo root:
    python3 .claude/skills/internship-check/scripts/check_pages.py feeds
    python3 .claude/skills/internship-check/scripts/check_pages.py quotes
    python3 .claude/skills/internship-check/scripts/check_pages.py quotes "BDO" "Deloitte"

feeds   Lists intern and student jobs from the companies' public job feeds.
quotes  Checks that each eligibility quote in data/listings.yml is still on its source page.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
LISTINGS_FILE = ROOT / "data" / "listings.yml"
TIMEOUT_SECONDS = 20
WORKERS = 6

# Company -> (job board system, board name)
FEEDS = {
    "Culture Amp": ("greenhouse", "cultureamp"),
    "Block (Afterpay)": ("greenhouse", "block"),
    "Akuna Capital": ("greenhouse", "akunacapital"),
    "Rocket Lab": ("greenhouse", "rocketlab"),
    "SafetyCulture": ("ashby", "mitti"),
    "Partly": ("ashby", "partly.com"),
}
FEED_URLS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}",
}
STUDENT_TITLE = re.compile(r"\bintern(ship)?s?\b|student|vacation|summer|graduate|campus", re.I)
AU_NZ = re.compile(
    r"australia|new zealand|\bNZ\b|sydney|melbourne|brisbane|perth|adelaide|canberra|hobart|darwin"
    r"|auckland|christchurch|wellington|hamilton", re.I)


def fetch(url: str) -> str:
    """Download one page. Raises OSError if the site refuses or times out."""
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return response.read().decode("utf-8", "ignore")


def read_feed(company: str) -> tuple[list[str], bool]:
    """Return the lines to print for one company, and whether its feed could be read."""
    system, board = FEEDS[company]
    try:
        jobs = json.loads(fetch(FEED_URLS[system].format(board)))["jobs"]
        rows = [(job["title"],
                 job["location"]["name"] if system == "greenhouse" else job["location"],
                 (job.get("first_published") or job.get("publishedAt") or "no date")[:10],
                 job.get("absolute_url") or job.get("jobUrl") or "") for job in jobs]
    except (OSError, ValueError, KeyError, TypeError) as error:
        return [f"{company}: COULDN'T READ ({error})"], False
    students = [row for row in rows if STUDENT_TITLE.search(row[0])]
    local = [row for row in students if AU_NZ.search(f"{row[0]} {row[1]}")]
    lines = [f"{company}: {len(rows)} jobs, {len(students)} student titles, {len(local)} in AU/NZ"]
    lines += [f"    AU/NZ: {title} | {place} | posted {posted} | {url}" for title, place, posted, url in local]
    return lines, True


def letters(text: str) -> str:
    """Keep only letters and digits, so spacing and punctuation can't cause a false mismatch."""
    return re.sub(r"[\W_]+", "", text.lower())


def page_letters(raw: str) -> str:
    """Turn a page's HTML into comparable text, including text stored in its scripts as JSON."""
    raw = re.sub(r"\\u([0-9a-fA-F]{4})", lambda match: chr(int(match[1], 16)), raw)
    return letters(html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(raw))))


def missing_parts(quote: str, raw: str) -> list[str]:
    """Return the parts of a quote that aren't on the page. … marks a cut, ; joins bullet points."""
    page = page_letters(raw)
    parts = [part.strip() for part in re.split(r"…|;", quote)]
    return [part for part in parts if letters(part) and letters(part) not in page]


def check_quote(entry: dict) -> tuple[str, str]:
    """Return (result, line to print) for one listing."""
    company = entry["company"]
    if entry["international"] == "unknown":
        return "note", f"NO QUOTE  {company}: check there is still no work-rights wording"
    try:
        raw = fetch(entry["source"])
    except OSError as error:
        return "browser", f"BROWSER   {company}: couldn't open the source ({error})"
    missing = missing_parts(entry["eligibility"], raw)
    if missing:
        return "browser", f"BROWSER   {company}: not found in the page's HTML: {missing[0][:90]}"
    return "match", f"MATCH     {company}"


def run_feeds() -> int:
    with ThreadPoolExecutor(WORKERS) as pool:
        results = list(pool.map(read_feed, FEEDS))
    for lines, _ in results:
        print("\n".join(lines))
    return 0 if all(ok for _, ok in results) else 1


def run_quotes(names: list[str]) -> int:
    entries = yaml.safe_load(LISTINGS_FILE.read_text(encoding="utf-8"))["listings"]
    unknown = set(names) - {entry["company"] for entry in entries}
    if unknown:
        print(f"Not in listings.yml: {', '.join(sorted(unknown))}")
        return 1
    if names:
        entries = [entry for entry in entries if entry["company"] in names]
    with ThreadPoolExecutor(WORKERS) as pool:
        results = list(pool.map(check_quote, entries))
    for _, line in sorted(results):
        print(line)
    counts = {kind: sum(result == kind for result, _ in results) for kind in ("match", "browser", "note")}
    print(f"\n{counts['match']} match, {counts['browser']} to check in the browser, {counts['note']} without a quote")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only page checks for the internship check.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("feeds", help="list intern and student jobs from public job feeds")
    quotes = commands.add_parser("quotes", help="compare eligibility quotes with their source pages")
    quotes.add_argument("company", nargs="*", help="only these companies (default: all)")
    args = parser.parse_args()
    return run_feeds() if args.command == "feeds" else run_quotes(args.company)


if __name__ == "__main__":
    sys.exit(main())
