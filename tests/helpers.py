"""Shared helpers for the tests: import the generator and build test listings.

Run all tests from the repo root:
    python3 -m unittest discover tests
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import generate_readme as gen  # noqa: E402  (needs the path above)

# One complete, valid listing. Tests copy it and change only the fields they care about.
VALID_LISTING = {
    "company": "Test Co",
    "role": "Software Intern",
    "category": "software",
    "country": ["AU"],
    "locations": ["Sydney"],
    "careers_page": "https://example.com/careers",
    "study_year": "Penultimate year",
    "duration": "12 weeks",
    "status": "not_open",
    "expected_open": "Not announced",
    "last_round": "2026/27",
    "international": "no",
    "summary": "Only citizens could apply.",
    "eligibility": "You must be a citizen.",
    "source": "https://example.com/ad",
    "source_note": "Test Co careers site",
    "last_checked": "2026-12-01",
}


def make_raw(**changes) -> dict:
    """A copy of VALID_LISTING with some fields changed. Pass a value of None to remove a field."""
    raw = dict(VALID_LISTING, **changes)
    return {key: value for key, value in raw.items() if value is not None}


def make_listing(**changes) -> "gen.Listing":
    """A Listing built (and validated) from VALID_LISTING with some fields changed."""
    return gen.Listing.from_dict(make_raw(**changes), 0)
