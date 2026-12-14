"""The Metropolitan Museum of Art, Collection API (no key needed).

Its open data has no description or provenance fields; wiki.py fills some gaps.
"""

import re
import time
from collections import Counter
from collections.abc import Iterator
from urllib.error import HTTPError

from . import wiki
from .fetch import get_json
from .text import plain_text
from .work import CC0_NOTE, CC0_URL, Skip, Work, is_https

API = "https://collectionapi.metmuseum.org/public/collection"
MUSEUM = "The Metropolitan Museum of Art"

# English Wikipedia's articles about the museum's works, and how Wikidata names the museum and its objects.
ARTICLES = 'deepcat:"Collection of the Metropolitan Museum of Art"'
ON_WIKIDATA, OBJECT_ID = "Q160236", "P3634"
DEPARTMENTS_SHARE = 6  # the list is to hold works from at least this many departments
# Wikipedia writes most about these departments' works, and the wall already has many like them.
# They get half a share, to leave room for the rest of the museum.
CROWDED = ("European Paintings", "Robert Lehman Collection", "The American Wing")
WAITS = (60, 180)  # seconds to wait before asking again, when turned away
# How the museum names a maker whom nobody can name: "Unidentified artist", "Akan artist", "Mexica artist(s)".
NOBODY = re.compile(r"unidentified|\bartists?(?:\(s\))?$", re.IGNORECASE)


def records(limit: int) -> Iterator[dict]:
    """Works that Wikipedia has an article about, as only those can be given a description.

    The best known come first, but no department may fill more than its share of
    the list, or European and American paintings would crowd out the rest.
    Public domain can only be checked per record.
    """
    most = -(-limit // DEPARTMENTS_SHARE)  # rounded up
    share = {department: most // 2 for department in CROWDED}
    taken, used = Counter(), set()
    for item, entity in wiki.written_about(ARTICLES, ON_WIKIDATA).items():
        numbers = wiki.values(entity, wiki.INVENTORY_NUMBER)
        for object_id in wiki.values(entity, OBJECT_ID):
            if item in used:
                break  # one object for each article is enough
            try:
                found = record(object_id)
            except HTTPError as error:
                if error.code != 404:  # Wikidata's id for it is out of date
                    raise
                continue
            # Use it only if the museum's record points to the same Wikidata record, or has the number given there.
            if not ((found.get("objectWikidata_URL") or "").endswith(f"/{item}") or found.get("accessionNumber") in numbers):
                continue
            if not found.get("isPublicDomain"):
                yield found  # to be turned down with its reason; it takes nobody's place
            elif taken[found.get("department")] < share.get(found.get("department"), most):
                taken[found.get("department")] += 1
                used.add(item)
                yield found


def record(source_id: str) -> dict:
    """One object. The museum's server turns a program away for a while if it has asked for many, so wait and try again."""
    for wait in (*WAITS, None):
        try:
            return get_json(f"{API}/v1/objects/{source_id}", pause=0.5)
        except HTTPError as error:
            if error.code != 403 or wait is None:
                raise
            print(f"  The museum's server turned us away; waiting {wait}s.")
            time.sleep(wait)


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
        culture=", ".join(dict.fromkeys(place for place in places if place)) or None,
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
    # The culture and place say where such a work is from. A maker is named only if the museum names one.
    return [maker for maker in makers if not NOBODY.search(maker.split(" (")[0].split(",")[0])]


def _with_role(name: str, role: str | None) -> str:
    return f"{name}, {role.lower()}" if role and role.lower() != "artist" else name
