"""The manual's list of sources must agree with the collection, and its pictures must exist."""

import re
import unittest
from collections import Counter

from gallery import __version__, db, paths
from gallery.work import OPEN_RIGHTS

DOCS = paths.PROGRAM_DIR / "docs"
# The licences a description may have. Images have their own rule: see OPEN_RIGHTS.
TEXT_LICENCES = ("CC0", "CC BY 4.0", "CC BY-SA 4.0")


def without_links(text: str) -> str:
    return re.sub(r"\[([^]]*)]\([^)]*\)", r"\1", text)


def table(manual: str, heading: str) -> list[list[str]]:
    """The rows of the first table under a heading, without its header."""
    part = manual.split(f"\n### {heading}\n")[1].split("\n#")[0]
    rows = [line.strip("|").split("|") for line in without_links(part).splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in row] for row in rows[2:]]


def counts(rows: list[list[str]]) -> dict[tuple, int]:
    """The second column is the number of works."""
    return {(row[0], *row[2:]): int(row[1]) for row in rows}


def origin(source: str | None) -> str:
    if not source:
        return "None given"
    wikis = ("Wikidata", "Wikipedia", "Wikimedia Commons")
    return next((wiki for wiki in wikis if wiki in source), "The museum")


class Sources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.works = db.load_works(paths.SHIPPED_DATABASE)
        cls.manual = (DOCS / "MANUAL.md").read_text(encoding="utf-8")

    def test_museums(self):
        listed = {row[0]: int(row[1]) for row in table(self.manual, "Museums")}
        self.assertEqual(listed, Counter(work.museum for work in self.works))
        self.assertIn(f"The collection has {len(self.works)} works.", self.manual)

    def test_images(self):
        # An image from Commons is listed under Commons' own mark: "Wikimedia Commons, CC0".
        found = Counter(
            (w.museum, origin(w.image_source or w.museum), w.image_source.split(", ")[1] if w.image_source else w.rights)
            for w in self.works
        )
        self.assertEqual(counts(table(self.manual, "Images")), found)

    def test_descriptions(self):
        found = Counter((w.museum, origin(w.blurb_source), w.blurb_license or "Not stated") for w in self.works)
        self.assertEqual(counts(table(self.manual, "Descriptions")), found)

    def test_ownership_history(self):
        found = Counter((w.museum, origin(w.provenance_source)) for w in self.works)
        self.assertEqual(counts(table(self.manual, "Ownership history")), found)

    def test_everything_in_the_collection_is_open_to_use(self):
        """The rule for what gets in, applied to the collection that ships with the app."""
        for work in self.works:
            with self.subTest(work=f"{work.title} ({work.museum})"):
                self.assertIn(work.rights, OPEN_RIGHTS)
                if work.image_source:  # an image borrowed from Wikimedia Commons goes by its mark there
                    self.assertIn(work.image_source.split(", ")[1], OPEN_RIGHTS)
                self.assertTrue(work.blurb and work.blurb_source)
                if work.blurb_license is None:
                    # Only Wellcome's records state no licence for their text; the manual says what its website does.
                    self.assertEqual(work.museum, "Wellcome Collection")
                else:
                    self.assertIn(work.blurb_license, TEXT_LICENCES)
                    self.assertTrue(work.blurb_license_url)

    def test_wikis(self):
        used = {origin(s) for w in self.works for s in (w.image_source, w.blurb_source, w.provenance_source)}
        listed = {row[0] for row in table(self.manual, "Wikis")}
        self.assertEqual(used - {"None given", "The museum"}, listed)


class Version(unittest.TestCase):
    def test_the_manual_has_the_version_of_the_app(self):
        manual = (DOCS / "MANUAL.md").read_text(encoding="utf-8")
        version, date = re.search(r"^Version (\S+), updated ([^.]+)\.", manual, re.MULTILINE).groups()
        self.assertEqual(version, __version__)
        latest = manual.split("\n## Changes to this manual\n")[1].strip().splitlines()[2]
        self.assertTrue(latest.startswith(f"| {version} | {date} |"), latest)


class Pictures(unittest.TestCase):
    def test_pictures_exist(self):
        for page in (DOCS / "MANUAL.md", paths.PROGRAM_DIR / "README.md"):
            for name in re.findall(r"!\[[^]]*]\(([^)]*)\)", page.read_text(encoding="utf-8")):
                with self.subTest(page=page.name, picture=name):
                    self.assertTrue((page.parent / name).is_file())


if __name__ == "__main__":
    unittest.main()
