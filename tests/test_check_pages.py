"""Tests for the internship check's page script. They never go online."""
from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / ".claude/skills/internship-check/scripts/check_pages.py"
spec = importlib.util.spec_from_file_location("check_pages", SCRIPT)
check_pages = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_pages)


class MissingPartsTest(unittest.TestCase):
    def test_finds_parts_across_tags_cuts_and_bullets(self):
        page = "<p>You must <b>live</b> in&nbsp;Australia</p><li>Hold a visa</li><p>Other.</p><p>No sponsorship.</p>"
        quote = "You must live in Australia; Hold a visa … No sponsorship."
        self.assertEqual(check_pages.missing_parts(quote, page), [])

    def test_reports_changed_wording(self):
        self.assertEqual(check_pages.missing_parts("Citizens only", "<p>Citizens and residents only</p>"),
                         ["Citizens only"])

    def test_reads_text_stored_as_json(self):
        self.assertEqual(check_pages.missing_parts("Full rights", r'{"a":"\u003cp\u003eFull rights\u003c/p\u003e"}'), [])


class CheckQuoteTest(unittest.TestCase):
    entry = {"company": "Acme", "international": "no", "source": "https://x.test", "eligibility": "Citizens only"}

    def test_blocked_page_goes_to_the_browser(self):
        with mock.patch.object(check_pages, "fetch", side_effect=OSError("403")):
            self.assertEqual(check_pages.check_quote(self.entry)[0], "browser")

    def test_unknown_entry_is_not_a_match(self):
        self.assertEqual(check_pages.check_quote({**self.entry, "international": "unknown"})[0], "note")


class ReadFeedTest(unittest.TestCase):
    def test_lists_only_au_nz_student_jobs(self):
        jobs = [("Intern", "Auckland, NZ"), ("Intern", "Austin, US"), ("Internal Auditor", "Sydney")]
        feed = json.dumps({"jobs": [{"title": title, "location": {"name": place}} for title, place in jobs]})
        with mock.patch.object(check_pages, "fetch", return_value=feed):
            lines, ok = check_pages.read_feed("Rocket Lab")
        self.assertTrue(ok)
        self.assertEqual(lines[0], "Rocket Lab: 3 jobs, 2 student titles, 1 in AU/NZ")
        self.assertEqual(len(lines), 2)

    def test_unreadable_feed_is_reported(self):
        with mock.patch.object(check_pages, "fetch", return_value="<html>"):
            lines, ok = check_pages.read_feed("Partly")
        self.assertFalse(ok)
        self.assertIn("COULDN'T READ", lines[0])


if __name__ == "__main__":
    unittest.main()
