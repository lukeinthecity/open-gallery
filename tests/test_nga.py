"""Reading the National Gallery of Art's data files."""

import copy
import unittest
from unittest.mock import patch

from gallery import browse, nga, wiki
from gallery.work import Skip

PROVENANCE = (
    "Princes of Liechtenstein, Vienna, by 1733;[1] by descent to Prince Franz Josef II [1906-1989], Vaduz"
    " (his sale, London; lot 5); purchased 1967 by NGA.\r\n\r\n\r\n"
    "[1] See _The Princely Collections_, 1985.\r\n\r\n     The seal is on the reverse.\r\n\r\n[2] Never cited."
)
LEONARDO = {
    "role": "painter", "prefix": "", "suffix": "", "name": "Leonardo da Vinci",
    "displaydate": "Florentine, 1452 - 1519", "nationality": "Italian", "constituenttype": "individual",
}
UNNAMED = LEONARDO | {"name": "Florentine 15th Century", "displaydate": "", "constituenttype": "anonymous"}
RECORD = {
    "object": {
        "objectid": "50724", "accessionnum": "1967.6.1.a", "title": "Ginevra de' Benci [obverse]",
        "displaydate": "c. 1474/1478", "beginyear": "1474", "endyear": "1478", "medium": "oil on panel",
        "attribution": "Leonardo da Vinci", "provenancetext": PROVENANCE, "creditline": "Ailsa Mellon Bruce Fund",
        "classification": "Painting", "wikidataid": "Q1267893",
    },
    "image": {
        "depictstmsobjectid": "50724", "iiifurl": "https://api.nga.gov/iiif/abc", "width": "3000", "height": "3100",
        "created": "2020-01-01 10:00:00-05",
    },
    "makers": [LEONARDO],
}


def maker(**changes):
    return LEONARDO | changes


class Reading(unittest.TestCase):
    def setUp(self):
        self.record = copy.deepcopy(RECORD)

    def test_a_full_record(self):
        work = nga.to_work(self.record)
        self.assertEqual((work.source_id, work.title, work.accession_number), ("50724", "Ginevra de' Benci [obverse]", "1967.6.1.a"))
        self.assertEqual((work.date_text, work.year_from, work.year_to), ("c. 1474/1478", 1474, 1478))
        self.assertEqual((work.attribution, work.culture), (["Leonardo da Vinci (Italian, Florentine, 1452 - 1519)"], None))
        self.assertEqual((work.medium, work.credit_line, work.wikidata_id), ("oil on panel", "Ailsa Mellon Bruce Fund", "Q1267893"))
        self.assertEqual((work.rights, work.blurb), ("CC0", None))
        self.assertEqual(work.image_url, "https://api.nga.gov/iiif/abc/full/600,/0/default.jpg")
        self.assertEqual(work.image_large_url, "https://api.nga.gov/iiif/abc/full/1600,/0/default.jpg")
        self.assertEqual((work.image_width, work.image_height), (600, 620))
        self.assertEqual(work.page_url, "https://www.nga.gov/collection/art-object-page.50724.html")
        self.assertEqual(browse.place(work), "Italy")

    def test_an_image_must_be_open_access(self):
        self.record["image"] = None
        with self.assertRaises(Skip):
            nga.to_work(self.record)

    def test_images_are_no_wider_than_the_original(self):
        for width, normal, large in (("1200", "600", "1200"), ("450", "450", None)):
            self.record["image"]["width"] = width
            work = nga.to_work(self.record)
            with self.subTest(width=width):
                self.assertIn(f"/full/{normal},/", work.image_url)
                self.assertEqual(work.image_width, int(normal))
                self.assertEqual(large and f"https://api.nga.gov/iiif/abc/full/{large},/0/default.jpg", work.image_large_url)

    def test_missing_facts_are_left_empty(self):
        self.record["object"] |= {"displaydate": "", "beginyear": "", "endyear": "", "provenancetext": "", "wikidataid": ""}
        work = nga.to_work(self.record)
        self.assertEqual((work.date_text, work.year_from, work.year_to, work.wikidata_id), (None, None, None, None))
        self.assertEqual((work.provenance, work.provenance_source), ([], None))

    def test_makers_keep_their_qualifiers_and_roles(self):
        self.record["makers"] = [
            maker(prefix="Attributed to", name="Titian", displaydate="Venetian, 1488/1490 - 1576"),
            maker(prefix="and", name="Giovanni Bellini", displaydate="", nationality=""),
            maker(role="related artist", prefix="or Follower of", name="Titian", displaydate=""),
            maker(role="artist after", name="Raphael", displaydate="Marchigian, 1483 - 1520"),
            maker(role="artist after", prefix="after", name="Jean Arp", displaydate="French, 1886 - 1966", nationality="French"),
            maker(role="printer", name="Atelier Mourlot", suffix=", Paris", displaydate="", nationality="Unknown"),
            maker(role="publisher", name="Gemini G.E.L.", suffix="(technician)", displaydate="", nationality="American"),
            maker(name="Dutch 17th Century", constituenttype="anonymous"),
        ]
        work = nga.to_work(self.record)
        self.assertEqual(work.attribution, [
            "Attributed to Titian (Italian, Venetian, 1488/1490 - 1576)",
            "Giovanni Bellini",
            "or Follower of Titian (Italian)",
            "After Raphael (Italian, Marchigian, 1483 - 1520)",
            "After Jean Arp (French, 1886 - 1966)",
            "Atelier Mourlot, printer, Paris",
            "Gemini G.E.L. (American), publisher (technician)",
        ])
        self.assertEqual(browse.maker_names([work]), ["Titian"])

    def test_an_unnamed_maker_is_a_culture(self):
        for makers, wording, culture in (
            ([UNNAMED], "Florentine 15th Century", "Florentine 15th Century, Italian"),
            ([maker(name="American 19th Century", nationality="American", constituenttype="anonymous")],
             "American 19th Century", "American 19th Century"),
            # A named person the work is only "after" or "near" doesn't make its maker known.
            ([UNNAMED, maker(role="related artist", prefix="Studio of")], "Studio of Leonardo da Vinci",
             "Studio of Leonardo da Vinci, Italian"),
            ([], "", None),
        ):
            self.record["makers"], self.record["object"]["attribution"] = makers, wording
            work = nga.to_work(self.record)
            with self.subTest(wording=wording):
                self.assertEqual((work.attribution, work.culture), ([], culture))
                self.assertEqual(browse.maker_names([work]), [browse.UNNAMED])

    def test_provenance_is_split_into_steps_with_their_footnotes(self):
        self.assertEqual(nga.to_work(self.record).provenance, [
            {"date": None, "text": "Princes of Liechtenstein, Vienna, by 1733",
             "notes": ["See The Princely Collections, 1985.\nThe seal is on the reverse."]},
            {"date": None, "text": "by descent to Prince Franz Josef II [1906-1989], Vaduz (his sale, London; lot 5)",
             "notes": []},
            {"date": None, "text": "purchased 1967 by NGA.", "notes": []},
        ])


def an_object(objectid, number, item, kind="Painting"):
    return RECORD["object"] | {"objectid": objectid, "accessionnum": number, "wikidataid": item, "classification": kind}


def an_image(objectid, address, **changes):
    values = {"viewtype": "primary", "openaccess": "1", "created": "2015-02-26 15:05:21-05"} | changes
    return RECORD["image"] | {"depictstmsobjectid": objectid, "iiifurl": f"https://api.nga.gov/iiif/{address}"} | values


def a_part(objectid, person, order, roletype="artist", role="painter"):
    return {"objectid": objectid, "constituentid": person, "displayorder": order, "roletype": roletype, "role": role,
            "prefix": "", "suffix": ""}


def on_wikidata(numbers, languages, museum="Q214867"):
    """A Wikidata record held by a museum under these numbers, with articles in so many languages."""
    def claim(value):
        return {"rank": "normal", "mainsnak": {"snaktype": "value", "datavalue": {"value": value}}}

    return {
        "claims": {"P195": [claim({"id": museum})], "P217": [claim(number) for number in numbers]},
        "sitelinks": {f"wiki{n}": {} for n in range(languages)},
    }


def a_person(person, name):
    return {"constituentid": person, "forwarddisplayname": name, "displaydate": "", "nationality": "Italian",
            "constituenttype": "individual"}


class Files(unittest.TestCase):
    def setUp(self):
        self.files = {
            "objects": [
                an_object("1", "1937.1.1", "Q1"), an_object("2", "1937.1.2", "Q2"),
                an_object("3", "1943.3.1", "Q3", "Print"), an_object("4", "1943.3.2", "Q3", "Print"),
                an_object("5", "1950.1.1", "Q4"), an_object("6", "1961.9.1", "Q5"),
                an_object("7", "1942.9.1", "Q6", "Sculpture"), an_object("8", "1970.1.1", "Q8"),
            ],
            "published_images": [
                an_image("1", "old"), an_image("1", "new", created="2026-07-29 09:35:17-04"),
                an_image("1", "side", viewtype="alternate", created="2026-08-01 09:00:00-04"),
                an_image("2", "closed", openaccess="0"),
            ],
            "objects_constituents": [
                a_part("1", "20", "10"), a_part("1", "10", "9"), a_part("1", "30", "1", roletype="owner", role="previous owner"),
            ],
            "constituents": [a_person("10", "First"), a_person("20", "Second"), a_person("30", "An Owner")],
        }
        self.failure = None
        patcher = patch("gallery.nga.get_rows", side_effect=self.rows)
        self.get_rows = patcher.start()
        self.addCleanup(patcher.stop)
        self.forget()
        self.addCleanup(self.forget)

    def forget(self):
        """Close the index made from the files, if there is one, so that the next test reads them afresh."""
        if nga._read_files.cache_info().currsize:
            index = nga._read_files()
            if not isinstance(index, Exception):
                index.close()
        nga._read_files.cache_clear()

    def rows(self, url):
        yield from self.files[url.rsplit("/", 1)[1].removesuffix(".csv")]
        if self.failure:
            raise self.failure

    def test_a_record_gathers_its_rows_from_every_file(self):
        record = nga.record("1")
        self.assertEqual(record["object"]["accessionnum"], "1937.1.1")
        self.assertEqual(record["image"]["iiifurl"], "https://api.nga.gov/iiif/new")  # the newest main image
        self.assertEqual([maker["name"] for maker in record["makers"]], ["First", "Second"])  # in order; no owners
        self.assertEqual(nga.to_work(record).attribution, ["First (Italian)", "Second (Italian)"])

    def test_closed_and_missing_images_are_left_out(self):
        for source_id in ("2", "3"):
            with self.subTest(source_id=source_id), self.assertRaises(Skip):
                nga.to_work(nga.record(source_id))

    def test_each_file_is_read_once(self):
        nga.record("1")
        nga.record("2")
        self.assertEqual(self.get_rows.call_count, len(nga.FILES))
        self.assertTrue(all(call.args[0].startswith("https://raw.githubusercontent.com/") for call in self.get_rows.call_args_list))

    def test_a_failed_download_is_an_error_and_is_not_tried_again(self):
        # Skip would remove the work from the collection. An error only marks it as unchecked.
        for failure in (OSError("the file was cut short"), KeyError("openaccess")):
            self.failure = failure
            self.forget()
            self.get_rows.reset_mock()
            for _ in range(3):
                with self.subTest(failure=failure), self.assertRaises(OSError):
                    nga.record("1")
            self.assertEqual(self.get_rows.call_count, 1)

    def test_an_object_that_has_gone_is_an_error(self):
        with self.assertRaises(OSError):
            nga.record("999")

    def test_the_best_known_works_are_chosen_and_confirmed_by_number(self):
        pages = [{"title": f"Article {n}", "pageprops": {"wikibase_item": f"Q{n}"}} for n in range(1, 9)]
        pages.append({"title": "List of painters in the National Gallery of Art"})
        entities = {
            "Q6": on_wikidata(["1942.9.1"], 2),
            "Q5": on_wikidata(["1961.9.1"], 3),
            "Q2": on_wikidata(["1937.1.2"], 5),
            "Q1": on_wikidata(["1937.1.1"], 9),
            "Q3": on_wikidata(["1943.3.2", "RP-P-OB-1269"], 8),  # a print: another museum's impression is there too
            "Q4": on_wikidata(["K-1"], 7),  # another number, so it may be another object
            "Q7": on_wikidata(["2000.1.1"], 6),  # not in the museum's data
            "Q8": on_wikidata(["1970.1.1"], 4, museum="Q160236"),  # another museum
        }
        with (
            patch.object(wiki, "_ask", return_value={"query": {"pages": pages}}) as ask,
            patch.object(wiki, "_entities", return_value=entities) as get_entities,
        ):
            found = [record["object"]["objectid"] for record in nga.records(10)]
        self.assertIn("Paintings in the National Gallery of Art", ask.call_args.args[1]["gsrsearch"])
        self.assertEqual(get_entities.call_args.args[0], {f"Q{n}" for n in range(1, 9)})
        # Two paintings, then one work of another kind, each kind in turn.
        self.assertEqual(found, ["1", "2", "4", "6", "7"])


if __name__ == "__main__":
    unittest.main()
