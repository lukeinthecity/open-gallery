"""Group works by period, place and maker, and link related ones."""

import re
from collections import Counter

from .duplicates import DOUBTS, MINOR_WORDS, OTHER_HANDS, words
from .work import Work

UNDATED, UNPLACED, UNNAMED = "Date not recorded", "Place not recorded", "Maker not named"

# Each period with the first year after it. Negative years are BCE.
PERIODS = [
    ("Before 500 BCE", -500),
    ("500 BCE to 499 CE", 500),
    ("500 to 999", 1000),
    ("1000 to 1399", 1400),
    ("1400s", 1500),
    ("1500s", 1600),
    ("1600s", 1700),
    ("1700s", 1800),
    ("1800 to 1849", 1850),
    ("1850 to 1899", 1900),
    ("1900 onwards", 10_000),
]

# Places as today's names, with the words museums use for each.
PLACES = {
    "Austria": "austria austrian vienna",
    "Britain": "britain british england english scotland scottish wales welsh london",
    "China": "china chinese shanxi",
    "Cyprus": "cyprus cypriot",
    "Egypt": "egypt egyptian",
    "France": "france french paris saint-rémy-de-provence",
    "Germany": "germany german",
    "Ghana": "ghana ghanaian akan asante",
    "Greece": "greece greek crete cretan",
    "India": "india indian tamil",
    "Indonesia": "indonesia indonesian java javanese",
    "Iran": "iran iranian persia persian parthian elamite",
    "Iraq": "iraq iraqi assyrian babylonian mesopotamia",
    "Italy": "italy italian etruria etruscan florence",
    "Japan": "japan japanese",
    "Korea": "korea korean",
    "Low Countries": (
        "netherlands netherlandish dutch holland flanders flemish belgium belgian"
        " amsterdam antwerp brussels delft haarlem hague leiden utrecht"
    ),
    "Mexico": "mexico mexican",
    "Nigeria": "nigeria nigerian yoruba",
    "Peru and the Andes": "peru peruvian andes andean",
    "Poland": "poland polish",
    "Russia": "russia russian",
    "Spain": "spain spanish",
    "Switzerland": "switzerland swiss",
    "Thailand": "thailand thai",
    "Tibet and Nepal": "tibet tibetan nepal nepalese",
    "Turkey": "turkey turkish ottoman",
    "United States": "united states|america|american",
    "Vietnam": "vietnam vietnamese",
}
PLACE_PATTERNS = {
    place: re.compile(r"(?<!\w)(" + (names if "|" in names else names.replace(" ", "|")) + r")(?!\w)", re.IGNORECASE)
    for place, names in PLACES.items()
}

# Words in titles that describe the object, not its subject.
PLAIN_TITLE_WORDS = {"oil", "gouache", "painting", "distemper", "portrait", "study", "man", "woman", "young", "with", "two"}
MOST_RELATED = 6


def period(work: Work) -> str:
    if work.year_from is None:
        return UNDATED
    middle = (work.year_from + (work.year_to if work.year_to is not None else work.year_from)) / 2
    return next(name for name, end in PERIODS if middle < end)


def place(work: Work) -> str:
    """Where it was made or, if the museum doesn't say, the first-named maker's nationality."""
    nationality = " ".join(re.findall(r"\(([^)]*)", work.attribution[0])) if work.attribution else ""
    for text in (work.culture or "", nationality):
        found = [(match.start(), name) for name, pattern in PLACE_PATTERNS.items() if (match := pattern.search(text))]
        if found:
            return min(found)[1]
    return UNPLACED


def maker_names(works: list[Work]) -> list[str]:
    """The first-named maker of each work, spelled the same way wherever it's the same person."""
    names = [_maker(work) for work in works]
    longest = sorted({name for name in names if name != UNNAMED}, key=lambda name: (-len(words(name)), name))
    chosen = {UNNAMED: UNNAMED}
    for name in longest:
        # "Auguste Renoir" and "Pierre-Auguste Renoir". One shared word is too little to go on.
        fuller = next((
            other for other in longest
            if other in chosen.values() and len(words(name)) > 1 and words(name) <= words(other)
            and words(name) & OTHER_HANDS == words(other) & OTHER_HANDS
        ), name)
        chosen[name] = fuller
    return [chosen[name] for name in names]


def _maker(work: Work) -> str:
    if not work.attribution:
        return UNNAMED
    name = re.split(r"[(,]", work.attribution[0])[0].strip()
    # "Cabinet by Jacques Dubois" and "Painted decoration attributed to Charles-Nicolas Dodin".
    name = re.sub(r"^[A-Z][a-z]+(?: [a-z]+)* (?:by|attributed to) (?:the )?", "", name)
    # "Attributed to", and one museum's "Attributed here to".
    name = re.sub(rf"^(?:made by|(?:{'|'.join(DOUBTS)})(?: here)?(?: to| by)?)\s+(?:the\s+)?", "", name, flags=re.IGNORECASE)
    # "Tawaraya Sotatsu 俵屋宗達": the name again in its own writing, which the wall's index can't be filed by.
    name = re.sub(r"\s+[\u2E80-\u9FFF\uF900-\uFAFF]+$", "", name)
    return name or UNNAMED


def describe(works: list[Work]) -> list[dict]:
    """Give each work its key, period, place, maker and related works, in order."""
    facts = [
        {"key": f"{work.source}:{work.source_id}", "period": period(work), "place": place(work), "maker": maker}
        for work, maker in zip(works, maker_names(works))
    ]
    subjects = [
        {word for word in words(work.title) - MINOR_WORDS - PLAIN_TITLE_WORDS if len(word) > 3 and not word.isdigit()}
        for work in works
    ]
    uses = Counter(word for subject in subjects for word in subject)
    for i, fact in enumerate(facts):
        related = []
        for j, other in enumerate(facts):
            if i == j:
                continue
            score, reason = _relation(fact, other, subjects[i] & subjects[j], uses)
            if score:
                related.append((-score, _years_apart(works[i], works[j]), other["key"], reason))
        fact["related"] = [{"key": key, "reason": reason} for _, _, key, reason in sorted(related)[:MOST_RELATED]]
    return facts


def _relation(a: dict, b: dict, shared_words: set[str], uses: Counter) -> tuple[int, str]:
    score, reasons = 0, []
    if a["maker"] == b["maker"] != UNNAMED:
        score += 4
        reasons.append(f"Also {a['maker']}")
    if shared_words:
        word = min(shared_words, key=lambda word: (uses[word], word))
        # A word in many titles says little about what a work shows.
        score += 3 if uses[word] <= 5 else 1
        reasons.append(f"Title also mentions “{word.capitalize()}”")
    same_place = a["place"] == b["place"] != UNPLACED
    same_period = a["period"] == b["period"] != UNDATED
    if same_place or same_period:
        score += 2 if same_place and same_period else 1
        shared = [name for name, same in ((a["place"], same_place), (a["period"], same_period)) if same]
        reasons.append(f"Also {', '.join(shared)}")
    return score, reasons[0] if reasons else ""


def _years_apart(a: Work, b: Work) -> int:
    if a.year_from is None or b.year_from is None:
        return 10_000
    return abs(a.year_from - b.year_from)
