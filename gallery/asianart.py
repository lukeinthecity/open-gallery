"""National Museum of Asian Art, Washington: Smithsonian Open Access data (no key needed).

The Smithsonian's API needs a key, so this reads the files it publishes beside
it: 256 small ones for this museum, with a record to a line. A record's file can
be told from its name, so checking a work reads one file; choosing works reads
them all. Each file is read once per run, into a temporary index on disk.
"""

import hashlib
import json
import re
import sqlite3
from collections import defaultdict
from collections.abc import Iterator
from functools import cache
from http.client import HTTPException
from itertools import chain, zip_longest
from urllib.parse import quote

from . import fetch
from .text import plain_text
from .work import CC0_NOTE, CC0_URL, Skip, Work

DATA = "https://smithsonian-open-access.s3-us-west-2.amazonaws.com/metadata/edan/fsg"
IMAGES = "https://ids.si.edu/ids/deliveryService"
PAGE = "https://asia.si.edu/object/{}/"  # the museum sends this on to the work's page
MUSEUM = "National Museum of Asian Art"
IMAGE_CREDIT = "The Smithsonian asks for no credit, and suggests giving the title, maker, source, licence and a link."

# Where the museum's European and American works were made, Whistler's above all. The app has
# plenty of those; this museum is here for the rest.
LEFT_OUT = ("France", "Italy", "Netherlands", "United Kingdom", "England", "United States")
# How a title names the other half of a set, such as a case and its cap, by the museum's number.
OTHER_HALF = re.compile(r"\(set with ([^)]+)\)")
SHORTEST_DESCRIPTION = 80  # a line of a label shorter than this is a line of verse, a date or a name
# How a name begins that the museum gives only to say that this is not the maker.
NOT_THE_MAKER = re.compile(r"(?:formerly|originally) attributed|spurious|false", re.IGNORECASE)

# In the ownership history: a line that only says when, and the heading of the notes.
WHEN = re.compile(
    r"(?=.*[\d?])(?:(?:from|to|by|before|after|until|about|in|as early as|likely|possibly|probably|prior to)\b|[\d?])"
    r"[^,()\[\]]{0,40}",
    re.IGNORECASE,
)
NOTES = re.compile(r"notes?:?", re.IGNORECASE)

# The words of a date that count: parts of a century, numbers, "century", and the two eras.
DATE_WORDS = re.compile(
    r"(early|mid|late|(?:first|1st) half|(?:second|2nd) half)|(\d+)(st|nd|rd|th|s)?|(centur)|(\bb\.? ?c)|(\bc\.? ?e\b)",
    re.IGNORECASE,
)
PARTS = {"ear": (0, 33), "mid": (33, 66), "lat": (66, 99), "fir": (0, 49), "1st": (0, 49), "sec": (50, 99), "2nd": (50, 99)}


def records(limit: int) -> Iterator[dict]:
    """Works that the museum has described and exhibited, the most often exhibited first.

    Each country has its turn and, within a country, each kind of object, or
    Whistler's prints and Japanese and Chinese paintings would fill the list.
    """
    _read_all()
    countries = defaultdict(lambda: defaultdict(list))
    found = _index().execute("SELECT id, origin, kind FROM records WHERE described AND shown ORDER BY shown DESC, id")
    for source_id, origin, kind in found:
        if not any(country in origin for country in LEFT_OUT):
            # "probably Kyoto, Kyoto prefecture, Japan" is filed under its last word.
            countries[origin.rstrip("?").split(" ")[-1]][kind].append(source_id)
    chosen = set()  # by the museum's number
    for source_id in _in_turn(_in_turn(kinds.values()) for kinds in countries.values()):
        found = record(source_id)
        other = OTHER_HALF.search(found["content"]["descriptiveNonRepeating"]["title"]["content"])
        if not (other and other[1] in chosen):  # one half of a set is enough
            chosen.add(_one(found, "identifier", "Accession Number"))
            yield found


def record(source_id: str) -> dict:
    # The Smithsonian doesn't promise that a record stays in the file its name points to, so the rest are tried too.
    for read in (lambda: _read(_file(source_id)), _read_all):
        read()
        found = _index().execute("SELECT data FROM records WHERE id = ?", (source_id,)).fetchone()
        if found:
            return json.loads(found["data"])
    raise OSError(f"the museum's data has no object {source_id}")


def to_work(record: dict) -> Work:
    facts = record["content"]["descriptiveNonRepeating"]
    pictures = [item for item in (facts.get("online_media") or {}).get("media") or [] if item.get("type") == "Images"]
    # Each image has its own mark. Any other, such as "Usage conditions apply", means that it isn't open.
    if not pictures or (pictures[0].get("usage") or {}).get("access") != "CC0":
        raise Skip("no image marked CC0")
    # The record has a mark of its own for its facts, its ownership history and its label.
    if (facts.get("metadata_usage") or {}).get("access") != "CC0":
        raise Skip("record not marked CC0")
    image = f"{IMAGES}?id={quote(pictures[0]['idsId'])}"
    size = next((file for file in pictures[0].get("resources") or [] if file.get("width") and file.get("height")), None)
    shown = min(size["width"], 600) if size else None

    number = _one(record, "identifier", "Accession Number") or ""
    makers, doubted = _makers(record)
    year_from, year_to = _years(_one(record, "date", "Date") or "")
    blurb = _description(record)
    provenance = _provenance(_all(record, "notes", "Provenance"))
    return Work(
        source="asianart",
        source_id=facts["record_ID"],
        museum=MUSEUM,
        accession_number=number,
        title=plain_text(facts["title"]["content"]) or "Untitled",
        date_text=", ".join(_all(record, "date", "Period") + _all(record, "date", "Date")) or None,
        year_from=year_from,
        year_to=year_to,
        attribution=makers,
        culture="; ".join(_all(record, "culture", "Culture") + _all(record, "place", "Origin") + doubted) or None,
        medium=_one(record, "physicalDescription", "Medium"),
        credit_line=_one(record, "creditLine", "Credit Line"),
        provenance=provenance,
        provenance_source=MUSEUM if provenance else None,
        rights="CC0",
        rights_url=CC0_URL,
        rights_note=f"{CC0_NOTE} {IMAGE_CREDIT}",
        blurb=blurb,
        blurb_source=MUSEUM if blurb else None,
        blurb_license="CC0" if blurb else None,
        blurb_license_url=CC0_URL if blurb else None,
        # The image server never makes a picture wider than the original.
        image_url=f"{image}&max_w=600",
        image_large_url=f"{image}&max_w=1600" if not size or size["width"] > 600 else None,
        image_width=shown,
        image_height=round(size["height"] * shown / size["width"]) if size else None,
        page_url=PAGE.format(number),
        record_url=_file(facts["record_ID"]),
    )


def _file(source_id: str) -> str:
    """The file a record is in. Files are named by the start of a code worked out from the record's name."""
    return f"{DATA}/{hashlib.sha1(f'edanmdm:{source_id}'.encode()).hexdigest()[:2]}.txt"


@cache
def _read_all() -> None:
    for address in _lines(f"{DATA}/index.txt"):  # the Smithsonian's list of the museum's files
        _read(f"{DATA}/{address.rsplit('/', 1)[-1]}")


@cache
def _read(url: str) -> None:
    """Put a file's records into the index. That it was read is remembered, so no file is read twice."""
    try:
        rows = [_row(line) for line in _lines(url)]
    except (ValueError, KeyError, TypeError, AttributeError) as error:  # half a line, or not the records expected
        raise OSError(f"the museum's data file isn't as expected: {error!r}") from error
    _index().executemany("INSERT OR REPLACE INTO records VALUES (?, ?, ?, ?, ?, ?)", rows)


def _lines(url: str) -> list[str]:
    """The lines of a file of text. Whatever goes wrong is an OSError: the checker then keeps the work and says so."""
    try:
        # Not splitlines(), which also breaks at characters that a record may contain.
        return [line for line in fetch.get_text(url, 0.05).split("\n") if line.strip()]
    except (HTTPException, ValueError) as error:  # the connection broke, or this isn't text
        raise OSError(f"the museum's data file couldn't be read: {error!r}") from error


@cache
def _index() -> sqlite3.Connection:
    """A database that SQLite deletes when the program ends, so that the records aren't all held in memory."""
    index = sqlite3.connect("")  # with no name, a private file that isn't kept
    index.row_factory = sqlite3.Row
    index.execute("CREATE TABLE records (id PRIMARY KEY, origin, kind, shown, described, data)")
    return index


def _row(line: str) -> tuple:
    """What choosing needs to know about a record, and the record as it came."""
    record = json.loads(line)
    return (
        record["content"]["descriptiveNonRepeating"]["record_ID"],
        _one(record, "place", "Origin") or "",
        _one(record, "objectType", "Type") or "",
        len(_all(record, "notes", "Exhibition History")),  # how many exhibitions it has been in
        bool(_description(record)),
        line,
    )


def _in_turn(lists) -> list:
    """One from each list in turn, until all are used up."""
    return [item for item in chain.from_iterable(zip_longest(*lists)) if item is not None]


def _all(record: dict, group: str, label: str) -> list[str]:
    """Every text of one kind. A record keeps its texts in groups, each text under a label."""
    texts = record["content"]["freetext"].get(group) or []
    found = [plain_text(text.get("content")) for text in texts if text.get("label") == label]
    return [text for text in found if text]


def _one(record: dict, group: str, label: str) -> str | None:
    return "; ".join(_all(record, group, label)) or None


def _description(record: dict) -> str | None:
    """The opening paragraphs of the museum's label, if the record puts its own text under CC0.

    A label may go on to quote a poem line by line, or to name its writer. The
    description stops there, and leaves out paragraphs that only point to a web page.
    """
    if (record["content"]["descriptiveNonRepeating"].get("metadata_usage") or {}).get("access") != "CC0":
        return None
    paragraphs = []
    for text in _all(record, "notes", "Label"):
        if "http" in text:
            continue
        if len(text) < SHORTEST_DESCRIPTION:
            break
        paragraphs.append(text)
    return "\n".join(paragraphs) or None


def _makers(record: dict) -> tuple[list[str], list[str]]:
    """The makers in the museum's words, qualifiers and all. Apart from them, the names it has taken back.

    "Formerly attributed to Yan Liben" says who didn't make the work, so the work isn't filed under him.
    """
    names = [name for name in _all(record, "name", "Artist") if name != "Unknown"]
    names += [f"{name}, calligrapher" for name in _all(record, "name", "Calligrapher")]
    doubted = [name for name in names if NOT_THE_MAKER.match(name)]
    return [name for name in names if name not in doubted], doubted


def _years(text: str) -> tuple[int | None, int | None]:
    """The first and last year that a date such as "late 12th-early 13th century" or "206 BCE-220 CE" allows."""
    numbers, parts = [], []
    # What comes after a semicolon or in brackets is about a later repair, say, or gives another calendar's year.
    for part, digits, ending, century, bce, _ in DATE_WORDS.findall(re.sub(r"\(.*?\)|;.*", "", text)):
        if part:
            parts.append(PARTS[part[:3].lower()])
        elif digits:
            numbers.append({"digits": digits, "ending": ending.lower(), "parts": parts})
            parts = []
        elif century:  # "12th" alone could be a day or a month
            for number in numbers:
                number["century"] = number["ending"] not in ("", "s")
        else:  # an era holds for the numbers before it that have none yet
            for number in numbers:
                number.setdefault("bce", bool(bce))

    spans, last = [], ""
    for number in numbers:
        value, bce = int(number["digits"]), number.get("bce")
        if number.get("century"):
            start = -value * 100 if bce else (value - 1) * 100
            first, final = (number["parts"][0][0], number["parts"][-1][1]) if number["parts"] else (0, 99)
            spans.append((start + first, start + final))
        elif number["ending"] == "s":  # a decade
            spans.append((value, value + 9))
        elif not number["ending"]:
            if not bce and len(number["digits"]) < len(last):  # "1640-50" ends in 1650
                value = int(last[:-len(number["digits"])] + number["digits"])
            last = "" if bce else str(value)
            spans.append((-value, -value) if bce else (value, value))
    return (min(span[0] for span in spans), max(span[1] for span in spans)) if spans else (None, None)


def _provenance(lines: list[str]) -> list[dict]:
    """The steps of the ownership history.

    The museum gives a line that says when ("From 1907 to 1919"), then a line for who
    had the work, and at the end its notes, numbered like the marks in the lines above.
    """
    end = next((place for place, line in enumerate(lines) if NOTES.fullmatch(line)), len(lines))
    notes, number = {}, None
    for line in lines[end + 1:]:
        if mark := re.match(r"\[(\d+)\]\s*", line):
            number = mark[1]
            notes[number] = line[mark.end():]
        elif number:  # a later paragraph of the same note
            notes[number] += f"\n{line}"
    # "See note 1." means nothing where the notes have no numbers, so note 1 is given in its place.
    for number, note in notes.items():
        notes[number] = re.sub(r"^See note (\d+)\.", lambda other: notes.get(other[1], other[0]), note)

    steps, when = [], None
    for line in lines[:end]:
        if WHEN.fullmatch(line):
            when = line
            continue
        cited = [number for number in re.findall(r"\[(\d+)\]", line) if number in notes]
        text = re.sub(r"\s*\[(\d+)\]", lambda mark: "" if mark[1] in cited else mark[0], line).strip()
        if text:
            steps.append({"date": when, "text": text, "notes": list(dict.fromkeys(notes[number] for number in cited))})
        when = None
    return steps
