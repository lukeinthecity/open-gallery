"""Saving copies of images, and serving them to the app's page."""

import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from gallery import fetch, images, pages

from . import make_work

JPEG = b"\xff\xd8\xff" + b"picture"


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name) / "images"

    def save(self, works, replies, large=False):
        """Save images, answering each address from replies. Returns results and addresses asked for."""
        def answer(url):
            reply = replies.get(url, JPEG)
            if isinstance(reply, Exception):
                raise reply
            return reply

        with patch("gallery.images.get_image", side_effect=answer) as get_image:
            results = dict(images.save_missing(works, large, self.folder))
        return results, [call.args[0] for call in get_image.call_args_list]


class Saving(Folder):
    def setUp(self):
        super().setUp()
        self.works = [
            make_work(1, image_url="https://thumb.wikimedia.org/1", image_large_url="https://example.org/1-large"),
            make_work(2, image_url="https://example.org/2"),
        ]

    def test_only_normal_images_unless_asked_and_slow_servers_last(self):
        _, asked = self.save(self.works, {})
        self.assertEqual(asked, ["https://example.org/2", "https://thumb.wikimedia.org/1"])
        _, asked = self.save(self.works, {}, large=True)
        self.assertEqual(asked, ["https://example.org/1-large"])

    def test_a_failure_is_reported_and_tried_again_next_time(self):
        url = "https://example.org/2"
        for reply in (OSError("no internet"), b"<html>Sorry</html>", b""):
            with self.subTest(reply=reply):
                results, _ = self.save(self.works, {url: reply})
                self.assertTrue(results[url])
                self.assertIsNone(images.address(url, self.folder))
        results, asked = self.save(self.works, {})
        self.assertEqual((results, asked), ({url: None}, [url]))

    def test_it_can_be_stopped_and_continued(self):
        with patch("gallery.images.get_image", return_value=JPEG):
            next(images.save_missing(self.works, folder=self.folder))
        self.assertEqual(len(list(self.folder.iterdir())), 1)
        _, asked = self.save(self.works, {})
        self.assertEqual(asked, ["https://thumb.wikimedia.org/1"])

    def test_a_full_disk_stops_everything(self):
        with patch.object(Path, "write_bytes", side_effect=OSError("disk full")), self.assertRaises(OSError):
            self.save(self.works, {})

    def test_images_no_longer_needed_are_removed(self):
        self.save(self.works, {}, large=True)
        (self.folder / "half.new").write_bytes(b"half")
        self.assertEqual(images.remove_unused(self.works, True, self.folder), 1)
        self.assertEqual(images.remove_unused(self.works[:1], False, self.folder), 2)
        self.assertTrue(images.address(self.works[0].image_url, self.folder))
        self.assertEqual(images.remove_unused(self.works, False, self.folder / "absent"), 0)


class CutShort(unittest.TestCase):
    def test_half_an_image_is_refused(self):
        reply = MagicMock(url="https://example.org/", length=10)
        reply.__enter__.return_value = reply
        reply.__exit__.return_value = False
        reply.read.return_value = JPEG
        with patch("gallery.fetch.urlopen", return_value=reply), patch("gallery.fetch.time.sleep"):
            with self.assertRaisesRegex(OSError, "cut short"):
                fetch.get_image("https://example.org/")
            self.assertEqual(fetch.get_image("https://example.org/", size=16), JPEG)  # only the start was wanted
            reply.length = 0
            self.assertEqual(fetch.get_image("https://example.org/"), JPEG)


class Serving(Folder):
    def get(self, path, host="127.0.0.1:5000"):
        web = self.folder.parent / "web"
        web.mkdir(exist_ok=True)
        (web / "index.html").write_text("the page")
        answer = {}
        body = pages.create_app(web, self.folder)(
            {"REQUEST_METHOD": "GET", "PATH_INFO": path, "HTTP_HOST": host, "wsgi.input": io.BytesIO(),
             "wsgi.errors": io.StringIO()},
            lambda status, headers, *_: answer.update(status=int(status[:3]), headers=dict(headers)),
        )
        content = b"".join(body)
        if hasattr(body, "close"):
            body.close()
        self.headers = answer["headers"]
        return answer["status"], self.headers.get("Content-Type"), content

    def test_the_page(self):
        self.assertEqual(self.get("/")[::2], (200, b"the page"))
        self.assertEqual(self.get("/index.html")[0], 200)

    def test_saved_images(self):
        url = make_work().image_url
        self.save([make_work()], {})
        self.assertEqual(self.get("/" + images.address(url, self.folder)), (200, "image/jpeg", JPEG))

    def test_other_websites_are_kept_out(self):
        self.save([make_work()], {})
        for path in ("/", "/" + images.address(make_work().image_url, self.folder)):
            for host in ("evil.example", "evil.example:5000", "127.0.0.1.evil.example", ""):
                with self.subTest(path=path, host=host):
                    self.assertEqual(self.get(path, host)[0], 403)
            self.assertEqual(self.get(path)[0], 200)
            self.assertEqual(self.headers["X-Content-Type-Options"], "nosniff")
            self.assertEqual(self.headers["Cross-Origin-Resource-Policy"], "same-origin")

    def test_nothing_else_is_served(self):
        self.folder.mkdir()
        (self.folder.parent / "private.txt").write_text("private")
        (self.folder / ("a" * 64)).write_text("<html>not an image</html>")
        for path in ("/saved/" + "a" * 64, "/saved/" + "b" * 64, "/saved/../private.txt", "/../private.txt",
                     "/..\\private.txt", "/saved/..\\private.txt"):
            with self.subTest(path=path):
                self.assertIn(self.get(path)[0], (403, 404))


if __name__ == "__main__":
    unittest.main()
