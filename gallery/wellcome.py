"""Wellcome Collection, Catalogue API (no key needed): history of health and science."""

import re
from collections.abc import Iterator

from .fetch import get_json
from .text import plain_text
from .work import CC0_NOTE, Skip, Work

API = "https://api.wellcomecollection.org/catalogue/v2/works"
MUSEUM = "Wellcome Collection"
# The licences accepted, as (name, note).
LICENSES = {
    "pdm": ("Public Domain Mark", "No known copyright restrictions."),
    "cc-0": ("CC0", CC0_NOTE),
}
INCLUDE = "identifiers,items,contributors,production,notes"
PROVENANCE_NOTES = ("ownership-note", "acquisition-note")


def records(limit: int) -> Iterator[dict]:
    """Pictures (work type k) that are openly licensed and viewable online."""
    yield from get_json(API, {
        "query": "painting",
        "workType": "k",
        "items.locations.license": ",".join(LICENSES),
        "availabilities": "online",
        "include": INCLUDE,
        "pageSize": min(100, limit * 5),
    })["results"]


def record(source_id: str) -> dict:
    return get_json(f"{API}/{source_id}", {"include": INCLUDE})


def to_work(record: dict) -> Work:
    image = _open_image(record)
    blurb = plain_text(record.get("description"))
    if not blurb:
        raise Skip("no description")

    license_ = image["license"]
    rights, rights_note = LICENSES[license_["id"]]
    base = image["url"].removesuffix("/info.json")
    notes = [
        plain_text(text)
        for note in record.get("notes") or []
        if note["noteType"]["id"] in PROVENANCE_NOTES
        for text in note["contents"]
    ]
    dates = _labels(record, "dates")
    years = [int(year) for year in re.findall(r"\b1\d{3}\b|\b20\d\d\b", dates or "")]
    provenance = [{"date": None, "text": text, "notes": []} for text in notes if text]
    return Work(
        source="wellcome",
        source_id=record["id"],
        museum=MUSEUM,
        accession_number=record.get("referenceNumber") or record["id"],
        title=plain_text(record.get("title")) or "Untitled",
        date_text=dates,
        year_from=min(years, default=None),
        year_to=max(years, default=None),
        culture=_labels(record, "places"),
        attribution=[_maker(c) for c in record.get("contributors") or []],
        medium=plain_text(record.get("physicalDescription")),
        credit_line=image.get("credit"),
        provenance=provenance,
        provenance_source=MUSEUM if provenance else None,
        rights=rights,
        rights_url=license_["url"],
        rights_note=rights_note,
        blurb=blurb,
        blurb_source=MUSEUM,
        image_url=f"{base}/full/600,/0/default.jpg",
        image_large_url=f"{base}/full/1600,/0/default.jpg",
        page_url=f"https://wellcomecollection.org/works/{record['id']}",
        record_url=f"{API}/{record['id']}",
    )


def _labels(record: dict, kind: str) -> str | None:
    labels = [item["label"] for event in record.get("production") or [] for item in event.get(kind) or []]
    return "; ".join(label for label in labels if not label.lower().startswith("no place")) or None


def _open_image(record: dict) -> dict:
    """The search filters match any copy of a work, so check the image itself."""
    for item in record.get("items") or []:
        for location in item["locations"]:
            if (
                location["locationType"]["id"] == "iiif-image"
                and (location.get("license") or {}).get("id") in LICENSES
                and all(c.get("status", {}).get("id") == "open" for c in location["accessConditions"])
            ):
                return location
    raise Skip("no openly licensed image")


def _maker(contributor: dict) -> str:
    roles = ", ".join(role["label"] for role in contributor.get("roles") or [])
    name = contributor["agent"]["label"]
    return f"{name}, {roles}" if roles else name
