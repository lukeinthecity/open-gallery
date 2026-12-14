"""Saving copies of images, and serving them to the app's page."""

import contextlib
import io
import json
import tempfile
import threading
import types
import unittest
import warnings
from collections import namedtuple
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError

from webview.util import js_bridge_call

import main
from gallery import fetch, images, pages, settings
from gallery.keeper import Keeper
from gallery.work import Skip

from . import Reply, make_work

JPEG = b"\xff\xd8\xff" + b"picture"


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name) / "images"
        # The tests mustn't depend on how full this computer's disk is.
        self.free = 10 * images.KEEP_FREE
        disk = patch("gallery.images.disk_usage", side_effect=lambda _: namedtuple("Disk", "free")(self.free))
        disk.start()
        self.addCleanup(disk.stop)

    def save(self, works, replies, large=False):
        """Save images, answering each address from replies. Returns results and addresses asked for."""
        def answer(url, wait=None):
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

    def test_the_disk_is_never_filled(self):
        self.free = images.KEEP_FREE + len(JPEG) - 1
        with self.assertRaisesRegex(OSError, "nearly full"):
            self.save(self.works, {})
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_images_no_longer_needed_are_removed(self):
        self.save(self.works, {}, large=True)
        (self.folder / ("a" * 64 + ".new")).write_bytes(b"half")
        self.assertEqual(images.space_used(self.folder), 3 * len(JPEG) + 4)
        self.assertEqual(images.remove_unused(self.works, True, self.folder), 1)
        self.assertEqual(images.remove_unused(self.works[:1], False, self.folder), 2)
        self.assertTrue(images.address(self.works[0].image_url, self.folder))
        self.assertEqual(images.remove_unused(self.works, False, self.folder / "absent"), 0)
        self.assertEqual((images.remove_all(self.folder), images.space_used(self.folder)), (1, 0))

    def test_only_the_apps_own_files_are_ever_deleted(self):
        self.save(self.works, {})
        others = [self.folder / name for name in ("holiday.jpg", "A" * 64, "a" * 63, "a" * 64 + ".txt")]
        for file in others:
            file.write_bytes(b"mine")
        (self.folder / ("b" * 64)).mkdir()
        self.assertEqual(images.remove_all(self.folder), 2)
        self.assertEqual(sorted(self.folder.iterdir()), sorted(others + [self.folder / ("b" * 64)]))
        self.assertEqual(images.space_used(self.folder), 0)


def within_reach(api) -> list[str]:
    """Names, up to four steps from the object, that lead to something the page must not get hold of."""
    seen, reached, unsafe = set(), [api], []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # some old names warn when looked at
        for _ in range(4):
            found = []
            for thing in reached:
                for name in dir(thing):
                    try:
                        value = getattr(thing, name)
                    except Exception:
                        continue
                    if id(value) not in seen:
                        seen.add(id(value))
                        found.append(value)
                        if isinstance(value, (types.ModuleType, Keeper, Path, threading.Thread)):
                            unsafe.append(name)
            reached = found
    return unsafe


class Choices(Folder):
    """The Settings switch, from the page's request to the files on disk."""

    def setUp(self):
        super().setUp()
        self.path = self.folder.parent / "settings.json"
        self.works = [
            make_work(1, image_url="https://example.org/1", image_large_url="https://example.org/1-large"),
            make_work(2, image_url="https://example.org/2"),
        ]
        self.replies = {}
        self.asked = []
        self.reached = threading.Event()  # set when a download is held up
        self.release = threading.Event()
        patcher = patch("gallery.images.get_image", side_effect=self.answer)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.release.set)

    def answer(self, url, wait=None):
        self.asked.append(url)
        reply = self.replies.get(url, JPEG)
        if reply == "held up":
            self.reached.set()
            while not self.release.is_set():
                wait(0.01)  # as fetch.py does between the pieces of a reply
            reply = JPEG
        if isinstance(reply, Exception):
            raise reply
        return reply

    def keeper(self):
        return Keeper(lambda: self.works, self.folder, self.path)

    def settled(self, keeper):
        keeper._pass.join(5)
        return keeper.status()

    def test_nothing_is_saved_unless_asked(self):
        keeper = self.keeper()
        keeper.start()
        status = self.settled(keeper)
        self.assertEqual((status["keep"], status["large"], status["state"]), (False, False, "off"))
        self.assertEqual((self.asked, self.folder.exists(), keeper.saved()), ([], False, {}))

    def test_damaged_choices_mean_off(self):
        for text in ("", "[]", "null", '{"keep_images": "yes", "large_images": 1}', '{"keep_images": true'):
            self.path.write_text(text)
            with self.subTest(text=text):
                self.assertEqual(settings.load(self.path), {"keep_images": False, "large_images": False})
        self.path.write_text('{"keep_images": true, "more": 1}')
        self.assertEqual(settings.load(self.path), {"keep_images": True, "large_images": False})

    def test_switching_on_saves_and_is_remembered(self):
        keeper = self.keeper()
        self.assertEqual(keeper.choose(True, False)["keep"], True)
        status = self.settled(keeper)
        self.assertEqual((status["state"], status["saved"], status["wanted"]), ("complete", 2, 2))
        self.assertEqual(status["bytes"], 2 * len(JPEG))
        self.assertEqual(keeper.saved(), {work.image_url: images.address(work.image_url, self.folder) for work in self.works})
        self.assertEqual(json.loads(self.path.read_text()), {"keep_images": True, "large_images": False})

        again = self.keeper()  # the app, opened again
        again.start()
        self.assertEqual(self.settled(again)["state"], "complete")
        self.assertEqual(len(self.asked), 2)

    def test_large_images_are_added_and_removed_again(self):
        keeper = self.keeper()
        keeper.choose(True, True)
        self.assertEqual(self.settled(keeper)["saved"], 3)
        keeper.choose(True, False)
        status = self.settled(keeper)
        self.assertEqual((status["saved"], status["wanted"], status["bytes"]), (2, 2, 2 * len(JPEG)))

    def test_switching_off_stops_promptly_and_keeps_what_is_saved(self):
        self.replies["https://example.org/2"] = "held up"
        keeper = self.keeper()
        self.assertEqual(keeper.choose(True, False)["state"], "saving")
        self.assertTrue(self.reached.wait(5))
        saving = keeper._pass
        status = keeper.choose(False, False)
        self.assertFalse(saving.is_alive())  # the download was abandoned part-way
        self.assertEqual((status["state"], status["saved"]), ("off", 1))
        self.release.set()
        self.settled(keeper)
        self.assertEqual(self.asked, ["https://example.org/1", "https://example.org/2"])
        self.assertEqual(len(list(self.folder.iterdir())), 1)

    def test_deleting_switches_off_and_removes_every_copy(self):
        self.replies["https://example.org/2"] = "held up"
        keeper = self.keeper()
        keeper.choose(True, False)
        self.assertTrue(self.reached.wait(5))
        saving = keeper._pass
        status = keeper.delete()
        self.assertFalse(saving.is_alive())
        self.assertEqual((status["keep"], status["state"], status["saved"], status["bytes"]), (False, "off", 0, 0))
        self.release.set()
        self.assertEqual((list(self.folder.iterdir()), keeper.saved()), ([], {}))
        self.assertFalse(settings.load(self.path)["keep_images"])

    def test_failures_are_counted_and_tried_again(self):
        self.replies["https://example.org/2"] = OSError("no internet")
        keeper = self.keeper()
        keeper.choose(True, False)
        status = self.settled(keeper)
        self.assertEqual((status["state"], status["saved"], status["wanted"]), ("incomplete", 1, 2))
        del self.replies["https://example.org/2"]
        keeper.choose(True, False)
        self.assertEqual(self.settled(keeper)["state"], "complete")

    def test_a_disk_problem_stops_the_saving_and_says_why(self):
        self.free = 0
        keeper = self.keeper()
        keeper.choose(True, False)
        status = self.settled(keeper)
        self.assertEqual((status["state"], status["saved"]), ("stopped", 0))
        self.assertIn("nearly full", status["problem"])

    def test_copies_are_cleared_up_after_a_collection_update(self):
        keeper = self.keeper()
        keeper.choose(True, True)
        self.settled(keeper)
        self.works = [make_work(2, image_url="https://example.org/2"), make_work(3, image_url="https://example.org/3")]
        updated = self.keeper()
        updated.start()
        status = self.settled(updated)
        self.assertEqual((status["state"], status["saved"]), ("complete", 2))
        self.assertEqual(
            {file.name for file in self.folder.iterdir()}, {images.file_name(work.image_url) for work in self.works},
        )

    def test_an_unreadable_collection_deletes_nothing(self):
        keeper = self.keeper()
        keeper.choose(True, False)
        self.settled(keeper)
        for works in ([], OSError("locked")):
            broken = Keeper(lambda: (_ for _ in ()).throw(works) if isinstance(works, Exception) else works,
                            self.folder, self.path)
            broken.start()
            broken._pass.join(5)
            with self.subTest(works=works):
                self.assertEqual(len(list(self.folder.iterdir())), 2)

    def test_a_choice_takes_effect_even_if_it_cannot_be_written_down(self):
        self.replies["https://example.org/2"] = "held up"
        keeper = self.keeper()
        keeper.choose(True, False)
        self.assertTrue(self.reached.wait(5))
        saving = keeper._pass
        with patch("gallery.settings.save", side_effect=PermissionError("locked")):
            for change in (lambda: keeper.choose(False, False), keeper.delete):
                with self.assertRaises(PermissionError):
                    change()
        self.assertFalse(saving.is_alive())
        status = self.settled(keeper)
        self.assertEqual((status["state"], status["saved"], self.asked[2:]), ("off", 0, []))

    def test_a_malformed_address_fails_alone(self):
        self.replies["https://example.org/1"] = ValueError("Invalid IPv6 URL")
        keeper = self.keeper()
        keeper.choose(True, False)
        status = self.settled(keeper)
        self.assertEqual((status["state"], status["problem"], status["saved"]), ("incomplete", None, 1))
        self.assertFalse(fetch.is_slow("https://[x/a.jpg"))
        with self.assertRaises(Skip):
            make_work(image_url="https://[x/a.jpg")

    def test_the_page_can_only_ask_for_these_things(self):
        keeper = self.keeper()
        api = main.make_api(keeper)
        self.assertEqual(
            {name for name in dir(api) if not name.startswith("_")},
            {"list_works", "version", "saved_images", "image_settings", "keep_images", "delete_images",
             "check_for_update"},
        )
        for keep, large in ((1, 0), ("true", False), (None, None), (True, "https://example.org/")):
            with self.subTest(keep=keep, large=large), self.assertRaises(ValueError):
                api.keep_images(keep, large)
        self.assertEqual((self.asked, self.path.exists()), ([], False))
        self.assertEqual(api.keep_images(True, False)["keep"], True)
        self.assertEqual(self.settled(keeper)["state"], "complete")
        self.assertEqual(api.delete_images()["bytes"], 0)

    def test_the_page_can_reach_nothing_else(self):
        """pywebview follows any chain of names the page sends, so follow them all, four deep."""
        api = main.make_api(self.keeper())
        self.assertEqual(within_reach(api), [])
        api.keeper = self.keeper()  # what the test would find if the object held one
        self.assertIn("keeper", within_reach(api))

        # And as pywebview itself looks a name up.
        window = SimpleNamespace(_functions={}, _js_api=api, evaluate_js=lambda script: None)
        with patch("webview.util.Thread") as thread, self.assertLogs("pywebview", "ERROR"):
            for name in ("_keeper._path.write_text", "_keeper.delete", "keep_images.__closure__.cell_contents"):
                js_bridge_call(window, name, [], "1")
            thread.assert_not_called()
            js_bridge_call(window, "version", [], "1")
            thread.assert_called_once()


class CutShort(unittest.TestCase):
    def get(self, promised, **more):
        reply = Reply(JPEG, promised=promised)
        with patch("gallery.fetch.urlopen", return_value=reply), patch("gallery.fetch.time.sleep"):
            return fetch.get_image("https://example.org/", **more)

    def test_half_an_image_is_refused(self):
        with self.assertRaisesRegex(OSError, "cut short"):
            self.get(len(JPEG) + 10)
        self.assertEqual(self.get(len(JPEG) + 10, size=4), JPEG[:4])  # only the start was wanted
        self.assertEqual(self.get(len(JPEG)), JPEG)

    def test_a_request_can_be_stopped_part_way(self):
        waits = []

        def wait(seconds):
            waits.append(seconds)
            if len(waits) == 2:
                raise KeyboardInterrupt

        with patch("gallery.fetch.PIECE", 4), self.assertRaises(KeyboardInterrupt):
            self.get(len(JPEG), wait=wait)
        self.assertEqual(waits, [0, 0])

    def test_a_server_that_dawdles_is_given_up_on(self):
        with patch("gallery.fetch.MAX_SECONDS", -1), self.assertRaisesRegex(OSError, "too slow"):
            self.get(len(JPEG))

    def test_a_request_to_slow_down_is_obeyed_only_if_it_makes_sense(self):
        for asked, expected in (("7", [8]), ("\u00b2", [15]), ("soon", [15]), ("9999", [])):
            busy = HTTPError("https://example.org/", 503, "Busy", {"Retry-After": asked}, None)
            self.addCleanup(busy.close)
            waits = []
            with (
                self.subTest(asked=asked), patch("gallery.fetch.urlopen", side_effect=[busy, Reply(JPEG)]),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                if expected:
                    self.assertEqual(fetch.get_image("https://example.org/", wait=waits.append), JPEG)
                else:
                    with self.assertRaises(HTTPError):
                        fetch.get_image("https://example.org/", wait=waits.append)
                self.assertEqual([wait for wait in waits if wait >= 1], expected)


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
