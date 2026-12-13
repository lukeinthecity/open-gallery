"""Rijksmuseum, Amsterdam: collection data as Linked Art (no key needed).

A record here is several documents: the object, the size of its image, and the
nationality of each maker, which the museum keeps in the maker's own record.
"""

import re
from collections.abc import Iterator
from functools import cache
from itertools import chain, zip_longest

from .fetch import get_json
from .text import plain_text
from .work import CC0_NOTE, CC0_URL, Skip, Work

DATA = "https://data.rijksmuseum.nl"
SEARCH = f"{DATA}/search/collection"
PERMANENT = "https://id.rijksmuseum.nl/"  # how records name each other; a browser is sent on to the website
MUSEUM = "Rijksmuseum"
TOP_100 = f"{PERMANENT}260213"  # the museum's own choice of its best-known works

# Kinds of text in a record, by the ends of their addresses in Getty's vocabulary.
ACCESSION_NUMBER, PREFERRED = "300312355", "300404670"
MATERIALS, CREDIT_LINE, PROVENANCE, MAKER = "300435429", "300026687", "300444174", "300435416"
GALLERY_TEXT, ITS_WORDS = "300417268", "300048722"  # the label beside the work, and the part that describes it
WEB_PAGE, DATA_RECORD, NATIONALITY = "300264578", "300379475", "300379842"
ENGLISH = "300388277"

# How a record marks its image, as (name, note). Any other mark means it isn't open.
IMAGE_RIGHTS = {
    "https://creativecommons.org/publicdomain/mark/1.0/": ("Public Domain Mark", "No known copyright restrictions."),
    "https://creativecommons.org/publicdomain/zero/1.0/": ("CC0", CC0_NOTE),
}
# The licences a record may give for its own text, by the ends of their addresses.
TEXT_LICENSES = {
    "creativecommons.org/publicdomain/zero/1.0/": ("CC0", CC0_URL),
    "creativecommons.org/licenses/by/4.0/": ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"),
}
GAP = ["A gap in the known history."]  # the note on a step of the ownership history that is only "…"


def records(limit: int) -> Iterator[dict]:
    """The museum's Top 100: two paintings, then one object of another kind, and so on."""
    everything = _found({})
    painted = _found({"type": "painting"})

    def wholes(addresses: list[str]) -> Iterator[dict]:
        for address in addresses:
            found = record(address.rsplit("/", 1)[1])
            # The figures of a tomb, say, are listed one by one. The tomb as a whole is enough.
            if not any(whole["id"] in everything for whole in _all(found["object"].get("part_of"))):
                yield found

    paintings = wholes(painted)
    others = wholes([address for address in everything if address not in painted])
    # Naming the paintings twice takes two of them for each of the others.
    yield from (found for found in chain.from_iterable(zip_longest(paintings, paintings, others)) if found)


def record(source_id: str) -> dict:
    data = get_json(f"{DATA}/{source_id}")
    image = _open_image(data)
    people = [person for part in _parts(data) for person in _people(part)]
    return {
        "object": data,
        "image": get_json(f"{image[0]}/info.json") if image else {},
        "nationalities": {person: _nationality(person) for person in people},
    }


def to_work(record: dict) -> Work:
    data, size = record["object"], record["image"]
    image = _open_image(data)
    if not image:
        raise Skip("image not marked as open")
    rights, rights_note = IMAGE_RIGHTS[image[1]]
    width = min(size["width"], 600)

    texts = _all(data.get("referred_to_by"))
    names = _all(data.get("identified_by"))
    source_id = data["id"].rsplit("/", 1)[1]
    spans = _all(data.get("produced_by", {}).get("timespan"))
    dates = [_text(_all(span.get("identified_by"))) for span in spans]
    years = [_year(span.get(end)) for span in spans for end in ("begin_of_the_begin", "end_of_the_end")]
    years = [year for year in years if year is not None]
    makers, places = _makers(data, record["nationalities"])
    blurb, license_ = _description(data)
    provenance = _owners(_text(texts, PROVENANCE))
    return Work(
        source="rijksmuseum",
        source_id=source_id,
        museum=MUSEUM,
        accession_number=_text(names, ACCESSION_NUMBER) or "",
        title=_text([name for name in names if name.get("type") == "Name"], PREFERRED) or "Untitled",
        date_text="; ".join(dict.fromkeys(date for date in dates if date)) or None,
        year_from=min(years, default=None),
        year_to=max(years, default=None),
        attribution=makers,
        culture="; ".join(places) or None,
        medium=_text(texts, MATERIALS, only_english=True) or _materials(data),
        credit_line=_text(texts, CREDIT_LINE, only_english=True),
        provenance=provenance,
        provenance_source=MUSEUM if provenance else None,
        rights=rights,
        rights_url=image[1],
        rights_note=rights_note,
        blurb=blurb,
        blurb_source=MUSEUM if blurb else None,
        blurb_license=license_[0] if blurb and license_ else None,
        blurb_license_url=license_[1] if blurb and license_ else None,
        image_url=f"{image[0]}/full/{width},/0/default.jpg",
        image_large_url=f"{image[0]}/full/{min(size['width'], 1600)},/0/default.jpg" if size["width"] > 600 else None,
        image_width=width,
        image_height=round(size["height"] * width / size["width"]),
        page_url=_page(data) or f"{PERMANENT}{source_id}",
        record_url=f"{DATA}/{source_id}",
    )


def _found(more: dict) -> list[str]:
    """The addresses of the Top 100 works with an image. The search gives them 100 at a time."""
    page = get_json(SEARCH, {"memberOfSetId": TOP_100, "imageAvailable": "true"} | more)
    found = [item["id"] for item in page["orderedItems"]]
    while "next" in page:
        page = get_json(page["next"]["id"])
        found += [item["id"] for item in page["orderedItems"]]
    return found


def _all(value) -> list:
    """Records give one thing by itself and several as a list."""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _is(item: dict, kind: str) -> bool:
    return any(type_.get("id", "").endswith(kind) for type_ in _all(item.get("classified_as")))


def _in(item: dict, language: str) -> bool:
    return any(spoken.get("id", "").endswith(language) for spoken in _all(item.get("language")))


def _text(items: list[dict], kind: str | None = None, only_english: bool = False) -> str | None:
    """The first text of a kind: in English if there is one, or else as the record has it."""
    found = [item for item in items if (not kind or _is(item, kind)) and item.get("content")]
    found = [item for item in found if _in(item, ENGLISH)] or ([] if only_english else found)
    return plain_text(found[0]["content"]) if found else None


def _open_image(data: dict) -> tuple[str, str] | None:
    """The address of the picture, without its size, and the address of the mark that makes it open."""
    for page in _all(data.get("subject_of")):
        for file in _all(page.get("digitally_carried_by")):
            marks = [mark.get("content") for mark in _all(file.get("referred_to_by"))]
            for point in _all(file.get("access_point")):
                if "/full/" in point.get("id", "") and marks and all(mark in IMAGE_RIGHTS for mark in marks):
                    return point["id"].split("/full/")[0], marks[0]
    return None


def _page(data: dict) -> str | None:
    """The work's page on the museum's website. The record gives the Dutch one; the English is beside it."""
    for page in _all(data.get("subject_of")):
        for file in _all(page.get("digitally_carried_by")):
            if _is(file, WEB_PAGE):
                for point in _all(file.get("access_point")):
                    return point["id"].replace("/nl/collectie/object/", "/en/collection/object/")
    return None


def _description(data: dict) -> tuple[str | None, tuple[str, str] | None]:
    """The English text of the label beside the work, and the licence the record gives for its own text."""
    pages = _all(data.get("subject_of"))
    labels = [page for page in pages if _is(page, GALLERY_TEXT) and _in(page, ENGLISH)]
    stated = [
        type_.get("id", "") for page in pages if _is(page, DATA_RECORD)
        for right in _all(page.get("subject_to")) for type_ in _all(right.get("classified_as"))
    ]
    licenses = [TEXT_LICENSES[end] for address in stated for end in TEXT_LICENSES if address.endswith(end)]
    return _text([part for label in labels for part in _all(label.get("part"))], ITS_WORDS), next(iter(licenses), None)


def _materials(data: dict) -> str | None:
    """With no sentence about the materials, list them. "(metal)" after "silver" only tells it from the colour."""
    names = [note.get("@value") for material in _all(data.get("made_of")) for note in _english(material)]
    return ", ".join(dict.fromkeys(re.sub(r" \([^)]*\)$", "", name) for name in names if name)) or None


def _english(item: dict) -> list[dict]:
    return [note for note in _all(item.get("notation")) if isinstance(note, dict) and note.get("@language") == "en"]


def _parts(data: dict) -> list[dict]:
    """Each maker's share of the work."""
    return _all(data.get("produced_by", {}).get("part"))


def _people(part: dict) -> list[str]:
    """The addresses of a part's makers. A maker the museum has doubts about is given in a roundabout way."""
    doubted = [
        person for claim in _all(part.get("assigned_by")) if claim.get("assigned_property") == "carried_out_by"
        for person in _all(claim.get("assigned"))
    ]
    people = _all(part.get("carried_out_by")) + doubted
    return [person["id"] for person in people if isinstance(person, dict) and "id" in person]


def _makers(data: dict, nationalities: dict) -> tuple[list[str], list[str]]:
    """The makers, with any doubts kept, and the places where they made the work.

    The record says "painter: attributed to Rembrandt van Rijn, Amsterdam". The trade is left out,
    as it is often in Dutch, and the nationality is added in the way other museums give it.
    """
    makers, places = [], []
    for part in _parts(data):
        said = _text(_all(part.get("referred_to_by")), MAKER, only_english=True)
        if not said:
            continue
        # A maker's name can contain a comma, so count the places from the end.
        name, *made_in = re.sub(r"^[^:,]*: ", "", said).rsplit(", ", len(_all(part.get("took_place_at"))))
        places += made_in
        if name and name.lower() != "anonymous":
            nationality = next(filter(None, (nationalities.get(person) for person in _people(part))), None)
            makers.append(f"{name[0].upper()}{name[1:]}" + (f" ({nationality})" if nationality else ""))
    if not _parts(data):
        said = _text(_all(data.get("produced_by", {}).get("referred_to_by")), MAKER, only_english=True)
        if said and said.lower() != "anonymous":
            makers.append(f"{said[0].upper()}{said[1:]}")
    return list(dict.fromkeys(makers)), list(dict.fromkeys(places))


@cache
def _document(address: str) -> dict:
    """Something a record refers to. Makers and nationalities come up again and again, so each is asked for once."""
    return get_json(address.replace(PERMANENT, f"{DATA}/"))


def _nationality(person: str) -> str | None:
    kinds = [kind["id"] for kind in _all(_document(person).get("classified_as")) if _is(kind, NATIONALITY)]
    names = [_text(_all(_document(kind).get("identified_by")), only_english=True) for kind in kinds]
    return ", ".join(name for name in names if name and name != "unknown") or None


def _owners(text: str | None) -> list[dict]:
    """Split the ownership history into its steps. Each ends with ";", and notes on a step are in {braces}.

    A step that is only "…" stands for owners nobody knows of, which the entry says in words.
    """
    steps, depth = [{"text": "", "notes": []}], 0
    text = re.sub(r"_(\S[^_]*)_", r"\1", text or "")  # titles are marked _like this_
    for piece in re.split(r"(\{[^}]*\})", text):
        if piece.startswith("{"):
            # A note placed straight after the ";" is about the step that has just ended.
            about = steps[-1] if steps[-1]["text"].strip() or len(steps) == 1 else steps[-2]
            about["notes"].append(piece[1:-1].strip())
            if steps[-1]["text"].strip():
                steps.append({"text": "", "notes": []})
            continue
        for char in piece:
            depth += (char in "([") - (char in ")]" and depth > 0)
            if char == ";" and not depth:
                steps.append({"text": "", "notes": []})
            else:
                steps[-1]["text"] += char
    owners = []
    for step in steps:
        if said := " ".join(step["text"].split()):
            notes = [note for note in step["notes"] if note] + (GAP if said in ("…", "...") else [])
            owners.append({"date": None, "text": said, "notes": notes})
    return owners


def _year(moment: str | None) -> int | None:
    match = re.match(r"-?\d+", moment or "")
    return int(match[0]) if match else None
