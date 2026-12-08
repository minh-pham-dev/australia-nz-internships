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


class PendingValidationTest(unittest.TestCase):
    """Items 3, 21 and 15: pending.yml has a fixed field list and its values are checked."""

    def pending(self, **changes) -> dict:
        item = {"company": "Test Co", "category": "software", "coming_soon": "hidden",
                "needs_human_check": "No program found."}
        item.update(changes)
        return {key: value for key, value in item.items() if value is not None}

    def errors(self, *items) -> list[str]:
        return gen.validate_pending(list(items))

    def test_minimal_hidden_entry_is_valid(self):
        self.assertEqual(self.errors(self.pending()), [])

    def test_full_waiting_entry_is_valid(self):
        item = self.pending(coming_soon="waiting", link="https://example.com/jobs", check_hint="Search 'intern'.",
                            last_checked="2026-12-04", role="Intern", country=["NZ"], locations=["Auckland"],
                            expected_open="July 2027", international="conditional", sponsorship="unknown",
                            eligibility="Quote.", source="https://example.com/ad", notes="Note.")
        self.assertEqual(self.errors(item), [])

    def test_missing_company_is_an_error_not_a_crash(self):
        errors = self.errors(self.pending(company=None, coming_soon="waiting",
                                          link="https://example.com", check_hint="Look."))
        self.assertIn("pending #1 (?): missing 'company', expected the company name", errors)

    def test_missing_company_stops_the_rebuild_before_it_crashes(self):
        bad = [self.pending(company=None, coming_soon="waiting", link="https://example.com", check_hint="Look.")]
        with patch.object(gen, "load_listings", return_value=[make_listing()]), \
                patch.object(gen, "load_pending", return_value=bad), \
                patch.object(gen, "README_FILE") as readme, \
                patch("builtins.print") as printed:
            self.assertEqual(gen.main(), 1)
        readme.write_text.assert_not_called()
        self.assertIn("missing 'company'", printed.call_args.args[0])

    def test_wrong_types_are_errors_not_crashes(self):
        cases = {
            "category": ["software"],          # a list where text is expected
            "coming_soon": ["waiting"],
            "international": {"a": 1},
            "country": [["AU"]],               # a nested list
            "locations": "Sydney",             # text where a list is expected
            "link": ["https://example.com"],
            "check_hint": 42,
            "last_checked": "20261204",        # no dashes
        }
        for key, value in cases.items():
            with self.subTest(key=key):
                errors = self.errors(self.pending(**{key: value}))
                self.assertEqual(len(errors), 1, errors)
                self.assertIn(f"'{key}' is {value!r}", errors[0])

    def test_unquoted_date_and_time_is_not_a_date(self):
        # YAML reads an unquoted 2026-12-04 10:00:00 as a date *with* a time, which isn't YYYY-MM-DD.
        when = datetime(2026, 12, 4, 10, 0)
        errors = self.errors(self.pending(last_checked=when))
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("'last_checked'", errors[0])

    def test_company_that_is_not_text(self):
        for company in (1234, ["Acme"], True, "   "):
            with self.subTest(company=company):
                errors = self.errors(self.pending(company=company, coming_soon="waiting",
                                                  link="https://example.com", check_hint="Look."))
                self.assertEqual(len(errors), 1, errors)
                self.assertTrue(errors[0].startswith("pending #1 (?)"), errors)

    def test_blank_values_count_as_missing(self):
        errors = self.errors(self.pending(coming_soon="waiting", link="https://", check_hint="   "))
        self.assertEqual(len(errors), 2, errors)
        self.assertIn("'link' is 'https://'", errors[0])
        self.assertIn("missing 'check_hint'", errors[1])

    def test_unknown_field(self):
        errors = self.errors(self.pending(status="upcoming"))
        self.assertEqual(len(errors), 1)
        self.assertIn("unknown field 'status'", errors[0])

    def test_http_link_is_rejected(self):
        errors = self.errors(self.pending(link="http://example.com"))
        self.assertIn("pending #1 (Test Co): 'link' is 'http://example.com', expected a link starting with https://",
                      errors)

    def test_bad_values(self):
        errors = self.errors(self.pending(category="sales", international="maybe", country="NZ",
                                          last_checked="4 Dec 2026", coming_soon="soon"))
        joined = "\n".join(errors)
        for field in ("category", "international", "country", "last_checked", "coming_soon"):
            self.assertIn(f"'{field}' is", joined)
        self.assertEqual(len(errors), 5)

    def test_unquoted_yes_no_is_accepted(self):
        # YAML reads an unquoted no as False.
        self.assertEqual(self.errors(self.pending(international=False)), [])

    def test_shown_entry_needs_link_and_hint(self):
        errors = self.errors(self.pending(coming_soon="adding"))
        self.assertEqual(len(errors), 2)
        self.assertIn("missing 'link'", errors[0])
        self.assertIn("missing 'check_hint'", errors[1])

    def test_entry_that_is_not_a_mapping(self):
        self.assertIn("pending #1: expected an entry with fields", self.errors("Fonterra")[0])

    def test_all_errors_are_collected(self):
        errors = self.errors(self.pending(company=None), self.pending(category="sales"))
        self.assertEqual([e.split(":")[0] for e in errors], ["pending #1 (?)", "pending #2 (Test Co)"])


if __name__ == "__main__":
    unittest.main()
