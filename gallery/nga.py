"""National Gallery of Art, Washington, open data (no key needed).

The data is a set of large files, with no way to ask for one object. Each file is
read once per run, as it downloads, into a temporary index on disk. The records
have no descriptions; wiki.py supplies them.
"""

import re
import sqlite3
from collections import defaultdict
from collections.abc import Iterator
from functools import cache
from itertools import chain, zip_longest

from . import wiki
from .fetch import get_rows
from .text import plain_text
from .work import CC0_NOTE, CC0_URL, Skip, Work

DATA = "https://raw.githubusercontent.com/NationalGalleryOfArt/opendata/main/data"
RECORDS = "https://github.com/NationalGalleryOfArt/opendata/tree/main/data"
PAGE = "https://www.nga.gov/collection/art-object-page.{}.html"  # the museum sends this on to the work's page
MUSEUM = "National Gallery of Art"
IMAGE_CREDIT = "The museum encourages this credit: Courtesy National Gallery of Art, Washington."

# The columns kept from each file, its key first, and the rows wanted.
FILES = {
    "objects": (
        ("objectid", "accessionnum", "title", "displaydate", "beginyear", "endyear", "medium", "attribution",
         "provenancetext", "creditline", "classification", "wikidataid"),
        lambda row: True,
    ),
    # "Open access" is the museum's mark for an image released under CC0.
    "published_images": (
        ("depictstmsobjectid", "iiifurl", "width", "height", "created"),
        lambda row: row["viewtype"] == "primary" and row["openaccess"] == "1",
    ),
    "objects_constituents": (
        ("objectid", "constituentid", "displayorder", "role", "prefix", "suffix"),
        lambda row: row["roletype"] == "artist",
    ),
    "constituents": (
        ("constituentid", "forwarddisplayname", "displaydate", "nationality", "constituenttype"),
        lambda row: True,
    ),
}
MAKERS = """
SELECT role, prefix, suffix, forwarddisplayname AS name, displaydate, nationality, constituenttype
FROM objects_constituents JOIN constituents USING (constituentid)
WHERE objectid = ? ORDER BY CAST(displayorder AS INTEGER)"""

# Where English Wikipedia files its articles about the museum's works, and the museum on Wikidata.
CATEGORIES = (
    "Collection of the National Gallery of Art", "Paintings in the National Gallery of Art",
    "Photographs in the National Gallery of Art", "Sculptures in the National Gallery of Art",
)
ON_WIKIDATA = "Q214867"

# Roles that say no more than that the person made the work, or that the words before the name already give.
PLAIN_ROLES = {"artist", "painter", "sculptor", "artist after", "related artist"}


def records(limit: int) -> Iterator[dict]:
    """Works that Wikipedia has an article about, as only those can be given a description.

    The best known come first, and every third is not a painting, or paintings would fill the list.
    """
    kinds = defaultdict(list)
    for item, numbers in _written_about().items():
        rows = _index().execute("SELECT * FROM objects WHERE wikidataid = ? ORDER BY accessionnum", (item,))
        # The museum's data must link to the Wikidata record, and the record give the museum's number.
        # Of several impressions of one print, one is enough.
        found = next((row for row in rows if row["accessionnum"] in numbers), None)
        if found:
            kinds[found["classification"]].append(found["objectid"])
    paintings = kinds.pop("Painting", [])
    for source_id in _in_turn(paintings[::2], paintings[1::2], _in_turn(*kinds.values())):
        yield record(source_id)


def _written_about() -> dict[str, set[str]]:
    """Wikidata records of the museum's works with an English article, each with its museum numbers.

    Those with articles in the most languages come first.
    """
    pages = wiki._ask(wiki.WIKIPEDIA, {
        "action": "query", "generator": "search", "gsrsearch": f'incategory:"{"|".join(CATEGORIES)}"',
        "gsrlimit": 500, "prop": "pageprops", "ppprop": "wikibase_item", "formatversion": 2,
    })["query"]["pages"]
    items = {page["pageprops"]["wikibase_item"] for page in pages if page.get("pageprops")}
    entities = wiki._entities(items, "claims|sitelinks")
    held = {
        item: {wiki._value(claim) for claim in wiki._claims(entity, wiki.INVENTORY_NUMBER)}
        for item, entity in entities.items()
        if ON_WIKIDATA in {wiki._value(claim)["id"] for claim in wiki._claims(entity, wiki.COLLECTION)}
    }
    return {item: held[item] for item in sorted(held, key=lambda item: (-len(entities[item].get("sitelinks", {})), item))}


def record(source_id: str) -> dict:
    index = _index()
    data = index.execute("SELECT * FROM objects WHERE objectid = ?", (source_id,)).fetchone()
    if not data:
        raise OSError(f"the museum's data has no object {source_id}")
    # A work photographed again has two main images. The newer is the better.
    image = index.execute(
        "SELECT * FROM published_images WHERE depictstmsobjectid = ? ORDER BY created DESC, iiifurl", (source_id,)
    ).fetchone()
    makers = index.execute(MAKERS, (source_id,)).fetchall()
    return {"object": dict(data), "image": dict(image) if image else None, "makers": [dict(m) for m in makers]}


def to_work(record: dict) -> Work:
    data, image = record["object"], record["image"]
    if not image:
        raise Skip("no open access image")
    width, height = int(image["width"]), int(image["height"])
    shown = min(width, 600)
    attribution, culture = _makers(record["makers"], plain_text(data["attribution"]))
    provenance = _provenance(data["provenancetext"])
    return Work(
        source="nga",
        source_id=data["objectid"],
        museum=MUSEUM,
        accession_number=data["accessionnum"],
        title=plain_text(data["title"]) or "Untitled",
        date_text=plain_text(data["displaydate"]),
        year_from=_year(data["beginyear"]),
        year_to=_year(data["endyear"]),
        attribution=attribution,
        culture=culture,
        medium=plain_text(data["medium"]),
        credit_line=plain_text(data["creditline"]),
        provenance=provenance,
        provenance_source=MUSEUM if provenance else None,
        rights="CC0",
        rights_url=CC0_URL,
        rights_note=f"{CC0_NOTE} {IMAGE_CREDIT}",
        image_url=f"{image['iiifurl']}/full/{shown},/0/default.jpg",
        image_large_url=f"{image['iiifurl']}/full/{min(width, 1600)},/0/default.jpg" if width > 600 else None,
        image_width=shown,
        image_height=round(height * shown / width),
        wikidata_id=data["wikidataid"] or None,
        page_url=PAGE.format(data["objectid"]),
        record_url=RECORDS,
    )


def _index() -> sqlite3.Connection:
    index = _read_files()
    if isinstance(index, Exception):
        raise OSError(f"the museum's data files couldn't be read: {index!r}")
    return index


@cache
def _read_files() -> sqlite3.Connection | Exception:
    """Put what is needed from each file into a database that SQLite deletes when the program ends.

    A failure is returned, not raised, so that it is remembered: the files are far
    too large to try again for every work.
    """
    index = sqlite3.connect("")  # with no name, a private file that isn't kept
    index.row_factory = sqlite3.Row
    try:
        for name, (columns, wanted) in FILES.items():
            index.execute(f"CREATE TABLE {name} ({', '.join(columns)})")
            rows = (tuple(row[column] for column in columns) for row in get_rows(f"{DATA}/{name}.csv") if wanted(row))
            index.executemany(f"INSERT INTO {name} VALUES ({', '.join('?' * len(columns))})", rows)
            index.execute(f"CREATE INDEX {name}_key ON {name} ({columns[0]})")
        index.execute("CREATE INDEX objects_item ON objects (wikidataid)")
    except (OSError, KeyError) as error:  # KeyError: a file has lost a column
        index.close()
        return error
    return index


def _in_turn(*lists: list) -> list:
    """One from each list in turn, until all are used up."""
    return [item for item in chain.from_iterable(zip_longest(*lists)) if item is not None]


def _year(text: str) -> int | None:
    return int(text) if re.fullmatch(r"-?\d+", text or "") else None


def _makers(makers: list[dict], wording: str | None) -> tuple[list[str], str | None]:
    """The attribution and the culture.

    The museum lists an unnamed maker as, say, "Florentine 15th Century". That is a
    culture: the work is then filed under no maker, in the museum's own wording.
    """
    if makers and makers[0]["constituenttype"] != "anonymous":
        return [_maker(maker) for maker in makers if maker["constituenttype"] != "anonymous"], None
    nationality = _nationality(makers[0]) if makers else ""
    if nationality.lower() in (wording or "").lower():
        return [], wording
    return [], f"{wording}, {nationality}" if wording else nationality


def _maker(maker: dict) -> str:
    """Keep qualifiers such as "Workshop of": they change who made the work."""
    prefix = maker["prefix"].strip()
    if maker["role"] == "artist after" and "after" not in prefix.lower():
        prefix = f"{prefix} after".strip()
    # "and" only joins names in a sentence; here each maker has its own line.
    prefix = re.sub(r"^(?:and\b|,)\s*", "", prefix)
    if not prefix.startswith("or"):
        prefix = prefix[:1].upper() + prefix[1:]
    # "Florentine, 1452 - 1519" doesn't say Italian, so the nationality is given first.
    nationality, dates = _nationality(maker), maker["displaydate"].strip()
    details = ", ".join(part for part in (nationality if nationality.lower() not in dates.lower() else "", dates) if part)
    name = f"{prefix} {maker['name']}".strip() + (f" ({details})" if details else "")
    if maker["role"] not in PLAIN_ROLES:
        name += f", {maker['role']}"
    suffix = maker["suffix"].strip()  # "(technician)" or ", New York"
    return name + (suffix if suffix.startswith(",") else f" {suffix}" if suffix else "")


def _nationality(maker: dict) -> str:
    return maker["nationality"] if maker["nationality"] != "Unknown" else ""


def _provenance(text: str | None) -> list[dict]:
    """Split the museum's paragraph into steps at its semicolons. Its footnotes become the steps' notes."""
    text = re.sub(r"_([^_\n]+)_", r"\1", (text or "").replace("\r\n", "\n"))  # _titles_ are marked as italic
    body, *numbered = re.split(r"\n\s*\[(\d+)\]", text)
    footnotes = {number: plain_text(note) for number, note in zip(numbered[::2], numbered[1::2])}
    # A footnote's number comes after the semicolon that ends its step.
    body = re.sub(r";((?:\s*\[\d+\])+)", r"\1;", body)
    steps = []
    for part in re.split(r";(?![^()\[\]]*[)\]])", body):  # not the semicolons inside brackets
        cited = [number for number in re.findall(r"\[(\d+)\]", part) if footnotes.get(number)]
        step = plain_text(re.sub(r"\s*\[(\d+)\]", lambda mark: "" if mark[1] in cited else mark[0], part))
        if step:
            steps.append({"date": None, "text": step, "notes": [footnotes[number] for number in cited]})
    return steps
