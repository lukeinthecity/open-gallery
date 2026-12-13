"""Find works that are the same thing, and merge them into single entries.

Nothing is deleted: records stay separate in the database and are merged when
listed, so changing a rule here takes effect at once.

The image limits come from measuring this collection. Copies of one image on two
servers mostly differed by under 0.20, and no two different works by under 0.25.
"""

import re
import unicodedata
from itertools import combinations

from .fingerprint import difference
from .work import Work

SAME_IMAGE = 0.05  # one photograph, for works that exist only once
SIMILAR_PRINT = 0.10  # two impressions of a print, with the maker matching
SAME_TITLE_PRINT = 0.25  # the same, with both maker and title matching

# Media made in several copies. Two similar paintings are two works, but two
# impressions of one print are the same work.
MULTIPLES = re.compile(
    r"\b(print|woodblock|woodcut|engraving|etching|drypoint|aquatint|mezzotint|lithograph|screenprint|photograph"
    r"|albumen|gelatin silver|daguerreotype|photogravure)s?\b", re.IGNORECASE)
MINOR_WORDS = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "known", "of", "on", "or", "the", "to", "with"}

# A copy "after" someone, or a follower's work, is not that person's own work.
OTHER_HANDS = {"after", "circle", "copy", "follower", "imitator", "manner", "near", "school", "studio", "style", "workshop"}
# These only say how sure the museum is.
DOUBTS = {"attributed", "possibly", "probably"}

SAME_OBJECT, SHARED_IMAGE, ANOTHER_IMPRESSION = "same object", "same image", "another impression"


def why_same(a: Work, b: Work, difference_: float | None) -> str | None:
    """Say why two records are the same work, or None if they aren't."""
    if a.source == b.source and a.accession_number == b.accession_number:
        return SAME_OBJECT
    makers = _same_maker(a, b)
    if makers is False:
        return None

    same_item = bool(a.wikidata_id) and a.wikidata_id == b.wikidata_id
    if _is_multiple(a) and _is_multiple(b):
        # Wikidata often has one item for a print, shared by all its impressions.
        alike = makers and difference_ is not None and (
            difference_ <= SIMILAR_PRINT or difference_ <= SAME_TITLE_PRINT and _similar_title(a, b)
        )
        return ANOTHER_IMPRESSION if same_item or alike else None

    if same_item:
        return SAME_OBJECT
    # Artists repeated paintings almost exactly. Separate Wikidata items mean separate works.
    if a.wikidata_id and b.wikidata_id:
        return None
    return SHARED_IMAGE if difference_ is not None and difference_ <= SAME_IMAGE else None

def group(works: list[Work], fingerprints: dict[str, str]) -> list[tuple[Work, list[tuple[Work, str]]]]:
    """Return each entry to show, with the other records merged into it and why.

    Every merged record matches the one shown, so a chain of small similarities
    can't join works that aren't alike.
    """
    matches = {}
    for (i, a), (j, b) in combinations(enumerate(works), 2):
        prints = fingerprints.get(a.image_url), fingerprints.get(b.image_url)
        reason = why_same(a, b, difference(*prints) if all(prints) else None)
        if reason:
            matches.setdefault(i, {})[j] = reason
            matches.setdefault(j, {})[i] = reason

    merged, groups = set(), {}
    for i in sorted(matches, key=lambda i: _completeness(works[i]), reverse=True):
        if i not in merged:
            others = {j: reason for j, reason in matches[i].items() if j not in merged and j not in groups}
            groups[i] = [(works[j], reason) for j, reason in others.items()]
            merged |= others.keys()
    return [(work, groups.get(i, [])) for i, work in enumerate(works) if i not in merged]


def _completeness(work: Work) -> tuple:
    """Prefer the fullest record; the last parts only make the choice repeatable."""
    return (
        work.blurb_about == "work",
        bool(work.provenance) and not (work.provenance_source or "").startswith("Wikidata"),
        not work.blurb_url,  # the museum's own text
        len(work.provenance),
        bool(work.attribution),
        work.source,
        work.source_id,
    )


def _is_multiple(work: Work) -> bool:
    return bool(MULTIPLES.search(work.medium or ""))


def words(text: str) -> set[str]:
    plain = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    return set(re.findall(r"[a-z0-9]+", plain))


def _same_maker(a: Work, b: Work) -> bool | None:
    """Compare first-named makers. None if either record names nobody."""
    if not (a.attribution and b.attribution):
        return None
    first, second = (
        words(re.split(r"[(,]", work.attribution[0])[0]) - MINOR_WORDS - DOUBTS for work in (a, b)
    )
    if first & OTHER_HANDS != second & OTHER_HANDS:
        return False
    # Museums give names at different lengths: "Rembrandt" and "Rembrandt van Rijn".
    return bool(first and second) and (first <= second or second <= first)

def _similar_title(a: Work, b: Work) -> bool:
    # Prints in a series share its name, which says nothing about which print it is.
    first, second = (
        words(re.split(r",? from the (?:series|portfolio|book)", work.title, flags=re.IGNORECASE)[0]) - MINOR_WORDS
        for work in (a, b)
    )
    if not (first and second):
        return False
    return first == second or len(first & second) >= max(2, 0.6 * min(len(first), len(second)))
