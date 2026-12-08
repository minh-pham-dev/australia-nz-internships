"""Tests for mcp-server/server.py. They need the `mcp` library, so they're skipped without it.

Run from the repo root, with the MCP server's virtual environment:
    .venv/bin/python -m unittest discover tests
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from helpers import ROOT, gen
from test_generate_readme import GOOD_LISTINGS

HAS_MCP = importlib.util.find_spec("mcp") is not None
if HAS_MCP:
    sys.path.insert(0, str(ROOT / "mcp-server"))
    import server

# GOOD_LISTINGS has one valid program; these add an open one, an expired one and an unquoted "no".
OPEN_LISTING = """\
  - company: Open Co
    role: Data Intern
    category: data
    country: [AU, NZ]
    locations: [Sydney]
    careers_page: https://example.com/open
    study_year: Any year
    duration: "10 weeks"
    status: open
    expected_open: "Feb 2027"
    apply_link: https://example.com/open/apply
    posted: "2027-02-01"
    closes: "{closes}"
    last_round: "2026/27"
    international: no
    summary: "Only citizens could apply."
    eligibility: "Citizens only."
    source: https://example.com/open/ad
    source_note: "Open Co careers site"
    last_checked: "2027-02-01"
"""


def call(result) -> tuple[bool, object]:
    return bool(result.is_error), json.loads(result.content[0].text)


@unittest.skipUnless(HAS_MCP, "the mcp library isn't installed (see mcp-server/README.md)")
class McpServerTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        self.file = self.folder / "listings.yml"
        for patcher in (patch.object(server, "LISTINGS_PATH", self.file),
                        patch.object(gen, "today", return_value=date(2027, 3, 2))):
            patcher.start()
            self.addCleanup(patcher.stop)

    def write(self, *closes_dates: str):
        extra = "".join(OPEN_LISTING.format(closes=closes).replace("Open Co", f"Open Co {i}")
                        for i, closes in enumerate(closes_dates, start=1))
        self.file.write_text(GOOD_LISTINGS + extra, encoding="utf-8")

    def test_filters_are_the_generators_values(self):
        self.assertEqual(server.FILTERS["category"], set(gen.CATEGORIES))
        self.assertEqual(server.FILTERS["status"], gen.ALLOWED["status"])
        self.assertEqual(server.FILTERS["international"], gen.ALLOWED["international"])

    def test_expired_round_counts_as_closed_like_the_readme(self):
        # Open Co 1 closes in the future; Open Co 2 closed on 1 Mar 2027 (today is 2 Mar).
        self.write("2027-03-20", "2027-03-01")
        self.assertEqual([r["company"] for r in call(server.search_listings(status="open"))[1]], ["Open Co 1"])
        self.assertEqual([r["company"] for r in call(server.search_listings(status="closed"))[1]], ["Open Co 2"])
        self.assertEqual(call(server.get_listing("open co 2"))[1][0]["status"], "closed")
        counts = json.loads(server.catalogue())["counts"]["status"]
        self.assertEqual(counts, {"not_open": 1, "open": 1, "closed": 1})

    def test_unquoted_no_matches_the_no_filter(self):
        self.write("2027-03-20")  # Open Co 1 has `international: no` without quotes
        names = [r["company"] for r in call(server.search_listings(international="no"))[1]]
        self.assertEqual(names, ["Test Co", "Open Co 1"])

    def test_get_listing_returns_only_fields_with_values(self):
        self.write()
        is_error, entries = call(server.get_listing("TEST CO"))
        self.assertFalse(is_error)
        self.assertNotIn("closes", entries[0])
        self.assertEqual(entries[0]["eligibility"], "You must be a citizen.")

    def test_bad_filter_value(self):
        self.write()
        is_error, body = call(server.search_listings(status="opened"))
        self.assertTrue(is_error)
        self.assertEqual(body["errorCategory"], "validation")
        self.assertIn("['closed', 'not_open', 'open']", body["message"])

    def test_not_found_suggests_similar_names(self):
        self.write()
        is_error, body = call(server.get_listing("Test Coo"))
        self.assertTrue(is_error)
        self.assertEqual(body["errorCategory"], "not_found")
        self.assertIn("['Test Co']", body["message"])

    def test_invalid_data_is_an_error_not_an_answer(self):
        self.file.write_text(GOOD_LISTINGS.replace("category: software", "category: sales"), encoding="utf-8")
        with patch.object(gen, "DATA_FILE", self.file):  # act as if this were data/listings.yml
            self.assert_internal_error(server.search_listings(), "'category' is 'sales'")
            self.assertIn("--check", call(server.search_listings())[1]["message"])
            with self.assertRaises(server.ResourceError):
                server.catalogue()

    def test_same_company_twice_is_an_error(self):
        entries = GOOD_LISTINGS.split("\n", 1)[1]  # everything after the "listings:" line
        self.file.write_text(GOOD_LISTINGS + entries, encoding="utf-8")
        self.assert_internal_error(server.get_listing("Test Co"), "'company' is also used by #1")

    def assert_internal_error(self, result, expected_message):
        is_error, body = call(result)
        self.assertTrue(is_error)
        self.assertEqual(set(body), {"errorCategory", "isRetryable", "message"})  # the documented format
        self.assertEqual((body["errorCategory"], body["isRetryable"]), ("internal", False))
        self.assertIn(expected_message, body["message"])

    def test_missing_file(self):
        self.assert_internal_error(server.get_listing("Test Co"), "can't read the file")  # never written

    def test_broken_files_still_give_the_documented_error_format(self):
        cases = {
            "not valid YAML": b"listings:\n  - company: [unclosed\n",
            "not saved as UTF-8 text": b"listings:\n  - company: Caf\xe9\n",
            "an unquoted date isn't a real date": GOOD_LISTINGS.replace('"2026-12-01"', "2026-02-30").encode(),
        }
        for message, content in cases.items():
            with self.subTest(message=message):
                self.file.write_bytes(content)
                self.assert_internal_error(server.search_listings(), message)
                with self.assertRaises(server.ResourceError):
                    server.catalogue()

    def test_check_hint_only_for_the_real_data_file(self):
        # --check reads data/listings.yml, so for another file the message names that file instead.
        self.file.write_text(GOOD_LISTINGS.replace("category: software", "category: sales"), encoding="utf-8")
        is_error, body = call(server.search_listings())
        self.assertNotIn("--check", body["message"])
        self.assertIn(str(self.file), body["message"])


@unittest.skipUnless(HAS_MCP, "the mcp library isn't installed (see mcp-server/README.md)")
class SimilarNamesTest(unittest.TestCase):
    NAMES = ["ANZ", "ANZ New Zealand", "Atlassian", "EY", "EY New Zealand", "KPMG", "KPMG New Zealand",
             "PwC Australia", "WSP Australia"]

    def test_suggestions(self):
        cases = {
            "kpmg australia": ["KPMG", "KPMG New Zealand"],   # not the other "... Australia" companies first
            "anz bank": ["ANZ", "ANZ New Zealand"],
            "ey oceania": ["EY", "EY New Zealand"],
            "atlasian": ["Atlassian"],                        # a typo
            "zzz": [],
        }
        for wanted, expected in cases.items():
            with self.subTest(wanted=wanted):
                self.assertEqual(server.similar_names(wanted, self.NAMES)[:len(expected) or None], expected)


if __name__ == "__main__":
    unittest.main()
