"""Every museum, with the number of works to import by default."""

from . import asianart, chicago, cleveland, getty, met, nga, rijksmuseum, walters, wellcome

SOURCES = {
    "cleveland": (cleveland, 60),
    "chicago": (chicago, 20),
    "met": (met, 60),
    "wellcome": (wellcome, 20),
    "getty": (getty, 25),
    "rijksmuseum": (rijksmuseum, 75),
    "nga": (nga, 30),
    "asianart": (asianart, 30),
    "walters": (walters, 20),
}
