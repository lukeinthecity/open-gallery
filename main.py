"""Open Gallery: desktop entry point."""

import sys
import time

import webview

from gallery import __version__, db, images, pages, paths

WEB_DIR = paths.PROGRAM_DIR / "web"


class Api:
    """Functions the page can call as window.pywebview.api.<name>()."""

    def list_works(self) -> list[dict]:
        works = db.list_works()
        for work in works:
            for name in ("image_url", "image_large_url"):
                work[f"saved_{name}"] = images.address(work[name])
        return works

    def version(self) -> str:
        return __version__


def create_window() -> webview.Window:
    return webview.create_window(
        "Open Gallery",
        url=pages.create_app(WEB_DIR),
        js_api=Api(),
        width=1280,
        height=800,
        min_size=(800, 560),
        background_color="#123039",
    )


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
    window = create_window()
    # Naming Edge WebView2 avoids a silent fallback to the obsolete Internet
    # Explorer engine. It ships with Windows 11, and the installer checks for it.
    if "--check" in sys.argv:
        result: list[bool] = []
        webview.start(self_check, (window, result), gui="edgechromium")
        return 0 if result else 1
    webview.start(gui="edgechromium")
    return 0


if __name__ == "__main__":
    sys.exit(main())
