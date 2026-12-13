"""The Metropolitan Museum of Art, Collection API (no key needed).

Its open data has no description or provenance fields; wiki.py fills some gaps.
"""

from collections.abc import Iterator

from .fetch import get_json, is_https
from .text import plain_text
from .work import CC0_NOTE, CC0_URL, Skip, Work

API = "https://collectionapi.metmuseum.org/public/collection"
MUSEUM = "The Metropolitan Museum of Art"


def records(limit: int) -> Iterator[dict]:
    """Highlighted works with images. Public domain can only be checked per record."""
    found = get_json(f"{API}/v1.1/search", {"isHighlight": "true", "hasImages": "true", "q": "painting", "limit": limit * 3})
    for object_id in found["objectIDs"]:
        yield record(object_id)


def record(source_id: str) -> dict:
    return get_json(f"{API}/v1/objects/{source_id}")


def to_work(record: dict) -> Work:
    if not record.get("isPublicDomain"):
        raise Skip("not public domain")
    if not is_https(record.get("primaryImageSmall")):
        raise Skip("no displayable image")

    places = [record.get(key) for key in ("culture", "country", "period", "dynasty")]
    large_url = record.get("primaryImage")
    return Work(
        source="met",
        source_id=str(record["objectID"]),
        museum=MUSEUM,
        accession_number=record["accessionNumber"],
        title=plain_text(record.get("title")) or record.get("objectName") or "Untitled",
        date_text=record.get("objectDate") or None,
        # Undated works have no date text but still carry placeholder years.
        year_from=record.get("objectBeginDate") if record.get("objectDate") else None,
        year_to=record.get("objectEndDate") if record.get("objectDate") else None,
        attribution=_attribution(record),
        culture=", ".join(place for place in places if place) or None,
        medium=plain_text(record.get("medium")),
        credit_line=plain_text(record.get("creditLine")),
        rights="CC0",
        rights_url=CC0_URL,
        rights_note=CC0_NOTE,
        image_url=record["primaryImageSmall"],
        image_large_url=large_url if is_https(large_url) else None,
        wikidata_id=(record.get("objectWikidata_URL") or "").rsplit("/", 1)[-1] or None,
        page_url=record["objectURL"],
        record_url=f"{API}/v1/objects/{record['objectID']}",
    )


def _attribution(record: dict) -> list[str]:
    name = record.get("artistDisplayName")
    if not name:
        return []
    # The prefix holds qualifiers such as "Attributed to".
    first = " ".join(part for part in (record.get("artistPrefix"), name, record.get("artistSuffix")) if part)
    if record.get("artistDisplayBio"):
        first += f" ({record['artistDisplayBio']})"
    makers = [_with_role(first, record.get("artistRole"))]
    for person in record.get("constituents") or []:
        if person.get("name") and person["name"] != name:
            makers.append(_with_role(person["name"], person.get("role")))
    return makers


def _with_role(name: str, role: str | None) -> str:
    return f"{name}, {role.lower()}" if role and role.lower() != "artist" else name
