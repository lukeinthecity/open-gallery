"""Tests that need no network. Run with: python -m unittest"""

from gallery.work import Work


def make_work(number=1, **fields) -> Work:
    values = {
        "source": "met",
        "source_id": str(number),
        "museum": "A Museum",
        "accession_number": str(number),
        "title": f"Title{number}",
        "image_url": f"https://example.org/{number}.jpg",
        "page_url": "https://example.org/page",
        "record_url": "https://example.org/record",
        "rights": "CC0",
    }
    return Work(**(values | fields))
