"""Every museum, with the number of works to import by default."""

from . import chicago, cleveland, getty, met, wellcome

SOURCES = {
    "cleveland": (cleveland, 60),
    "chicago": (chicago, 20),
    "met": (met, 30),
    "wellcome": (wellcome, 20),
    "getty": (getty, 25),
}
