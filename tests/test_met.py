"""Choosing the Met's works."""

import contextlib
import io
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from gallery import met, wiki
from gallery.work import Skip

API = met.API


def entity(object_ids, numbers):
    """A Wikidata record with the museum's ids and numbers for a work."""
    def claims(values):
        return [{"rank": "normal", "mainsnak": {"snaktype": "value", "datavalue": {"value": value}}} for value in values]

    return {"claims": {met.OBJECT_ID: claims(object_ids), wiki.INVENTORY_NUMBER: claims(numbers)}}


def a_record(object_id, number, item=None, **more):
    return {
        "objectID": object_id, "accessionNumber": number, "isPublicDomain": True, "title": f"Work {object_id}",
        "primaryImageSmall": f"https://images.metmuseum.org/{object_id}.jpg", "objectURL": f"https://www.metmuseum.org/art/collection/search/{object_id}",
        "objectWikidata_URL": f"https://www.wikidata.org/wiki/{item}" if item else "",
    } | more


class Choosing(unittest.TestCase):
    def setUp(self):
        # In the order Wikipedia covers them, the best known first.
        self.written_about = {
            "Q1": entity(["11"], ["29.100.1"]), "Q2": entity(["12"], ["29.100.2"]), "Q3": entity(["13"], ["29.100.3"]),
            "Q4": entity(["14"], ["wrong number"]), "Q5": entity(["99"], ["gone"]), "Q6": entity(["31", "32"], ["40.1"]),
            "Q7": entity(["15"], ["29.100.5"]), "Q8": entity(["21"], ["30.1"]),
        }
        painting, asian, modern = "European Paintings", "Asian Art", "Modern and Contemporary Art"
        self.records = {
            11: a_record(11, "29.100.1", "Q1", department=painting), 12: a_record(12, "29.100.2", department=painting),
            13: a_record(13, "29.100.3", department=painting), 14: a_record(14, "29.100.4", "Q77", department=asian),
            31: a_record(31, "40.1a", "Q6", department=asian), 32: a_record(32, "40.1", department=asian),
            15: a_record(15, "29.100.5", department=modern, isPublicDomain=False), 21: a_record(21, "30.1", department=asian),
        }
        self.asked = []
        patchers = [
            patch.object(wiki, "written_about", return_value=self.written_about),
            patch("gallery.met.get_json", side_effect=self.get_json),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def get_json(self, url, pause=None):
        self.asked.append(url)
        object_id = int(url.rsplit("/", 1)[1])
        if object_id not in self.records:
            error = HTTPError(url, 404, "Not Found", {}, None)
            self.addCleanup(error.close)
            raise error
        return self.records[object_id]

    def chosen(self, limit):
        return [record["objectID"] for record in met.records(limit)]

    def test_the_best_known_come_first_but_no_department_takes_more_than_its_share(self):
        # A sixth of twelve is two, and half of that for European paintings. A work that isn't open takes nobody's place.
        self.assertEqual(self.chosen(12), [11, 31, 15, 21])
        self.assertEqual(self.chosen(24), [11, 12, 31, 15, 21])
        self.assertEqual(self.chosen(36), [11, 12, 13, 31, 15, 21])

    def test_a_work_must_be_confirmed_by_the_museums_own_link_or_number(self):
        chosen = self.chosen(60)
        self.assertNotIn(14, chosen)  # neither its link nor its number is the one Wikidata gives
        self.assertNotIn(99, chosen)  # the museum no longer has a record with that id
        self.assertTrue({11, 12} <= set(chosen))  # by its link, and by its number
        self.assertNotIn(32, chosen)  # part of the same work as 31: one object for each article

    def test_only_the_works_wanted_are_fetched(self):
        records = met.records(60)
        next(records)
        self.assertEqual(self.asked, [f"{API}/v1/objects/11"])

    def test_only_public_domain_works_with_an_image_are_accepted(self):
        self.assertEqual(met.to_work(self.records[11]).rights, "CC0")
        for change in ({"isPublicDomain": False}, {"primaryImageSmall": ""}, {"primaryImageSmall": "http://images.metmuseum.org/11.jpg"}):
            with self.subTest(change=change), self.assertRaises(Skip):
                met.to_work(self.records[11] | change)


class TurnedAway(unittest.TestCase):
    def refused(self, code=403):
        error = HTTPError(f"{API}/v1/objects/1", code, "Forbidden", {}, None)
        self.addCleanup(error.close)
        return error

    def ask(self, *replies):
        with (
            patch("gallery.met.get_json", side_effect=list(replies)) as get_json, patch("gallery.met.time.sleep") as sleep,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            try:
                return met.record("1"), get_json.call_count, [call.args[0] for call in sleep.call_args_list]
            except HTTPError as error:
                return error.code, get_json.call_count, [call.args[0] for call in sleep.call_args_list]

    def test_it_waits_and_asks_again(self):
        self.assertEqual(self.ask(self.refused(), {"objectID": 1}), ({"objectID": 1}, 2, [60]))
        self.assertEqual(self.ask(self.refused(), self.refused(), {"objectID": 1}), ({"objectID": 1}, 3, [60, 180]))

    def test_it_gives_up_in_the_end_and_at_once_for_anything_else(self):
        self.assertEqual(self.ask(self.refused(), self.refused(), self.refused()), (403, 3, [60, 180]))
        self.assertEqual(self.ask(self.refused(404)), (404, 1, []))


class Reading(unittest.TestCase):
    def test_a_maker_nobody_can_name_is_no_maker(self):
        for name in ("Unidentified artist", "Unidentified artist Chinese, active late 17th century", "Akan artist", "Mexica artist(s)"):
            record = a_record(1, "1.1", artistDisplayName=name, culture="Akan peoples", country="Ghana")
            with self.subTest(name=name):
                self.assertEqual(met.to_work(record).attribution, [])
        named = a_record(1, "1.1", artistDisplayName="Han Gan", artistDisplayBio="Chinese, active ca. 742–756",
                         constituents=[{"name": "Han Gan", "role": "Artist"}, {"name": "Unidentified artist", "role": "Artist"}])
        self.assertEqual(met.to_work(named).attribution, ["Han Gan (Chinese, active ca. 742–756)"])

    def test_a_place_is_given_once(self):
        record = a_record(1, "1.1", culture="Parthian", period="Parthian", country="Iran")
        self.assertEqual(met.to_work(record).culture, "Parthian, Iran")


if __name__ == "__main__":
    unittest.main()
