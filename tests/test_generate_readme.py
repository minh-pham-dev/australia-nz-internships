"""Tests for scripts/generate_readme.py.

Run from the repo root:
    python3 -m unittest discover tests
"""

from __future__ import annotations

import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

import yaml

from helpers import gen, make_listing, make_raw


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
        return next(line for line in gen.build_section(listings).splitlines() if " program" in line and " open now" in line)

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


class QuickAnswerTest(unittest.TestCase):
    """The lines above the tables name who accepts international students and what is open."""

    def test_only_yes_programs_are_named(self):
        text = gen.build_quick_answer([make_listing(company="B Co", international="yes"),
                                       make_listing(company="A Co", international="yes"),
                                       make_listing(company="C Co", international="conditional")])[0]
        self.assertTrue(text.endswith("[A Co](#program-a-co) · [B Co](#program-b-co)"), text)

    def test_nothing_open_yet(self):
        self.assertIn("**Open now:** none yet.", "\n".join(gen.build_quick_answer([make_listing(status="not_open")])))

    def test_everything_closed_does_not_say_yet(self):
        text = "\n".join(gen.build_quick_answer([make_listing(status="closed")]))
        self.assertIn("**Open now:** none right now.", text)
        self.assertNotIn("yet", text)


class RowLayoutTest(unittest.TestCase):
    def test_international_and_applications_come_right_after_company(self):
        cells = make_listing().to_row().split(" | ")
        self.assertEqual(len(cells), 6)
        self.assertIn("<b>", cells[1])
        self.assertIn("Not open yet", cells[2])

    def test_duration_is_under_the_role_only_when_known(self):
        self.assertIn("<sub>12 weeks</sub>", make_listing(duration="12 weeks").role_cell())
        self.assertNotIn("Not stated", make_listing(duration="Not stated").role_cell())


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
                            eligibility="Quote.", source="https://example.com/ad", notes="Note.",
                            check_log=["2026-12-01 rechecked: no ad.", "2026-12-04 rechecked in a browser: still none.",
                                       "2026-12-04 decided: keep waiting."])
        self.assertEqual(self.errors(item), [])

    def test_bad_check_log(self):
        cases = {
            "not a list": "2026-12-01 rechecked: no ad.",
            "no date": ["rechecked: no ad."],
            "unknown word": ["2026-12-01 looked: no ad."],
            "nothing found": ["2026-12-01 rechecked: "],
            "newest first": ["2026-12-04 rechecked: b.", "2026-12-01 rechecked: a."],
            "not text": [{"date": "2026-12-01"}],
        }
        for label, value in cases.items():
            with self.subTest(label):
                errors = self.errors(self.pending(check_log=value))
                self.assertEqual(len(errors), 1, errors)
                self.assertIn("'check_log' ", errors[0])
                self.assertIn("oldest first", errors[0])

    def test_check_log_errors_name_the_line_and_the_reason(self):
        with patch.object(gen, "today", return_value=date(2026, 12, 8)):
            log = ["2026-12-01 rechecked: a.", "2027-12-04 rechecked: typo in the year."]
            self.assertEqual(self.errors(self.pending(check_log=log)), [
                "pending #1 (Test Co): 'check_log' line 2 is '2027-12-04 rechecked: typo in the year.', which is in "
                "the future, expected today or earlier (typo in the year?)"])
            self.assertEqual(self.errors(self.pending(check_log=["2026-12-09 rechecked: NZ morning."])), [])
            self.assertIn("line 1 is '2026-02-30 rechecked: x.', expected a real date",
                          self.errors(self.pending(check_log=["2026-02-30 rechecked: x."]))[0])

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
            self.assertEqual(gen.main([]), 1)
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

    def test_company_that_would_break_its_link(self):
        errors = self.errors(self.pending(company="Acme [AU]"))
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("expected a name without [ ] < >", errors[0])
        self.assertEqual(self.errors(self.pending(company="Fisher & Paykel Healthcare")), [])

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
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith(
            "pending #1 (Test Co): 'link' is 'http://example.com', expected a link starting with https://"))

    def test_bad_values(self):
        errors = self.errors(self.pending(category="sales", international="maybe", country="NZ",
                                          last_checked="4 Dec 2026", coming_soon="soon"))
        joined = "\n".join(errors)
        for field in ("category", "international", "country", "last_checked", "coming_soon"):
            self.assertIn(f"'{field}' is", joined)
        self.assertEqual(len(errors), 5)

    def test_unquoted_yes_no_is_accepted(self):
        # The strict loader keeps an unquoted no as the text "no" (plain YAML would give False).
        item = yaml.load("international: no\nsponsorship: yes\n", Loader=gen.StrictLoader)
        self.assertEqual(item, {"international": "no", "sponsorship": "yes"})
        self.assertEqual(self.errors(self.pending(**item)), [])

    def test_line_break_in_company(self):
        errors = self.errors(self.pending(company="Test\nCo"))
        self.assertEqual(len(errors), 1)
        self.assertIn("'company' has a line break", errors[0])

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


GOOD_README = "\n".join([
    "# Title", "<!-- UPDATED:START -->", "old", "<!-- UPDATED:END -->",
    "<!-- LISTINGS:START -->", "old", "<!-- LISTINGS:END -->",
    "<!-- COMING:START -->", "old", "<!-- COMING:END -->", "Footer",
])
GOOD_LISTINGS = """\
listings:
  - company: Test Co
    role: Software Intern
    category: software
    country: [AU]
    locations: [Sydney]
    careers_page: https://example.com/careers
    study_year: Penultimate year
    duration: "12 weeks"
    status: not_open
    expected_open: "Not announced"
    last_round: "2026/27"
    international: "no"
    summary: "Only citizens could apply."
    eligibility: "You must be a citizen."
    source: https://example.com/ad
    source_note: "Test Co careers site"
    last_checked: "2026-12-01"
"""
GOOD_PENDING = """\
pending:
- company: Later Co
  category: data
  coming_soon: waiting
  link: https://example.com/jobs
  check_hint: Search 'intern'.
  needs_human_check: No ad yet.
"""


class MainTest(unittest.TestCase):
    """Items 5, 11, 12: main() lists every problem and exits 1 instead of crashing, and writes nothing."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        self.files = {"listings": self.folder / "listings.yml", "pending": self.folder / "pending.yml",
                      "readme": self.folder / "README.md"}
        for patcher in (patch.object(gen, "DATA_FILE", self.files["listings"]),
                        patch.object(gen, "PENDING_FILE", self.files["pending"]),
                        patch.object(gen, "README_FILE", self.files["readme"])):
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_main(self, listings=GOOD_LISTINGS, pending=GOOD_PENDING, readme=GOOD_README, argv=()):
        for key, text in (("listings", listings), ("pending", pending), ("readme", readme)):
            if text is not None:
                self.files[key].write_text(text, encoding="utf-8")
        output = io.StringIO()
        with redirect_stdout(output):
            code = gen.main(list(argv))
        return code, output.getvalue()

    def test_good_data_check_passes_and_writes_nothing(self):
        code, output = self.run_main(argv=["--check"])
        self.assertEqual((code, output.strip()), (0, "OK: 1 listings and 1 pending entries are valid."))
        self.assertEqual(self.files["readme"].read_text(encoding="utf-8"), GOOD_README)

    def test_good_data_rebuild_fills_every_marker(self):
        with patch.object(gen, "today", return_value=date(2026, 12, 8)):
            code, _ = self.run_main()
        readme = self.files["readme"].read_text(encoding="utf-8")
        self.assertEqual(code, 0)
        self.assertNotIn("old", readme)
        self.assertIn("**Test Co**", readme)
        self.assertIn("[Later Co](https://example.com/jobs)", readme)
        self.assertIn("Last updated: 1 December 2026", readme)
        self.assertTrue(readme.startswith("# Title") and readme.endswith("Footer"))

    def assert_fails_without_writing(self, expected_message, **files):
        code, output = self.run_main(**files)
        self.assertEqual(code, 1, output)
        self.assertIn(expected_message, output)
        if self.files["readme"].exists():
            self.assertEqual(self.files["readme"].read_text(encoding="utf-8"), files.get("readme", GOOD_README))
        return output

    def test_broken_yaml(self):
        self.assert_fails_without_writing("listings.yml: not valid YAML", listings="listings:\n  - company: [unclosed\n")

    def test_file_not_utf8(self):
        self.files["pending"].write_bytes(b"pending:\n- company: Caf\xe9\n")
        self.assert_fails_without_writing("pending.yml: not saved as UTF-8 text", pending=None)

    def test_readme_not_utf8(self):
        self.files["readme"].write_bytes(GOOD_README.encode("utf-8") + b"\xff\xfe")
        code, output = self.run_main(readme=None)
        self.assertEqual(code, 1, output)
        self.assertIn("README.md: not saved as UTF-8 text", output)
        self.assertTrue(self.files["readme"].read_bytes().endswith(b"\xff\xfe"))  # left as it was

    def test_company_in_both_files(self):
        pending = GOOD_PENDING.replace("company: Later Co", "company: test co")
        self.assert_fails_without_writing("pending #1 (test co): 'company' is also in listings.yml (#1)",
                                          pending=pending)

    def test_impossible_unquoted_date(self):
        listings = GOOD_LISTINGS.replace('last_checked: "2026-12-01"', "last_checked: 2026-02-30")
        self.assert_fails_without_writing("listings.yml: an unquoted date isn't a real date", listings=listings)

    def test_missing_file(self):
        self.assert_fails_without_writing("pending.yml: can't read the file", pending=None)

    def test_listings_is_not_a_list(self):
        self.assert_fails_without_writing("'listings' is str, expected a list", listings="listings: nothing here\n")

    def test_file_is_not_a_mapping(self):
        self.assert_fails_without_writing("expected the file to start with 'listings:'", listings="- just a list\n")

    def test_no_listings(self):
        self.assert_fails_without_writing("no listings found", listings="listings: []\n")

    def test_entry_is_not_a_mapping(self):
        self.assert_fails_without_writing("#2: expected an entry with fields", listings=GOOD_LISTINGS + "  - Atlassian\n")

    def test_missing_marker(self):
        readme = GOOD_README.replace("<!-- COMING:END -->", "")
        self.assert_fails_without_writing("'<!-- COMING:END -->' 0 time(s)", readme=readme)

    def test_markers_in_wrong_order(self):
        readme = GOOD_README.replace("<!-- LISTINGS:START -->", "@@").replace("<!-- LISTINGS:END -->",
                                                                              "<!-- LISTINGS:START -->")
        readme = readme.replace("@@", "<!-- LISTINGS:END -->")
        self.assert_fails_without_writing("'<!-- LISTINGS:END -->' comes before", readme=readme)

    def test_errors_from_every_file_are_listed_together(self):
        output = self.assert_fails_without_writing(
            "not valid YAML", pending="pending: [unclosed\n",
            listings=GOOD_LISTINGS.replace("category: software", "category: sales"),
            readme=GOOD_README.replace("<!-- UPDATED:START -->", ""))
        self.assertIn("'category' is 'sales'", output)
        self.assertIn("'<!-- UPDATED:START -->' 0 time(s)", output)

    def test_typo_in_top_level_key(self):
        # Before, "pendng:" silently emptied the Coming soon section.
        self.assert_fails_without_writing("pending.yml: expected the file to start with 'pending:', found ['pendng']",
                                          pending=GOOD_PENDING.replace("pending:", "pendng:"))

    def test_extra_top_level_key(self):
        self.assert_fails_without_writing("unknown top-level key(s) ['extra']", pending=GOOD_PENDING + "extra: 1\n")

    def test_explicitly_empty_pending_is_fine(self):
        code, output = self.run_main(pending="pending:\n", argv=["--check"])
        self.assertEqual(code, 0, output)

    def test_duplicate_key_in_data(self):
        self.assert_fails_without_writing("found the key 'status' twice",
                                          listings=GOOD_LISTINGS + "    status: open\n")

    def test_overlapping_markers(self):
        # UPDATED sits inside LISTINGS: each pair is fine on its own, but the rebuild would crash.
        readme = "\n".join(["<!-- LISTINGS:START -->", "<!-- UPDATED:START -->", "<!-- UPDATED:END -->",
                            "<!-- LISTINGS:END -->", "<!-- COMING:START -->", "<!-- COMING:END -->"])
        self.assert_fails_without_writing("'<!-- UPDATED:START -->' is inside '<!-- LISTINGS:START -->'", readme=readme)

    def test_marker_text_in_the_data_is_never_written(self):
        # The field checks reject < and >, so marker text is caught before the build...
        listings = GOOD_LISTINGS.replace('"Only citizens could apply."', '"Only citizens. <!-- COMING:START -->"')
        self.assert_fails_without_writing("'summary' has < >", listings=listings)
        # ...and if anything still put one into the built README, the last check stops the write.
        with patch.object(gen, "build_readme", return_value=GOOD_README + "\n<!-- COMING:START -->\n"):
            self.assert_fails_without_writing("Data errors (some text in the data looks like a README marker "
                                              "comment):\n  the rebuilt README.md: found")

    def test_typo_in_option_stops_before_anything_runs(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
            gen.main(["--chek"])
        self.assertEqual(stop.exception.code, 2)
        self.assertFalse(self.files["readme"].exists())


class ListingMessagesTest(unittest.TestCase):
    """Item 11: each message names the listing, the field and what was expected; odd types are errors."""

    def test_missing_field_says_what_is_expected(self):
        self.assertEqual(make_listing(role=None).errors,
                         ["#1 (Test Co): missing 'role', expected the program or role name"])

    def test_blank_text_counts_as_missing(self):
        self.assertIn("missing 'summary'", make_listing(summary="   ").errors[0])

    def test_too_long_text_gives_the_length(self):
        errors = make_listing(summary="x" * 121, other_requirements="y" * 130).errors
        self.assertEqual(errors, ["#1 (Test Co): 'summary' is 121 characters, expected 120 or fewer",
                                  "#1 (Test Co): 'other_requirements' is 130 characters, expected 120 or fewer"])

    def test_exactly_120_characters_is_allowed(self):
        self.assertEqual(make_listing(summary="x" * 120).errors, [])

    def test_wrong_types_are_errors_not_crashes(self):
        cases = {"country": [["AU"]], "locations": "Sydney", "summary": ["a", "b"], "role": {"a": 1}}
        for key, value in cases.items():
            with self.subTest(key=key):
                errors = make_listing(**{key: value}).errors
                self.assertEqual(len(errors), 1, errors)
                self.assertIn(f"'{key}' is {value!r}", errors[0])

    def test_unknown_country_code(self):
        self.assertEqual(make_listing(country=["AU", "UK"]).errors, ["#1 (Test Co): 'country' has 'UK', expected AU or NZ"])

    def test_bad_link_and_date(self):
        errors = make_listing(source="http://example.com", last_checked="1 Dec 2026").errors
        self.assertEqual(errors, [f"#1 (Test Co): 'source' is 'http://example.com', expected {gen.LINK_HINT}",
                                  "#1 (Test Co): 'last_checked' is '1 Dec 2026', expected a date as YYYY-MM-DD"])

    def test_links_that_would_break_markdown_or_html(self):
        for link in ("https://example.com/my careers", 'https://example.com/"x"', "https://example.com/<a>",
                     "https://example.com/a|b", "https://"):
            with self.subTest(link=link):
                self.assertEqual(len(make_listing(careers_page=link).errors), 1)

    def test_line_break_in_shown_text(self):
        for key, value in (("summary", "Line one.\nLine two."), ("role", "Intern\r\n"), ("locations", ["Syd\nney"])):
            with self.subTest(key=key):
                errors = make_listing(**{key: value}).errors
                self.assertEqual(errors, [f"#1 (Test Co): '{key}' has a line break, expected one line "
                                          "(it would split the table row)"])

    def test_characters_that_break_a_cell(self):
        cases = (("summary", "Yes | no", "|"), ("company", "<b>Co</b>", "< >"), ("locations", ["Sydney", "a>b"], ">"))
        for key, value, shown in cases:
            with self.subTest(key=key):
                errors = make_listing(**{key: value}).errors
                self.assertEqual(errors, [f"#1 ({value if key == 'company' else 'Test Co'}): '{key}' has {shown}, "
                                          "expected text without | < > (they break the README table)"])

    def test_ampersand_is_fine(self):
        self.assertEqual(make_listing(role="Internship & Scholarship").errors, [])

    def test_line_break_in_hidden_text_is_fine(self):
        self.assertEqual(make_listing(eligibility="Line one.\nLine two.", notes="a\nb").errors, [])

    def test_errors_is_not_a_field_you_can_write(self):
        raw = make_raw()
        raw["errors"] = "hello"
        self.assertEqual(gen.Listing.from_dict(raw, 0).errors,
                         ["#1 (Test Co): unknown field 'errors' (typo?), expected a field listed at the top of listings.yml"])

    def test_unknown_needs_a_bracketed_note(self):
        self.assertEqual(make_listing(international="unknown", eligibility="(No work-rights wording.)").errors, [])
        errors = make_listing(international="unknown", eligibility="You must be a citizen.").errors
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("expected a note in brackets when 'international' is unknown", errors[0])

    def test_note_with_spaces_around_it_is_fine_but_empty_brackets_are_not(self):
        self.assertEqual(make_listing(international="unknown", eligibility=" (No wording.)\n").errors, [])
        self.assertEqual(len(make_listing(international="unknown", eligibility="( )").errors), 1)

    def test_bracketed_note_only_for_unknown(self):
        errors = make_listing(international="no", eligibility="(Citizens only, I think.)").errors
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("'eligibility' is a note in brackets", errors[0])

    def test_unknown_keys_of_mixed_types_dont_crash(self):
        # YAML reads an unquoted 2027: key as a number, which can't be sorted together with text.
        raw = make_raw()
        raw[2027] = "x"
        raw["typo"] = "y"
        errors = gen.Listing.from_dict(raw, 0).errors
        self.assertEqual(len(errors), 2)
        self.assertIn("unknown field '2027'", errors[0])


class StrictLoaderTest(unittest.TestCase):
    """Review of item 5: the YAML loader never changes or drops data silently."""

    def load(self, text):
        return yaml.load(text, Loader=gen.StrictLoader)

    def test_yes_no_on_off_stay_text(self):
        self.assertEqual(self.load("a: no\nb: on\nc: off\nd: true\n"), {"a": "no", "b": "on", "c": "off", "d": "true"})

    def test_off_is_not_a_valid_international_value(self):
        self.assertIn("'international' is 'off'", make_listing(**self.load("international: off")).errors[0])

    def test_numbers_and_dates_still_load(self):
        self.assertEqual(self.load("n: 12\nd: 2026-12-01\n"), {"n": 12, "d": date(2026, 12, 1)})

    def test_duplicate_key_is_an_error(self):
        with self.assertRaises(yaml.YAMLError) as caught:
            self.load("- company: A\n  status: open\n  status: closed\n")
        self.assertIn("found the key 'status' twice", str(caught.exception))

    def test_duplicate_top_level_block_is_an_error(self):
        with self.assertRaises(yaml.YAMLError):
            self.load("listings:\n- company: A\nlistings:\n- company: B\n")


class DuplicateCompanyTest(unittest.TestCase):
    """Each company once per file and not in both: the name is also the row's link anchor."""

    def test_no_duplicates(self):
        listings = [make_listing(company="PwC Australia"), make_listing(company="PwC New Zealand")]
        self.assertEqual(gen.check_duplicates(listings, [{"company": "Later Co"}]), [])

    def test_same_company_twice_in_listings(self):
        listings = [make_listing(company="Trade Me"), make_listing(), make_listing(company="trade-me")]
        errors = gen.check_duplicates(listings, [])
        self.assertEqual(len(errors), 1, errors)
        self.assertTrue(errors[0].startswith("#3 (trade-me): 'company' is also used by #1"), errors)

    def test_same_company_twice_in_pending(self):
        errors = gen.check_duplicates([], [{"company": "Later Co"}, {"company": "LATER CO"}])
        self.assertEqual(errors, ["pending #2 (LATER CO): 'company' is also used by pending #1, "
                                  "expected each company once in pending.yml"])

    def test_company_in_both_files(self):
        errors = gen.check_duplicates([make_listing(company="Canva")], [{"company": "Canva "}])
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("'company' is also in listings.yml (#1)", errors[0])

    def test_names_in_other_languages_and_symbols(self):
        listings = [make_listing(company="東京"), make_listing(company="大阪"), make_listing(company="C++"),
                    make_listing(company="C#"), make_listing(company="!!!")]
        self.assertEqual(gen.check_duplicates(listings, []), [
            "#4 (C#): 'company' is also used by #3, expected each company once in listings.yml "
            "(give two programs different names, e.g. 'PwC Australia' and 'PwC New Zealand')",
            "#5 (!!!): 'company' is '!!!', expected a name with letters or numbers"])

    def test_missing_or_odd_companies_are_left_to_the_other_checks(self):
        self.assertEqual(gen.check_duplicates([make_listing(company="")], [{"company": 12}, "x", {}]), [])


class DateSanityTest(unittest.TestCase):
    """A date in the future, or an ad closing before it was posted, is probably a typo."""

    def setUp(self):
        patcher = patch.object(gen, "today", return_value=date(2026, 12, 8))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_future_last_checked_and_posted(self):
        errors = make_listing(last_checked="2027-12-08").errors
        self.assertEqual(errors, ["#1 (Test Co): 'last_checked' is '2027-12-08', which is in the future, "
                                  "expected today or earlier (typo in the year?)"])
        open_round = {"status": "open", "apply_link": "https://example.com/apply", "posted": "2027-12-01"}
        self.assertIn("'posted' is '2027-12-01', which is in the future", make_listing(**open_round).errors[0])

    def test_one_day_ahead_is_allowed_for_new_zealand(self):
        self.assertEqual(make_listing(last_checked="2026-12-09").errors, [])
        self.assertEqual(len(make_listing(last_checked="2026-12-10").errors), 1)

    def test_closes_before_posted(self):
        listing = make_listing(status="open", apply_link="https://example.com/apply",
                               posted="2026-12-01", closes="2026-11-30")
        self.assertEqual(listing.errors, ["#1 (Test Co): 'closes' is '2026-11-30', before 'posted' ('2026-12-01'), "
                                          "expected a closing date on or after the posting date"])
        self.assertEqual(make_listing(status="open", apply_link="https://example.com/apply",
                                      posted="2026-12-01", closes="2026-12-01").errors, [])

    def test_future_closing_date_is_fine(self):
        self.assertEqual(make_listing(status="open", apply_link="https://example.com/apply",
                                      posted="2026-12-01", closes="2027-03-01").errors, [])

    def test_pending_future_last_checked(self):
        item = {"company": "Later Co", "category": "data", "coming_soon": "hidden",
                "needs_human_check": "No program found.", "last_checked": date(2027, 12, 4)}
        errors = gen.validate_pending([item])
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("'last_checked' is '2027-12-04', which is in the future", errors[0])


if __name__ == "__main__":
    unittest.main()
