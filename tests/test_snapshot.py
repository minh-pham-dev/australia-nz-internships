"""Snapshot test: the README built from tests/fixtures/ must match tests/fixtures/expected_README.md exactly.

This catches accidental changes to the table layout. If you change the layout on purpose, rebuild the
expected file, read its diff carefully, and commit it with your change:
    UPDATE_SNAPSHOT=1 python3 -m unittest discover tests

Run from the repo root:
    python3 -m unittest discover tests
"""

from __future__ import annotations

import os
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from helpers import gen

FIXTURES = Path(__file__).resolve().parent / "fixtures"
EXPECTED = FIXTURES / "expected_README.md"
TODAY = date(2027, 3, 2)  # fixed, so ages and closed rounds never change


def build() -> str:
    # The fixed "today" applies to the checks too: they reject dates in the future.
    with patch.object(gen, "today", return_value=TODAY):
        listings = gen.load_listings(FIXTURES / "listings.yml")
        pending = gen.load_pending(FIXTURES / "pending.yml")
        readme = (FIXTURES / "README.md").read_text(encoding="utf-8")
        errors = [error for listing in listings for error in listing.errors] + gen.validate_pending(pending)
        errors += gen.check_duplicates(listings, pending)
        errors += gen.check_markers(readme)
        assert not errors, errors
        return gen.build_readme(readme, listings, pending)


class SnapshotTest(unittest.TestCase):
    def test_readme_matches_snapshot(self):
        built = build()
        if os.environ.get("UPDATE_SNAPSHOT") == "1":
            EXPECTED.write_text(built, encoding="utf-8")
        self.maxDiff = None
        self.assertEqual(built, EXPECTED.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
