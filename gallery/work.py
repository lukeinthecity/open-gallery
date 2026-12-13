"""The common shape every museum record is turned into."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit

# Only images anyone may copy, share and reuse, with no conditions, are allowed.
# Non-commercial and no-derivatives terms don't qualify.
OPEN_RIGHTS = ("CC0", "Public domain", "Public Domain Mark")

# Every address a record brings with it. They are opened by the app or the browser.
URL_FIELDS = (
    "image_url", "image_large_url", "page_url", "record_url", "rights_url", "blurb_url", "blurb_license_url",
)

URL_CHARACTERS = "%:/?#[]@!$&'()*+,;="

CC0_URL = "https://creativecommons.org/publicdomain/zero/1.0/"
CC0_NOTE = "Free to use for any purpose, no permission needed."


class Skip(Exception):
    """Raised when a record can't be shown; the message says why."""


def is_https(url: str | None) -> bool:
    return bool(url) and url.startswith("https://")


def names_a_server(url: str) -> bool:
    try:
        return bool(urlsplit(url).hostname)
    except ValueError:  # such as an unclosed "["
        return False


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
        for url in [getattr(self, name) for name in URL_FIELDS] + [link["url"] for link in self.wiki_links]:
            if url and not is_https(url):
                raise Skip(f"not a secure address: {url}")
            if url and not names_a_server(url):
                raise Skip(f"not a usable address: {url}")
        # Some museums' addresses contain raw spaces. "%" is safe: the rest is already encoded.
        self.image_url = quote(self.image_url, safe=URL_CHARACTERS)
        if self.image_large_url:
            self.image_large_url = quote(self.image_large_url, safe=URL_CHARACTERS)
