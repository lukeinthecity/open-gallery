"""Small HTTP helper shared by the importers and the checker."""

import json
import time
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from . import __version__

HEADERS = {"User-Agent": f"OpenGallery/{__version__} (desktop art gallery)"}
# Wikimedia limits clients that give no contact details to about 10 requests a minute.
WIKI_PAUSE = 6.5
MAX_TRIES = 4
MAX_WAIT = 120
IMAGE_SIGNATURES = (b"\xff\xd8\xff", b"\x89PNG", b"GIF8", b"RIFF")


def get_json(url: str, params: dict | None = None, pause: float = 0.2) -> dict:
    if params:
        url = f"{url}?{urlencode(params)}"
    return json.loads(_get(url, {"Accept": "application/json"}, pause))


def image_problem(url: str) -> str | None:
    """Request an image as the app's page does. Return what went wrong, if anything."""
    try:
        start = get_image(url, size=16)
    except HTTPError as error:
        return f"the server answered {error.code}"
    except (OSError, HTTPException) as error:
        return f"the server could not be reached ({error})"
    return None if start.startswith(IMAGE_SIGNATURES) else "the server sent something that isn't an image"


def get_image(url: str, size: int = -1) -> bytes:
    host = urlsplit(url).hostname or ""
    pause = WIKI_PAUSE if host.endswith("wikimedia.org") else 0.2
    # The app's page is served from this address, and some servers refuse on that basis.
    return _get(url, {"Referer": "http://127.0.0.1/"}, pause, size)


def _get(url: str, headers: dict, pause: float, size: int = -1) -> bytes:
    """GET, then pause. Waits as told when a server says to slow down."""
    for attempt in range(1, MAX_TRIES + 1):
        try:
            with urlopen(Request(url, headers=HEADERS | headers), timeout=60) as response:
                body = response.read(size)
            time.sleep(pause)
            return body
        except HTTPError as error:
            if error.code not in (429, 503) or attempt == MAX_TRIES:
                raise
            asked = error.headers.get("Retry-After") or ""
            wait = int(asked) + 1 if asked.isdigit() else 15 * attempt
            if wait > MAX_WAIT:
                raise
            print(f"  Server asked us to slow down; waiting {wait}s.")
            time.sleep(wait)
    raise AssertionError("unreachable")


def is_https(url: str | None) -> bool:
    return bool(url) and url.startswith("https://")
