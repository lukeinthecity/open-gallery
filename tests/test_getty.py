"""Reading Getty's records."""

import copy
import unittest

from gallery import browse, getty
from gallery.work import Skip

from . import make_work

AAT = "http://vocab.getty.edu/aat/"
LOCAL = "https://data.getty.edu/local/thesaurus/"
CC0 = "http://creativecommons.org/publicdomain/zero/1.0/"
DESCRIPTION = "Herakles fights in *The Labours,* a story that was told again and again in Greek and Roman art and poetry."


def text(kind, content, **more):
    return {"classified_as": [{"id": kind}], "content": content, **more}


def licensed(address):
    return {"subject_to": [{"classified_as": [{"id": address}]}]}


def step(label, *texts, dates=None):
    period = {"referred_to_by": [{"_label": f"Provenance {kind}", "content": content} for kind, content in texts]}
    if dates:
        period["timespan"] = {"identified_by": [{"content": dates}]}
    return {"transferred_title_to": [{"_label": label}], "part_of": [period]}


RECORD = {
    "object": {
        "id": "https://data.getty.edu/museum/collection/object/abc",
        "identified_by": [
            {"type": "Identifier", **text(AAT + "300312355", "70.AA.1")},
            {"type": "Identifier", **text(AAT + "300404670", "Display number")},
            {"type": "Name", **text(AAT + "300404670", "Herakles")},
        ],
        "subject_of": [{"id": "https://www.getty.edu/art/collection/object/X"}],
        "referred_to_by": [
            text(AAT + "300055768", "Greek"),
            text(AAT + "300435448", "Athens, Greece"),
            text(AAT + "300080091", "<p>Old</p>", deprecated={}, **licensed("http://creativecommons.org/licenses/by/4.0/")),
            text(AAT + "300080091", DESCRIPTION, **licensed("http://creativecommons.org/licenses/by/4.0/")),
        ],
        "produced_by": {
            "timespan": {
                "identified_by": [{"content": "520–510 B.C."}],
                "begin_of_the_begin": "-520-01-01T00:00:00", "end_of_the_end": "-510-12-31T23:59:59",
            },
            "part": [
                {"referred_to_by": [text(LOCAL + "producer-description", "Attributed to Eagle Painter (Greek)")]},
                {"referred_to_by": [text(LOCAL + "producer-description", "and Unknown")]},
            ],
        },
        "changed_ownership_through": [
            step("Ludwig Pollak", ("Location", "Rome"), ("Statement", "sold, 1935."), dates="-  1935"),
            step("A Duke", ("Proofed Statement", "Needs Review")),
        ],
        "representation": [{"id": "https://media.getty.edu/iiif/image/main/full/full/0/default.jpg"}],
    },
    "manifest": {
        "rights": CC0,
        "items": [
            {"id": "https://media.getty.edu/iiif/manifest/canvas/back", "width": 9000},
            {"id": "https://media.getty.edu/iiif/manifest/canvas/main", "width": 900},
        ],
    },
}


class Getty(unittest.TestCase):
    def setUp(self):
        self.record = copy.deepcopy(RECORD)

    def test_a_full_record(self):
        work = getty.to_work(self.record)
        self.assertEqual((work.source_id, work.title, work.accession_number), ("abc", "Herakles", "70.AA.1"))
        self.assertEqual((work.date_text, work.year_from, work.year_to), ("520–510 B.C.", -520, -510))
        self.assertEqual((work.attribution, work.culture), (["Attributed to Eagle Painter (Greek)"], "Athens, Greece"))
        self.assertEqual((work.blurb, work.blurb_license), (DESCRIPTION.replace("*", ""), "CC BY 4.0"))
        self.assertEqual(work.provenance, [
            {"date": "- 1935", "text": "Ludwig Pollak, Rome, sold, 1935.", "notes": []},
            {"date": None, "text": "A Duke", "notes": ["The museum marks this step as needing review."]},
        ])
        self.assertTrue(work.image_url.endswith("/image/main/full/600,/0/default.jpg"))
        self.assertTrue(work.image_large_url.endswith("/full/900,/0/default.jpg"))  # no wider than the original

    def test_only_cc0_images_are_accepted(self):
        for rights in ("http://rightsstatements.org/vocab/InC/1.0/", "https://creativecommons.org/licenses/by-nc/4.0/", ""):
            self.record["manifest"]["rights"] = rights
            with self.subTest(rights=rights), self.assertRaises(Skip):
                getty.to_work(self.record)
        self.record["manifest"] = {}
        with self.assertRaises(Skip):
            getty.to_work(self.record)

    def test_descriptions_need_an_open_licence_and_some_length(self):
        current = self.record["object"]["referred_to_by"][3]
        for change in (licensed("http://rightsstatements.org/vocab/InC/1.0/"), {"subject_to": []}, {"content": "A wave."}):
            self.record["object"]["referred_to_by"][3] = current | change
            with self.subTest(change=change):
                work = getty.to_work(self.record)
                self.assertEqual((work.blurb, work.blurb_license, work.blurb_source), (None, None, None))


class Makers(unittest.TestCase):
    def test_makers_are_filed_under_their_name(self):
        for maker, name in {
            "Cabinet by Jacques Dubois (French, 1694 - 1763)": "Jacques Dubois",
            "Painted decoration attributed to Charles-Nicolas Dodin (French)": "Charles-Nicolas Dodin",
            "Attributed to the Brygos Painter (Greek)": "Brygos Painter",
            "Mary Cassatt (American)": "Mary Cassatt",
            "Attributed here to Manohar (active 1582–ca. 1624)": "Manohar",
            "Tawaraya Sotatsu 俵屋宗達 (fl. ca. 1600-1643)": "Tawaraya Sotatsu",
            "Attributed to Hon'ami Koetsu 本阿弥光悦 (1558-1637)": "Hon'ami Koetsu",
        }.items():
            with self.subTest(maker=maker):
                self.assertEqual(browse.maker_names([make_work(attribution=[maker])]), [name])


if __name__ == "__main__":
    unittest.main()