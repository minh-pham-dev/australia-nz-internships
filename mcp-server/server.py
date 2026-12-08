"""MCP server over the internship list (data/listings.yml).

Run from the repo root (Claude Code starts it for you through .mcp.json):
    python3 -m venv .venv && .venv/bin/pip install -r mcp-server/requirements.txt
    .venv/bin/python mcp-server/server.py

Two tools and one resource:
  - search_listings:      filter programs and get a short list
  - get_listing:          get the full entry for one company
  - listings://catalogue: the valid filter values and program counts

The data is read and checked by scripts/generate_readme.py (the same code that builds the README),
so the server and the README always agree on the rules and on whether a round is open.

Errors are returned as structured JSON with isError=true:
  {"errorCategory": "validation|not_found|internal", "isRetryable": bool, "message": str}
"""

from __future__ import annotations

import dataclasses
import difflib
import json
import os
import sys
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError
from mcp.types import CallToolResult, TextContent

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import generate_readme as gen  # noqa: E402  (needs the path above)

# LISTINGS_PATH can point at another copy of the file (e.g. for testing).
LISTINGS_PATH = Path(os.environ.get("LISTINGS_PATH") or gen.DATA_FILE).expanduser()

# The allowed filter values come from the generator, so there is only one list of each.
FILTERS = {
    "category": set(gen.CATEGORIES),
    "country": gen.COUNTRIES,
    "status": gen.ALLOWED["status"],
    "international": gen.ALLOWED["international"],
}

mcp = MCPServer("internship-listings")


class ListingsUnavailable(Exception):
    """The listings file can't be read, or it has data errors (the same ones --check reports)."""


def error(category: str, retryable: bool, message: str) -> CallToolResult:
    """Build a structured error result (isError = true)."""
    body = {"errorCategory": category, "isRetryable": retryable, "message": message}
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(body))],
                          is_error=True)


def ok(data) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(data, default=str))])


def load_listings() -> list[gen.Listing]:
    """Read and check the listings with the generator's own code. Raises ListingsUnavailable."""
    try:
        listings = gen.load_listings(LISTINGS_PATH)
    except gen.DataError as e:
        raise ListingsUnavailable(str(e)) from e
    problems = [problem for listing in listings for problem in listing.errors]
    problems += gen.check_duplicates(listings, [])
    if problems:
        # Don't answer from data the README itself would refuse to publish.
        shown = "; ".join(problems[:5]) + (f"; and {len(problems) - 5} more" if len(problems) > 5 else "")
        if LISTINGS_PATH.resolve() == gen.DATA_FILE.resolve():
            see_all = "Run `python3 scripts/generate_readme.py --check` to see them all."
        else:  # --check only reads data/listings.yml, so it wouldn't show this file's errors
            see_all = f"(file: {LISTINGS_PATH})"
        raise ListingsUnavailable(f"The listings file has {len(problems)} data error(s): {shown}. {see_all}")
    return listings


def similar_names(wanted: str, names: list[str]) -> list[str]:
    """Up to 5 company names to suggest for a lowercase query that matched nothing.

    Same first word comes first ("kpmg australia" -> KPMG, KPMG New Zealand), then the same first
    three letters (catches typos like "atlasian"), then close spellings, then names containing the query.
    """
    first_word = wanted.split()[0]
    by_lower = {name.lower(): name for name in names}
    ranked = [name for name in names if name.lower().split()[0] == first_word]
    ranked += [name for name in names if name.lower().startswith(wanted[:3])]
    ranked += [by_lower[n] for n in difflib.get_close_matches(wanted, list(by_lower), n=5, cutoff=0.6)]
    ranked += [name for name in names if wanted in name.lower()]
    return list(dict.fromkeys(ranked))[:5]  # drop repeats, keep the order


def full_entry(listing: gen.Listing) -> dict:
    """Every field that has a value, but with `status` as it is today (an open round past its closing date is closed)."""
    entry = {key: value for key, value in dataclasses.asdict(listing).items() if key != "errors" and value != ""}
    entry["status"] = listing.effective_status
    return entry


def check_choice(name: str, value: str | None) -> CallToolResult | None:
    """Return a validation error if value is given but not allowed, else None."""
    allowed = FILTERS[name]
    if value is not None and value not in allowed:
        return error("validation", False,
                     f"Invalid {name} '{value}'. Allowed values: {sorted(allowed)}.")
    return None


@mcp.tool()
def search_listings(
    category: str | None = None,
    country: str | None = None,
    status: str | None = None,
    international: str | None = None,
) -> CallToolResult:
    """Search the Australia/NZ internship programs list and return a SHORT summary of each match.

    Use this to browse or filter, e.g. "which quant programs are in AU?". All filters are
    optional and combined with AND; leave all out to list every program. To read the full
    details of one program (eligibility, links, dates), call get_listing afterwards.

    Args:
        category: One of software, data, cyber, quant, finance, consulting, engineering,
            design, business.
        country: "AU" or "NZ". Matches programs that run in that country (a program in
            both countries matches either).
        status: Whether the 2027/28 round is open today: "not_open", "open" or "closed".
            A round whose closing date has passed counts as "closed", as in the README.
        international: What the program's most recent ad said about international/student-visa
            holders (each entry's last_round says which round that ad was for):
            "yes", "no", "conditional" or "unknown".

    Returns a JSON list of {company, role, category, country, status, expected_open}.
    A valid search with no matches returns an empty list [] (this is NOT an error).
    An unknown filter value returns a validation error that lists the allowed values.
    """
    for name, value in (("category", category), ("country", country),
                        ("status", status), ("international", international)):
        if (err := check_choice(name, value)):
            return err
    try:
        listings = load_listings()
    except ListingsUnavailable as e:
        return error("internal", False, str(e))

    results = []
    for listing in listings:
        if category and listing.category != category:
            continue
        if country and country not in listing.country:
            continue
        if status and listing.effective_status != status:
            continue
        if international and listing.international != international:
            continue
        results.append({"company": listing.company, "role": listing.role, "category": listing.category,
                        "country": listing.country, "status": listing.effective_status,
                        "expected_open": listing.expected_open})
    return ok(results)


@mcp.tool()
def get_listing(company: str) -> CallToolResult:
    """Get the FULL entry for one company's internship program (eligibility quote, summary,
    locations, apply/interest links, expected opening, last checked date).

    Use this after search_listings when you need details about a specific program. It does
    not search or filter: pass a company name as it appears in search_listings output.
    Only published programs are included; companies in the README's "Coming soon" list are not.

    Args:
        company: Company name, e.g. "Atlassian". Case-insensitive, exact name (no partial
            match). If the company has several programs, all of them are returned.

    Returns a JSON list of full entries. `status` is today's status (an open round past its
    closing date is "closed"). If no company matches, returns a not_found error with a few
    similar names so you can retry with the right spelling.
    """
    if not company or not company.strip():
        return error("validation", False, "company must be a non-empty string.")
    try:
        listings = load_listings()
    except ListingsUnavailable as e:
        return error("internal", False, str(e))

    wanted = company.strip().lower()
    matches = [full_entry(listing) for listing in listings if listing.company.lower() == wanted]
    if not matches:
        similar = similar_names(wanted, sorted({listing.company for listing in listings}))
        return error("not_found", False,
                     f"No program found for company '{company}'. Similar names: {similar}. "
                     "Companies in the README's 'Coming soon' list aren't included.")
    return ok(matches)


@mcp.resource(
    "listings://catalogue",
    name="catalogue",
    description=("Read-only overview of the internship list: the valid values for every "
                 "search_listings filter, plus how many programs exist per category, "
                 "country and status. Read this first to know what exists before searching."),
    mime_type="application/json",
)
def catalogue() -> str:
    # Resources have no isError flag. Raising ResourceError turns a failure into a real protocol
    # error (with this message), so the client never mistakes an error for catalogue data.
    try:
        listings = load_listings()
    except ListingsUnavailable as e:
        raise ResourceError(f"Could not read the listings: {e}") from e
    counts: dict[str, dict[str, int]] = {"category": {}, "country": {}, "status": {}}
    for listing in listings:
        counts["category"][listing.category] = counts["category"].get(listing.category, 0) + 1
        counts["status"][listing.effective_status] = counts["status"].get(listing.effective_status, 0) + 1
        for code in listing.country:
            counts["country"][code] = counts["country"].get(code, 0) + 1
    return json.dumps({
        "total_programs": len(listings),
        "filters": {name: sorted(values) for name, values in FILTERS.items()},
        "counts": counts,
    }, indent=2)


if __name__ == "__main__":
    mcp.run()  # stdio transport: Claude Code starts this as a subprocess
