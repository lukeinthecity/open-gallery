"""Keeps copies of the images up to date in the background, as chosen in Settings.

The choices are whether to keep copies at all, and whether to keep the large
images too. Switching off stops the saving but leaves the copies in place.
"""

import threading
from collections.abc import Callable
from pathlib import Path

from . import images, settings
from .paths import IMAGES, SETTINGS
from .work import Work

PATIENCE = 3  # seconds to give a download that is under way to notice it should stop


class _Stopped(Exception):
    """Raised inside a download to abandon it."""


class _Pass(threading.Thread):
    """One pass over the collection: remove what is no longer needed, then save what is missing."""

    def __init__(self, works: Callable[[], list[Work]], keep: bool, large: bool, folder: Path):
        super().__init__(daemon=True)  # closing the app ends it; the next pass clears up
        self.works, self.keep, self.large, self.folder = works, keep, large, folder
        self.stopping = threading.Event()
        self.problem = None  # why it gave up, if it did

    def wait(self, seconds: float) -> None:
        if self.stopping.wait(seconds):
            raise _Stopped

    def run(self) -> None:
        try:
            works = self.works()
            if not works:
                return  # an unreadable collection is no reason to throw the copies away
            images.remove_unused(works, self.large, self.folder)
            if self.keep:
                for _ in images.save_missing(works, self.large, self.folder, self.wait):
                    if self.stopping.is_set():
                        return
        except _Stopped:
            pass
        except Exception as error:  # nothing else is watching this thread
            self.problem = getattr(error, "strerror", None) or str(error) or type(error).__name__


class Keeper:
    def __init__(self, works: Callable[[], list[Work]], folder: Path = IMAGES, choices: Path = SETTINGS):
        """`works` loads the works whose images are shown. It is called when first needed."""
        self._load, self._loaded = works, None
        self._folder, self._path = folder, choices
        self._choices = settings.load(choices)
        self._changing = threading.Lock()  # one change at a time
        self._pass = None

    def _works(self) -> list[Work]:
        if self._loaded is None:
            self._loaded = self._load()
        return self._loaded

    def start(self) -> None:
        """Call when the app opens: the collection may have changed since last time."""
        with self._changing:
            self._begin()

    def choose(self, keep: bool, large: bool) -> dict:
        with self._changing:
            self._end()  # first, so that switching off stops the saving whatever happens next
            self._choices = {"keep_images": keep, "large_images": large}
            try:
                settings.save(self._choices, self._path)
            finally:
                self._begin()
            return self._status()

    def delete(self) -> dict:
        """Stop keeping copies and delete those there are."""
        with self._changing:
            self._end()
            self._choices = self._choices | {"keep_images": False}
            try:
                images.remove_all(self._folder)
            finally:
                settings.save(self._choices, self._path)
            return self._status()

    def _begin(self) -> None:
        self._end()
        self._pass = _Pass(self._works, self._choices["keep_images"], self._choices["large_images"], self._folder)
        self._pass.start()

    def _end(self) -> None:
        """Stop the pass under way. A download checks between pieces, so this is quick.

        One that is stuck waiting for a server is left behind: it stops as soon as
        the server answers, before anything is written.
        """
        if self._pass:
            self._pass.stopping.set()
            self._pass.join(PATIENCE)

    def status(self) -> dict:
        """The choices, and how far the saving has got."""
        with self._changing:  # never half-way through a change
            return self._status()

    def _status(self) -> dict:
        current, choices = self._pass, self._choices
        urls = images.wanted(self._works(), choices["large_images"])
        saved = sum(bool(images.address(url, self._folder)) for url in urls)
        if not choices["keep_images"]:
            state = "off"
        elif current and current.is_alive():
            state = "saving"
        elif current and current.problem:
            state = "stopped"
        else:
            state = "complete" if saved == len(urls) else "incomplete"
        return {
            "keep": choices["keep_images"],
            "large": choices["large_images"],
            "state": state,
            "problem": current.problem if current else None,
            "saved": saved,
            "wanted": len(urls),
            "bytes": images.space_used(self._folder),
        }

    def saved(self) -> dict[str, str]:
        """Where the page finds each saved copy, by the address the image came from."""
        found = {url: images.address(url, self._folder) for url in images.wanted(self._works(), large=True)}
        return {url: copy for url, copy in found.items() if copy}
