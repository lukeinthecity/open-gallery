"""The Walters Art Museum, Baltimore: its open data file and each work's own page (no key needed).

The file gives a work's plain facts. It doesn't say whether the work's picture may
be shared, nor who made it in the museum's own words ("After Raphael"). Both are on
the work's page on the museum's website, so a record here is the two together.
The museum's descriptions are under a licence with conditions and are not taken;
wiki.py supplies them.
"""

import csv
import re
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterator
from functools import cache
from html.parser import HTMLParser
from http.client import HTTPException
from itertools import chain, zip_longest
from urllib.parse import quote

from . import fetch, wiki
from .duplicates import OTHER_HANDS, words
from .fetch import get_rows
from .text import plain_text
from .work import CC0_NOTE, CC0_URL, URL_CHARACTERS, Skip, Work

DATA = "https://raw.githubusercontent.com/WaltersArtMuseum/api-thewalters-org/main/art.csv"
RECORDS = "https://github.com/WaltersArtMuseum/api-thewalters-org"
MUSEUM = "The Walters Art Museum"
IMAGE_CREDIT = "The museum asks for this credit: The Walters Art Museum."
NORMAL_WIDTH = 575  # of the smaller copy that the museum keeps of every picture
# The full picture is mostly 1800 a side at most. A few are the photographer's own, 10,000 across: too much to show.
LARGEST = 4096

# The columns kept from the file. ResourceURL is the museum's lasting address for the work's page.
COLUMNS = (
    "ObjectID", "AccessionNumber", "Title", "DateText", "DateBeginYear", "DateEndYear", "Medium", "Culture",
    "Classification", "ObjectName", "Provenance", "ResourceURL", "Images",
)

# How a page marks a picture that anyone may share, as (name, address, note). Any other mark means it isn't open.
OPEN_MARKS = {
    "creativecommons.org/publicdomain/zero/1.0": ("CC0", CC0_URL, CC0_NOTE),
    "creativecommons.org/publicdomain/mark/1.0": (
        "Public Domain Mark", "https://creativecommons.org/publicdomain/mark/1.0/", "No known copyright restrictions.",
    ),
}

# Where English Wikipedia files its articles about the museum's works, and the museum and "painting" on Wikidata.
CATEGORIES = (
    "Collection of the Walters Art Museum", "Paintings in the Walters Art Museum",
    "Illuminated manuscripts in the Walters Art Museum",
)
ON_WIKIDATA, PAINTING = "Q210081", "Q3305213"

# Roles that say no more than that the person made the work, and names that say no more than that nobody knows who.
PLAIN_ROLES = {"", "artist", "painter", "sculptor"}
NOBODY = {"anonymous", "unidentified", "unknown"}
# How many of one maker's works to take when only the maker has an article: each would say the same.
MOST_BY_ONE_MAKER = 2


def records(limit: int) -> Iterator[dict]:
    """Works that can be given a description, as Wikipedia has an article about them or about their maker.

    The best known come first, one of each kind in turn, or European paintings would fill the list.
    """
    kinds = defaultdict(list)
    for numbers, by_its_maker in _written_about():
        for number in sorted(numbers):
            found = _index().execute(
                "SELECT * FROM objects WHERE AccessionNumber = ? AND Images != ''", (number,)
            ).fetchone()
            if found:
                # Half the works have no classification, but all are named as a kind of object.
                kind = found["Classification"] or (found["ObjectName"] or "").split(";")[0].strip()
                kinds[kind].append((found["ObjectID"], by_its_maker))
                break
    described = Counter()  # by maker, the works that only an article about the maker describes
    for source_id, by_its_maker in filter(None, chain.from_iterable(zip_longest(*kinds.values()))):
        found = record(source_id)
        if by_its_maker:
            # An article about Raphael describes nothing that is only "after Raphael", whatever Wikidata says.
            if not _names_its_maker(found["page"]["makers"]):
                continue
            maker = next(maker["name"] for maker in found["page"]["makers"] if not maker["people"])
            if described[maker] == MOST_BY_ONE_MAKER:
                continue
            described[maker] += 1
        yield found


def _written_about() -> list[tuple[set[str], bool]]:
    """The museum's numbers for each work that Wikipedia can describe, the best known first.

    With each comes whether it is the maker that Wikipedia describes and not the work.
    Wikidata's record must name the museum and give the work's number there, as that is how wiki.py
    finds it. Few of its records of the museum's works do, and most of those are paintings.
    """
    held = wiki.written_about(f'incategory:"{"|".join(CATEGORIES)}"', ON_WIKIDATA)
    # Works of other kinds seldom have an article, but their makers often do. Paintings are left to the articles.
    others = wiki._ask(wiki.WIKIDATA, {
        "action": "query", "list": "search", "srlimit": 500,
        "srsearch": f"haswbstatement:{wiki.COLLECTION}={ON_WIKIDATA} -haswbstatement:P31={PAINTING}",
    })["query"]["search"]
    held |= {
        item: entity
        for item, entity in wiki._entities({hit["title"] for hit in others} - held.keys(), "claims|sitelinks").items()
        if ON_WIKIDATA in {value["id"] for value in wiki.values(entity, wiki.COLLECTION)}
    }
    # As wiki.py does: the work's own article, or else that of its one undoubted maker.
    makers = {item: wiki._maker_id(entity) for item, entity in held.items() if not wiki._article(entity)}
    people = wiki._entities({maker for maker in makers.values() if maker}, "sitelinks")
    fame = {}
    for item, entity in held.items():
        maker = people.get(makers.get(item), {})
        if wiki._article(entity) or wiki._article(maker):
            fame[item] = (-len(entity.get("sitelinks", {})), -len(maker.get("sitelinks", {})), item)
    numbers = {item: set(wiki.values(entity, wiki.INVENTORY_NUMBER)) for item, entity in held.items()}
    # Two records with one number can't be told apart, so wiki.py would match neither.
    times = Counter(number for found in numbers.values() for number in found)
    return [
        ({number for number in numbers[item] if times[number] == 1}, item in makers) for item in sorted(fame, key=fame.get)
    ]


def record(source_id: str) -> dict:
    index = _index()
    data = index.execute("SELECT * FROM objects WHERE ObjectID = ?", (source_id,)).fetchone()
    if not data:
        raise OSError(f"the museum's data has no object {source_id}")
    page = _Page()
    page.feed(_read_page(data["ResourceURL"] or ""))
    page.close()
    if page.number != data["AccessionNumber"]:
        raise OSError(f"the museum's page for {data['AccessionNumber']} doesn't say that it is about that work")
    return {"object": dict(data), "page": page.said(lambda name: _is_a_people(index, name))}


def to_work(record: dict) -> Work:
    data, page = record["object"], record["page"]
    picture, (rights, rights_url, rights_note) = _open_picture(page)
    width, height = picture["width"], picture["height"]
    shown = min(width, NORMAL_WIDTH)
    large = width > NORMAL_WIDTH and max(width, height) <= LARGEST
    folder, name = picture["address"].rsplit("/", 1)
    provenance = _owners(_text(data["Provenance"]))
    peoples = [maker["name"] for maker in page["makers"] if maker["people"]]
    cultures = [culture.strip() for culture in (data["Culture"] or "").split(";") if culture.strip()]
    return Work(
        source="walters",
        source_id=data["ObjectID"],
        museum=MUSEUM,
        accession_number=data["AccessionNumber"],
        title=_text(data["Title"]) or "Untitled",
        date_text=_text(data["DateText"]),
        year_from=_year(data["DateBeginYear"]),
        year_to=_year(data["DateEndYear"]),
        attribution=list(dict.fromkeys(_maker(maker) for maker in page["makers"] if not maker["people"])),
        culture="; ".join(dict.fromkeys(peoples + cultures + page["made_in"])) or None,
        medium=_text(data["Medium"]),
        credit_line=page["credit_line"],
        provenance=provenance,
        provenance_source=MUSEUM if provenance else None,
        rights=rights,
        rights_url=rights_url,
        rights_note=f"{rights_note} {IMAGE_CREDIT}",
        image_url=f"{folder}/large/l_{name}" if width > NORMAL_WIDTH else picture["address"],
        image_large_url=picture["address"] if large else None,
        image_width=shown,
        image_height=round(height * shown / width),
        page_url=quote(data["ResourceURL"], safe=URL_CHARACTERS),
        record_url=RECORDS,
    )


def _index() -> sqlite3.Connection:
    index = _read_file()
    if isinstance(index, Exception):
        raise OSError(f"the museum's data file couldn't be read: {index!r}")
    return index


@cache
def _read_file() -> sqlite3.Connection | Exception:
    """Put what is needed from the file into a database that SQLite deletes when the program ends.

    A failure is returned, not raised, so that it is remembered: the file is far
    too large to try again for every work.
    """
    index = sqlite3.connect("")  # with no name, a private file that isn't kept
    index.row_factory = sqlite3.Row
    try:
        index.execute(f"CREATE TABLE objects ({', '.join(COLUMNS)})")
        index.execute("CREATE TABLE peoples (word PRIMARY KEY)")
        for row in get_rows(DATA):
            index.execute(
                f"INSERT INTO objects VALUES ({', '.join('?' * len(COLUMNS))})", tuple(row[column] for column in COLUMNS)
            )
            index.executemany("INSERT OR IGNORE INTO peoples VALUES (?)", ((word,) for word in _words(row["Culture"])))
        index.execute("CREATE INDEX objects_id ON objects (ObjectID)")
        index.execute("CREATE INDEX objects_number ON objects (AccessionNumber)")
    except (OSError, KeyError, ValueError, csv.Error) as error:  # KeyError: the file has lost a column
        index.close()
        return error
    return index


def _read_page(address: str) -> str:
    """The text of a work's page."""
    try:
        text = fetch.get_text(quote(address, safe=URL_CHARACTERS))
    except (HTTPException, ValueError) as error:  # the connection broke part-way, or this isn't text
        raise OSError(f"the museum's page couldn't be read: {error!r}") from error
    # The server doesn't say how long a page is, so its last line is the only proof that all of it came.
    if "</html>" not in text:
        raise OSError("the museum's page was cut short")
    return text


class _Page(HTMLParser):
    """Gathers from a work's page what the file leaves out.

    The pictures are the slides at the top. Under each is the museum's mark: a link to
    the licence it gives the picture, or the words "Under Copyright". A maker is listed
    as a link and what the maker did, "After Raphael (Italian, 1483-1520) (Artist)", and
    a place in the same way. The page's tags don't always close in order, so nothing
    here counts on that.
    """

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.number, self.no_photo = None, False
        self.pictures, self.makers, self.places, self.heading, self.credit_line = [], [], [], [], []
        self.among_pictures = self.in_main_picture = False
        # The list that text is being added to, and the closing tag that ends it: None for whichever comes next.
        self.into = self.until = None
        self.listed = {"name": [], "role": []}  # the maker or place being read

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        self.number = self.number or attrs.get("data-object-accession-no")  # on the first part of the page
        if tag == "section":
            self.among_pictures = "section-item" in classes
        elif self.among_pictures:
            self.picture_part(tag, attrs, classes)
        elif tag == "a" and "/browse/place/" in (attrs.get("href") or ""):
            self.list_in(self.places, "name", "a")
        elif tag == "div" and "section__author" in classes:
            self.list_in(self.makers, "role")
        elif tag == "a" and self.into is self.listed["role"]:  # the link in a maker's line is the name
            self.gather(self.listed["name"], "a")
        elif tag == "h3" and self.until != "h3":
            self.heading = []
            self.gather(self.heading, "h3")
        elif tag == "p" and self.into is None and not self.credit_line and _said(self.heading) == "Credit Line":
            self.gather(self.credit_line, "p")

    def picture_part(self, tag, attrs, classes):
        if tag == "div" and "item" in classes:
            self.pictures.append({"mark": []})
        elif tag == "div" and "section__image" in classes:  # holds the words "no photo available"
            self.no_photo = True
        elif not self.pictures:
            return
        elif tag == "a" and "item__image" in classes:
            self.in_main_picture = True
        elif tag == "img" and self.in_main_picture and attrs.get("src"):
            self.pictures[-1].setdefault("address", attrs["src"])
            for side in ("width", "height"):
                if (attrs.get(side) or "").isdigit():
                    self.pictures[-1].setdefault(side, int(attrs[side]))
        elif tag == "a" and (attrs.get("href") or "").startswith("http") and not self.pictures[-1]["mark"]:
            self.pictures[-1]["mark"].append(attrs["href"])
        elif tag == "div" and "art--copyright-text" in classes:
            self.gather(self.pictures[-1]["mark"], "div")

    def list_in(self, group: list, part: str, until: str | None = None):
        self.listed = {"name": [], "role": []}
        group.append(self.listed)
        self.gather(self.listed[part], until)

    def gather(self, into: list, until: str | None):
        self.into, self.until = into, until

    def handle_data(self, data):
        if self.into is not None:
            self.into.append(data)

    def handle_endtag(self, tag):
        if tag == "a":
            self.in_main_picture = False
        if self.into is None or self.until not in (tag, None):
            return
        if self.into is self.listed["name"]:  # what the maker did, or the place was, comes next
            self.gather(self.listed["role"], None)
        else:
            self.into = self.until = None

    def said(self, is_a_people) -> dict:
        """What was gathered, as plain values. is_a_people tells a people ("Egyptian") from a person."""
        makers, places = ([(_said(one["name"]), _said(one["role"])) for one in group] for group in (self.makers, self.places))
        return {
            "pictures": [picture | {"mark": _said(picture["mark"])} for picture in self.pictures],
            "no_photo": self.no_photo,
            "makers": [
                # The role is in brackets, and may have brackets of its own: "(Engraver (Inciser))".
                {"name": name, "role": re.sub(r"^\((.*)\)$", r"\1", role), "people": is_a_people(name)}
                for name, role in makers if name and name.lower() not in NOBODY
            ],
            "made_in": [name for name, role in places if role == "(Place of Origin)"],
            "credit_line": _said(self.credit_line) or None,
        }


def _said(parts: list[str]) -> str:
    return " ".join("".join(parts).split())


def _words(text: str | None) -> list[str]:
    return re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", (text or "").lower())


def _is_a_people(index: sqlite3.Connection, name: str) -> bool:
    """Whether a maker is a people or a place, as in "Egyptian" or "South Arabian", and not somebody's name.

    Nothing in the museum's data says which. But it files every work under a culture in the same
    words, so a name made up only of words that it uses for cultures is taken to be one.
    """
    its = set(_words(name))
    known = index.execute(f"SELECT COUNT(*) FROM peoples WHERE word IN ({', '.join('?' * len(its))})", tuple(its))
    return bool(its) and known.fetchone()[0] == len(its)


def _open_picture(page: dict) -> tuple[dict, tuple[str, str, str]]:
    """The work's main picture, and the open mark that the museum gives it.

    Skip only when the page says that the picture can't be shared. A page that says nothing
    readable may have been redesigned, which is no reason to drop a work from the collection.
    """
    if not page["pictures"]:
        if page["no_photo"]:
            raise Skip("no photo")
        raise OSError("the museum's page has no picture that could be found")
    picture = page["pictures"][0]
    if not picture["mark"]:
        raise OSError("the museum's page doesn't say whether its picture may be shared")
    mark = OPEN_MARKS.get(re.sub(r"^https?://(www\.)?|/$", "", picture["mark"]))
    if not mark:
        raise Skip(f"image marked: {picture['mark']}")
    return picture, mark


def _text(value: str | None) -> str | None:
    """The file writes every quotation mark twice."""
    return plain_text((value or "").replace('""', '"'))


def _year(text: str | None) -> int | None:
    """The file gives 0 where it has no year."""
    return int(text) or None if re.fullmatch(r"-?\d+", text or "") else None


def _names_its_maker(makers: list[dict]) -> bool:
    """Whether the museum says who made the work, and not only whose follower or copyist did."""
    named = [maker["name"] for maker in makers if not maker["people"]]
    return bool(named) and not words(named[0].split("(")[0]) & OTHER_HANDS


def _maker(maker: dict) -> str:
    """The museum's wording, which keeps doubts such as "Follower of", with what the maker did if not the art."""
    role = maker["role"].lower()
    # "Workshop of Orcagna" is listed as a workshop, which adds nothing.
    return maker["name"] if role in PLAIN_ROLES or maker["name"].lower().startswith(role) else f"{maker['name']}, {role}"


def _owners(text: str | None) -> list[dict]:
    """Split the museum's paragraph into steps at its semicolons. Its footnotes become the steps' notes.

    A footnote's number is given twice: in the step, and where the footnotes begin, straight after the last step.
    """
    text = text or ""
    starts = [found.start() for found in re.finditer(r"\[1\]", text)]
    body, numbered = (text[:starts[1]], text[starts[1]:]) if len(starts) > 1 else (text, "")
    parts = re.split(r"\[(\d+)\]\.?", numbered)[1:]
    footnotes = {number: note.strip() for number, note in zip(parts[::2], parts[1::2])}
    steps = []
    for part in re.split(r";(?![^()\[\]]*[)\]])", body):  # not the semicolons inside brackets
        cited = [number for number in re.findall(r"\[(\d+)\]", part) if footnotes.get(number)]
        step = " ".join(re.sub(r"\s*\[(\d+)\]", lambda mark: "" if mark[1] in cited else mark[0], part).split())
        if step:
            steps.append({"date": None, "text": step, "notes": [footnotes[number] for number in cited]})
    return steps
