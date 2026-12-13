"""Every museum, with the number of works to import by default."""

from . import chicago, cleveland, getty, met, nga, rijksmuseum, wellcome

SOURCES = {
    "cleveland": (cleveland, 60),
    "chicago": (chicago, 20),
    "met": (met, 30),
    "wellcome": (wellcome, 20),
    "getty": (getty, 25),
    "rijksmuseum": (rijksmuseum, 45),
    "nga": (nga, 30),
}
