"""Open Gallery: desktop entry point."""

import sys
import time

import webview

from gallery import __version__, db, pages, paths, updates
from gallery.keeper import Keeper

WEB_DIR = paths.PROGRAM_DIR / "web"


def make_api(keeper: Keeper) -> object:
    """The functions the page can call as window.pywebview.api.<name>().

    pywebview lets the page follow any chain of names from this object, "_" ones
    included, and call what it finds. So the object holds nothing: the keeper is
    known only inside the functions. None of them takes an address or a file name,
    so the page can't make the app fetch, save or delete anything but the
    collection's own images.
    """

    class Api:
        def list_works(self) -> list[dict]:
            return db.list_works()

        def version(self) -> str:
            return __version__

        def saved_images(self) -> dict[str, str]:
            return keeper.saved()

        def image_settings(self) -> dict:
            return keeper.status()

        def keep_images(self, keep: bool, large: bool) -> dict:
            if not (isinstance(keep, bool) and isinstance(large, bool)):
                raise ValueError("each choice must be true or false")
            return keeper.choose(keep, large)

        def delete_images(self) -> dict:
            return keeper.delete()

        def check_for_update(self) -> dict:
            return updates.check()

    return Api()


def create_window(keeper: Keeper) -> webview.Window:
    window = webview.create_window(
        "Open Gallery",
        url=pages.create_app(WEB_DIR),
        js_api=make_api(keeper),
        width=1280,
        height=800,
        min_size=(800, 560),
        background_color="#123039",
    )
    window.events.loaded += stay_on_the_gallery
    return window


def stay_on_the_gallery(window: webview.Window) -> None:
    """Refuse to show any page but the app's own, which alone may call the functions above.

    Links open in the web browser. This stops a file or link dropped on the window.
    """
    window.events.loaded -= stay_on_the_gallery  # once is enough
    home = window.get_current_url()

    def check(sender, args) -> None:
        if not str(args.Uri).startswith(home):
            args.Cancel = True

    window.native.webview.NavigationStarting += check


def self_check(window: webview.Window, result: list[bool]) -> None:
    """Wait for every work to be on the wall, then close. Needs no internet."""
    try:
        expected = len(db.list_works())
        deadline = time.monotonic() + 60
        while expected and not result and time.monotonic() < deadline:
            if window.evaluate_js("typeof wall === 'object' && wall.pictures?.length") == expected:
                result.append(True)
            time.sleep(0.5)
    finally:
        window.destroy()


def main() -> int:
    if paths.INSTALLED:
        paths.install_collection()
    keeper = Keeper(db.shown_works)
    window = create_window(keeper)
    # Naming Edge WebView2 avoids a silent fallback to the obsolete Internet
    # Explorer engine. It ships with Windows 11, and the installer checks for it.
    if "--check" in sys.argv:
        result: list[bool] = []
        webview.start(self_check, (window, result), gui="edgechromium")
        return 0 if result else 1
    keeper.start()
    webview.start(gui="edgechromium")
    return 0


if __name__ == "__main__":
    sys.exit(main())
