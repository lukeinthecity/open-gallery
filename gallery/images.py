"""Copies of images kept on this computer, so that the gallery works offline.

Each file is named after a hash of the address it came from. Nothing is saved
unless save_missing() is called; the rest only uses what is there.
"""

import hashlib
import os
import re
from collections.abc import Iterator
from http.client import HTTPException
from pathlib import Path
from shutil import disk_usage

from .fetch import Wait, get_image, is_slow
from .paths import IMAGES
from .work import Work

# Only files with names like the app's own are ever deleted, whatever else is in the folder.
# An unfinished copy ends in ".new", after the number of the program writing it.
OURS = re.compile(r"[0-9a-f]{64}((\.\d+)?\.new)?")
KEEP_FREE = 500_000_000  # bytes of the disk that saving images must leave free


def image_type(start: bytes) -> str | None:
    """The type of an image from its first bytes, or None if it isn't one a browser shows."""
    if start.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if start.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if start.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if start.startswith(b"RIFF") and start[8:12] == b"WEBP":
        return "image/webp"
    return None


def file_name(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()


def address(url: str | None, folder: Path = IMAGES) -> str | None:
    """Where the app's page finds the saved copy (see pages.py), or None if there isn't one."""
    return f"saved/{file_name(url)}" if url and (folder / file_name(url)).is_file() else None


def wanted(works: list[Work], large: bool) -> list[str]:
    """Addresses to keep copies of. Those on slow servers come last, so most are ready soon."""
    urls = [work.image_url for work in works]
    if large:
        urls += [work.image_large_url for work in works if work.image_large_url]
    return sorted(dict.fromkeys(urls), key=is_slow)


def save_missing(
    works: list[Work], large: bool = False, folder: Path = IMAGES, wait: Wait | None = None,
) -> Iterator[tuple[str, str | None]]:
    """Save each image that isn't there yet, yielding its address and what went wrong, if anything.

    It can be stopped after any image and carries on from there next time. Being
    unable to write to the folder raises OSError, as every other image would fail too.
    A wait that raises stops it part-way through an image (see fetch.py).
    """
    folder.mkdir(parents=True, exist_ok=True)
    for url in wanted(works, large):
        if address(url, folder):
            continue
        try:
            image = get_image(url, wait=wait)
        except (OSError, HTTPException, ValueError) as error:  # ValueError: sent on to a malformed address
            yield url, str(error) or type(error).__name__
            continue
        if not image_type(image):
            yield url, "the server sent something that isn't an image"
            continue
        if disk_usage(folder).free - len(image) < KEEP_FREE:
            raise OSError("this computer's disk is nearly full")
        # Write beside it and swap, so an interruption can't leave half an image. Two
        # windows of the app saving at once each write their own file.
        new = folder / f"{file_name(url)}.{os.getpid()}.new"
        new.write_bytes(image)
        try:
            if wait:
                wait(0)  # told to stop while writing: nothing new may appear afterwards
        except BaseException:
            new.unlink(missing_ok=True)
            raise
        os.replace(new, folder / file_name(url))
        yield url, None


def _copies(folder: Path) -> list[Path]:
    """The app's own files in the folder, finished or not."""
    if not folder.is_dir():
        return []
    return [file for file in folder.iterdir() if OURS.fullmatch(file.name) and file.is_file()]


def remove_unused(works: list[Work], large: bool = False, folder: Path = IMAGES) -> int:
    """Delete copies the collection no longer needs, and leftovers. Returns how many."""
    keep = {file_name(url) for url in wanted(works, large)}
    removed = 0
    for file in _copies(folder):
        if file.name not in keep:
            try:
                file.unlink(missing_ok=True)
                removed += 1
            except OSError:  # still being written or read; the next pass removes it
                pass
    return removed


def remove_all(folder: Path = IMAGES) -> int:
    """Delete every copy. Returns how many."""
    return remove_unused([], folder=folder)


def space_used(folder: Path = IMAGES) -> int:
    """How many bytes the copies take up."""
    total = 0
    for file in _copies(folder):
        try:
            total += file.stat().st_size
        except OSError:  # removed or renamed since it was listed
            pass
    return total
