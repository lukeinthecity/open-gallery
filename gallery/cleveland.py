"""Cleveland Museum of Art, Open Access API (no key needed)."""

from collections.abc import Iterator

from .fetch import get_json, is_https
from .text import plain_text
from .work import CC0_NOTE, CC0_URL, Skip, Work

API = "https://openaccess-api.clevelandart.org/api/artworks/"
MUSEUM = "The Cleveland Museum of Art"


def records(limit: int) -> Iterator[dict]:
    """Highlighted works marked CC0 that have an image."""
    yield from get_json(API, {"highlight": 1, "cc0": 1, "has_image": 1, "limit": limit})["data"]


def record(source_id: str) -> dict:
    return get_json(f"{API}{source_id}")["data"]


def to_work(record: dict) -> Work:
    if record.get("share_license_status") != "CC0":
        raise Skip("not marked CC0")
    images = record.get("images") or {}
    web = images.get("web") or {}
    if not is_https(web.get("url")):
        raise Skip("no displayable image")

    large_url = (images.get("print") or {}).get("url")
    blurb = plain_text(record.get("description"))
    provenance = _provenance(record.get("provenance") or [])
    wikidata = (record.get("external_resources") or {}).get("wikidata") or []
    return Work(
        source="cleveland",
        source_id=str(record["id"]),
        museum=MUSEUM,
        accession_number=record["accession_number"],
        title=plain_text(record.get("title")) or "Untitled",
        date_text=record.get("creation_date"),
        year_from=record.get("creation_date_earliest"),
        year_to=record.get("creation_date_latest"),
        attribution=[_attribution(c) for c in record.get("creators") or []],
        culture="; ".join(record.get("culture") or []) or None,
        medium=plain_text(record.get("technique")),
        credit_line=plain_text(record.get("creditline")),
        provenance=provenance,
        provenance_source=MUSEUM if provenance else None,
        rights="CC0",
        rights_url=CC0_URL,
        rights_note=CC0_NOTE,
        blurb=blurb,
        blurb_source=MUSEUM if blurb else None,
        blurb_license="CC0" if blurb else None,
        blurb_license_url=CC0_URL if blurb else None,
        image_url=web["url"],
        image_large_url=large_url if is_https(large_url) else None,
        image_width=int(web.get("width") or 0) or None,
        image_height=int(web.get("height") or 0) or None,
        wikidata_id=wikidata[0].rsplit("/", 1)[-1] if len(wikidata) == 1 else None,
        page_url=record["url"],
        record_url=f"{API}{record['id']}",
    )


def _attribution(creator: dict) -> str:
    """Keep qualifiers such as "circle of": they change who made the work."""
    name = plain_text(creator.get("description")) or "Unnamed maker"
    qualifier = (creator.get("qualifier") or "").strip()
    # "and" only joins names in a sentence; here each maker has its own line.
    if qualifier and qualifier.lower() != "and":
        name = f"{qualifier[0].upper()}{qualifier[1:]} {name}"
    role = (creator.get("role") or "").strip()
    if role and role.lower() != "artist":
        name = f"{name}, {role}"
    return name


def _provenance(entries: list[dict]) -> list[dict]:
    result = []
    for entry in sorted(entries, key=lambda e: e.get("sortorder") or 0):
        text = plain_text(entry.get("description"))
        if text:
            notes = [plain_text(note) for note in entry.get("footnotes") or []]
            result.append({
                "date": entry.get("date"),
                "text": text,
                "notes": [note for note in notes if note],
            })
    return result
