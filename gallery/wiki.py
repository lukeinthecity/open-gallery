"""Fill gaps in museum records from Wikidata, Wikipedia and Wikimedia Commons.

Works are matched by the museum's own Wikidata link or by accession number plus
museum, never by title. Museum text is never replaced.
"""

import re
import time
from collections import defaultdict
from dataclasses import dataclass
from urllib.parse import quote

from .fetch import MAX_TRIES, WIKI_PAUSE, get_json
from .text import plain_text
from .work import OPEN_RIGHTS, Work, is_https

WIKIDATA = "https://www.wikidata.org/w/api.php"
WIKIPEDIA = "https://en.wikipedia.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"

COLLECTIONS = {
    "cleveland": "Q657415",
    "chicago": "Q239303",
    "met": "Q160236",
    "getty": "Q731126",
    "rijksmuseum": "Q190804",
    "nga": "Q214867",
    "walters": "Q210081",
    "asianart": "Q1075126",  # Wikidata files the works under the Freer Gallery of Art, one of the museum's two parts
}
ANONYMOUS = "Q4233718"
COLLECTION, INVENTORY_NUMBER, COPYRIGHT_STATUS = "P195", "P217", "P6216"
CREATOR, IMAGE, OWNED_BY, START, END = "P170", "P18", "P127", "P580", "P582"
BLURB_LENGTH = 700
# Parts of the error codes that mean "busy", as opposed to "wrong question".
TEMPORARY_ERRORS = ("ratelimited", "maxlag", "readonly", "busy", "internal_api_error", "timeout", "backend-error")
PUBLIC_DOMAIN = {"Q19652", "Q88088423"}  # the second: dedicated to it by the rights holder
COPYRIGHTED = "Q50423863"


@dataclass
class Evidence:
    """What the wikis say about a work, for comparing with the museum."""
    same_object: bool  # Wikidata's record has this museum and accession number
    copyright: list[str]  # Wikidata's copyright statuses, as item ids
    commons_license: str | None

    @property
    def disputed(self) -> bool:
        """The museum says anyone may share it, but Wikidata says it is in copyright."""
        return self.same_object and COPYRIGHTED in self.copyright


def enrich(works: list[Work]) -> dict[tuple[str, str], Evidence]:
    """Fill gaps in the works. Returns evidence by (source, source_id)."""
    _match(works)
    matched = [work for work in works if work.wikidata_id]
    print(f"  {len(matched)} of {len(works)} works found on Wikidata.")
    entities = _entities({work.wikidata_id for work in matched}, "claims|sitelinks/urls")
    licenses = _add_links(matched, entities)
    _add_owners(matched, entities)
    _add_blurbs(matched, entities)

    evidence = {}
    for work in matched:
        entity = entities.get(work.wikidata_id, {})
        museums = [_value(claim)["id"] for claim in _claims(entity, COLLECTION)]
        numbers = [_value(claim) for claim in _claims(entity, INVENTORY_NUMBER)]
        evidence[work.source, work.source_id] = Evidence(
            same_object=COLLECTIONS.get(work.source) in museums and work.accession_number in numbers,
            copyright=[_value(claim)["id"] for claim in _claims(entity, COPYRIGHT_STATUS)],
            commons_license=licenses.get(work.wikidata_id),
        )
    return evidence


def written_about(search: str, museum: str) -> dict[str, dict]:
    """Wikidata records of a museum's works that have an English Wikipedia article.

    `search` finds the articles, such as those in a category. Only records that
    name the museum as the work's collection are kept. Those with articles in
    the most languages come first.
    """
    items, more = set(), {}
    while more is not None:
        data = _ask(WIKIPEDIA, {
            "action": "query", "generator": "search", "gsrsearch": search, "gsrlimit": 500,
            "prop": "pageprops", "ppprop": "wikibase_item", "formatversion": 2,
        } | more)
        pages = data.get("query", {}).get("pages", [])
        items |= {page["pageprops"]["wikibase_item"] for page in pages if page.get("pageprops")}
        more = data.get("continue")
    held = {
        item: entity for item, entity in _entities(items, "claims|sitelinks").items()
        if museum in {value["id"] for value in values(entity, COLLECTION)}
    }
    return dict(sorted(held.items(), key=lambda found: (-len(found[1].get("sitelinks", {})), found[0])))


def values(entity: dict, prop: str) -> list:
    """What a Wikidata record states for a property, leaving out what editors have marked as wrong."""
    return [_value(claim) for claim in _claims(entity, prop)]


class WikiError(OSError):
    """A wiki answered, but with an error message instead of data."""


def _ask(url: str, params: dict) -> dict:
    """Query a wiki. They report errors inside replies that otherwise look fine."""
    for attempt in range(1, MAX_TRIES + 1):
        data = get_json(url, params | {"format": "json"}, WIKI_PAUSE)
        error = data.get("error")
        if not error:
            return data
        code = error.get("code", "unknown")
        message = f"{code}: {error.get('info', 'no explanation given')}"
        if attempt == MAX_TRIES or not any(word in code for word in TEMPORARY_ERRORS):
            raise WikiError(message)
        wait = 20 * attempt
        print(f"  The wiki asked us to try again later ({message}); waiting {wait}s.")
        time.sleep(wait)
    raise AssertionError("unreachable")


def _chunks(values, size: int):
    values = sorted(values)
    for start in range(0, len(values), size):
        yield values[start:start + size]


def _match(works: list[Work]) -> None:
    """Find works by accession number, then confirm number and museum on the record."""
    for source, museum in COLLECTIONS.items():
        wanted = {w.accession_number: w for w in works if w.source == source and not w.wikidata_id}
        candidates = set()
        for chunk in _chunks(wanted, 8):  # searches have a length limit
            numbers = "|".join(f"P217={number}" for number in chunk)
            data = _ask(WIKIDATA, {
                "action": "query", "list": "search", "srlimit": 50,
                "srsearch": f'haswbstatement:P195={museum} haswbstatement:"{numbers}"',
            })
            candidates |= {hit["title"] for hit in data["query"]["search"]}

        found = defaultdict(set)
        for item, entity in _entities(candidates, "claims").items():
            if museum in {_value(claim)["id"] for claim in _claims(entity, COLLECTION)}:
                for claim in _claims(entity, INVENTORY_NUMBER):
                    found[_value(claim)].add(item)
        for number, work in wanted.items():
            if len(found[number]) == 1:  # several items for one number is ambiguous, so skip it
                work.wikidata_id = next(iter(found[number]))


def _entities(ids: set[str], props: str) -> dict[str, dict]:
    result = {}
    for chunk in _chunks(ids, 50):
        result |= _ask(WIKIDATA, {
            "action": "wbgetentities", "ids": "|".join(chunk), "props": props, "languages": "en|mul",
        })["entities"]
    return result


def _claims(entity: dict, prop: str) -> list[dict]:
    """Statements with a known value that editors haven't marked as wrong."""
    return [
        claim for claim in entity.get("claims", {}).get(prop, [])
        if claim["rank"] != "deprecated" and claim["mainsnak"]["snaktype"] == "value"
    ]


def _value(claim: dict):
    return claim["mainsnak"]["datavalue"]["value"]


def _commons_files(titles: set[str], width: int) -> dict[str, dict]:
    """Licence and scaled image URL per file. Width must be a size Commons allows."""
    result = {}
    for chunk in _chunks(titles, 50):
        data = _ask(COMMONS, {
            "action": "query", "titles": "|".join(chunk), "prop": "imageinfo",
            "iiprop": "url|size|extmetadata", "iiextmetadatafilter": "LicenseShortName",
            "iiurlwidth": width, "formatversion": 2,
        })
        result |= {page["title"]: page["imageinfo"][0] for page in data["query"]["pages"] if page.get("imageinfo")}
    return result


def _add_links(works: list[Work], entities: dict) -> dict[str, str | None]:
    """Add wiki links and missing images. Returns Commons' licence by Wikidata id."""
    files = {}
    for work in works:
        images = _claims(entities.get(work.wikidata_id, {}), IMAGE)
        if images:
            files[work.wikidata_id] = f"File:{_value(images[0])}"

    infos = _commons_files(set(files.values()), 960)
    licenses = {
        title: plain_text(info["extmetadata"].get("LicenseShortName", {}).get("value"))
        for title, info in infos.items()
    }

    # Show Commons' image where the museum's server won't serve ours.
    borrowers = {
        work.source_id: files[work.wikidata_id] for work in works
        if not work.image_url and licenses.get(files.get(work.wikidata_id)) in OPEN_RIGHTS
    }
    large = _commons_files(set(borrowers.values()), 1920)
    for work in works:
        file = borrowers.get(work.source_id) if not work.image_url else None
        if file and is_https(infos[file]["thumburl"]) and is_https(large[file]["thumburl"]):
            work.image_url = infos[file]["thumburl"]
            work.image_large_url = large[file]["thumburl"]
            work.image_width, work.image_height = infos[file]["width"], infos[file]["height"]
            work.image_source = f"Wikimedia Commons, {licenses[file]}"

    for work in works:
        sitelinks = entities.get(work.wikidata_id, {}).get("sitelinks", {})
        links = []
        articles = {
            match[1]: link["url"] for site, link in sitelinks.items()
            if (match := re.fullmatch(r"(?!commons|species|wikidata|meta)(\w+)wiki", site)) and is_https(link["url"])
        }
        if "en" in articles:
            links.append({"label": "Wikipedia article", "url": articles["en"]})
        else:
            for language, url in sorted(articles.items())[:3]:
                links.append({"label": f"Wikipedia article ({language})", "url": url})
        file = files.get(work.wikidata_id)
        if file in licenses:
            stated = f" (licence stated there: {licenses[file]})" if licenses[file] else ""
            links.append({
                "label": f"Image on Wikimedia Commons{stated}",
                "url": "https://commons.wikimedia.org/wiki/" + quote(file.replace(" ", "_")),
            })
        links.append({"label": "Wikidata record", "url": f"https://www.wikidata.org/wiki/{work.wikidata_id}"})
        work.wiki_links = links
    return {item: licenses.get(file) for item, file in files.items()}


def _year(claim: dict, prop: str) -> str:
    for snak in claim.get("qualifiers", {}).get(prop, []):
        if snak["snaktype"] == "value" and snak["datavalue"]["value"]["precision"] >= 9:
            return snak["datavalue"]["value"]["time"][1:5].lstrip("0")
    return ""


def _add_owners(works: list[Work], entities: dict) -> None:
    """List owners from Wikidata where the museum's open data gives none."""
    owners = {}
    for work in works:
        if work.provenance:
            continue
        claims = [
            claim for claim in _claims(entities.get(work.wikidata_id, {}), OWNED_BY)
            if _value(claim)["id"] != COLLECTIONS.get(work.source)
        ]
        if claims:
            owners[work.wikidata_id] = sorted(claims, key=lambda c: _year(c, START) or _year(c, END) or "9999")
    names = _entities({_value(c)["id"] for claims in owners.values() for c in claims}, "labels")
    for work in works:
        entries = []
        for claim in owners.get(work.wikidata_id, []):
            labels = names.get(_value(claim)["id"], {}).get("labels", {})
            label = labels.get("en") or labels.get("mul")
            if label:
                start, end = _year(claim, START), _year(claim, END)
                date = f"{start}–{end}" if start or end else None
                entries.append({"date": date, "text": label["value"], "notes": []})
        if entries:
            work.provenance = entries
            work.provenance_source = "Wikidata, edited by volunteers; may be incomplete or out of order"


def _article(entity: dict) -> str | None:
    return entity.get("sitelinks", {}).get("enwiki", {}).get("title")


def _maker_id(entity: dict) -> str | None:
    """The maker, only if there is exactly one and nothing qualifies the claim.

    Qualifiers carry doubt such as "circle of" or "attributed to".
    """
    if len(entity.get("claims", {}).get(CREATOR, [])) != 1:
        return None
    claims = _claims(entity, CREATOR)
    if not claims or claims[0].get("qualifiers") or _value(claims[0])["id"] == ANONYMOUS:
        return None
    return _value(claims[0])["id"]


def _add_blurbs(works: list[Work], entities: dict) -> None:
    """Use Wikipedia where the museum has no text: on the work, else its maker."""
    needed = [work for work in works if not work.blurb]
    articles, makers = {}, {}
    for work in needed:
        entity = entities.get(work.wikidata_id, {})
        if _article(entity):
            articles[work.wikidata_id] = ("work", _article(entity))
        elif _maker_id(entity):
            makers[work.wikidata_id] = _maker_id(entity)
    people = _entities(set(makers.values()), "sitelinks")
    for item, maker in makers.items():
        if _article(people.get(maker, {})):
            articles[item] = ("maker", _article(people[maker]))

    pages = {}
    for chunk in _chunks({title for _, title in articles.values()}, 20):
        data = _ask(WIKIPEDIA, {
            "action": "query", "titles": "|".join(chunk), "prop": "extracts|info",
            "exintro": 1, "explaintext": 1, "exlimit": 20, "formatversion": 2,
        })
        pages |= {page["title"]: page for page in data["query"]["pages"]}

    for work in needed:
        about, title = articles.get(work.wikidata_id, (None, None))
        page = pages.get(title, {})
        text = _excerpt(page.get("extract"))
        if text:
            work.blurb = text
            work.blurb_about = about
            work.blurb_source = f"Excerpt from Wikipedia, “{title}”"
            # Link the exact version quoted, whose history credits its authors.
            work.blurb_url = f"https://en.wikipedia.org/w/index.php?oldid={page['lastrevid']}"
            work.blurb_license = "CC BY-SA 4.0"
            work.blurb_license_url = "https://creativecommons.org/licenses/by-sa/4.0/"


def _excerpt(text: str | None) -> str | None:
    paragraph = next((line.strip() for line in (text or "").split("\n") if line.strip()), "")
    # Plain-text extracts drop sound links, leaving "(UK: , US: , ..." or "(; ...".
    paragraph = re.sub(r"\b(?:UK|US)(?: also)?: ?[,;] *", "", paragraph)
    paragraph = re.sub(r"\([\s,;]+", "(", paragraph).replace("()", "")
    paragraph = re.sub(r"\s+", " ", paragraph)
    if len(paragraph) > BLURB_LENGTH:
        cut = paragraph.rfind(". ", 0, BLURB_LENGTH)
        paragraph = (paragraph[:cut + 1] if cut > 0 else paragraph[:BLURB_LENGTH]) + " …"
    return paragraph or None
