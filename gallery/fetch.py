"""Small HTTP helper shared by the importers, the checker and the saving of images."""

import csv
import io
import json
import time
from collections.abc import Callable, Iterator
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import __version__
from .work import is_https

HEADERS = {"User-Agent": f"OpenGallery/{__version__} (desktop art gallery)"}
# Wikimedia limits clients that give no contact details to about 10 requests a minute.
WIKI_PAUSE = 6.5
MAX_TRIES = 4
MAX_WAIT = 120
MAX_BYTES = 50_000_000  # far more than any record or image the app uses
MAX_FILE_BYTES = 200_000_000  # twice the largest data file a museum publishes
MAX_FIELD = 1_000_000  # characters in one cell of a data file
MAX_SECONDS = 600  # for one reply to arrive; a server that sends a little at a time is given up on
PIECE = 65_536
IMAGE_SIGNATURES = (b"\xff\xd8\xff", b"\x89PNG", b"GIF8", b"RIFF")

# Called for every pause, and between the pieces of a reply. One that raises stops the request.
Wait = Callable[[float], None]


class _SecureRedirects(HTTPRedirectHandler):
    """Refuse to be sent on to an address that isn't secure, at any step of the way."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not is_https(newurl):
            raise OSError(f"sent on to an address that isn't secure: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


urlopen = build_opener(_SecureRedirects).open


def get_json(url: str, params: dict | None = None, pause: float = 0.2, wait: Wait | None = None) -> dict:
    if params:
        url = f"{url}?{urlencode(params)}"
    return json.loads(_get(url, {"Accept": "application/json"}, pause, wait=wait))


def get_text(url: str, pause: float = 0.2) -> str:
    """A file of text, such as one with a record to a line."""
    return _get(url, {}, pause).decode()


def get_rows(url: str) -> Iterator[dict[str, str]]:
    """The rows of a large CSV file, by column name, read as it arrives and not held in memory.

    Raises OSError if the file ends early, so reading every row proves that all of it came.
    """
    csv.field_size_limit(MAX_FIELD)
    with _open(url, {}) as response:
        # Without a stated size there is no telling a whole file from half of one.
        if response.length is None:
            raise OSError("the server didn't say how large the file is")
        if response.length > MAX_FILE_BYTES:
            raise OSError("the file is too large")
        lines = io.TextIOWrapper(response, encoding="utf-8-sig", newline="")
        yield from csv.DictReader(lines)
        if response.length:
            raise OSError("the file was cut short")


def image_problem(url: str) -> str | None:
    """Request an image as the app's page does. Return what went wrong, if anything."""
    try:
        start = get_image(url, size=16)
    except HTTPError as error:
        return f"the server answered {error.code}"
    except (OSError, HTTPException, ValueError) as error:  # ValueError: sent on to a malformed address
        return f"the server could not be reached ({error})"
    return None if start.startswith(IMAGE_SIGNATURES) else "the server sent something that isn't an image"


def is_slow(url: str) -> bool:
    try:
        return (urlsplit(url).hostname or "").endswith("wikimedia.org")
    except ValueError:  # not an address at all
        return False


def get_image(url: str, size: int = -1, wait: Wait | None = None) -> bytes:
    pause = WIKI_PAUSE if is_slow(url) else 0.2
    # The app's page is served from this address, and some servers refuse on that basis.
    return _get(url, {"Referer": "http://127.0.0.1/"}, pause, size, wait)


def _open(url: str, headers: dict):
    if not is_https(url):
        raise OSError(f"not a secure address: {url}")
    response = urlopen(Request(url, headers=HEADERS | headers), timeout=60)
    if not is_https(response.url):
        response.close()
        raise OSError(f"sent on to an address that isn't secure: {response.url}")
    return response


def _get(url: str, headers: dict, pause: float, size: int = -1, wait: Wait | None = None) -> bytes:
    """GET, then pause. Waits as told when a server says to slow down."""
    wait = wait or time.sleep
    limit = MAX_BYTES + 1 if size < 0 else size
    for attempt in range(1, MAX_TRIES + 1):
        try:
            with _open(url, headers) as response:
                pieces, length, began = [], 0, time.monotonic()
                # read1 hands over what has arrived, so a slow server can't hold up a request to stop.
                while length < limit and (piece := response.read1(min(PIECE, limit - length))):
                    pieces.append(piece)
                    length += len(piece)
                    if time.monotonic() - began > MAX_SECONDS:
                        raise OSError("the server is too slow")
                    wait(0)
                missing = response.length  # what the server promised but hasn't sent
            if length > MAX_BYTES:
                raise OSError("the reply is too large")
            if size < 0 and missing:
                raise OSError("the reply was cut short")
            wait(pause)
            return b"".join(pieces)
        except HTTPError as error:
            if error.code not in (429, 503) or attempt == MAX_TRIES:
                raise
            asked = error.headers.get("Retry-After") or ""
            delay = int(asked) + 1 if asked.isascii() and asked.isdigit() else 15 * attempt
            if delay > MAX_WAIT:
                raise
            print(f"  Server asked us to slow down; waiting {delay}s.")
            wait(delay)
    raise AssertionError("unreachable")
