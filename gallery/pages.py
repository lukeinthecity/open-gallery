"""Serves the app's page and the saved images to the app's own window.

pywebview runs this on 127.0.0.1, which other computers can't reach.
"""

from pathlib import Path

import bottle

from .images import image_type
from .paths import IMAGES


def _guarded(response: bottle.HTTPResponse) -> bottle.HTTPResponse:
    """Tell browsers not to guess the type of a file, nor to let other sites' pages use it."""
    response.set_header("X-Content-Type-Options", "nosniff")
    response.set_header("Cross-Origin-Resource-Policy", "same-origin")
    return response


def create_app(web: Path, images: Path = IMAGES) -> bottle.Bottle:
    app = bottle.Bottle()

    @app.hook("before_request")
    def only_this_computer():
        # A website can point its own name at 127.0.0.1 to read what is served here.
        if bottle.request.get_header("Host", "").split(":")[0] != "127.0.0.1":
            bottle.abort(403)

    @app.get("/saved/<name:re:[0-9a-f]{64}>")
    def saved(name: str):
        try:
            with open(images / name, "rb") as file:
                kind = image_type(file.read(16))
        except OSError:
            kind = None
        if not kind:
            return bottle.HTTPError(404)
        return _guarded(bottle.static_file(name, root=images, mimetype=kind))

    @app.get("/")
    @app.get("/<file:path>")
    def page(file: str = "index.html"):
        response = _guarded(bottle.static_file(file, root=web))
        response.set_header("Cache-Control", "no-store")  # a new version must not show old pages
        return response

    return app
