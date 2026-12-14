"""Reading the National Museum of Asian Art's records from the Smithsonian's data files."""

import copy
import json
import unittest
from collections import defaultdict
from http.client import IncompleteRead
from unittest.mock import patch

from gallery import asianart, browse
from gallery.work import Skip

LABEL = (
    "The god of thunder strides through storm clouds, beating the ring of drums at his back."
    " Hokusai painted him in the last years of a long life."
)
SECOND = "Thunder gods had been painted on Japanese screens for two hundred years, but seldom with such menace as here."


def text(label, content):
    return {"label": label, "content": content}


RECORD = {
    "id": "ld1-1", "unitCode": "FSG", "url": "edanmdm:fsg_F1900.47", "title": "Thunder god",
    "content": {
        "freetext": {
            "date": [text("Date", "1847"), text("Period", "Edo period")],
            "name": [text("Artist", "Katsushika Hokusai 葛飾北斎 (1760-1849)")],
            "place": [text("Origin", "Tokyo, Japan")],
            "notes": [
                text("Label", LABEL),
                text("Label", "To learn more about this painting, visit http://www.asia.si.edu/hokusai"),
                text("Label", SECOND),
                text("Label", "Thunder rolls,"),
                text("Label", "A paragraph that comes after the verse belongs to something else, however long it may be."),
                text("Provenance", "To 1900"),
                text("Provenance", "Bunshichi Kobayashi (circa 1861-1923), Boston, to 1900 [1]"),
                text("Provenance", "From 1900 to 1919"),
                text("Provenance", "Charles Lang Freer (1854-1919), purchased from Bunshichi Kobayashi in 1900 [2]"),
                text("Provenance", "From 1920"),
                text("Provenance", "Freer Gallery of Art, gift of Charles Lang Freer in 1920 [3]"),
                text("Provenance", "Notes:"),
                text("Provenance", "[1] See Original Kakemono List, pg. 9."),
                text("Provenance", "It was bought with two others."),
                text("Provenance", "[2] See note 1."),
                text("Exhibition History", "Hokusai (March 4 to May 14, 2006)"),
                text("Collection", "Freer Gallery of Art Collection"),
            ],
            "identifier": [text("Accession Number", "F1900.47")],
            "objectType": [text("Type", "Painting")],
            "creditLine": [text("Credit Line", "Gift of Charles Lang Freer")],
            "physicalDescription": [text("Medium", "Ink and color on paper"), text("Dimensions", "H x W: 126 x 53 cm")],
        },
        "descriptiveNonRepeating": {
            "title": {"label": "Title", "content": "Thunder god (<em>Raijin</em>)"},
            "record_ID": "fsg_F1900.47",
            "record_link": "https://asia.si.edu/object/F1900.47/",
            "metadata_usage": {"access": "CC0"},
            "online_media": {"mediaCount": 1, "media": [{
                "type": "Images", "idsId": "FS-7000_01", "usage": {"access": "CC0"},
                "content": "https://ids.si.edu/ids/deliveryService?id=FS-7000_01",
                "resources": [
                    {"label": "High-resolution JPEG", "url": "https://ids.si.edu/ids/download?id=FS-7000_01.jpg",
                     "width": 3000, "height": 4500},
                    {"label": "Screen Image", "url": "https://ids.si.edu/ids/download?id=FS-7000_01_screen"},
                ],
            }]},
        },
    },
}


class Reading(unittest.TestCase):
    def setUp(self):
        self.record = copy.deepcopy(RECORD)
        self.facts = self.record["content"]["descriptiveNonRepeating"]
        self.texts = self.record["content"]["freetext"]
        self.image = self.facts["online_media"]["media"][0]

    def test_a_full_record(self):
        work = asianart.to_work(self.record)
        self.assertEqual((work.source, work.source_id), ("asianart", "fsg_F1900.47"))
        self.assertEqual(work.museum, "National Museum of Asian Art")
        self.assertEqual((work.title, work.accession_number, work.wikidata_id), ("Thunder god (Raijin)", "F1900.47", None))
        self.assertEqual((work.date_text, work.year_from, work.year_to), ("Edo period, 1847", 1847, 1847))
        self.assertEqual((work.attribution, work.culture), (["Katsushika Hokusai 葛飾北斎 (1760-1849)"], "Tokyo, Japan"))
        self.assertEqual((work.medium, work.credit_line), ("Ink and color on paper", "Gift of Charles Lang Freer"))
        self.assertEqual((work.rights, work.rights_url), ("CC0", "https://creativecommons.org/publicdomain/zero/1.0/"))
        self.assertIn("asks for no credit", work.rights_note)
        self.assertEqual(work.image_url, "https://ids.si.edu/ids/deliveryService?id=FS-7000_01&max_w=600")
        self.assertEqual(work.image_large_url, "https://ids.si.edu/ids/deliveryService?id=FS-7000_01&max_w=1600")
        self.assertEqual((work.image_width, work.image_height), (600, 900))
        self.assertEqual(work.page_url, "https://asia.si.edu/object/F1900.47/")
        # The data can be seen in the file that the record is read from.
        self.assertEqual(work.record_url, asianart._file("fsg_F1900.47"))
        self.assertRegex(work.record_url, r"^https://smithsonian-open-access\.s3-us-west-2\.amazonaws\.com/.*/fsg/[0-9a-f]{2}\.txt$")
        self.assertEqual((browse.place(work), browse.period(work)), ("Japan", "1800 to 1849"))
        self.assertEqual(browse.maker_names([work]), ["Katsushika Hokusai"])  # filed as other museums spell him

    def test_an_image_must_have_its_own_cc0_mark(self):
        for usage in ({"access": "Usage conditions apply"}, {"access": ""}, {}, None):
            self.image["usage"] = usage
            with self.subTest(usage=usage), self.assertRaises(Skip):
                asianart.to_work(self.record)
        # The main image decides. An open picture of the back doesn't open the front.
        self.facts["online_media"]["media"].append(self.image | {"usage": {"access": "CC0"}})
        with self.assertRaises(Skip):
            asianart.to_work(self.record)
        for media in ({"media": []}, {"media": [self.image | {"type": "3d_voyager", "usage": {"access": "CC0"}}]}, None):
            self.facts["online_media"] = media
            with self.subTest(media=media), self.assertRaises(Skip):
                asianart.to_work(self.record)

    def test_a_small_image_is_not_asked_for_twice(self):
        # The server never enlarges, so only the sizes given here need to be right.
        for size, width, height, large in (({"width": 450, "height": 900}, 450, 900, False), ({}, None, None, True)):
            self.image["resources"] = [{"label": "High-resolution JPEG"} | size]
            work = asianart.to_work(self.record)
            with self.subTest(size=size):
                self.assertTrue(work.image_url.endswith("&max_w=600"))
                self.assertEqual((work.image_width, work.image_height, bool(work.image_large_url)), (width, height, large))

    def test_the_description_is_the_opening_of_the_label(self):
        work = asianart.to_work(self.record)
        self.assertEqual(work.blurb, f"{LABEL}\n{SECOND}")  # not the web address, the verse or what follows it
        self.assertEqual((work.blurb_source, work.blurb_license), ("National Museum of Asian Art", "CC0"))
        self.assertEqual(work.blurb_license_url, "https://creativecommons.org/publicdomain/zero/1.0/")

    def test_a_record_must_put_its_own_text_and_facts_under_cc0(self):
        for usage in ({"access": "Usage conditions apply"}, {}, None):
            self.facts["metadata_usage"] = usage
            with self.subTest(usage=usage):
                self.assertIsNone(asianart._description(self.record))
                with self.assertRaises(Skip):
                    asianart.to_work(self.record)

    def test_a_label_with_nothing_to_say_is_no_description(self):
        self.texts["notes"] = [text("Label", 'Whistler etchings are identified by "G" numbers: see http://etchings.arts.gla.ac.uk.')]
        self.assertIsNone(asianart.to_work(self.record).blurb)

    def test_makers_keep_their_qualifiers(self):
        self.texts["name"] = [
            text("Artist", "Attributed to Kano Motonobu (1476-1559)"),
            text("Artist", "Style of Ni Zan 倪瓚 (1306-1374)"),
            text("Artist", "Unknown"),
            text("Calligrapher", "Imad al-Hasani (died 1615)"),
            text("Sitter", "A Sitter"),
        ]
        work = asianart.to_work(self.record)
        self.assertEqual(work.attribution, [
            "Attributed to Kano Motonobu (1476-1559)", "Style of Ni Zan 倪瓚 (1306-1374)",
            "Imad al-Hasani (died 1615), calligrapher",
        ])
        self.assertEqual(browse.maker_names([work]), ["Kano Motonobu"])

    def test_a_name_the_museum_has_taken_back_is_not_the_maker(self):
        for taken_back in (
            "Formerly attributed to Yan Liben (ca. 600-674)", "Originally attributed to Joshin",
            "Spurious signature of Yuan Qian (Mid-15th century)", "False seal of Chojiro",
        ):
            self.texts["name"] = [text("Artist", taken_back)]
            work = asianart.to_work(self.record)
            with self.subTest(name=taken_back):
                self.assertEqual((work.attribution, work.culture), ([], f"Tokyo, Japan; {taken_back}"))
                self.assertEqual(browse.maker_names([work]), [browse.UNNAMED])
                self.assertEqual(browse.place(work), "Japan")
        # A maker the museum does believe in stays, and so does an attribution that is only old.
        self.texts["name"] = [
            text("Artist", "Possibly by Lü Ji (ca. 1420-ca. 1505)"),
            text("Artist", "Formerly attributed to Zhao Chang (ca. 960-after 1015)"),
            text("Artist", "Traditionally attributed to Zhao Ji (1082-1135)"),
        ]
        work = asianart.to_work(self.record)
        self.assertEqual(
            work.attribution, ["Possibly by Lü Ji (ca. 1420-ca. 1505)", "Traditionally attributed to Zhao Ji (1082-1135)"]
        )
        self.assertEqual(browse.maker_names([work]), ["Lü Ji"])

    def test_no_maker_leaves_the_culture_and_the_place(self):
        self.texts["name"] = []
        self.texts["culture"] = [text("Culture", "Liangzhu culture, ca. 3300-ca. 2250 BCE")]
        self.texts["place"] = [text("Origin", "Lake Tai region, China")]
        work = asianart.to_work(self.record)
        self.assertEqual(work.attribution, [])
        self.assertEqual(work.culture, "Liangzhu culture, ca. 3300-ca. 2250 BCE; Lake Tai region, China")
        self.assertEqual(browse.place(work), "China")

    def test_dates_become_years(self):
        for date, first, last in (
            ("1847", 1847, 1847),
            ("ca. 1640-50", 1640, 1650),
            ("1879 and 1887", 1879, 1887),
            ("ca. 1810s", 1810, 1819),
            ("17th century", 1600, 1699),
            ("16th century?", 1500, 1599),
            ("late 12th-early 13th century", 1166, 1233),
            ("early to mid 19th century", 1800, 1866),
            ("first half of the 8th century", 700, 749),
            ("2nd half of the 17th century", 1650, 1699),
            ("206 BCE-220 CE", -206, 220),
            ("ca. 3300-ca. 2250 BCE", -3300, -2250),
            ("206-9 B.C.E", -206, -9),
            ("5th-4th century BCE", -500, -301),
            ("late 11th century BCE", -1034, -1001),
            ("1st century BCE-4th century CE", -100, 399),
            ("Dated 564 C. E.", 564, 564),
            ("1864-1870; additions 1870-1879", 1864, 1870),  # when it was made, not when it was altered
            ("dated 1686 (Samvat 1743)", 1686, 1686),  # not the year of another calendar
            ("1806, 6th month", 1806, 1806),  # a month is not a century
            ("Mid-eighteenth century", None, None),
            ("", None, None),
        ):
            self.texts["date"] = [text("Date", date)] if date else []
            work = asianart.to_work(self.record)
            with self.subTest(date=date):
                self.assertEqual((work.year_from, work.year_to), (first, last))
                self.assertEqual(work.date_text, date or None)

    def test_the_ownership_history_is_split_into_steps_with_their_notes(self):
        note = "See Original Kakemono List, pg. 9.\nIt was bought with two others."
        work = asianart.to_work(self.record)
        self.assertEqual(work.provenance, [
            {"date": "To 1900", "text": "Bunshichi Kobayashi (circa 1861-1923), Boston, to 1900", "notes": [note]},
            # "See note 1." would mean nothing here, so the note it points to is given again.
            {"date": "From 1900 to 1919", "text": "Charles Lang Freer (1854-1919), purchased from Bunshichi Kobayashi in 1900",
             "notes": [note]},
            # A mark with no note to go with it is left as it is.
            {"date": "From 1920", "text": "Freer Gallery of Art, gift of Charles Lang Freer in 1920 [3]", "notes": []},
        ])
        self.assertEqual(work.provenance_source, "National Museum of Asian Art")

    def test_a_note_that_points_to_another_brings_it_along(self):
        self.texts["notes"] = [
            text("Provenance", "Kirkor Minassian, New York [1]"),
            text("Provenance", "Freer Gallery of Art, purchased from Kirkor Minassian in 1929 [2] [3]"),
            text("Provenance", "Notes:"),
            text("Provenance", "[1] Object file, undated folder sheet note."),
            text("Provenance", "[2] See note 1. Also see the Purchase List file."),
            text("Provenance", "[3] See note 1."),
        ]
        first, second = asianart.to_work(self.record).provenance
        self.assertEqual(first["notes"], ["Object file, undated folder sheet note."])
        self.assertEqual(second["text"], "Freer Gallery of Art, purchased from Kirkor Minassian in 1929")
        self.assertEqual(second["notes"], [
            "Object file, undated folder sheet note. Also see the Purchase List file.",
            "Object file, undated folder sheet note.",
        ])

    def test_an_owner_needs_no_date(self):
        self.texts["notes"] = [
            text("Provenance", "Reportedly excavated at Gaeseong, Korea [1]"),
            text("Provenance", "Possibly from 1903 to 1904"),
            text("Provenance", "Yamanaka & Company, New York"),
            text("Provenance", "Estate of Agnes E. Meyer (1887-1970)"),
        ]
        self.assertEqual(asianart.to_work(self.record).provenance, [
            {"date": None, "text": "Reportedly excavated at Gaeseong, Korea [1]", "notes": []},
            {"date": "Possibly from 1903 to 1904", "text": "Yamanaka & Company, New York", "notes": []},
            {"date": None, "text": "Estate of Agnes E. Meyer (1887-1970)", "notes": []},
        ])

    def test_missing_facts_are_left_empty(self):
        self.record["content"]["freetext"] = {"identifier": [text("Accession Number", "F1900.47")]}
        work = asianart.to_work(self.record)
        self.assertEqual((work.date_text, work.year_from, work.year_to, work.medium, work.credit_line), (None,) * 5)
        self.assertEqual((work.attribution, work.culture, work.blurb), ([], None, None))
        self.assertEqual((work.provenance, work.provenance_source), ([], None))


def a_work(number, origin="Japan", kind="Painting", shown=1, label=LABEL, title=None):
    """A record of the museum's: where it was made, what it is, how often it was exhibited and what its label says."""
    record = copy.deepcopy(RECORD)
    record["content"]["descriptiveNonRepeating"]["record_ID"] = f"fsg_{number}"
    if title:
        record["content"]["descriptiveNonRepeating"]["title"]["content"] = title
    record["content"]["freetext"] |= {
        "identifier": [text("Accession Number", number)],
        "place": [text("Origin", origin)],
        "objectType": [text("Type", kind)],
        "notes": [text("Label", label)] * bool(label) + [text("Exhibition History", f"Exhibition {n}") for n in range(shown)],
    }
    return record


class Files(unittest.TestCase):
    INDEX = f"{asianart.DATA}/index.txt"

    def setUp(self):
        self.files = defaultdict(list)
        for number in ("F1", "F2", "F3"):
            self.put(a_work(number))
        self.failure = None
        patcher = patch("gallery.asianart._lines", side_effect=self.lines)
        self.read = patcher.start()
        self.addCleanup(patcher.stop)
        self.forget()
        self.addCleanup(self.forget)

    def put(self, record, file=None):
        """File a record where its name points to, as the Smithsonian does, or somewhere else."""
        self.files[file or asianart._file(record["content"]["descriptiveNonRepeating"]["record_ID"])].append(json.dumps(record))

    def forget(self):
        """Close the index made from the files, if there is one, so that the next test reads them afresh."""
        if asianart._index.cache_info().currsize:
            asianart._index().close()
        for remembered in (asianart._index, asianart._read, asianart._read_all):
            remembered.cache_clear()

    def lines(self, url):
        if self.failure:
            raise self.failure
        if url == self.INDEX:
            return list(self.files)
        if url not in self.files:
            raise OSError("the server answered 404")
        return self.files[url]

    def urls_read(self):
        return [call.args[0] for call in self.read.call_args_list]

    def test_checking_a_work_reads_one_file(self):
        record = asianart.record("fsg_F2")
        self.assertEqual(asianart.to_work(record).accession_number, "F2")
        self.assertEqual(self.urls_read(), [asianart._file("fsg_F2")])
        self.assertTrue(self.urls_read()[0].startswith("https://smithsonian-open-access.s3-us-west-2.amazonaws.com/"))

    def test_no_file_is_read_twice(self):
        for _ in range(3):
            asianart.record("fsg_F1")
        list(asianart.records(10))
        asianart.record("fsg_F3")
        self.assertEqual(sorted(self.urls_read()), sorted([self.INDEX, *self.files]))

    def test_a_work_that_is_in_another_file_is_still_found(self):
        elsewhere = f"{asianart.DATA}/zz.txt"
        self.put(a_work("F9"), elsewhere)
        self.files[asianart._file("fsg_F9")]  # the file its name points to exists, without it
        self.assertEqual(asianart.to_work(asianart.record("fsg_F9")).accession_number, "F9")
        self.assertEqual(self.urls_read()[:2], [asianart._file("fsg_F9"), self.INDEX])
        self.assertIn(elsewhere, self.urls_read())

    def test_a_work_that_has_gone_is_an_error(self):
        # Skip would remove the work from the collection. An error only marks it as unchecked.
        self.files[asianart._file("fsg_F404")]
        with self.assertRaises(OSError):
            asianart.record("fsg_F404")
        self.assertIn(self.INDEX, self.urls_read())  # every file was looked in first

    def test_a_failed_download_is_an_error(self):
        self.failure = OSError("the reply was cut short")
        for read in (lambda: asianart.record("fsg_F1"), lambda: list(asianart.records(10))):
            with self.assertRaises(OSError):
                read()
        self.failure = None
        self.assertEqual(asianart.record("fsg_F1")["content"]["descriptiveNonRepeating"]["record_ID"], "fsg_F1")  # tried again

    def test_a_file_that_is_not_as_expected_is_an_error(self):
        url = asianart._file("fsg_F1")
        whole = self.files[url]
        for lines in ([whole[0][:200]], ["{}"], ["[]"], ['"a web page"'], [whole[0].replace('"freetext"', '"other"')]):
            self.files[url] = lines
            with self.subTest(lines=lines), self.assertRaises(OSError):
                asianart.record("fsg_F1")

    def test_the_most_exhibited_are_chosen_with_each_country_and_kind_in_turn(self):
        self.files.clear()
        for record in (
            a_work("J1", shown=9), a_work("J2", "probably Kyoto, Kyoto prefecture, Japan", shown=5),
            a_work("J3", kind="Vessel", shown=2),
            a_work("C1", "China", shown=7), a_work("C2", "Henan province, China", "Sculpture", shown=6),
            a_work("S1", "Syria?", "Vessel", shown=3), a_work("K1", "Korea", shown=1),
            a_work("N1", shown=0),  # never exhibited
            a_work("N2", shown=8, label=None),  # no description
            a_work("N3", shown=8, label="Too short to be one."),
            a_work("E1", "France", shown=30), a_work("E2", "Possibly Netherlands", shown=20),  # European
            a_work("A1", "United States", shown=40),  # American
            a_work("K2", "Korea", "Container", shown=1, title="Cap for a needle case (set with K1)"),
        ):
            self.put(record)
        found = [record["content"]["descriptiveNonRepeating"]["record_ID"] for record in asianart.records(3)]
        # K2 is the other half of K1, which is already there.
        self.assertEqual(found, ["fsg_J1", "fsg_C1", "fsg_S1", "fsg_K1", "fsg_J3", "fsg_C2", "fsg_J2"])
        self.assertEqual(sorted(self.urls_read()), sorted([self.INDEX, *self.files]))


class Download(unittest.TestCase):
    URL = f"{asianart.DATA}/00.txt"

    def test_a_file_is_read_through_the_shared_helper_a_line_to_a_record(self):
        # A record may contain characters that end a line elsewhere, but not here.
        body = '{"a": "x y"}\n\n{"b": 1}\n'.encode()
        with patch("gallery.fetch._get", return_value=body) as get:
            self.assertEqual(asianart._lines(self.URL), ['{"a": "x y"}', '{"b": 1}'])
        self.assertEqual(get.call_args.args[0], self.URL)

    def test_whatever_goes_wrong_is_an_error(self):
        for failure in (OSError("the reply was cut short"), IncompleteRead(b"half"), TimeoutError()):
            with self.subTest(failure=failure), patch("gallery.fetch._get", side_effect=failure), self.assertRaises(OSError):
                asianart._lines(self.URL)
        with patch("gallery.fetch._get", return_value=b"\xff\xfe not text"), self.assertRaises(OSError):
            asianart._lines(self.URL)


if __name__ == "__main__":
    unittest.main()
