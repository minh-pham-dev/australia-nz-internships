"""Build the README tables from data/listings.yml and data/pending.yml.

Run from the repo root:
    python3 scripts/generate_readme.py --check  # only validate the data (run this locally)
    python3 scripts/generate_readme.py          # rewrite README.md (the GitHub Action does this)
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parent.parent
# Dates like "closes" and "posted" are Australian/NZ dates, but the daily rebuild runs on a
# UTC server that is 10-11 hours behind. "Today" is always worked out in Sydney time.
TIMEZONE_NAME = "Australia/Sydney"
DATA_FILE = ROOT / "data" / "listings.yml"
PENDING_FILE = ROOT / "data" / "pending.yml"
README_FILE = ROOT / "README.md"
START_MARKER = "<!-- LISTINGS:START -->"
END_MARKER = "<!-- LISTINGS:END -->"
UPDATED_START = "<!-- UPDATED:START -->"
UPDATED_END = "<!-- UPDATED:END -->"
COMING_START = "<!-- COMING:START -->"
COMING_END = "<!-- COMING:END -->"

# Category key -> heading shown in the README (also sets the section order).
CATEGORIES = {
    "software": "Software & IT",
    "data": "Data & AI",
    "cyber": "Cyber Security",
    "quant": "Quant & Trading",
    "finance": "Banking & Finance",
    "consulting": "Accounting & Consulting",
    "engineering": "Engineering",
    "design": "Product & Design",
    "business": "Business & Other",
}
COUNTRIES = {"AU", "NZ"}
ALLOWED = {
    "category": set(CATEGORIES),
    "status": {"not_open", "open", "closed"},
    "international": {"yes", "no", "conditional", "unknown"},
    "sponsorship": {"yes", "no", "unknown"},  # optional field
}
# The round people are applying for now. Change it once a year (see data/CLAUDE.md, "New round").
CURRENT_ROUND = "2027/28"
SUMMARY_MAX = 120  # one or two short sentences shown when the cell is clicked; 120 characters or fewer
# listings.yml required fields. Each maps to a hint shown when it's missing (the full list is in the file's header).
REQUIRED = {
    "company": "the company name",
    "role": "the program or role name",
    "category": f"one of {sorted(CATEGORIES)}",
    "country": "a list of AU and/or NZ, e.g. [AU]",
    "locations": "a list of cities, e.g. [Sydney]",
    "careers_page": "the company's careers page for this program (https://)",
    "study_year": 'who can apply, e.g. "Penultimate year"',
    "duration": 'how long it runs, e.g. "12 weeks", or "Not stated"',
    "status": f"one of {sorted(ALLOWED['status'])}",
    "expected_open": 'when the round should open, e.g. "Feb–Jun 2027" or "Not announced"',
    "last_round": 'the round the eligibility quote is from, e.g. "2026/27"',
    "international": f"one of {sorted(ALLOWED['international'])}",
    "summary": f"the rule in plain English, {SUMMARY_MAX} characters or fewer",
    "eligibility": "the exact wording copied from the source",
    "source": "the link where that wording can be read now (https://)",
    "source_note": 'a short label for the source, e.g. "Atlassian careers site"',
    "last_checked": 'the day the source was last checked, as "YYYY-MM-DD"',
}
URL_FIELDS = ("careers_page", "source", "apply_link", "interest_link")
COMING_SOON_STATES = {"waiting", "adding", "hidden"}
SHOWN_STATES = {"waiting", "adding"}  # the states listed in the README's "Coming soon" section
# pending.yml fields. Each required field maps to a hint shown when it's missing.
PENDING_REQUIRED = {
    "company": "the company name",
    "category": f"one of {sorted(CATEGORIES)}",
    "coming_soon": f"one of {sorted(COMING_SOON_STATES)}",
    "needs_human_check": "why it isn't in listings.yml yet",
}
# Optional draft fields use the same names and formats as listings.yml, so an entry can move there as it is.
PENDING_OPTIONAL = ("link", "check_hint", "last_checked", "role", "country", "locations", "expected_open",
                    "international", "sponsorship", "eligibility", "source", "notes", "check_log")
LIST_FIELDS = ("country", "locations")
# One check_log line: the date, what was done, then what was found, e.g. "2026-12-04 rechecked: no new ad."
CHECK_LOG_ENTRY = re.compile(r"(\d{4}-\d{2}-\d{2}) (rechecked|rechecked in a browser|decided): \S.*", re.S)
CHECK_LOG_HINT = ('a list of lines like "2026-12-04 rechecked: what you found" '
                  '(or "rechecked in a browser:" / "decided:"), oldest first')
# Fields shown inside a README table row; a line break in any of them would split the row.
# Characters that break a README table cell or its HTML: | ends the cell, < and > start or end a tag.
CELL_BREAKERS = "|<>"
SHOWN_TEXT_FIELDS = ("company", "role", "study_year", "locations", "duration", "expected_open", "last_opened",
                     "last_round", "summary", "other_requirements")
STATUS_ORDER = {"open": 0, "not_open": 1, "closed": 2}

INTERNATIONAL_ICON = {"yes": "✅ Yes", "no": "❌ No", "conditional": "⚠️ Depends", "unknown": "❓ Not stated"}
# Icon + label for the Applications cell, so open rows are easy to spot in a wide table.
STATUS_ICON = {"open": "🟢 **Open now**", "not_open": "⏳ Not open yet", "closed": "🔒 Closed"}


def is_blank(value: object) -> bool:
    """True for a missing value: None, an empty list, or text that is empty or only spaces."""
    return value is None or value == [] or (isinstance(value, str) and not value.strip())


LINK_HINT = 'a link starting with https:// with no spaces or "<>| characters'


def is_link(value: object) -> bool:
    """True for an https:// link that can't break the Markdown or HTML it's placed in."""
    return isinstance(value, str) and re.fullmatch(r'https://[^\s"<>|]+', value) is not None


def latest_allowed_date() -> date:
    """The newest date a check or an ad can have: today in Sydney, plus one day, because
    New Zealand is a few hours ahead and its "today" can already be Sydney's tomorrow."""
    return today() + timedelta(days=1)


def future_date_error(name: str, key: str, value: object) -> str | None:
    """An error if a YYYY-MM-DD date (text or a YAML date) is in the future, e.g. a typo in the year."""
    when = value if isinstance(value, date) else date.fromisoformat(str(value))
    if when > latest_allowed_date():
        return f"{name}: '{key}' is '{when}', which is in the future, expected today or earlier (typo in the year?)"
    return None


def is_iso_date(value: object) -> bool:
    """True for a real date written exactly as YYYY-MM-DD (YAML may already have read it as a date)."""
    if isinstance(value, date):
        return not isinstance(value, datetime)  # an unquoted "2026-12-04 10:00" has a time too
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        date.fromisoformat(value)  # rejects impossible dates like 2026-02-30
    except ValueError:
        return False
    return True


def today(now: datetime | None = None) -> date:
    """Today's date in Sydney. Pass `now` (any time zone) only in tests.

    The time zone is loaded here, not at import, so `--check` still works on Windows,
    which has no built-in time zone data (only the rebuild needs it).
    """
    zone = ZoneInfo(TIMEZONE_NAME)
    return (now or datetime.now(zone)).astimezone(zone).date()


@dataclass
class Listing:
    company: str
    role: str
    category: str
    country: list[str]
    locations: list[str]
    careers_page: str
    study_year: str
    duration: str
    status: str
    expected_open: str
    last_round: str
    international: str
    summary: str
    eligibility: str
    source: str
    source_note: str
    last_checked: str
    sponsorship: str = "unknown"  # kept in the data, not shown: students already here don't need it for internships
    apply_link: str = ""
    interest_link: str = ""  # official "register your interest" form for the next round, shown until it opens
    closes: str = ""
    posted: str = ""  # "YYYY-MM-DD" the live ad went up; shown as its age
    last_round_dates: str = ""
    last_opened: str = ""
    study_year_detail: str = ""
    other_requirements: str = ""  # shown on click, e.g. "Credit average of 65 WAM"
    notes: str = ""
    errors: list[str] = field(default_factory=list, repr=False)

    @classmethod
    def from_dict(cls, raw: object, index: int) -> "Listing":
        """Build a Listing from one YAML entry. Problems are collected in `listing.errors`, never raised."""
        if not isinstance(raw, dict):
            listing = cls(**{key: [] if key in LIST_FIELDS else "" for key in REQUIRED})
            listing.errors = [f"#{index + 1}: expected an entry with fields (company: ..., role: ...), got {raw!r}"]
            return listing
        name = f"#{index + 1} ({raw.get('company') or '?'})"
        errors = [f"{name}: missing '{key}', expected {hint}" for key, hint in REQUIRED.items() if is_blank(raw.get(key))]
        # "errors" is where this class keeps its own messages, so it isn't a field you can write in the YAML.
        unknown = set(raw) - (set(cls.__dataclass_fields__) - {"errors"})
        # key=str: YAML can read an unquoted key like 2027: as a number, which can't be sorted with text.
        errors += [f"{name}: unknown field '{key}' (typo?), expected a field listed at the top of listings.yml"
                   for key in sorted(unknown, key=str)]

        values = {}
        for key in cls.__dataclass_fields__:
            if key == "errors" or is_blank(raw.get(key)):
                continue
            value = raw[key]
            if key in LIST_FIELDS:
                if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
                    errors.append(f"{name}: '{key}' is {value!r}, expected {REQUIRED[key]}")
                    continue
                values[key] = value
            elif isinstance(value, (list, dict)):
                errors.append(f"{name}: '{key}' is {value!r}, expected text")
            else:
                values[key] = str(value)  # YAML may have turned dates into date objects, or text into a number
        for key in REQUIRED:
            values.setdefault(key, [] if key in LIST_FIELDS else "")

        listing = cls(**values)
        listing.errors = errors
        listing._validate(name)
        return listing

    def _validate(self, name: str) -> None:
        for key, allowed in ALLOWED.items():
            value = getattr(self, key)
            if value and value not in allowed:
                self.errors.append(f"{name}: '{key}' is '{value}', expected one of {sorted(allowed)}")
        for code in self.country:
            if code not in COUNTRIES:
                self.errors.append(f"{name}: 'country' has '{code}', expected AU or NZ")
        for key in URL_FIELDS:
            value = getattr(self, key)
            if value and not is_link(value):
                self.errors.append(f"{name}: '{key}' is '{value}', expected {LINK_HINT}")
        # "unknown" means the ad had no wording to copy, so its eligibility is a note in brackets instead.
        text = self.eligibility.strip()  # a block scalar (|) ends with a line break
        note = text.startswith("(") and text.endswith(")") and bool(text[1:-1].strip())
        if self.international == "unknown" and text and not note:
            self.errors.append(f"{name}: 'eligibility' is '{self.eligibility}', expected a note in brackets when "
                               f"'international' is unknown, e.g. \"(No work-rights wording in the ad.)\"")
        elif note and self.international in ALLOWED["international"] - {"unknown"}:
            self.errors.append(f"{name}: 'eligibility' is a note in brackets, expected the exact wording from the "
                               f"source (a note is only for international: unknown)")
        for key in SHOWN_TEXT_FIELDS:
            values = getattr(self, key)
            if any("\n" in value or "\r" in value for value in (values if isinstance(values, list) else [values])):
                self.errors.append(f"{name}: '{key}' has a line break, expected one line (it would split the table row)")
            found = sorted({ch for value in (values if isinstance(values, list) else [values])
                            for ch in value if ch in CELL_BREAKERS})
            if found:
                self.errors.append(f"{name}: '{key}' has {' '.join(found)}, expected text without | < > "
                                   f"(they break the README table)")
        for key in ("summary", "other_requirements"):
            length = len(getattr(self, key))
            if length > SUMMARY_MAX:
                self.errors.append(f"{name}: '{key}' is {length} characters, expected {SUMMARY_MAX} or fewer")
        if self.status == "open" and not self.apply_link:
            self.errors.append(f"{name}: status is 'open' but 'apply_link' is missing, expected the live ad's link")
        if self.status == "open" and not self.posted:
            self.errors.append(f"{name}: status is 'open' but 'posted' is missing, expected the date the ad went up")
        good = {}
        for key in ("last_checked", "closes", "posted"):
            value = getattr(self, key)
            if value and not is_iso_date(value):
                self.errors.append(f"{name}: '{key}' is '{value}', expected a date as YYYY-MM-DD")
            elif value:
                good[key] = date.fromisoformat(value)
        # A closing date can be in the future; a check or a posting date can't.
        for key in ("last_checked", "posted"):
            error = future_date_error(name, key, good[key]) if key in good else None
            if error:
                self.errors.append(error)
        if "closes" in good and "posted" in good and good["closes"] < good["posted"]:
            self.errors.append(f"{name}: 'closes' is '{self.closes}', before 'posted' ('{self.posted}'), "
                               f"expected a closing date on or after the posting date")

    @property
    def effective_status(self) -> str:
        """An open round counts as closed once its closing date has passed."""
        if self.status == "open" and self.closes and date.fromisoformat(self.closes) < today():
            return "closed"
        return self.status

    def age(self) -> str:
        """How long the live ad has been up, like Simplify's Age column. Only right if the README is rebuilt daily."""
        days = (today() - date.fromisoformat(self.posted)).days
        if days <= 0:
            return "Posted today"
        return f"Posted {days} day{'' if days == 1 else 's'} ago"

    def closes_text(self) -> str:
        d = date.fromisoformat(self.closes)
        return f"Closes {d.day} {d:%b %Y}"

    def round_cell(self) -> str:
        label = STATUS_ICON[self.effective_status]
        if self.effective_status == "open":
            closes = f"<br><sub>{self.closes_text()}</sub>" if self.closes else ""
            return f"{label}<br>{self.age()}{closes}"
        if self.effective_status == "closed":
            return label
        visible = f"{label}<br>Expected: {self.expected_open}"
        if not self.last_opened:
            return visible  # nothing more to say, so no click needed
        return f"<details><summary>{visible}</summary><br>Last round: {self.last_opened}</details>"

    def eligibility_cell(self) -> str:
        # Visible: the icon. Click: a plain-English summary and the source link.
        # The exact quote (eligibility) stays in the data file as proof for each summary,
        # along with last_round_dates, notes and source_note, but readers don't see them.
        origin = f"<sub>{self.last_round} round · <a href=\"{self.source}\">Source</a></sub>"
        # Bold label so it stands apart from the explanation that opens under it.
        label = f"<b>{INTERNATIONAL_ICON[self.international]}</b>"
        also = f"<br><b>Also needs:</b> {self.other_requirements}" if self.other_requirements else ""
        return f"<details><summary>{label}</summary><br>{self.summary}{also}<br>{origin}</details>"

    @property
    def row_anchor(self) -> str:
        """Anchor for this row, so the "Open now" line can jump straight to it."""
        return "program-" + "".join(ch if ch.isalnum() else "-" for ch in self.company.lower()).strip("-")

    def links_cell(self) -> str:
        careers = f"[Careers page]({self.careers_page})"
        if self.effective_status == "open":
            return f"**[Apply here]({self.apply_link})**<br>{careers}"
        if self.interest_link:
            return f"**[Register interest]({self.interest_link})**<br>{careers}"
        return careers

    def role_cell(self) -> str:
        """The role, with who can apply and how long it runs in small text under it."""
        details = [self.study_year] + ([] if self.duration == "Not stated" else [self.duration])
        return f"{self.role}<br>" + "<br>".join(f"<sub>{text}</sub>" for text in details)

    def to_row(self) -> str:
        flags = " / ".join(self.country)
        company = f"~~{self.company}~~" if self.effective_status == "closed" else f"**{self.company}**"
        # GitHub keeps <a name="..."> anchors, so links to #program-... land on this row.
        company = f'<a name="{self.row_anchor}"></a>{company}'
        # study_year_detail (last round's exact dates) stays in the data but isn't shown:
        # it describes last year's cohort and would confuse people applying this year.
        # The two cells people come for are right after the company: a phone only fits about three columns.
        cells = [
            company,
            self.eligibility_cell(),
            self.round_cell(),
            self.role_cell(),
            f"{flags}<br>{', '.join(self.locations)}",
            self.links_cell(),
        ]
        # The checks reject | in text and links, so no cell can split the row.
        return "| " + " | ".join(str(cell) for cell in cells) + " |"


class DataError(Exception):
    """A file can't be used at all: missing, not valid YAML, or the wrong shape."""


class StrictLoader(yaml.SafeLoader):
    """YAML's safe loader, with two changes so nothing is silently changed:

    - A key written twice in one entry (or two `listings:` blocks) is an error, not "last one wins".
    - yes/no/on/off/true/false stay as text. Plain YAML turns them into True/False, so
      `international: no` would arrive as False and `international: off` would quietly mean "no".
    """


StrictLoader.yaml_implicit_resolvers = {
    first: [(tag, regexp) for tag, regexp in resolvers if tag != "tag:yaml.org,2002:bool"]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def _construct_unique_mapping(loader: StrictLoader, node: yaml.MappingNode, deep: bool = False) -> dict:
    loader.flatten_mapping(node)
    seen = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in seen
        except TypeError:  # a list or mapping used as a key; the normal constructor reports it below
            continue
        if duplicate:
            raise yaml.constructor.ConstructorError(None, None, f"found the key {key!r} twice, expected it once",
                                                    key_node.start_mark)
        seen.add(key)
    return loader.construct_mapping(node, deep=deep)


StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_unique_mapping)


def read_entries(path: Path, key: str) -> list:
    """Read the list under `key:` in a YAML data file. Raises DataError with a readable message."""
    label = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise DataError(f"{label}: can't read the file ({error.strerror or error})") from error
    except UnicodeDecodeError as error:
        raise DataError(f"{label}: not saved as UTF-8 text ({error.reason} at byte {error.start}), "
                        "expected a UTF-8 file") from error
    try:
        raw = yaml.load(text, Loader=StrictLoader)
    except yaml.YAMLError as error:
        raise DataError(f"{label}: not valid YAML: {error}") from error
    except ValueError as error:
        # YAML reads an unquoted 2026-02-30 as a date, and Python refuses impossible dates.
        raise DataError(f"{label}: an unquoted date isn't a real date ({error}), "
                        'expected a real date, written in quotes like "2026-12-01"') from error
    if not isinstance(raw, dict) or key not in raw:
        found = sorted(map(str, raw)) if isinstance(raw, dict) else type(raw).__name__
        raise DataError(f"{label}: expected the file to start with '{key}:', found {found}")
    other_keys = sorted(map(str, set(raw) - {key}))
    if other_keys:
        raise DataError(f"{label}: unknown top-level key(s) {other_keys}, expected only '{key}:'")
    entries = raw[key]
    if entries is None:  # an explicit "pending:" with nothing under it means an empty list
        return []
    if not isinstance(entries, list):
        raise DataError(f"{label}: '{key}' is {type(entries).__name__}, expected a list of entries (each starting with '- ')")
    return entries


def load_listings(path: Path | None = None) -> list[Listing]:
    """All listings, each with its own `errors`. Raises DataError if the file can't be read."""
    return [Listing.from_dict(item, i) for i, item in enumerate(read_entries(path or DATA_FILE, "listings"))]


def anchor(heading: str) -> str:
    """GitHub-style anchor for a heading: lowercase, drop symbols, spaces become hyphens.

    The "&" is dropped but both spaces around it stay, so "Software & IT" becomes
    "software--it", which matches what GitHub generates.
    """
    text = "".join(ch for ch in heading.lower() if ch.isalnum() or ch in " -")
    return text.replace(" ", "-")


def build_quick_answer(listings: list[Listing]) -> list[str]:
    """The lines above the tables: who accepts international students, and what is open now.

    Every name links to its row, where the conditions are.
    """
    def links(items: list[Listing]) -> str:
        return " · ".join(f"[{l.company}](#{l.row_anchor})" for l in items)

    accepts = sorted((l for l in listings if l.international == "yes"), key=lambda l: l.company.lower())
    live = sorted((l for l in listings if l.effective_status == "open"), key=lambda l: l.posted, reverse=True)
    lines = []
    if accepts:
        lines += [f"**Accept international students, with conditions:** {links(accepts)}", ""]
    if live:
        now = links(live)
    elif any(l.effective_status == "not_open" for l in listings):
        now = "none yet. Each row shows when it is expected to open."
    else:  # every round has closed, so "yet" would be wrong
        now = "none right now."
    lines += [f"**Open now:** {now}", ""]
    return lines


def build_section(listings: list[Listing]) -> str:
    header = (
        f"| Company | International students? | Applications ({CURRENT_ROUND}) | Role | Location | Links |\n"
        "|---|---|---|---|---|---|"
    )
    count = lambda status: sum(l.effective_status == status for l in listings)
    # The parts must add up to the total, so closed programs are counted too (only shown when there are some).
    closed = f", {count('closed')} closed" if count("closed") else ""
    lines = [
        *build_quick_answer(listings),
        f"**{len(listings)} program{'' if len(listings) == 1 else 's'}**: {count('open')} open now, "
        f"{count('not_open')} not open yet{closed}.",
        "",
        "**International students?** ✅ Yes, often with conditions · ❌ No, citizens and permanent residents only · "
        "⚠️ Depends on your visa or work rights · ❓ Not stated in the ad. "
        "**Click an answer** to see the rule and its source.",
        "",
        "| Category | Programs |",
        "|---|---|",
    ]
    present = [key for key in CATEGORIES if any(l.category == key for l in listings)]
    for key in present:
        lines.append(f"| [{CATEGORIES[key]}](#{anchor(CATEGORIES[key])}) | {sum(l.category == key for l in listings)} |")
    lines.append("")
    for key in present:
        rows = sorted(
            (l for l in listings if l.category == key),
            key=lambda l: (STATUS_ORDER[l.effective_status], l.company.lower()),
        )
        lines += [f"### {CATEGORIES[key]}", "", header, *(l.to_row() for l in rows), ""]
    return "\n".join(lines).strip()


def load_pending(path: Path | None = None) -> list:
    """All pending entries, unchecked (see validate_pending). Raises DataError if the file can't be read."""
    return read_entries(path or PENDING_FILE, "pending")


def check_log_errors(name: str, log: object) -> list[str]:
    """Errors for a pending entry's check_log, naming the first bad line and what's wrong with it."""
    if not isinstance(log, list):
        return [f"{name}: 'check_log' is {log!r}, expected {CHECK_LOG_HINT}"]
    previous = ""
    for number, entry in enumerate(log, start=1):
        where = f"{name}: 'check_log' line {number} is {entry!r}"
        match = CHECK_LOG_ENTRY.fullmatch(entry) if isinstance(entry, str) else None
        if not match:
            return [f"{where}, expected {CHECK_LOG_HINT}"]
        when = match.group(1)
        if not is_iso_date(when):
            return [f"{where}, expected a real date as YYYY-MM-DD at the start"]
        # One day of slack: New Zealand's "today" can already be Sydney's tomorrow.
        if (date.fromisoformat(when) - today()).days > 1:
            return [f"{where}, which is in the future, expected today or earlier (typo in the year?)"]
        if when < previous:
            return [f"{where}, older than the line before it, expected the lines oldest first (add new ones at the end)"]
        previous = when
    return []


def validate_pending(items: list) -> list[str]:
    """Check pending.yml: required and known fields, allowed values, and that every company shown
    in "Coming soon" has a page to click and a hint for rechecking it."""
    errors = []
    known = set(PENDING_REQUIRED) | set(PENDING_OPTIONAL)
    choices = {**ALLOWED, "coming_soon": COMING_SOON_STATES}
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"pending #{i + 1}: expected an entry with fields (company: ..., category: ...), got {item!r}")
            continue
        company = item.get("company")
        name = f"pending #{i + 1} ({company.strip() if isinstance(company, str) and company.strip() else '?'})"
        errors += [f"{name}: missing '{key}', expected {hint}"
                   for key, hint in PENDING_REQUIRED.items() if is_blank(item.get(key))]
        errors += [f"{name}: unknown field '{key}' (typo?), expected a field listed at the top of pending.yml"
                   for key in sorted(set(item) - known, key=str)]

        for key, value in item.items():
            if key not in known or is_blank(value):
                continue  # already reported above
            if key in ("category", "coming_soon", "international", "sponsorship"):
                if not isinstance(value, str) or value not in choices[key]:
                    errors.append(f"{name}: '{key}' is {value!r}, expected one of {sorted(choices[key])}")
            elif key in LIST_FIELDS:
                ok = isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value)
                if key == "country" and ok and any(code not in COUNTRIES for code in value):
                    ok = False
                if not ok:
                    example = "a list of AU and/or NZ, e.g. [AU]" if key == "country" else "a list of cities, e.g. [Sydney]"
                    errors.append(f"{name}: '{key}' is {value!r}, expected {example}")
            elif key == "check_log":
                errors += check_log_errors(name, value)
            elif key == "last_checked":
                if not is_iso_date(value):
                    errors.append(f"{name}: 'last_checked' is {value!r}, expected a date as YYYY-MM-DD")
                elif error := future_date_error(name, "last_checked", value):
                    errors.append(error)
            elif not isinstance(value, str):
                errors.append(f"{name}: '{key}' is {value!r}, expected text")
            elif key in ("link", "source") and not is_link(value):
                errors.append(f"{name}: '{key}' is {value!r}, expected {LINK_HINT}")
            elif key == "company" and ("\n" in value or "\r" in value):
                errors.append(f"{name}: 'company' has a line break, expected one line (it's shown in Coming soon)")
            elif key == "company" and any(ch in value for ch in "[]<>"):
                errors.append(f"{name}: 'company' is {value!r}, expected a name without [ ] < > "
                              f"(it's shown as a link in Coming soon)")

        state = item.get("coming_soon")
        if isinstance(state, str) and state in SHOWN_STATES:
            if is_blank(item.get("link")):
                errors.append(f"{name}: shown in Coming soon but missing 'link', expected the page where its ad will appear")
            if is_blank(item.get("check_hint")):
                errors.append(f"{name}: shown in Coming soon but missing 'check_hint', expected how to read the link page")
    return errors


def build_coming_soon(items: list[dict]) -> str:
    """Two groups from pending.yml: waiting for new ads, and still being added.

    A company's name links to its page when pending.yml has a 'link' for it.
    """
    def label(d: dict) -> str:
        return f"[{d['company']}]({d['link']})" if d.get("link") else d["company"]

    names = lambda kind: " · ".join(
        label(d) for d in sorted((d for d in items if d.get("coming_soon") == kind), key=lambda d: d["company"].lower())
    )
    lines = []
    if names("waiting"):
        lines += ["**Waiting for new ads.** There's nothing current to check for these yet. "
                  f"They'll be added when their {CURRENT_ROUND} ads come out:", "", names("waiting"), ""]
    if names("adding"):
        lines += ["**Adding soon.** I'm checking these now. Want to help? See [CONTRIBUTING.md](CONTRIBUTING.md).",
                  "", names("adding")]
    return "\n".join(lines).strip()


MARKERS = [(UPDATED_START, UPDATED_END), (START_MARKER, END_MARKER), (COMING_START, COMING_END)]


def company_key(name: str) -> str:
    """How two company names are compared: like the row's anchor (letters and digits in any language),
    but a run of spaces or symbols counts as one, so "Trade Me" and "Trade - Me" are the same."""
    return re.sub(r"-+", "-", "".join(ch if ch.isalnum() else "-" for ch in name.casefold())).strip("-")


def check_duplicates(listings: list[Listing], pending: list) -> list[str]:
    """Each company is listed once per file, and not in both files.

    The company name is also the row's link anchor, so two programs from one company need
    different names, e.g. "PwC Australia" and "PwC New Zealand".
    """
    errors = []
    listed: dict[str, int] = {}
    for i, listing in enumerate(listings):
        key = company_key(listing.company)
        if not key:
            if listing.company.strip():  # a blank company is already reported as missing
                errors.append(f"#{i + 1} ({listing.company}): 'company' is '{listing.company}', "
                              f"expected a name with letters or numbers")
            continue
        if key in listed:
            errors.append(f"#{i + 1} ({listing.company}): 'company' is also used by #{listed[key] + 1}, "
                          f"expected each company once in listings.yml (give two programs different names, "
                          f"e.g. 'PwC Australia' and 'PwC New Zealand')")
        else:
            listed[key] = i
    waiting: dict[str, int] = {}
    for i, item in enumerate(pending):
        company = item.get("company") if isinstance(item, dict) else None
        key = company_key(company) if isinstance(company, str) else ""
        if not key:  # a missing or non-text company is already reported
            continue
        if key in waiting:
            errors.append(f"pending #{i + 1} ({company}): 'company' is also used by pending #{waiting[key] + 1}, "
                          f"expected each company once in pending.yml")
        else:
            waiting[key] = i
        if key in listed:
            errors.append(f"pending #{i + 1} ({company}): 'company' is also in listings.yml "
                          f"(#{listed[key] + 1}), expected it in only one file (remove it from pending.yml "
                          f"once it's in listings.yml)")
    return errors


def check_markers(text: str, label: str = "README.md") -> list[str]:
    """Every marker pair must appear exactly once, start before end, and pairs must not overlap,
    or the rebuild can't place the tables."""
    errors = []
    spans = []
    for start, end in MARKERS:
        counts = (text.count(start), text.count(end))
        if counts != (1, 1):
            errors.append(f"{label}: found '{start}' {counts[0]} time(s) and '{end}' {counts[1]} time(s), "
                          "expected each exactly once")
        elif text.index(start) > text.index(end):
            errors.append(f"{label}: '{end}' comes before '{start}', expected start first")
        else:
            spans.append((text.index(start), text.index(end), start, end))
    spans.sort()
    for (_, first_end, first_start_marker, first_end_marker), (second_start, _, second_start_marker, _) in zip(spans, spans[1:]):
        if second_start < first_end:
            errors.append(f"{label}: '{second_start_marker}' is inside '{first_start_marker}' ... '{first_end_marker}', "
                          "expected the marker pairs to be separate")
    return errors


def replace_between(text: str, start: str, end: str, content: str) -> str:
    """Swap whatever sits between two marker comments for new content. Run check_markers first."""
    before, rest = text.split(start, 1)
    _, after = rest.split(end, 1)
    return f"{before}{start}\n{content}\n{end}{after}"


def build_readme(readme: str, listings: list[Listing], pending: list[dict]) -> str:
    """The new README text. Only called after the data and the markers passed every check."""
    readme = replace_between(readme, START_MARKER, END_MARKER, build_section(listings))
    # "Last updated" is the most recent date someone actually checked a program, not the date
    # this script ran, so a daily automatic rebuild doesn't make the list look fresher than it is.
    latest = max(date.fromisoformat(l.last_checked) for l in listings)
    # A GitHub "note" box, so the date is easy to spot near the top.
    stamp = (
        "> [!NOTE]\n"
        f"> **Last updated: {latest.day} {latest:%B %Y}**<br>\n"
        "> New programs are added as their ads open."
    )
    readme = replace_between(readme, UPDATED_START, UPDATED_END, stamp)
    return replace_between(readme, COMING_START, COMING_END, build_coming_soon(pending))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the README tables from data/listings.yml and data/pending.yml.")
    parser.add_argument("--check", action="store_true", help="only validate the data and README markers; write nothing")
    args = parser.parse_args(argv)  # an unknown option (e.g. a typo like --chek) stops here with exit code 2

    # Collect every problem from every file first. Nothing is written unless the list stays empty.
    errors: list[str] = []
    listings: list[Listing] = []
    pending: list = []
    readme = ""
    try:
        listings = load_listings()
        errors += [error for listing in listings for error in listing.errors]
        if not listings:
            errors.append("data/listings.yml: no listings found, expected at least one entry under 'listings:'")
    except DataError as error:
        errors.append(str(error))
    try:
        pending = load_pending()
        errors += validate_pending(pending)
    except DataError as error:
        errors.append(str(error))
    errors += check_duplicates(listings, pending)
    try:
        readme = README_FILE.read_text(encoding="utf-8")
        errors += check_markers(readme)
    except OSError as error:
        errors.append(f"README.md: can't read the file ({error.strerror or error})")
    except UnicodeDecodeError:
        errors.append("README.md: not saved as UTF-8 text (re-save it as UTF-8 in your editor)")

    if errors:
        print("Data errors:\n  " + "\n  ".join(errors))
        return 1
    if args.check:
        print(f"OK: {len(listings)} listings and {len(pending)} pending entries are valid.")
        return 0
    new_readme = build_readme(readme, listings, pending)
    # Last safety net: if some text in the data looked like a marker comment, the new README would
    # have extra markers. Refuse to write it rather than publish a broken page.
    errors = check_markers(new_readme, label="the rebuilt README.md")
    if errors:
        print("Data errors (some text in the data looks like a README marker comment):\n  " + "\n  ".join(errors))
        return 1
    README_FILE.write_text(new_readme, encoding="utf-8")
    print(f"README updated with {len(listings)} listings.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
