"""J. Paul Getty Museum, collection data as Linked Art (no key needed).

A record here is two documents: the object, and the manifest of its images,
which gives the images' own licence.
"""

import re
from collections import defaultdict
from collections.abc import Iterator
from itertools import chain, zip_longest

from .fetch import get_json
from .text import plain_text
from .work import CC0_NOTE, CC0_URL, Skip, Work

DATA = "https://data.getty.edu/museum/collection"
OBJECT = f"{DATA}/object"
MUSEUM = "J. Paul Getty Museum"
TEXT_CREDIT = f"{MUSEUM}, © J. Paul Getty Trust"  # the licence asks for the copyright notice
IMAGE_CREDIT = "Getty asks for this credit: Digital image courtesy of Getty's Open Content Program."

# Kinds of text in a record, by the ends of their addresses in Getty's vocabularies.
ACCESSION_NUMBER, PREFERRED = "300312355", "300404670"
CULTURE, MADE_IN, MATERIALS, CREDIT_LINE, DESCRIPTION = "300055768", "300435448", "300435429", "300435418", "300080091"
MAKER = "thesaurus/producer-description"
CITATION = "http://vocab.getty.edu/aat/300311705"
SHORTEST_DESCRIPTION = 80  # some only say what the picture shows, in a few words
TEXT_LICENSES = {
    "http://creativecommons.org/licenses/by/4.0/": ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"),
    "http://creativecommons.org/publicdomain/zero/1.0/": ("CC0", CC0_URL),
}

# Open works with an image, the most written about first.
MOST_CITED = f"""
PREFIX crm: <http://www.cidoc-crm.org/cidoc-crm/>
SELECT ?object ?department (COUNT(DISTINCT ?text) AS ?citations) WHERE {{
  ?object a crm:E22_Human-Made_Object ;
    crm:P67i_is_referred_to_by <http://creativecommons.org/publicdomain/zero/1.0/>, ?text ;
    crm:P138i_has_representation ?image ;
    crm:P50_has_current_keeper ?department .
  ?text crm:P2_has_type <{CITATION}> .
}} GROUP BY ?object ?department ORDER BY DESC(?citations) ?object LIMIT 500"""


def records(limit: int) -> Iterator[dict]:
    """The most written about works of each department in turn, so that paintings don't crowd out the rest."""
    rows = get_json(f"{DATA}/sparql", {"query": MOST_CITED})["results"]["bindings"]
    departments = defaultdict(list)
    for row in rows:
        departments[row["department"]["value"]].append(row["object"]["value"])
    for address in chain.from_iterable(zip_longest(*departments.values())):
        if address:
            yield record(address.rsplit("/", 1)[1])


def record(source_id: str) -> dict:
    data = get_json(f"{OBJECT}/{source_id}")
    manifests = [page["id"] for page in data.get("subject_of", []) if "/iiif/manifest/3/" in page["id"]]
    return {"object": data, "manifest": get_json(manifests[0]) if manifests else {}}


def to_work(record: dict) -> Work:
    data, manifest = record["object"], record["manifest"]
    if "creativecommons.org/publicdomain/zero/" not in manifest.get("rights", ""):
        raise Skip("images not CC0")
    image, width = _image(data, manifest)

    texts = data.get("referred_to_by", [])
    production = data.get("produced_by", {})
    dates = production.get("timespan", {})
    blurb, license_ = _description(texts)
    if blurb and len(blurb) < SHORTEST_DESCRIPTION:
        blurb = None
    provenance = [step for change in data.get("changed_ownership_through", []) for step in _owners(change)]
    return Work(
        source="getty",
        source_id=data["id"].rsplit("/", 1)[1],
        museum=MUSEUM,
        accession_number=_text(data["identified_by"], ACCESSION_NUMBER) or "",
        title=_text([name for name in data["identified_by"] if name["type"] == "Name"], PREFERRED) or "Untitled",
        date_text="; ".join(name["content"] for name in dates.get("identified_by", [])) or None,
        year_from=_year(dates.get("begin_of_the_begin")),
        year_to=_year(dates.get("end_of_the_end")),
        attribution=_makers(production),
        culture=_text(texts, MADE_IN) or _text(texts, CULTURE),
        medium=_text(texts, MATERIALS),
        credit_line=_text(texts, CREDIT_LINE),
        provenance=provenance,
        provenance_source=MUSEUM if provenance else None,
        rights="CC0",
        rights_url=CC0_URL,
        rights_note=f"{CC0_NOTE} {IMAGE_CREDIT}",
        blurb=blurb,
        blurb_source=TEXT_CREDIT if blurb else None,
        blurb_license=license_[0] if blurb else None,
        blurb_license_url=license_[1] if blurb else None,
        image_url=f"{image}/full/{min(width, 600)},/0/default.jpg",
        image_large_url=f"{image}/full/{min(width, 1600)},/0/default.jpg" if width > 600 else None,
        page_url=next(page["id"] for page in data["subject_of"] if page["id"].startswith("https://www.getty.edu/")),
        record_url=data["id"],
    )


def _is(item: dict, kind: str) -> bool:
    return any(type_.get("id", "").endswith(kind) for type_ in item.get("classified_as", []))


def _text(items: list[dict], kind: str) -> str | None:
    """All current texts of one kind."""
    found = [plain_text(item.get("content")) for item in items if _is(item, kind) and "deprecated" not in item]
    return "; ".join(dict.fromkeys(text for text in found if text)) or None


def _description(texts: list[dict]) -> tuple[str | None, tuple[str, str] | None]:
    """The museum's description, if its own licence lets anyone share it."""
    for text in texts:
        if _is(text, DESCRIPTION) and "deprecated" not in text:
            for right in text.get("subject_to", []):
                for type_ in right.get("classified_as", []):
                    if type_.get("id") in TEXT_LICENSES:
                        return _from_markdown(text.get("content")), TEXT_LICENSES[type_["id"]]
    return None, None


def _from_markdown(text: str | None) -> str | None:
    text = re.sub(r"(?<!\\)(\*{1,3})(?=\S)(.+?)(?<=\S)(?<!\\)\1", r"\2", text or "", flags=re.DOTALL)
    text = re.sub(r"\[([^]]*)]\(https?://[^)]*\)", r"\1", text)
    return plain_text(re.sub(r"\\([\\`*_{}\[\]()#+.!-])", r"\1", text))


def _makers(production: dict) -> list[str]:
    """Works by several people have a part for each."""
    texts = production.get("referred_to_by", []) + [
        text for part in production.get("part", []) for text in part.get("referred_to_by", [])
    ]
    makers = [plain_text(text.get("content")) for text in texts if _is(text, MAKER)]
    makers = [re.sub(r"^and ", "", maker) for maker in makers if maker]
    return [maker for maker in dict.fromkeys(makers) if not maker.startswith("Unknown")]


def _owners(change: dict) -> Iterator[dict]:
    """One step of the ownership history: who had it, where, and what happened next."""
    names = [owner["_label"] for owner in change.get("transferred_title_to", []) if owner.get("_label")]
    for period in change.get("part_of", []):
        said = defaultdict(list)
        for text in period.get("referred_to_by", []):
            if content := plain_text(text.get("content")):
                said[text.get("_label")].append(content)
        parts = names + said["Provenance Location"] + said["Provenance Statement"]
        notes = said["Provenance Sales Statement"]
        if "Needs Review" in said["Provenance Proofed Statement"]:
            notes = notes + ["The museum marks this step as needing review."]
        dates = [plain_text(name["content"]) for name in period.get("timespan", {}).get("identified_by", [])]
        if parts:
            yield {"date": "; ".join(dates) or None, "text": ", ".join(dict.fromkeys(parts)), "notes": notes}


def _year(moment: str | None) -> int | None:
    match = re.match(r"-?\d+", moment or "")
    return int(match[0]) if match else None


def _image(data: dict, manifest: dict) -> tuple[str, int]:
    """The address of the main picture, without its size, and how wide it is."""
    for picture in data.get("representation", []):
        address = picture["id"].split("/full/")[0]
        for canvas in manifest.get("items", []):
            if canvas["id"].rsplit("/", 1)[1] == address.rsplit("/", 1)[1]:
                return address, canvas["width"]
    raise Skip("no main image")
