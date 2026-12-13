"""Sharing rule, storage, and copying the collection for an installed app."""

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request

from gallery import db, fetch, paths
from gallery.text import plain_text
from gallery.work import OPEN_RIGHTS, URL_FIELDS, Skip

from . import Reply, make_work


class SharingRule(unittest.TestCase):
    def test_only_open_rights_are_accepted(self):
        for rights in OPEN_RIGHTS:
            make_work(rights=rights)
        for rights in ("Museum terms of use", "CC BY-NC 4.0", "CC BY-ND 4.0", "", None):
            with self.subTest(rights=rights), self.assertRaises(Skip):
                make_work(rights=rights)


class SecureAddresses(unittest.TestCase):
    def test_records_with_other_addresses_are_refused(self):
        for field in URL_FIELDS:
            for url in ("http://example.org/", "file:///C:/x", "javascript:alert(1)"):
                with self.subTest(field=field, url=url), self.assertRaises(Skip):
                    make_work(**{field: url})
        with self.assertRaises(Skip):
            make_work(wiki_links=[{"label": "x", "url": "http://example.org/"}])

    def test_only_secure_addresses_are_fetched(self):
        with patch("gallery.fetch.urlopen") as urlopen, self.assertRaises(OSError):
            fetch.get_image("file:///C:/x")
        urlopen.assert_not_called()

    def test_insecure_redirects_and_huge_replies_are_refused(self):
        for url, body in (("http://example.org/", b"x"), ("https://example.org/", b"12345")):
            with (
                self.subTest(url=url), patch("gallery.fetch.urlopen", return_value=Reply(body, url)),
                patch("gallery.fetch.MAX_BYTES", 4), self.assertRaises(OSError),
            ):
                fetch.get_image("https://example.org/")

    def test_no_step_of_a_redirect_may_be_insecure(self):
        request = Request("https://example.org/")
        follow = fetch._SecureRedirects().redirect_request
        for url in ("http://example.org/", "file:///C:/x", "ftp://example.org/x"):
            with self.subTest(url=url), self.assertRaises(OSError):
                follow(request, None, 302, "Found", {}, url)
        self.assertEqual(follow(request, None, 302, "Found", {}, "https://example.org/b").full_url, "https://example.org/b")


class DataFiles(unittest.TestCase):
    FILE = "\ufeffid,title\r\n1,\"A cup,\nwith a lid\"\r\n2,Caf\u00e9\r\n".encode()

    def rows(self, reply, **limits):
        with patch.multiple("gallery.fetch", urlopen=lambda *_, **__: reply, **limits):
            return list(fetch.get_rows("https://example.org/works.csv"))

    def test_rows_are_read_by_column_name(self):
        self.assertEqual(self.rows(Reply(self.FILE)), [
            {"id": "1", "title": "A cup,\nwith a lid"}, {"id": "2", "title": "Caf\u00e9"},
        ])

    def test_half_a_file_or_one_of_unknown_or_huge_size_is_refused(self):
        for reply, limits in (
            (Reply(self.FILE, promised=len(self.FILE) + 9), {}),
            (Reply(self.FILE, promised=None), {}),
            (Reply(self.FILE), {"MAX_FILE_BYTES": 10}),
            (Reply(self.FILE, "http://example.org/works.csv"), {}),
        ):
            with self.subTest(promised=reply.promised, limits=limits), self.assertRaises(OSError):
                self.rows(reply, **limits)


class Text(unittest.TestCase):
    def test_spaces_in_image_addresses_are_encoded_once(self):
        work = make_work(image_url="https://x/a b%20c/!7,7/d.jpg")
        self.assertEqual(work.image_url, "https://x/a%20b%20c/!7,7/d.jpg")
        self.assertEqual(replace(work).image_url, work.image_url)

    def test_html_becomes_plain_text(self):
        self.assertEqual(plain_text("<p>A <em>fine</em> cup</p><p>B &amp;amp; C</p>"), "A fine cup\nB & C")
        self.assertIsNone(plain_text("<p> </p>"))
        self.assertIsNone(plain_text(None))


class Database(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.path = self.folder / "gallery.db"

    def test_importing_twice_keeps_one_row(self):
        db.save_works([make_work()], self.path)
        db.save_works([make_work(title="New title")], self.path)
        self.assertEqual([work["title"] for work in db.list_works(self.path)], ["New title"])

    def test_a_check_counts_until_the_work_is_imported_again(self):
        work = make_work(fetched_at="2026-01-01T00:00:00+00:00")
        db.save_works([work], self.path)
        self.assertIsNone(db.list_works(self.path)[0]["check"])
        db.save_check(work, {"checked_at": "2026-01-02T00:00:00+00:00", "error": None}, self.path)
        self.assertIsNotNone(db.list_works(self.path)[0]["check"])
        db.save_works([replace(work, fetched_at="2026-01-03T00:00:00+00:00")], self.path)
        self.assertIsNone(db.list_works(self.path)[0]["check"])

    def test_removing_a_work(self):
        db.save_works([make_work(1), make_work(2)], self.path)
        db.remove_work(make_work(1), self.path)
        self.assertEqual([work["source_id"] for work in db.list_works(self.path)], ["2"])

    def test_the_shipped_collection_is_copied_once_and_replaced_when_it_changes(self):
        shipped, user = self.folder / "shipped.db", self.folder / "user" / "gallery.db"
        db.save_works([make_work(1)], shipped)
        self.assertTrue(paths.install_collection(shipped, user))
        self.assertFalse(paths.install_collection(shipped, user))
        db.save_works([make_work(2)], shipped)
        self.assertTrue(paths.install_collection(shipped, user))
        self.assertEqual(len(db.list_works(user)), 2)


if __name__ == "__main__":
    unittest.main()
