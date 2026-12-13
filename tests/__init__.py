"""Tests that need no network. Run with: python -m unittest"""

import io

from gallery.work import Work


class Reply(io.BytesIO):
    """A server's reply. `promised` is the size the server said it would send, if not the real one."""

    def __init__(self, body: bytes, url: str = "https://example.org/", promised: int | None = -1):
        super().__init__(body)
        self.url = url
        self.promised = len(body) if promised == -1 else promised

    @property
    def length(self) -> int | None:
        """What is still to come, as http.client counts it."""
        return None if self.promised is None else self.promised - self.tell()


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
