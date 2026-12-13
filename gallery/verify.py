"""Check saved works against their live sources.

Each work is built again from scratch and compared with what is saved. If the
source has changed, the new version is kept and the change is recorded.

A check result holds:
  checked_at  when
  error       why the work couldn't be checked, or None
  fields      per section: {status, source, url}; status is "same", "changed",
              "absent" (the source gives nothing) or "unchecked"
  image       what is wrong with the image, or None
  rights      [{agrees, text}]: how the wikis' view of the rights compares
"""

from collections.abc import Iterator
from dataclasses import dataclass

from . import wiki
from .fetch import image_problem
from .sources import SOURCES
from .work import OPEN_RIGHTS, Skip, Work, now

# The sections shown in the app, and the saved fields each one covers.
SECTIONS = {
    "details": ("title", "date_text", "medium", "accession_number"),
    "attribution": ("attribution", "culture"),
    "blurb": ("blurb",),
    "provenance": ("provenance",),
    "credit_line": ("credit_line",),
    "rights": ("rights", "rights_url", "rights_note"),
}
BLURB_FIELDS = ("blurb", "blurb_about", "blurb_source", "blurb_url", "blurb_license", "blurb_license_url")
PROVENANCE_FIELDS = ("provenance", "provenance_source")
IMAGE_FIELDS = ("image_url", "image_large_url", "image_width", "image_height", "image_source")


@dataclass
class Outcome:
    work: Work  # the version to keep
    result: dict | None  # None if the work may no longer be shown
    removed_because: str | None = None


def verify(saved: list[Work]) -> Iterator[Outcome]:
    """Yield each outcome as it is known, so that it can be saved at once."""
    fresh = []
    for work in saved:
        module = SOURCES[work.source][0]
        try:
            live = module.to_work(module.record(work.source_id))
        except Skip as reason:
            yield Outcome(work, None, str(reason))
        except (OSError, KeyError, TypeError, ValueError) as error:
            yield Outcome(work, _failed(f"The museum's record couldn't be read: {error}"))
        else:
            live.wikidata_id = live.wikidata_id or work.wikidata_id
            fresh.append((work, live))

    try:
        evidence = wiki.enrich([live for _, live in fresh])
    except (OSError, KeyError, TypeError, ValueError) as error:
        print(f"  The wikis couldn't be checked: {error!r}")
        evidence = None
        for work, live in fresh:
            _keep_wiki_parts(work, live)

    for work, live in fresh:
        found = (evidence or {}).get((live.source, live.source_id))
        if found and found.disputed:
            yield Outcome(work, None, "Wikidata lists it as copyrighted")
        elif live.blurb and live.image_url:
            yield Outcome(live, _compare(work, live, evidence))
        else:
            missing = "description" if live.image_url else "image"
            yield Outcome(work, _failed(f"Its {missing} is no longer available from the source."))


def _failed(reason: str) -> dict:
    return {"checked_at": now(), "error": reason, "fields": {}, "image": None, "rights": []}


def _from_wiki(work: Work, section: str) -> bool:
    if section == "blurb":
        return (work.blurb_source or "").startswith("Excerpt from Wikipedia")
    if section == "provenance":
        return (work.provenance_source or "").startswith("Wikidata")
    return False


def _keep_wiki_parts(work: Work, live: Work) -> None:
    """With the wikis unreachable, hold on to what they gave us before."""
    names = ["wiki_links", "wikidata_id"]
    if _from_wiki(work, "blurb"):
        names += BLURB_FIELDS
    if _from_wiki(work, "provenance"):
        names += PROVENANCE_FIELDS
    if work.image_source:
        names += IMAGE_FIELDS
    for name in names:
        setattr(live, name, getattr(work, name))


def _compare(work: Work, live: Work, evidence: dict | None) -> dict:
    fields = {}
    for section, names in SECTIONS.items():
        before, after = ([getattr(w, name) for name in names] for w in (work, live))
        wiki_sourced = _from_wiki(live, section)
        if wiki_sourced and evidence is None:
            status = "unchecked"
        elif before != after:
            status = "changed"
        else:
            status = "same" if any(after) else "absent"
        source, url = live.museum, live.record_url
        if wiki_sourced:
            source, url = ("Wikipedia", live.blurb_url) if section == "blurb" else (
                "Wikidata", f"https://www.wikidata.org/wiki/{live.wikidata_id}")
        fields[section] = {"status": status, "source": source, "url": url}

    return {
        "image": image_problem(live.image_url),
        "error": None,
        "fields": fields,
        "rights": _compare_rights(live, evidence),
        "checked_at": now(),
    }


def _compare_rights(work: Work, evidence: dict | None) -> list[dict]:
    def note(agrees: bool | None, text: str) -> dict:
        return {"agrees": agrees, "text": text}

    if evidence is None:
        return [note(None, "The wikis couldn't be reached to compare rights.")]
    found = evidence.get((work.source, work.source_id))
    if not found:
        return [note(None, "No wiki record of this work to compare with.")]
    if not found.same_object:
        return [note(False, "The linked Wikidata record has a different museum or number, so it may be another work.")]

    notes = []
    if wiki.PUBLIC_DOMAIN & set(found.copyright):
        notes.append(note(True, "Wikidata also lists this work as public domain."))
    else:
        notes.append(note(None, "Wikidata gives no copyright status."))

    license_ = found.commons_license
    if license_ in OPEN_RIGHTS:
        notes.append(note(True, f"Wikimedia Commons marks its image as {license_}."))
    elif license_:
        notes.append(note(False, f"Wikimedia Commons' own image of this work is under {license_}, which has conditions."
                                 f" The image shown here is the museum's, under {work.rights}."))
    return notes
