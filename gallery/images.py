"""Copies of images kept on this computer, so that the gallery works offline.

Each file is named after a hash of the address it came from. Nothing is saved
unless save_missing() is called; the rest only uses what is there.
"""

import hashlib
import os
from collections.abc import Iterator
from http.client import HTTPException
from pathlib import Path

from .fetch import get_image, is_slow
from .paths import IMAGES
from .work import Work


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


def save_missing(works: list[Work], large: bool = False, folder: Path = IMAGES) -> Iterator[tuple[str, str | None]]:
    """Save each image that isn't there yet, yielding its address and what went wrong, if anything.

    It can be stopped after any image and carries on from there next time. Being
    unable to write to the folder raises OSError, as every other image would fail too.
    """
    folder.mkdir(parents=True, exist_ok=True)
    for url in wanted(works, large):
        if address(url, folder):
            continue
        try:
            image = get_image(url)
        except (OSError, HTTPException) as error:
            yield url, str(error) or type(error).__name__
            continue
        if not image_type(image):
            yield url, "the server sent something that isn't an image"
            continue
        # Write beside it and swap, so an interruption can't leave half an image.
        new = folder / f"{file_name(url)}.new"
        new.write_bytes(image)
        os.replace(new, folder / file_name(url))
        yield url, None


def remove_unused(works: list[Work], large: bool = False, folder: Path = IMAGES) -> int:
    """Delete copies the collection no longer needs, and leftovers. Returns how many."""
    if not folder.is_dir():
        return 0
    keep = {file_name(url) for url in wanted(works, large)}
    unused = [file for file in folder.iterdir() if file.is_file() and file.name not in keep]
    for file in unused:
        file.unlink()
    return len(unused)
