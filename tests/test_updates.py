"""Checking for a newer version."""

import contextlib
import io
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from gallery import updates

from . import Reply


def check(reply, current="0.2.0"):
    """Check with GitHub answering `reply`: a tag, a whole answer, or an error to raise."""
    answer = {"tag_name": reply} if isinstance(reply, str) else reply
    effect = {"side_effect": answer} if isinstance(answer, Exception) else {"return_value": answer}
    with patch("gallery.updates.get_json", **effect) as get_json:
        result = updates.check(current)
    get_json.assert_called_once()
    assert get_json.call_args.args == (updates.LATEST,)
    return result


class Updates(unittest.TestCase):
    def test_a_newer_version_is_reported(self):
        for tag in ("v0.3.0", "0.3.0", "v0.2.1", "v1.0.0", "v0.10.0"):
            with self.subTest(tag=tag):
                result = check(tag)
                self.assertEqual((result["newer"], result["newest"], result["problem"]), (True, tag.lstrip("v"), None))
                self.assertEqual(result["current"], "0.2.0")

    def test_the_same_or_an_older_version_is_not(self):
        for tag in ("v0.2.0", "v0.1.0", "v0.1.9"):
            with self.subTest(tag=tag):
                self.assertEqual((check(tag)["newer"], check(tag)["problem"]), (False, None))
        self.assertFalse(check("v0.9.0", current="0.10.0")["newer"])  # compared as numbers, not as text

    def test_an_answer_that_makes_no_sense_is_a_problem(self):
        odd = ("latest", "v1.2", "0.3.0-beta", "v0.3.0<script>", "99999.0.0", "", None, 3, {"name": "v0.3.0"}, [], "[]",
               ValueError("not JSON"))
        for reply in odd:
            answer = {"tag_name": reply} if reply is None or isinstance(reply, int) else reply
            with self.subTest(reply=reply):
                result = check(answer)
                self.assertEqual((result["newer"], result["newest"], result["problem"]), (False, None, updates.NONSENSE))

    def test_no_answer_or_a_busy_server_is_a_problem(self):
        def refused(code):
            error = HTTPError(updates.LATEST, code, "No", {}, None)
            self.addCleanup(error.close)
            return error

        for reply, problem in (
            (URLError("no internet"), updates.UNREACHABLE), (TimeoutError(), updates.UNREACHABLE),
            (refused(403), updates.BUSY), (refused(429), updates.BUSY), (refused(404), "GitHub answered with error 404"),
        ):
            with self.subTest(reply=reply):
                self.assertEqual((check(reply)["newer"], check(reply)["problem"]), (False, problem))

    def test_the_user_is_only_ever_sent_to_the_projects_own_releases_page(self):
        result = check({"tag_name": "v9.0.0", "html_url": "https://evil.example/", "assets": [{"url": "https://evil.example/x.exe"}]})
        self.assertEqual(result["page"], "https://github.com/lukeinthecity/open-gallery/releases")
        self.assertNotIn("evil", str(result))
        self.assertEqual(check(URLError("no internet"))["page"], result["page"])

    def test_it_does_not_wait_when_told_to_slow_down(self):
        busy = HTTPError(updates.LATEST, 503, "Busy", {"Retry-After": "60"}, None)
        self.addCleanup(busy.close)
        with (
            patch("gallery.fetch.urlopen", side_effect=[busy, Reply(b'{"tag_name": "v9.0.0"}')]) as urlopen,
            patch("gallery.fetch.time.sleep") as sleep, contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(updates.check("0.2.0")["problem"], updates.BUSY)
        self.assertEqual((urlopen.call_count, sleep.call_count), (1, 0))

    def test_a_real_answer_is_read(self):
        reply = Reply(b'{"tag_name": "v0.3.0", "name": "Open Gallery 0.3.0"}')
        with patch("gallery.fetch.urlopen", return_value=reply) as urlopen, patch("gallery.fetch.time.sleep"):
            result = updates.check("0.2.0")
        self.assertEqual((result["newer"], result["newest"]), (True, "0.3.0"))
        self.assertEqual(urlopen.call_args.args[0].full_url, "https://api.github.com/repos/lukeinthecity/open-gallery/releases/latest")


if __name__ == "__main__":
    unittest.main()
