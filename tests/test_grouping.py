"""Merging duplicates, and grouping works by period, place and maker."""

import json
import unittest
from dataclasses import replace
from pathlib import Path

from gallery.browse import describe, maker_names, period, place
from gallery.duplicates import group, why_same
from gallery.fingerprint import difference, fingerprint

from . import make_work

# Real records of prints held by the Met and Cleveland, some of them copies by others.
PRINTS = json.loads((Path(__file__).parent / "prints.json").read_text(encoding="utf-8"))


class RealPrints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        works, fingerprints = [], {}
        for record in PRINTS:
            values = dict(record)
            value = values.pop("fingerprint")
            work = make_work(image_url=f"https://example.org/{record['source']}/{record['source_id']}", **{
                key: values[key] for key in values
            })
            works.append(work)
            fingerprints[work.image_url] = value
        cls.entries = [
            {work.accession_number, *(other.accession_number for other, _ in others)}
            for work, others in group(works, fingerprints)
        ]

    def entry(self, number):
        return next(entry for entry in self.entries if number in entry)

    def test_impressions_are_merged_across_museums(self):
        for expected in (
            {"JP1847", "JP2569", "JP2972"},  # The Great Wave
            {"1926.211", "43.106.1", "19.73.85", "2003.446.1", "1984.1201.18"},  # Melencolia I
            {"1944.473", "1958.111", "19.73.1", "33.79.9", "67.679.4"},  # Adam and Eve
            {"29.107.31", "1966.334"},  # The Three Trees
        ):
            self.assertEqual(self.entry(next(iter(expected))), expected)

    def test_copies_by_other_hands_stay_separate(self):
        self.assertEqual(self.entry("53.596.3"), {"53.596.3"})  # after Dürer
        self.assertEqual(self.entry("1944.95"), {"1944.95"})  # Bretherton, after Rembrandt

    def test_every_record_is_in_exactly_one_entry(self):
        self.assertEqual(sum(len(entry) for entry in self.entries), len(PRINTS))


class Paintings(unittest.TestCase):
    A = make_work(1, medium="Oil on canvas", attribution=["Vincent van Gogh (Dutch)"], wikidata_id="Q1")
    B = replace(A, source="cleveland", source_id="2", accession_number="2", wikidata_id="Q2")

    def test_near_identical_paintings_with_their_own_records_stay_separate(self):
        self.assertIsNone(why_same(self.A, self.B, 0.02))

    def test_one_photograph_without_a_wiki_record_is_merged(self):
        self.assertEqual(why_same(replace(self.A, wikidata_id=None), self.B, 0.02), "same image")
        self.assertIsNone(why_same(replace(self.A, wikidata_id=None), self.B, 0.12))

    def test_a_shared_wiki_record_is_the_same_object(self):
        twin = replace(self.B, wikidata_id="Q1", attribution=["Attributed to Vincent van Gogh"])
        self.assertEqual(why_same(self.A, twin, None), "same object")


class Fingerprints(unittest.TestCase):
    def test_resizing_changes_little_and_mirroring_changes_much(self):
        original, small, mirrored = (fingerprint(self.picture(*size)) for size in ((600, 400), (300, 200), (600, 400, True)))
        self.assertEqual(original[1:], (600, 400))
        self.assertLess(difference(original[0], small[0]), 0.05)
        self.assertGreater(difference(original[0], mirrored[0]), 0.25)

    def test_something_that_is_not_an_image(self):
        with self.assertRaises(ValueError):
            fingerprint(b"<html>Not found</html>")

    @staticmethod
    def picture(width, height, mirrored=False) -> bytes:
        import clr

        clr.AddReference("System.Drawing")
        from System.Drawing import Bitmap, Color, Graphics, RotateFlipType, SolidBrush
        from System.Drawing.Imaging import ImageFormat
        from System.IO import MemoryStream

        image = Bitmap(width, height)
        canvas = Graphics.FromImage(image)
        for i in range(12):
            shade = (i * 97) % 256
            canvas.FillRectangle(
                SolidBrush(Color.FromArgb(shade, shade, shade)),
                i * width // 12, (i * 5 % 7) * height // 12, width // 3, height // 2,
            )
        canvas.Dispose()
        if mirrored:
            image.RotateFlip(RotateFlipType.RotateNoneFlipX)
        stream = MemoryStream()
        image.Save(stream, ImageFormat.Png)
        return bytes(stream.ToArray())


class Browsing(unittest.TestCase):
    def test_periods(self):
        for years, expected in (
            ((None, None), "Date not recorded"),
            ((-4700, -2920), "Before 500 BCE"),
            ((0, None), "500 BCE to 499 CE"),
            ((1400, 1499), "1400s"),
            ((1899, None), "1850 to 1899"),
        ):
            with self.subTest(years):
                self.assertEqual(period(make_work(year_from=years[0], year_to=years[1])), expected)

    def test_places(self):
        van_gogh = ["Vincent van Gogh (Dutch, 1853–1890)"]
        for culture, attribution, expected in (
            ("Saint-Rémy-de-Provence", van_gogh, "France"),
            (None, van_gogh, "Low Countries"),
            ("Niagara Falls", ["Thomas Cole (American, born England)"], "United States"),
            ("Neo-Assyrian, Iraq, Nimrud", [], "Iraq"),
            ("Indiana", [], "Place not recorded"),
        ):
            with self.subTest(culture):
                self.assertEqual(place(make_work(culture=culture, attribution=attribution)), expected)

    def test_makers(self):
        def names(*attributions):
            return maker_names([make_work(i, attribution=[name] if name else []) for i, name in enumerate(attributions)])

        self.assertEqual(
            names("Auguste Renoir (French)", "Pierre-Auguste Renoir (French)", None),
            ["Pierre-Auguste Renoir", "Pierre-Auguste Renoir", "Maker not named"],
        )
        self.assertEqual(
            names("After Albrecht Dürer (German)", "Albrecht Dürer (German)"),
            ["After Albrecht Dürer", "Albrecht Dürer"],
        )
        self.assertEqual(names("Attributed to Zhu Bishan (Chinese)"), ["Zhu Bishan"])

    def test_related_works(self):
        works = [make_work(i, title=title) for i, title in enumerate(("Saint Jerome", "Jerome reading", "Boats"))]
        self.assertEqual([item["key"] for item in describe(works)[0]["related"]], ["met:1"])
        self.assertEqual(describe(works)[2]["related"], [])
        self.assertEqual(describe([]), [])


if __name__ == "__main__":
    unittest.main()
