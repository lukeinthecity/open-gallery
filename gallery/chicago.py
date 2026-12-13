"""Art Institute of Chicago, public API (no key needed).

Its image server refuses requests from other sites' pages, so image_url is left
empty here and wiki.py supplies Wikimedia Commons' image of the same work.
"""

from collections.abc import Iterator

from .fetch import get_json
from .text import plain_text
from .work import CC0_URL, Skip, Work

API = "https://api.artic.edu/api/v1/artworks"
MUSEUM = "Art Institute of Chicago"
FIELDS = (
    "id,title,artist_display,artist_titles,date_display,date_start,date_end,medium_display,credit_line,"
    "provenance_text,description,short_description,main_reference_number,"
    "is_public_domain,place_of_origin"
)


def records(limit: int) -> Iterator[dict]:
    """Public domain works the museum promotes ("boosted")."""
    yield from get_json(f"{API}/search", {
        "query[bool][must][0][term][is_public_domain]": "true",
        "query[bool][must][1][term][is_boosted]": "true",
        "fields": FIELDS,
        "limit": limit,
    })["data"]


def record(source_id: str) -> dict:
    return get_json(f"{API}/{source_id}", {"fields": FIELDS}, pause=1.1)["data"]


def to_work(record: dict) -> Work:
    if not record.get("is_public_domain"):
        raise Skip("not public domain")

    artist = plain_text(record.get("artist_display"))
    artist = artist.replace("\n", ", ") if artist else None
    # With no named artist, artist_display holds the culture instead.
    named = bool(record.get("artist_titles"))
    # The API licenses `description` as CC BY 4.0 and everything else as CC0.
    short = plain_text(record.get("short_description"))
    blurb = short or plain_text(record.get("description"))
    provenance = _split_owners(plain_text(record.get("provenance_text")))
    return Work(
        source="chicago",
        source_id=str(record["id"]),
        museum=MUSEUM,
        accession_number=record["main_reference_number"],
        title=plain_text(record.get("title")) or "Untitled",
        date_text=record.get("date_display"),
        year_from=record.get("date_start"),
        year_to=record.get("date_end"),
        attribution=[artist] if artist and named else [],
        culture=record.get("place_of_origin") if named else artist or record.get("place_of_origin"),
        medium=plain_text(record.get("medium_display")),
        credit_line=plain_text(record.get("credit_line")),
        provenance=provenance,
        provenance_source=MUSEUM if provenance else None,
        rights="Public domain",
        rights_note="The museum marks this work as public domain.",
        blurb=blurb,
        blurb_source=MUSEUM if blurb else None,
        blurb_license=("CC0" if short else "CC BY 4.0") if blurb else None,
        blurb_license_url=(CC0_URL if short else "https://creativecommons.org/licenses/by/4.0/") if blurb else None,
        image_url="",
        page_url=f"https://www.artic.edu/artworks/{record['id']}",
        record_url=f"{API}/{record['id']}",
    )


def _split_owners(text: str | None) -> list[dict]:
    """Split on semicolons, except those inside brackets, which are notes."""
    if not text:
        return []
    parts, depth = [""], 0
    for char in text:
        if char in "([":
            depth += 1
        elif char in ")]":
            depth = max(0, depth - 1)
        if char == ";" and depth == 0:
            parts.append("")
        else:
            parts[-1] += char
    return [{"date": None, "text": part.strip(), "notes": []} for part in parts if part.strip()]
