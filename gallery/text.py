"""Turn the HTML fragments found in museum records into plain text."""

import html
import re
from html.parser import HTMLParser

BREAKING_TAGS = {"p", "div", "br", "li"}


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in BREAKING_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in BREAKING_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def plain_text(value: str | None) -> str | None:
    if not value:
        return None
    parser = _TextExtractor()
    parser.feed(value)
    parser.close()
    # Some records are escaped twice ("&amp;amp;"), so unescape once more.
    text = html.unescape("".join(parser.parts))
    lines = (re.sub(r"\s+", " ", line).strip() for line in text.split("\n"))
    return "\n".join(line for line in lines if line) or None
