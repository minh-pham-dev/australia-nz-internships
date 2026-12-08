"""MCP server over the internship list (data/listings.yml).

Run from the repo root (Claude Code starts it for you through .mcp.json):
    python3 -m venv .venv && .venv/bin/pip install -r mcp-server/requirements.txt
    .venv/bin/python mcp-server/server.py

Two tools:
  - search_listings: filter programs and get a short list
  - get_listing:     get the full entry for one company

Errors are returned as structured JSON with isError=true:
  {"errorCategory": "validation|not_found|internal", "isRetryable": bool, "message": str}
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import yaml
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError
from mcp.types import CallToolResult, TextContent

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "listings.yml"
# LISTINGS_PATH can point at another copy of the file (e.g. for testing).
LISTINGS_PATH = Path(os.environ.get("LISTINGS_PATH") or DATA_FILE).expanduser()

CATEGORIES = {"software", "data", "cyber", "quant", "finance", "consulting",
              "engineering", "design", "business"}
COUNTRIES = {"AU", "NZ"}
STATUSES = {"not_open", "open", "closed"}
INTERNATIONAL = {"yes", "no", "conditional", "unknown"}

mcp = MCPServer("internship-listings")


def error(category: str, retryable: bool, message: str) -> CallToolResult:
    """Build a structured error result (isError = true)."""
    body = {"errorCategory": category, "isRetryable": retryable, "message": message}
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(body))],
                          is_error=True)


def ok(data) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(data, default=str))])


def load_listings() -> list[dict]:
    with open(LISTINGS_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)["listings"]


def check_choice(name: str, value: str | None, allowed: set[str]) -> CallToolResult | None:
    """Return a validation error if value is given but not allowed, else None."""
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
        status: Whether the 2027/28 round is open: "not_open", "open" or "closed".
        international: Whether international/student-visa holders could apply last round:
            "yes", "no", "conditional" or "unknown".

    Returns a JSON list of {company, role, category, country, status, expected_open}.
    A valid search with no matches returns an empty list [] (this is NOT an error).
    An unknown filter value returns a validation error that lists the allowed values.
    """
    for name, value, allowed in (("category", category, CATEGORIES),
                                 ("country", country, COUNTRIES),
                                 ("status", status, STATUSES),
                                 ("international", international, INTERNATIONAL)):
        if (err := check_choice(name, value, allowed)):
            return err
    try:
        rows = load_listings()
    except Exception as e:  # file missing or broken YAML
        return error("internal", False, f"Could not read the listings file: {e}")

    results = []
    for r in rows:
        if category and r.get("category") != category:
            continue
        if country and country not in (r.get("country") or []):
            continue
        if status and r.get("status") != status:
            continue
        if international and r.get("international") != international:
            continue
        results.append({k: r.get(k) for k in
                        ("company", "role", "category", "country", "status", "expected_open")})
    return ok(results)


@mcp.tool()
def get_listing(company: str) -> CallToolResult:
    """Get the FULL entry for one company's internship program (eligibility quote, summary,
    locations, apply/interest links, expected opening, last checked date).

    Use this after search_listings when you need details about a specific program. It does
    not search or filter: pass a company name as it appears in search_listings output.

    Args:
        company: Company name, e.g. "Atlassian". Case-insensitive, exact name (no partial
            match). If the company has several programs, all of them are returned.

    Returns a JSON list of full entries. If no company matches, returns a not_found error
    with a few similar names so you can retry with the right spelling.
    """
    if not company or not company.strip():
        return error("validation", False, "company must be a non-empty string.")
    try:
        rows = load_listings()
    except Exception as e:
        return error("internal", False, f"Could not read the listings file: {e}")

    wanted = company.strip().lower()
    matches = [r for r in rows if str(r.get("company", "")).lower() == wanted]
    if not matches:
        similar = sorted({r["company"] for r in rows if wanted[:3] in r["company"].lower()})[:5]
        return error("not_found", False,
                     f"No program found for company '{company}'. Similar names: {similar}.")
    return ok(matches)


@mcp.resource(
    "listings://catalogue",
    name="catalogue",
    description=("Read-only overview of the internship list: the valid values for every "
                 "search_listings filter, plus how many programs exist per category and "
                 "country. Read this first to know what exists before searching."),
    mime_type="application/json",
)
def catalogue() -> str:
    # Resources have no isError flag. Raising ResourceError turns a failure into a real protocol
    # error (with this message), so the client never mistakes an error for catalogue data.
    try:
        rows = load_listings()
    except Exception as e:
        raise ResourceError(f"Could not read the listings file: {e}") from e
    counts: dict[str, dict[str, int]] = {"category": {}, "country": {}, "status": {}}
    for r in rows:
        counts["category"][r.get("category")] = counts["category"].get(r.get("category"), 0) + 1
        counts["status"][r.get("status")] = counts["status"].get(r.get("status"), 0) + 1
        for c in r.get("country") or []:
            counts["country"][c] = counts["country"].get(c, 0) + 1
    return json.dumps({
        "total_programs": len(rows),
        "filters": {"category": sorted(CATEGORIES), "country": sorted(COUNTRIES),
                    "status": sorted(STATUSES), "international": sorted(INTERNATIONAL)},
        "counts": counts,
    }, indent=2)


if __name__ == "__main__":
    mcp.run()  # stdio transport: Claude Code starts this as a subprocess
