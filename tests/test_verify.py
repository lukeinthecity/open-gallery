"""Checking works against their sources, and the wikis' awkward replies."""

import contextlib
import copy
import io
import unittest
from dataclasses import replace
from unittest import mock

from gallery import met, verify, wiki
from gallery.work import Skip

from . import make_work

SAVED = make_work(
    blurb="Old text",
    blurb_source="Excerpt from Wikipedia, “Title”",
    blurb_url="https://en.wikipedia.org/w/index.php?oldid=1",
    provenance=[{"date": None, "text": "Someone", "notes": []}],
    provenance_source="Wikidata, edited by volunteers",
    wikidata_id="Q1",
)
# What the museum alone provides: the wiki parts are missing.
FROM_MUSEUM = replace(
    SAVED, blurb=None, blurb_source=None, blurb_url=None, provenance=[], provenance_source=None
)


def wikis_say(text="Old text", **evidence):
    """Stand in for wiki.enrich, which fills works in and returns evidence."""
    facts = {"same_object": True, "copyright": ["Q19652"], "commons_license": "CC0"} | evidence

    def enrich(works):
        for work in works:
            if text:
                work.blurb, work.blurb_source, work.blurb_url = text, SAVED.blurb_source, SAVED.blurb_url
            work.provenance, work.provenance_source = SAVED.provenance, SAVED.provenance_source
        return {(work.source, work.source_id): wiki.Evidence(**facts) for work in works}

    return enrich


def check(museum=None, wikis=None, image=None):
    with (
        mock.patch.object(met, "record", return_value={}),
        mock.patch.object(met, "to_work", side_effect=museum or (lambda record: copy.deepcopy(FROM_MUSEUM))),
        mock.patch.object(wiki, "enrich", side_effect=wikis or wikis_say()),
        mock.patch.object(verify, "image_problem", return_value=image),
        contextlib.redirect_stdout(io.StringIO()),
    ):
        return next(verify.verify([copy.deepcopy(SAVED)]))


class Verify(unittest.TestCase):
    def test_an_unchanged_work_matches(self):
        fields = check().result["fields"]
        self.assertEqual(fields["blurb"]["status"], "same")
        self.assertEqual(fields["blurb"]["source"], "Wikipedia")
        self.assertEqual(fields["credit_line"]["status"], "absent")

    def test_changed_text_is_kept_and_recorded(self):
        outcome = check(wikis=wikis_say("New text"))
        self.assertEqual(outcome.work.blurb, "New text")
        self.assertEqual(outcome.result["fields"]["blurb"]["status"], "changed")

    def test_museum_unreachable_keeps_the_saved_work(self):
        outcome = check(museum=OSError("offline"))
        self.assertTrue(outcome.result["error"])
        self.assertEqual(outcome.work.blurb, "Old text")

    def test_wikis_unreachable_keeps_their_earlier_text(self):
        outcome = check(wikis=OSError("offline"))
        self.assertEqual(outcome.work.blurb, "Old text")
        self.assertTrue(outcome.work.provenance)
        for section in ("blurb", "provenance"):
            self.assertEqual(outcome.result["fields"][section]["status"], "unchecked")

    def test_a_description_that_vanished_is_an_error_not_a_blank(self):
        outcome = check(wikis=wikis_say(text=None))
        self.assertTrue(outcome.result["error"])
        self.assertEqual(outcome.work.blurb, "Old text")

    def test_works_that_may_no_longer_be_shared_are_removed(self):
        self.assertIsNone(check(museum=Skip("not public domain")).result)
        self.assertIsNone(check(wikis=wikis_say(copyright=["Q50423863"])).result)

    def test_rights_differences_are_flagged(self):
        for evidence in ({"same_object": False}, {"commons_license": "CC BY 3.0"}):
            with self.subTest(evidence):
                notes = check(wikis=wikis_say(**evidence)).result["rights"]
                self.assertTrue(any(note["agrees"] is False for note in notes))
        self.assertFalse(any(note["agrees"] is False for note in check().result["rights"]))

    def test_an_image_problem_is_recorded(self):
        self.assertEqual(check(image="the server answered 403").result["image"], "the server answered 403")


class WikiReplies(unittest.TestCase):
    BUSY = {"error": {"code": "cirrussearch-too-busy-error", "info": "Search is currently too busy."}}
    WRONG = {"error": {"code": "badvalue", "info": "Unrecognized value"}}

    def ask(self, *replies):
        self.waits = []
        with (
            mock.patch.object(wiki, "get_json", side_effect=replies),
            mock.patch.object(wiki.time, "sleep", side_effect=self.waits.append),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            return wiki._ask("https://example.org", {})

    def test_busy_is_retried_with_longer_waits(self):
        self.assertEqual(self.ask(self.BUSY, self.BUSY, {"query": {}}), {"query": {}})
        self.assertEqual(self.waits, [20, 40])

    def test_giving_up_reports_the_wikis_own_words(self):
        with self.assertRaisesRegex(wiki.WikiError, "too busy"):
            self.ask(*[self.BUSY] * 4)

    def test_a_wrong_question_is_not_retried(self):
        with self.assertRaisesRegex(wiki.WikiError, "Unrecognized"):
            self.ask(self.WRONG)
        self.assertEqual(self.waits, [])

    def test_an_error_is_never_taken_for_an_empty_answer(self):
        with mock.patch.object(wiki, "get_json", return_value=self.WRONG), self.assertRaises(wiki.WikiError):
            wiki._entities({"Q1"}, "claims")


if __name__ == "__main__":
    unittest.main()
