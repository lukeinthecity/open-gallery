"""Retake the pictures in docs/images from the app itself.

Usage: python make_pictures.py
Opens the app's window, puts it in each state the manual shows, and saves what
the window shows. It needs the internet, as the pictures show images from the
museums, and takes a minute or two. Leave the window alone while it works.

The captions in docs/MANUAL.md give some numbers from the pictures, such as how
many works a search found. This prints them at the end, to compare.
"""

import sys
import tempfile
import threading
import time
from pathlib import Path

import webview

from gallery import db
from gallery.keeper import Keeper
from main import create_window

PICTURES = Path(__file__).resolve().parent / "docs" / "images"
WINDOW = (1280, 800)  # the size the app opens at
# What the pictures show. The manual's captions name the same section, search and work.
SECTION, SEARCH, ENTRY = "1850 to 1899", "monet", "Twilight in the Wilderness"
SAVED_BEFORE_PICTURE = 20  # images, so that the picture of Settings shows some progress


class Failed(Exception):
    """The window didn't get into the state a picture needs."""


def wait_for(window: webview.Window, script: str, what: str, seconds: float = 120) -> None:
    deadline = time.monotonic() + seconds
    while not window.evaluate_js(script):
        if time.monotonic() > deadline:
            raise Failed(f"gave up waiting for {what}")
        time.sleep(0.3)


def settle(window: webview.Window) -> None:
    """Wait for moving to stop and for every image on the page to arrive."""
    time.sleep(1.5)
    wait_for(window, "[...document.images].every((image) => image.complete)", "the images to load", 240)
    time.sleep(1)


def save(window: webview.Window, path: Path) -> tuple[int, int]:
    """Save the page as the window shows it, and return the picture's size."""
    # WebView2 is part of the window, which pywebview has loaded by now.
    from Microsoft.Web.WebView2.Core import CoreWebView2CapturePreviewImageFormat as Format
    from System import Action, Func, Type
    from System.IO import FileMode, FileStream
    from System.Threading.Tasks import Task

    form, done = window.native, threading.Event()

    def capture():  # must run where the window does
        stream = FileStream(str(path), FileMode.Create)

        def finish(task):
            stream.Close()
            done.set()

        form.webview.CoreWebView2.CapturePreviewAsync(Format.Png, stream).ContinueWith(Action[Task](finish))

    form.Invoke(Func[Type](capture))
    if not done.wait(30):
        raise Failed(f"the window didn't give a picture for {path.name}")
    start = path.read_bytes()[:24]  # a PNG file gives its width and height here
    return int.from_bytes(start[16:20]), int.from_bytes(start[20:24])


class Camera:
    """Takes each picture at the same size, even if the window is resized meanwhile."""

    def __init__(self, window: webview.Window):
        self.window, self.size = window, None

    def take(self, name: str) -> None:
        for _ in range(4):
            size = save(self.window, PICTURES / f"{name}.png")
            self.size = self.size or size
            if size == self.size:
                print(f"  {name}.png")
                return
            # Someone resized the window. Put it back and try again.
            self.window.restore()
            self.window.resize(*WINDOW)
            time.sleep(2.5)
        raise Failed(f"the window kept changing size while taking {name}.png")


def take_pictures(window: webview.Window, notes: list[str]) -> None:
    ask, camera = window.evaluate_js, Camera(window)
    wait_for(window, "typeof wall === 'object' && wall.pictures.length > 0", "the wall")

    settle(window)
    camera.take("wall")

    ask(f"showSection({SECTION!r})")
    settle(window)
    camera.take("section")

    ask(f"showWholeWall(false); searchInput.value = {SEARCH!r}; searchInput.dispatchEvent(new Event('input'))")
    settle(window)
    notes.append(f"search.png: a search for {SEARCH}, showing {ask('count.textContent')}")
    camera.take("search")

    ask(f"searchInput.value = ''; update(); openEntry(gallery.works.find((work) => work.title === {ENTRY!r}))")
    settle(window)
    camera.take("entry")
    ask("entry.querySelector('.info').scrollTop = 1e6")
    time.sleep(1)
    camera.take("entry-rights")
    ask("entry.close()")

    for name in ("help", "about"):
        ask(f"document.getElementById('open-{name}').click()")
        time.sleep(1)
        camera.take(name)
        ask(f"document.getElementById('close-{name}').click()")
    facts = ask("document.getElementById('about-facts').textContent")
    notes.append(f"about.png: {facts}")

    # Settings while it is saving. The copies go to a folder that is thrown away (see main).
    ask("document.getElementById('open-settings').click()")
    wait_for(window, "!imageStatus.textContent.startsWith('Checking')", "Settings")
    ask("document.getElementById('keep-images').click()")
    wait_for(window, f"imageProgress.value >= {SAVED_BEFORE_PICTURE}", "some images to be saved")
    camera.take("settings")
    notes.append(f"settings.png: {ask('imageCount.textContent')}")
    ask("document.getElementById('delete-images').click()")
    wait_for(window, "imageStatus.textContent.startsWith('No images')", "the copies to be deleted", 30)


def run(window: webview.Window, notes: list[str], problems: list[str]) -> None:
    # If the window is closed by hand, this stops there and the problem stays as it is.
    problems.append("the window was closed before the pictures were finished")
    try:
        take_pictures(window, notes)
        problems.clear()
    except Exception as error:  # say what went wrong, and don't leave the window open
        problems[:] = [str(error) or type(error).__name__]
    finally:
        window.destroy()


def main() -> int:
    notes, problems = [], []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        keeper = Keeper(db.shown_works, Path(folder) / "images", Path(folder) / "settings.json")
        window = create_window(keeper)
        print(f"Taking the pictures in {PICTURES.relative_to(Path(__file__).resolve().parent)}:")
        webview.start(run, (window, notes, problems), gui="edgechromium")
    if problems:
        print(f"Stopped: {problems[0]}.")
        return 1
    print("Compare these with the captions in docs/MANUAL.md:")
    for note in notes:
        print(f"  {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
