"""Tests for scripts/generate_readme.py.

Run from the repo root:
    python3 -m unittest discover tests
"""

from __future__ import annotations

import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch

from helpers import gen, make_listing


class RealDataTest(unittest.TestCase):
    """The real data files must always pass validation."""

    def test_listings_are_valid(self):
        errors = [error for listing in gen.load_listings() for error in listing.errors]
        self.assertEqual(errors, [])

    def test_pending_is_valid(self):
        self.assertEqual(gen.validate_pending(gen.load_pending()), [])


class ValidListingTest(unittest.TestCase):
    def test_valid_listing_has_no_errors(self):
        self.assertEqual(make_listing().errors, [])


class TodayTest(unittest.TestCase):
    """Item 16: "today" is the Sydney date, not the UTC date of the server."""

    def test_utc_evening_is_next_day_in_sydney(self):
        # 21:00 UTC on 1 Mar 2027 is 08:00 on 2 Mar in Sydney (daylight saving time).
        self.assertEqual(gen.today(datetime(2027, 3, 1, 21, 0, tzinfo=timezone.utc)), date(2027, 3, 2))

    def test_utc_evening_in_winter(self):
        # 20:00 UTC on 1 Jul 2027 is 06:00 on 2 Jul in Sydney (no daylight saving).
        self.assertEqual(gen.today(datetime(2027, 7, 1, 20, 0, tzinfo=timezone.utc)), date(2027, 7, 2))

    def test_utc_morning_is_same_day(self):
        self.assertEqual(gen.today(datetime(2027, 3, 1, 1, 0, tzinfo=timezone.utc)), date(2027, 3, 1))


class OpenRoundTest(unittest.TestCase):
    """An open ad turns "closed" the day after its closing date (Sydney time), and shows its age."""

    def open_listing(self, **changes):
        return make_listing(status="open", apply_link="https://example.com/apply", posted="2027-02-28", **changes)

    @patch.object(gen, "today", return_value=date(2027, 3, 2))
    def test_closes_yesterday_counts_as_closed(self, _today):
        self.assertEqual(self.open_listing(closes="2027-03-01").effective_status, "closed")

    @patch.object(gen, "today", return_value=date(2027, 3, 2))
    def test_closes_today_is_still_open(self, _today):
        self.assertEqual(self.open_listing(closes="2027-03-02").effective_status, "open")

    @patch.object(gen, "today", return_value=date(2027, 3, 2))
    def test_age_in_days(self, _today):
        self.assertEqual(self.open_listing().age(), "Posted 2 days ago")

    @patch.object(gen, "today", return_value=date(2027, 2, 28))
    def test_age_posted_today(self, _today):
        self.assertEqual(self.open_listing().age(), "Posted today")

    @patch.object(gen, "today", return_value=date(2027, 3, 1))
    def test_age_one_day(self, _today):
        self.assertEqual(self.open_listing().age(), "Posted 1 day ago")


class HeadlineCountTest(unittest.TestCase):
    """Item 20: the headline counts add up to the total, closed programs included."""

    def headline(self, listings) -> str:
        return gen.build_section(listings).splitlines()[0]

    @patch.object(gen, "today", return_value=date(2027, 3, 2))
    def test_closed_programs_are_counted(self, _today):
        listings = [
            make_listing(company="A", status="not_open"),
            make_listing(company="B", status="closed"),
            make_listing(company="C", status="open", apply_link="https://example.com/a", posted="2027-03-01"),
            # Open, but its closing date has passed, so it counts as closed.
            make_listing(company="D", status="open", apply_link="https://example.com/d",
                         posted="2027-02-01", closes="2027-03-01"),
        ]
        self.assertIn("**4 programs**: 1 open now, 1 not open yet, 2 closed.", self.headline(listings))

    def test_no_closed_part_when_none_are_closed(self):
        headline = self.headline([make_listing(company="A"), make_listing(company="B")])
        self.assertIn("**2 programs**: 0 open now, 2 not open yet.", headline)
        self.assertNotIn("closed", headline)


if __name__ == "__main__":
    unittest.main()
