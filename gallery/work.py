"""The common shape every museum record is turned into."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import quote

# Only images anyone may copy, share and reuse, with no conditions, are allowed.
# Non-commercial and no-derivatives terms don't qualify.
OPEN_RIGHTS = ("CC0", "Public domain", "Public Domain Mark")

URL_CHARACTERS = "%:/?#[]@!$&'()*+,;="

CC0_URL = "https://creativecommons.org/publicdomain/zero/1.0/"
CC0_NOTE = "Free to use for any purpose, no permission needed."


class Skip(Exception):
    """Raised when a record can't be shown; the message says why."""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Work:
    source: str
    source_id: str
    museum: str
    accession_number: str
    title: str
    image_url: str
    page_url: str
    record_url: str
    rights: str
    rights_url: str | None = None
    rights_note: str | None = None
    date_text: str | None = None
    year_from: int | None = None  # negative for BCE
    year_to: int | None = None
    attribution: list[str] = field(default_factory=list)  # empty if no maker is named
    culture: str | None = None
    medium: str | None = None
    credit_line: str | None = None
    provenance: list[dict] = field(default_factory=list)  # {date, text, notes}
    provenance_source: str | None = None
    blurb: str | None = None
    blurb_about: str = "work"  # or "maker"
    blurb_source: str | None = None
    blurb_url: str | None = None
    blurb_license: str | None = None
    blurb_license_url: str | None = None
    image_source: str | None = None  # set when the image isn't from the museum's server
    image_large_url: str | None = None
    image_width: int | None = None
    image_height: int | None = None
    wikidata_id: str | None = None
    wiki_links: list[dict] = field(default_factory=list)  # {label, url}
    fetched_at: str = field(default_factory=now)

    def __post_init__(self):
        if self.rights not in OPEN_RIGHTS:
            raise Skip(f"not open for sharing: {self.rights}")
        # Some museums' addresses contain raw spaces. "%" is safe: the rest is already encoded.
        self.image_url = quote(self.image_url, safe=URL_CHARACTERS)
        if self.image_large_url:
            self.image_large_url = quote(self.image_large_url, safe=URL_CHARACTERS)
