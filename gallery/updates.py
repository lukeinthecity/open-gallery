"""Ask GitHub whether a newer version of the app has been released.

This only asks and compares. Nothing is downloaded or installed: the installer
isn't signed, so the app couldn't tell a real one from a fake.
"""

import re
from http.client import HTTPException
from urllib.error import HTTPError

from . import __version__
from .fetch import get_json

PROJECT = "lukeinthecity/open-gallery"
LATEST = f"https://api.github.com/repos/{PROJECT}/releases/latest"
# Where the user is sent for a newer version. It is never an address taken from GitHub's answer.
RELEASES = f"https://github.com/{PROJECT}/releases"
VERSION = re.compile(r"v?(\d{1,4})\.(\d{1,4})\.(\d{1,4})")

BUSY = "GitHub is busy"
UNREACHABLE = "GitHub couldn't be reached"
NONSENSE = "GitHub's answer made no sense"


class _Busy(OSError):
    """GitHub asked the app to wait and try again."""


def numbers(version: object) -> tuple[int, ...] | None:
    """A version such as "0.3.0" or "v0.3.0" as numbers to compare, or None if it isn't one."""
    match = VERSION.fullmatch(version) if isinstance(version, str) else None
    return tuple(int(part) for part in match.groups()) if match else None


def _no_waiting(seconds: float) -> None:
    # Someone is watching the button, so being told to wait counts as a failure.
    if seconds > 1:
        raise _Busy


def check(current: str = __version__) -> dict:
    """Compare this version with the newest release. `problem` says what went wrong, if anything.

    All that is kept of GitHub's answer is a version number, and only if it looks like one.
    """
    result = {"current": current, "newest": None, "newer": False, "problem": None, "page": RELEASES}
    try:
        found = numbers(get_json(LATEST, wait=_no_waiting)["tag_name"])
    except _Busy:
        return result | {"problem": BUSY}
    except HTTPError as error:
        return result | {"problem": BUSY if error.code in (403, 429, 503) else f"GitHub answered with error {error.code}"}
    except (OSError, HTTPException):
        return result | {"problem": UNREACHABLE}
    except (ValueError, KeyError, TypeError):
        return result | {"problem": NONSENSE}
    if not found:
        return result | {"problem": NONSENSE}
    return result | {"newest": ".".join(map(str, found)), "newer": found > (numbers(current) or ())}
