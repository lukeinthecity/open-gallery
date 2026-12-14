"""Fingerprint any new images and report which records are the same work.

Usage: python find_duplicates.py
import_works.py runs this too, so it is only needed on its own after an interruption.
"""

import sys
from http.client import HTTPException

from gallery import db
from gallery.duplicates import group
from gallery.fetch import get_image
from gallery.fingerprint import fingerprint


def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # a title may have letters this console can't show
    works = db.load_works()
    db.drop_unused_fingerprints()
    known = db.load_fingerprints()
    new = [work for work in works if work.image_url not in known]
    if new:
        print(f"Reading {len(new)} images to compare them. Only a short fingerprint of each is saved.")
    for work in new:
        try:
            value, width, height = fingerprint(get_image(work.image_url))
        except (OSError, HTTPException, ValueError) as error:
            print(f"  Can't compare the image of {work.title} ({work.museum}): {error}")
        else:
            known[work.image_url] = value
            db.save_fingerprint(work.image_url, value, width, height)

    groups = group(works, known)
    for shown, others in groups:
        for other, reason in others:
            print(f"Merged, {reason}: {other.title} ({other.museum}, {other.accession_number})"
                  f" into {shown.title} ({shown.museum}, {shown.accession_number})")
    print(f"{len(works)} records make {len(groups)} entries; {len(works) - len(groups)} merged.")


if __name__ == "__main__":
    main()
