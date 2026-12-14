"""Reading the Walters Art Museum's data file and its works' pages."""

import copy
import unittest
from http.client import IncompleteRead
from unittest.mock import patch

from gallery import browse, walters, wiki
from gallery.work import Skip

CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
IMAGES = "https://art.thewalters.org/images/art"
PROVENANCE = (
    "Prince Borghese, Rome, by 1693 [1693 inventory, no. 45] [1]; Sale, Rome, 1797 (lot 5; unsold);"
    " Henry Walters, Baltimore, 1901, by purchase [2]; Walters Art Museum, 1931, by bequest."
    '[1] Called ""Madonna"" there.[2]. With the Massarenti Collection.'
)
RAPHAEL = {"name": "Raphael (Italian, 1483-1520)", "role": "Artist", "people": False}
RECORD = {
    "object": {
        "ObjectID": "37626", "AccessionNumber": "37.484", "Title": 'Madonna of the ""Candelabra""',
        "DateText": "ca. 1513 (Renaissance)", "DateBeginYear": "1501", "DateEndYear": "1525", "Medium": "oil on panel",
        "Culture": "", "Classification": "Painting & Drawing", "ObjectName": "oil paintings (visual works); tondi",
        "Provenance": PROVENANCE, "ResourceURL": "https://purl.thewalters.org/art/37.484", "Images": "front.jpg|back.jpg",
    },
    "page": {
        "pictures": [
            {"address": f"{IMAGES}/front.jpg", "width": 1800, "height": 1790, "mark": CC0},
            {"address": f"{IMAGES}/back.jpg", "width": 1800, "height": 1200, "mark": "Under Copyright"},
        ],
        "no_photo": False,
        "makers": [RAPHAEL],
        "made_in": ["Italy, Rome"],
        "credit_line": "Acquired by Henry Walters, 1901",
    },
}

# A page as the museum writes them, cut down. Its tags don't all close in order: the <h1> and the places' <p>.
PAGE = """<html><body>
<div class="main" data-object-id="8184" data-object-accession-no="37.681">
<section class="section-item">
 <div class="slider__slide"><div class="item">
  <a href="#item-modal" class="item__image js-item-modal-trigger">
   <img src="https://art.thewalters.org/images/art/front.jpg" alt="Image for Young Woman" width="1436" height="1800"></a>
  <div class="item__actions "><div class="tooltip js-tooltip">
   <div class="tooltip__trigger"><em><img src="https://art.thewalters.org/cc.png" width="15" height="15"></em>
    <strong>Creative Commons License</strong></div>
   <div class="tooltip__inner">
    <p><a href="https://creativecommons.org/publicdomain/zero/1.0/" target="_blank">Creative Commons Zero</a></p></div></div>
   <a target="_blank" href="?download=front.jpg" class="btn">Download Image</a></div>
 </div></div>
 <div class="slider__slide"><div class="item item--book">
  <div class="item__inner"><a href="#item-modal" class="item__image">
   <img src="https://art.thewalters.org/images/art/back.jpg" width="1800" height="1200"></a></div>
  <div class="item__actions "><div class="tooltip js-tooltip"><div class="art--copyright-text">
   Under Copyright </div></div></div>
 </div></div>
 <div class="slider-thumbs"><a href="#" class="item-thumb">
  <img src="https://art.thewalters.org/images/art/thumbnails/s_front.jpg" width="60" height="60"></a></div>
</section>
<section class="section-info" id="js-content">
 <h1 class="artwork--title">Young Woman at a Window</h2>
 <div class="section__author">
  <a href="https://art.thewalters.org/browse/creator/dutch/">Dutch</a>
  (Artist) </div><!-- /.section__author -->
 <div class="section__author">
  <a href="https://art.thewalters.org/browse/creator/rembrandt/">Follower of Rembrandt van Rijn (Dutch, 1606-1669)</a>
  (Engraver (Inciser)) </div>
 <div class="section__date">1655-1665 (Baroque)</div>
 <p>The museum's description, which isn't taken, with <a href="https://creativecommons.org/licenses/by-nc/4.0/">a link</a>.</p>
 <h3 class="section__subtitle">Provenance <strong><div class="tooltip"><div class="tooltip__inner">
  Learn about <a href="https://thewalters.org/art-research/">provenance</a>.</div></div></strong></h3>
 <p>Henry Walters, 1925, by purchase.</p>
 <h3>Geographies</h3>
 <p> <strong> <a href="https://art.thewalters.org/browse/place/netherlands/" class="link">Netherlands</a>
  (Place of Origin) </strong> <strong> <a href="https://art.thewalters.org/browse/place/italy/" class="link">Italy, Rome</a>
  (Place of Discovery) </strong> </div>
 <h3 class="section__subtitle">Credit Line</h3>
 <p>Acquired by Henry Walters, 1925</p>
 <h3>Accession Number <strong><div class="tooltip"><p>What such a number is.</p></div></strong></h3>
 <p>37.681</p>
</section></div>
<div id="item-modal"><img src="https://art.thewalters.org/images/art/front.jpg"><strong>Creative Commons License</strong></div>
</body></html>"""
NO_PHOTO = """<html><div class="main" data-object-accession-no="W.285"><section class="section-item">
<div class="section__image"><em><img src="https://art.thewalters.org/no-photo.svg" alt="item-no-photo"></em>
<p>no photo available</p></div></section><section class="section-info"><h1>Book of Hours</h2></section></div></html>"""


def read(page, is_a_people=lambda name: name == "Dutch"):
    reader = walters._Page()
    reader.feed(page)
    reader.close()
    return reader, reader.said(is_a_people)


class Reading(unittest.TestCase):
    def setUp(self):
        self.record = copy.deepcopy(RECORD)

    def test_a_full_record(self):
        work = walters.to_work(self.record)
        self.assertEqual((work.source, work.source_id, work.accession_number), ("walters", "37626", "37.484"))
        self.assertEqual(work.title, 'Madonna of the "Candelabra"')  # the file writes every quotation mark twice
        self.assertEqual((work.date_text, work.year_from, work.year_to), ("ca. 1513 (Renaissance)", 1501, 1525))
        self.assertEqual((work.attribution, work.culture), (["Raphael (Italian, 1483-1520)"], "Italy, Rome"))
        self.assertEqual((work.medium, work.credit_line), ("oil on panel", "Acquired by Henry Walters, 1901"))
        self.assertEqual((work.rights, work.rights_url), ("CC0", CC0))
        self.assertIn("The Walters Art Museum", work.rights_note)
        self.assertEqual((work.blurb, work.wikidata_id), (None, None))  # the museum's descriptions are never taken
        self.assertEqual(work.image_url, f"{IMAGES}/large/l_front.jpg")
        self.assertEqual(work.image_large_url, f"{IMAGES}/front.jpg")
        self.assertEqual((work.image_width, work.image_height), (575, 572))
        self.assertEqual(work.page_url, "https://purl.thewalters.org/art/37.484")
        self.assertEqual(work.record_url, "https://github.com/WaltersArtMuseum/api-thewalters-org")
        self.assertEqual(browse.place(work), "Italy")

    def test_a_picture_must_be_marked_as_open(self):
        for mark in ("Under Copyright", "https://creativecommons.org/licenses/by-nc/4.0/",
                     "https://rightsstatements.org/vocab/InC/1.0/", "https://thewalters.org/terms-of-use/"):
            self.record["page"]["pictures"][0]["mark"] = mark
            with self.subTest(mark=mark), self.assertRaises(Skip):
                walters.to_work(self.record)

    def test_the_mark_is_that_of_the_picture_shown(self):
        self.record["page"]["pictures"].reverse()  # an open picture further down the page is no help
        with self.assertRaises(Skip):
            walters.to_work(self.record)

    def test_either_public_domain_mark_will_do(self):
        for mark, rights in (("http://creativecommons.org/publicdomain/zero/1.0", "CC0"),
                             ("https://creativecommons.org/publicdomain/mark/1.0/", "Public Domain Mark")):
            self.record["page"]["pictures"][0]["mark"] = mark
            work = walters.to_work(self.record)
            with self.subTest(mark=mark):
                self.assertEqual(work.rights, rights)
                self.assertTrue(work.rights_url.startswith("https://creativecommons.org/publicdomain/"))

    def test_a_page_that_cannot_be_understood_is_an_error(self):
        # Skip would remove the work from the collection. An error only marks it as unchecked.
        for change in ({"pictures": [{"address": f"{IMAGES}/front.jpg", "width": 1800, "height": 1790, "mark": ""}]},
                       {"pictures": []}):
            with self.subTest(change=change), self.assertRaises(OSError):
                walters.to_work(self.record | {"page": self.record["page"] | change})

    def test_a_work_without_a_photo_is_left_out(self):
        self.record["page"] |= {"pictures": [], "no_photo": True}
        with self.assertRaises(Skip):
            walters.to_work(self.record)

    def test_images_are_no_wider_than_the_original_and_not_huge(self):
        for width, normal, large in ((1178, f"{IMAGES}/large/l_front.jpg", f"{IMAGES}/front.jpg"), (400, f"{IMAGES}/front.jpg", None),
                                     (10004, f"{IMAGES}/large/l_front.jpg", None)):  # the last is too large to show
            self.record["page"]["pictures"][0] |= {"width": width, "height": width * 2}
            work = walters.to_work(self.record)
            with self.subTest(width=width):
                self.assertEqual((work.image_url, work.image_large_url), (normal, large))
                self.assertEqual((work.image_width, work.image_height), (min(width, 575), min(width, 575) * 2))

    def test_missing_facts_are_left_empty(self):
        self.record["object"] |= {"DateText": "", "DateBeginYear": "0", "DateEndYear": "0", "Medium": "", "Provenance": ""}
        self.record["page"] |= {"makers": [], "made_in": [], "credit_line": None}
        work = walters.to_work(self.record)
        self.assertEqual((work.date_text, work.year_from, work.year_to, work.medium), (None, None, None, None))
        self.assertEqual((work.attribution, work.culture, work.credit_line), ([], None, None))
        self.assertEqual((work.provenance, work.provenance_source), ([], None))

    def test_years_before_the_common_era_are_negative(self):
        self.record["object"] |= {"DateBeginYear": "-1792", "DateEndYear": "-850"}
        work = walters.to_work(self.record)
        self.assertEqual((work.year_from, work.year_to), (-1792, -850))

    def test_makers_keep_their_qualifiers_and_roles(self):
        rembrandt = {"name": "Follower of Rembrandt van Rijn (Dutch, 1606-1669)", "role": "Artist", "people": False}
        self.record["page"]["makers"] = [
            rembrandt,
            {"name": "Nizami Ganjavi (Azerbaijani, died 605 AH/AD 1209)", "role": "Author", "people": False},
            {"name": "Workshop of Orcagna (Italian, died 1368)", "role": "Workshop", "people": False},
            {"name": "After Marcantonio Raimondi (Italian) (?)", "role": "Engraver (Inciser)", "people": False},
            rembrandt,  # listed twice
        ]
        work = walters.to_work(self.record)
        self.assertEqual(work.attribution, [
            "Follower of Rembrandt van Rijn (Dutch, 1606-1669)",
            "Nizami Ganjavi (Azerbaijani, died 605 AH/AD 1209), author",
            "Workshop of Orcagna (Italian, died 1368)",
            "After Marcantonio Raimondi (Italian) (?), engraver (inciser)",
        ])
        self.assertEqual(browse.maker_names([work]), ["Follower of Rembrandt van Rijn"])

    def test_an_unnamed_maker_is_a_culture(self):
        dutch = {"name": "Dutch", "role": "Artist", "people": True}
        for makers, culture, made_in, attribution, said in (
            ([{"name": "Egyptian", "role": "Sculptor", "people": True}], "Egyptian", ["Egypt, Delta"], [], "Egyptian; Egypt, Delta"),
            ([dutch, RAPHAEL | {"name": "After Raphael (Italian, 1483-1520)"}], "Christian; Dutch", [],
             ["After Raphael (Italian, 1483-1520)"], "Dutch; Christian"),
            ([], "Islamic", ["Iran"], [], "Islamic; Iran"),
        ):
            self.record["object"]["Culture"] = culture
            self.record["page"] |= {"makers": makers, "made_in": made_in}
            work = walters.to_work(self.record)
            with self.subTest(culture=culture):
                self.assertEqual((work.attribution, work.culture), (attribution, said))
        self.assertEqual((browse.maker_names([work]), browse.place(work)), ([browse.UNNAMED], "Iran"))

    def test_a_maker_is_described_only_where_the_museum_names_that_maker(self):
        dutch = {"name": "Dutch", "role": "Artist", "people": True}
        for name, named in (("Raphael (Italian, 1483-1520)", True), ("Attributed to Raphael (Italian, 1483-1520)", True),
                            ("Achilles Painter (Greek, active ca. 470-ca. 425 BCE) (?)", True),
                            ("Circle of the Tarporley Painter (Greek)", False), ("After Raphael (Italian, 1483-1520)", False)):
            with self.subTest(name=name):
                self.assertEqual(walters._names_its_maker([dutch, RAPHAEL | {"name": name}]), named)
        self.assertFalse(walters._names_its_maker([dutch]))

    def test_provenance_is_split_into_steps_with_their_footnotes(self):
        self.assertEqual(walters.to_work(self.record).provenance, [
            {"date": None, "text": "Prince Borghese, Rome, by 1693 [1693 inventory, no. 45]", "notes": ['Called "Madonna" there.']},
            {"date": None, "text": "Sale, Rome, 1797 (lot 5; unsold)", "notes": []},
            {"date": None, "text": "Henry Walters, Baltimore, 1901, by purchase", "notes": ["With the Massarenti Collection."]},
            {"date": None, "text": "Walters Art Museum, 1931, by bequest.", "notes": []},
        ])
        # A number that no footnote explains stays where it is.
        self.record["object"]["Provenance"] = "A dealer [1]; Walters Art Museum, 1931, by bequest."
        self.assertEqual([step["text"] for step in walters.to_work(self.record).provenance],
                         ["A dealer [1]", "Walters Art Museum, 1931, by bequest."])

    def test_an_odd_number_still_makes_a_usable_address(self):
        self.record["object"]["ResourceURL"] = "https://purl.thewalters.org/art/VO.59 (57.375, 57.376)"
        self.assertEqual(walters.to_work(self.record).page_url, "https://purl.thewalters.org/art/VO.59%20(57.375,%2057.376)")


class Pages(unittest.TestCase):
    def test_a_page_gives_its_pictures_with_their_marks(self):
        reader, page = read(PAGE)
        self.assertEqual(reader.number, "37.681")
        self.assertEqual(page["pictures"], [
            {"address": f"{IMAGES}/front.jpg", "width": 1436, "height": 1800, "mark": CC0},
            {"address": f"{IMAGES}/back.jpg", "width": 1800, "height": 1200, "mark": "Under Copyright"},
        ])
        self.assertFalse(page["no_photo"])

    def test_a_page_gives_makers_places_and_the_credit_line(self):
        _, page = read(PAGE)
        self.assertEqual(page["makers"], [
            {"name": "Dutch", "role": "Artist", "people": True},
            {"name": "Follower of Rembrandt van Rijn (Dutch, 1606-1669)", "role": "Engraver (Inciser)", "people": False},
        ])
        self.assertEqual(page["made_in"], ["Netherlands"])  # not where it was found
        self.assertEqual(page["credit_line"], "Acquired by Henry Walters, 1925")
        _, page = read(PAGE.replace(">Dutch</a>", ">Unknown</a>"))  # which names nobody
        self.assertEqual([maker["name"] for maker in page["makers"]], ["Follower of Rembrandt van Rijn (Dutch, 1606-1669)"])

    def test_a_mark_is_looked_for_only_under_its_picture(self):
        # The licence linked from the description is not the picture's, and the icon is not the picture.
        unmarked = PAGE.replace('<a href="https://creativecommons.org/publicdomain/zero/1.0/" target="_blank">', "<a>")
        _, page = read(unmarked)
        self.assertEqual(page["pictures"][0], {"address": f"{IMAGES}/front.jpg", "width": 1436, "height": 1800, "mark": ""})

    def test_a_page_may_say_that_there_is_no_photo(self):
        reader, page = read(NO_PHOTO)
        self.assertEqual((reader.number, page["pictures"], page["no_photo"]), ("W.285", [], True))
        self.assertEqual((page["makers"], page["made_in"], page["credit_line"]), ([], [], None))

    def test_a_page_is_read_whole_or_not_at_all(self):
        with patch.object(walters.fetch, "_get", return_value=PAGE.encode()) as get:
            self.assertEqual(walters._read_page("https://purl.thewalters.org/art/VO.4 (27.168)"), PAGE)
        self.assertEqual(get.call_args.args[0], "https://purl.thewalters.org/art/VO.4%20(27.168)")
        for reply in ({"return_value": PAGE[:2000].encode()}, {"side_effect": IncompleteRead(b"<html>")}):
            with self.subTest(reply=reply), patch.object(walters.fetch, "_get", **reply), self.assertRaises(OSError):
                walters._read_page("https://purl.thewalters.org/art/37.681")


def a_row(objectid, number, kind="Painting & Drawing", **changes):
    values = {"ObjectID": objectid, "AccessionNumber": number, "Classification": kind, "Culture": "",
              "ResourceURL": f"https://purl.thewalters.org/art/{number}", "Description": "<p>The museum's own words.</p>"}
    return RECORD["object"] | values | changes


def on_wikidata(numbers, languages=0, english=False, maker=None, museum="Q210081", doubt=None):
    """A Wikidata record held by a museum under these numbers, with articles in so many languages."""
    def claim(value, **more):
        return {"rank": "normal", "mainsnak": {"snaktype": "value", "datavalue": {"value": value}}} | more

    claims = {"P195": [claim({"id": museum})], "P217": [claim(number) for number in numbers]}
    if maker:
        claims["P170"] = [claim({"id": maker}, **({"qualifiers": doubt} if doubt else {}))]
    sitelinks = {f"wiki{n}": {} for n in range(languages)} | ({"enwiki": {"title": "An article"}} if english else {})
    return {"claims": claims, "sitelinks": sitelinks}


class Files(unittest.TestCase):
    def setUp(self):
        self.rows = [
            a_row("1", "37.681", Culture="Christian; Dutch"), a_row("2", "37.2"),
            a_row("3", "22.203", "Sculpture", Culture="South Arabian"),
            a_row("4", "95.1", "Prints"), a_row("5", "95.2", "Prints"), a_row("6", "48.1", "Ceramics"),
            a_row("7", "61.1", "", ObjectName="shrines; altars"),
            a_row("8", "W.1", "", ObjectName="illuminated manuscripts; folios (leaves)", Culture="Unknown"),
            a_row("9", "44.1", "Enamels"), a_row("10", "37.3", Images=""), a_row("14", "95.5", "Prints"),
            a_row("15", "42.1", "Ivory & Bone"),
        ]
        self.failure = None
        self.pages = {}
        for name, with_ in (("get_rows", self.read_rows), ("_read_page", self.read_page)):
            patcher = patch(f"gallery.walters.{name}", side_effect=with_)
            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)
        self.forget()
        self.addCleanup(self.forget)

    def forget(self):
        """Close the index made from the file, if there is one, so that the next test reads it afresh."""
        if walters._read_file.cache_info().currsize:
            index = walters._read_file()
            if not isinstance(index, Exception):
                index.close()
        walters._read_file.cache_clear()

    def read_rows(self, url):
        yield from self.rows
        if self.failure:
            raise self.failure

    def read_page(self, address):
        number = address.rsplit("/", 1)[1]
        return self.pages.get(number, PAGE.replace('no="37.681"', f'no="{number}"').replace("Follower of ", ""))

    def test_a_record_is_a_row_of_the_file_and_what_its_page_says(self):
        record = walters.record("1")
        self.assertEqual((record["object"]["AccessionNumber"], record["object"]["Title"]), ("37.681", RECORD["object"]["Title"]))
        self.assertNotIn("Description", record["object"])  # under a licence that this app doesn't accept
        self.assertEqual(self._read_page.call_args.args[0], "https://purl.thewalters.org/art/37.681")
        work = walters.to_work(record)
        self.assertEqual(work.attribution, ["Rembrandt van Rijn (Dutch, 1606-1669), engraver (inciser)"])
        self.assertEqual((work.culture, work.blurb), ("Dutch; Christian; Netherlands", None))

    def test_a_people_is_told_from_a_person_by_the_words_the_museum_uses_for_cultures(self):
        index = walters._index()
        for name, people in (("Dutch", True), ("South Arabian", True), ("Arabian (?)", True), ("Farrukh", False),
                             ("Dutch Master", False), ("", False)):
            with self.subTest(name=name):
                self.assertEqual(walters._is_a_people(index, name), people)

    def test_a_closed_picture_and_a_missing_photo_are_left_out(self):
        closed = PAGE.replace("37.681", "37.2").replace(
            '<a href="https://creativecommons.org/publicdomain/zero/1.0/" target="_blank">Creative Commons Zero</a>',
            '<div class="art--copyright-text">Under Copyright</div>')
        self.pages = {"37.2": closed, "37.3": NO_PHOTO.replace("W.285", "37.3")}
        for source_id in ("2", "10"):
            with self.subTest(source_id=source_id), self.assertRaises(Skip):
                walters.to_work(walters.record(source_id))

    def test_the_file_is_read_once(self):
        walters.record("1")
        walters.record("2")
        self.assertEqual(self.get_rows.call_count, 1)
        self.assertTrue(self.get_rows.call_args.args[0].startswith("https://raw.githubusercontent.com/WaltersArtMuseum/"))

    def test_a_failed_download_is_an_error_and_is_not_tried_again(self):
        # Skip would remove the work from the collection. An error only marks it as unchecked.
        for failure in (OSError("the file was cut short"), KeyError("AccessionNumber"), UnicodeDecodeError("utf-8", b"", 0, 1, "")):
            self.failure = failure
            self.forget()
            self.get_rows.reset_mock()
            for _ in range(3):
                with self.subTest(failure=failure), self.assertRaises(OSError):
                    walters.record("1")
            self.assertEqual(self.get_rows.call_count, 1)

    def test_a_page_that_fails_is_an_error(self):
        self._read_page.side_effect = OSError("the museum's page was cut short")
        with self.assertRaises(OSError):
            walters.record("1")

    def test_an_object_that_has_gone_is_an_error(self):
        with self.assertRaises(OSError):
            walters.record("999")

    def test_a_page_about_another_work_is_an_error(self):
        self.pages = {"37.681": PAGE.replace('no="37.681"', 'no="37.1"')}
        with self.assertRaises(OSError):
            walters.record("1")

    def test_works_that_can_be_described_are_chosen_by_number_and_kind(self):
        articles = {
            "Q1": on_wikidata(["37.681"], 9, english=True),
            "Q2": on_wikidata(["37.2"], 5, english=True),
            "Q10": on_wikidata(["37.3"], 8, english=True),  # no image in the museum's file
        }
        others = {
            "Q3": on_wikidata(["22.203"], 4, english=True),
            "Q4": on_wikidata(["95.1", "2008,3037.1"], maker="Q50"),  # another museum's impression is there too
            "Q5": on_wikidata(["95.2"], maker="Q20"),
            "Q6": on_wikidata(["48.1"], maker="Q50"), "Q66": on_wikidata(["48.1"]),  # two records with one number
            "Q7": on_wikidata(["61.1"], 3),  # no article in English, and no maker
            "Q8": on_wikidata(["W.1"], maker="Q30"),
            "Q9": on_wikidata(["44.1"], maker="Q50", doubt={"P1773": []}),  # "attributed to"
            "Q11": on_wikidata(["MS W.2"], maker="Q50"),  # not the museum's way of writing a number
            "Q12": on_wikidata(["95.3"], maker="Q50", museum="Q160236"),  # another museum
            "Q13": on_wikidata(["95.4"], maker="Q40"),  # nothing is written about its maker
            "Q14": on_wikidata(["95.5"], maker="Q20"),  # the museum says only that a follower made it
            "Q15": on_wikidata(["42.1"], maker="Q20"),  # the museum names no maker
        }
        people = {"Q50": on_wikidata([], 50, english=True), "Q30": on_wikidata([], 30, english=True),
                  "Q20": on_wikidata([], 20, english=True), "Q40": on_wikidata([], 2)}
        hits = {"query": {"search": [{"title": item} for item in ("Q1", *others)]}}
        self.pages = {"95.5": PAGE.replace("37.681", "95.5"),
                      "42.1": PAGE.replace("37.681", "42.1").replace("Follower of Rembrandt van Rijn (Dutch, 1606-1669)", "Dutch")}
        with (
            patch.object(wiki, "written_about", return_value=dict(articles)) as written_about,
            patch.object(wiki, "_ask", return_value=hits) as ask,
            patch.object(wiki, "_entities", side_effect=lambda ids, props: {
                item: (people if props == "sitelinks" else others)[item] for item in ids
            }) as get_entities,
        ):
            found = [record["object"]["ObjectID"] for record in walters.records(10)]
        self.assertIn("Illuminated manuscripts in the Walters Art Museum", written_about.call_args.args[0])
        self.assertEqual(written_about.call_args.args[1], "Q210081")
        self.assertEqual(ask.call_args.args[1]["srsearch"], "haswbstatement:P195=Q210081 -haswbstatement:P31=Q3305213")
        self.assertEqual([call.args for call in get_entities.call_args_list],
                         [(set(others), "claims|sitelinks"), ({"Q50", "Q30", "Q20", "Q40"}, "sitelinks")])
        # The best known of each kind in turn: a painting, the statue, a print, the manuscript, and round again.
        # The pages here all name one maker, so the third work that only his article describes, "5", is one too many.
        self.assertEqual(found, ["1", "3", "4", "8", "2"])


if __name__ == "__main__":
    unittest.main()
