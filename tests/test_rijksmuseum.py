"""Reading the Rijksmuseum's records."""

import copy
import unittest
from unittest.mock import patch

from gallery import browse, rijksmuseum
from gallery.work import Skip

from . import make_work

AAT = "http://vocab.getty.edu/aat/"
ID = "https://id.rijksmuseum.nl/"
DATA = "https://data.rijksmuseum.nl/"
ENGLISH, DUTCH = [{"id": AAT + "300388277"}], [{"id": AAT + "300388256"}]
PUBLIC_DOMAIN = "https://creativecommons.org/publicdomain/mark/1.0/"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
IN_COPYRIGHT = "https://rightsstatements.org/vocab/InC/1.0/"
VERMEER, FRAMERS, NOBODY = ID + "21", ID + "22", ID + "23"
HISTORY = (
    "…; ? Jacob Dissius, Delft;{Montias 1989, p. 246.} his sale, Amsterdam (J. Yver; P. Cok), 1696, to the dealer"
    " <em>Rooleeuw</em> {Hoet 1752.} from whose heirs to the museum, 1908 {Reconstructed in _<em>Catalogue</em>_ 2007.}"
)


def text(kind, content, language=None, **more):
    return {"classified_as": [{"id": AAT + kind}], "content": content, **({"language": language} if language else {}), **more}


def picture(*marks):
    return {"digitally_carried_by": [{
        "access_point": [{"id": "https://iiif.micr.io/abc/full/max/0/default.jpg"}],
        "referred_to_by": [{"content": mark} for mark in marks],
    }]}


RECORD = {
    "object": {
        "id": ID + "2001",
        "identified_by": [
            {"type": "Identifier", **text("300312355", "SK-A-1")},
            {"type": "Name", **text("300404670", "Het melkmeisje", DUTCH)},
            {"type": "Name", **text("300404670", "The Milkmaid", ENGLISH)},
            {"type": "Name", **text("300417200", "A maid pouring milk", ENGLISH)},
        ],
        "produced_by": {
            "timespan": {
                "identified_by": [{"content": "ca. 1660", "language": DUTCH}, {"content": "c. 1660", "language": ENGLISH}],
                "begin_of_the_begin": "1660-01-01T00:00:00Z", "end_of_the_end": "1661-12-31T23:59:59Z",
            },
            "part": [
                {
                    "carried_out_by": [{"id": VERMEER}],
                    "took_place_at": [{"id": ID + "31"}],
                    "referred_to_by": [
                        text("300435416", "schilder: Johannes Vermeer, Delft", DUTCH),
                        text("300435416", "painter: Johannes Vermeer, Delft", ENGLISH),
                    ],
                },
                {   # A maker the museum isn't sure of, whose name has a comma and who has no place.
                    "assigned_by": [{"assigned_property": "carried_out_by", "assigned": [{"id": FRAMERS}]}],
                    "referred_to_by": [text("300435416", "lijstenmaker: attributed to Smit, Jansen & Co.", ENGLISH)],
                },
                {"carried_out_by": [{"id": NOBODY}], "referred_to_by": [text("300435416", "anonymous", ENGLISH)]},
            ],
        },
        "made_of": [
            {"notation": [{"@language": "en", "@value": "canvas"}, {"@language": "nl", "@value": "doek"}]},
            {"notation": [{"@language": "en", "@value": "oil paint (paint)"}]},
            {"notation": [{"@language": "nl", "@value": "vernis"}]},
        ],
        "referred_to_by": [
            text("300435429", "olieverf op doek", DUTCH),
            text("300435429", "oil on canvas", ENGLISH),
            text("300026687", "Aankoop met steun van de Vereniging Rembrandt", DUTCH),
            text("300026687", "Purchased with the support of the Vereniging Rembrandt", ENGLISH),
            text("300444174", HISTORY, ENGLISH),
        ],
        "subject_of": [
            picture(PUBLIC_DOMAIN),
            {
                "digitally_carried_by": [{
                    "access_point": [{"id": "https://www.rijksmuseum.nl/nl/collectie/object/SK-A-1--0f"}],
                    "classified_as": [{"id": AAT + "300264578"}],
                }],
                "language": DUTCH,
            },
            {"classified_as": [{"id": AAT + "300417268"}], "language": DUTCH, "part": [text("300048722", "Een dienstmeid.")]},
            {
                "classified_as": [{"id": AAT + "300417268"}], "language": ENGLISH,
                "part": [
                    text("300048722", "A maidservant pours milk."),
                    {"classified_as": [{"id": AAT + "300312075"}], "part": [{"content": "Johannes Vermeer (1632-1675)"}]},
                ],
            },
            {"id": DATA + "2001", "classified_as": [{"id": AAT + "300379475"}], "subject_to": [{"classified_as": [{"id": CC0}]}]},
        ],
    },
    "image": {"width": 900, "height": 1200},
    "nationalities": {VERMEER: "North Netherlandish", FRAMERS: None, NOBODY: None},
}


class Rijksmuseum(unittest.TestCase):
    def setUp(self):
        self.record = copy.deepcopy(RECORD)
        self.object = self.record["object"]

    def test_a_full_record(self):
        work = rijksmuseum.to_work(self.record)
        self.assertEqual((work.source_id, work.title, work.accession_number), ("2001", "The Milkmaid", "SK-A-1"))
        self.assertEqual((work.date_text, work.year_from, work.year_to), ("c. 1660", 1660, 1661))
        self.assertEqual(work.attribution, ["Johannes Vermeer (North Netherlandish)", "Attributed to Smit, Jansen & Co."])
        self.assertEqual((work.culture, work.medium), ("Delft", "oil on canvas"))
        self.assertEqual(work.credit_line, "Purchased with the support of the Vereniging Rembrandt")
        self.assertEqual((work.blurb, work.blurb_source, work.blurb_license), ("A maidservant pours milk.", "Rijksmuseum", "CC0"))
        self.assertEqual((work.rights, work.rights_url), ("Public Domain Mark", PUBLIC_DOMAIN))
        self.assertEqual(work.image_url, "https://iiif.micr.io/abc/full/600,/0/default.jpg")
        self.assertEqual(work.image_large_url, "https://iiif.micr.io/abc/full/900,/0/default.jpg")  # no wider than the original
        self.assertEqual((work.image_width, work.image_height), (600, 800))
        self.assertEqual(work.page_url, "https://www.rijksmuseum.nl/en/collection/object/SK-A-1--0f")
        self.assertEqual(work.record_url, DATA + "2001")

    def test_the_ownership_history_is_split_into_steps_with_their_notes(self):
        self.assertEqual(rijksmuseum.to_work(self.record).provenance, [
            {"date": None, "text": "…", "notes": ["A gap in the known history."]},
            {"date": None, "text": "? Jacob Dissius, Delft", "notes": ["Montias 1989, p. 246."]},
            {"date": None, "text": "his sale, Amsterdam (J. Yver; P. Cok), 1696, to the dealer Rooleeuw", "notes": ["Hoet 1752."]},
            {"date": None, "text": "from whose heirs to the museum, 1908", "notes": ["Reconstructed in Catalogue 2007."]},
        ])

    def test_only_images_marked_as_open_are_accepted(self):
        for marks in ((IN_COPYRIGHT,), (PUBLIC_DOMAIN, IN_COPYRIGHT), ()):
            self.object["subject_of"][0] = picture(*marks)
            with self.subTest(marks=marks), self.assertRaises(Skip):
                rijksmuseum.to_work(self.record)
        self.object["subject_of"][0] = picture(CC0)
        self.assertEqual(rijksmuseum.to_work(self.record).rights, "CC0")
        del self.object["subject_of"][0]
        with self.assertRaises(Skip):
            rijksmuseum.to_work(self.record)

    def test_dutch_is_used_for_a_title_only(self):
        for texts in (self.object["identified_by"], self.object["referred_to_by"], self.object["subject_of"]):
            texts[:] = [each for each in texts if each.get("language") != ENGLISH]
        work = rijksmuseum.to_work(self.record)
        self.assertEqual((work.title, work.medium, work.credit_line), ("Het melkmeisje", "canvas, oil paint", None))
        self.assertEqual((work.blurb, work.blurb_source, work.blurb_license, work.provenance), (None, None, None, []))

    def test_a_small_image_is_not_enlarged(self):
        self.record["image"] = {"width": 400, "height": 300}
        work = rijksmuseum.to_work(self.record)
        self.assertTrue(work.image_url.endswith("/full/400,/0/default.jpg"))
        self.assertEqual((work.image_large_url, work.image_width, work.image_height), (None, 400, 300))

    def test_a_work_made_in_two_goes_and_one_with_no_named_share(self):
        made = self.object["produced_by"]
        made["timespan"] = [made["timespan"], {"identified_by": [{"content": "1898", "language": ENGLISH}],
                                               "begin_of_the_begin": "1898-01-01T00:00:00Z"}]
        del made["part"]
        made["referred_to_by"] = [text("300435416", "workshop of Geertgen tot Sint Jans", ENGLISH)]
        work = rijksmuseum.to_work(self.record)
        self.assertEqual((work.date_text, work.year_from, work.year_to), ("c. 1660; 1898", 1660, 1898))
        self.assertEqual((work.attribution, work.culture), (["Workshop of Geertgen tot Sint Jans"], None))


class Fetching(unittest.TestCase):
    """What the module asks the museum for, answered from here."""

    def setUp(self):
        rijksmuseum._document.cache_clear()
        self.addCleanup(rijksmuseum._document.cache_clear)
        self.asked = []

    def answer(self, pages):
        def get_json(url, params=None):
            self.asked.append(url)
            return pages[url, (params or {}).get("type")] if params else pages[url]
        return patch("gallery.rijksmuseum.get_json", side_effect=get_json)

    def test_nationalities_come_from_the_makers_own_records(self):
        kind = [{"id": AAT + "300379842"}]
        pages = {
            DATA + "21": {"classified_as": [{"id": ID + "41", "classified_as": [{"id": AAT + "300055147"}]},
                                            {"id": ID + "42", "classified_as": kind}]},
            DATA + "22": {"classified_as": [{"id": ID + "43", "classified_as": kind}]},
            DATA + "23": {},
            DATA + "42": {"identified_by": [{"content": "Noord-Nederlands", "language": DUTCH},
                                            {"content": "North Netherlandish", "language": ENGLISH}]},
            DATA + "43": {"identified_by": [{"content": "unknown", "language": ENGLISH}]},
            DATA + "2001": RECORD["object"],
            "https://iiif.micr.io/abc/info.json": {"width": 900, "height": 1200},
        }
        with self.answer(pages):
            found = rijksmuseum.record("2001")
            self.assertEqual(found["nationalities"], RECORD["nationalities"])
            self.assertEqual(rijksmuseum.to_work(found), rijksmuseum.to_work(found | {"nationalities": RECORD["nationalities"]}))
            rijksmuseum.record("2001")
        self.assertEqual(self.asked.count(DATA + "21"), 1)  # each maker is asked for once

    def test_two_paintings_then_another_kind_of_object_and_no_parts_of_a_whole(self):
        def found(*numbers, more=None):
            page = {"orderedItems": [{"id": f"{ID}{number}"} for number in numbers]}
            return page | ({"next": {"id": more}} if more else {})

        search = rijksmuseum.SEARCH
        pages = {
            (search, None): found(1, 2, 3, more=f"{search}?pageToken=x"),
            f"{search}?pageToken=x": found(4, 5, 6),
            (search, "painting"): found(1, 4, 6),
            **{f"{DATA}{number}": {"id": f"{ID}{number}"} for number in range(1, 7)},
        }
        pages[DATA + "2"]["part_of"] = [{"id": ID + "3"}]  # a figure from a tomb that is itself in the list
        pages[DATA + "5"]["part_of"] = [{"id": ID + "99"}]  # one of a pair, whose whole isn't
        with self.answer(pages):
            chosen = [each["object"]["id"].removeprefix(ID) for each in rijksmuseum.records(10)]
        self.assertEqual(chosen, ["1", "4", "3", "6", "5"])


class Grouping(unittest.TestCase):
    def test_works_are_placed_by_where_they_were_made_or_their_makers_nationality(self):
        for culture, maker, place in (
            (None, "Rembrandt van Rijn (North Netherlandish)", "Low Countries"),
            ("Florence", "Piero di Cosimo", "Italy"),
            ("The Hague", "Gerrit Hutte", "Low Countries"),
            ("Paris", "Attributed to André-Charles Boulle (French)", "France"),
            ("Tamil Nadu", None, "India"),
            ("Shanxi", None, "China"),
            (None, "Jan Asselijn", browse.UNPLACED),
        ):
            with self.subTest(culture=culture, maker=maker):
                self.assertEqual(browse.place(make_work(culture=culture, attribution=[maker] if maker else [])), place)

    def test_makers_are_filed_under_their_name(self):
        for maker, name in {
            "Pieter Jansz Saenredam (signed by artist) (North Netherlandish)": "Pieter Jansz Saenredam",
            "Attributed to Alger Mensma (Dutch)": "Alger Mensma",
            "Gerard ter Borch (II) (North Netherlandish)": "Gerard ter Borch",
            "Workshop of Geertgen tot Sint Jans": "Workshop of Geertgen tot Sint Jans",
        }.items():
            with self.subTest(maker=maker):
                self.assertEqual(browse.maker_names([make_work(attribution=[maker])]), [name])


if __name__ == "__main__":
    unittest.main()
