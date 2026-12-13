"""Every museum, with the number of works to import by default."""

from . import chicago, cleveland, met, wellcome

SOURCES = {
    "cleveland": (cleveland, 60),
    "chicago": (chicago, 20),
    "met": (met, 30),
    "wellcome": (wellcome, 20),
}
