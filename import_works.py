"""Fetch works from museums into the local database.

Usage: python import_works.py [--source met] [--limit 20]
"""

import argparse
import sys
from collections import Counter

import find_duplicates
from gallery import db, wiki
from gallery.sources import SOURCES
from gallery.work import Skip, Work


def fetch(module, limit: int) -> list[Work]:
    works, skipped = [], Counter()
    for record in module.records(limit):
        try:
            works.append(module.to_work(record))
        except Skip as reason:
            skipped[str(reason)] += 1
        if len(works) == limit:
            break
    print(f"  {len(works)} works" + "".join(f"; skipped {n}: {why}" for why, n in skipped.items()))
    return works


def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # a title may have letters this console can't show
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", choices=SOURCES, action="append", help="only this museum (repeatable)")
    parser.add_argument("--limit", type=int, help="most works to fetch per museum")
    args = parser.parse_args()

    works, failed = [], []
    for name in args.source or SOURCES:
        module, default_limit = SOURCES[name]
        print(module.MUSEUM)
        try:
            works += fetch(module, args.limit or default_limit)
        except (OSError, KeyError, ValueError) as error:
            # One museum being down or changing its format shouldn't stop the rest.
            print(f"  Failed: {error!r}")
            failed.append(module.MUSEUM)

    print("Wikidata, Wikipedia and Wikimedia Commons (slow on purpose, a few minutes)")
    evidence = {}
    try:
        evidence = wiki.enrich(works)
    except (OSError, KeyError, ValueError) as error:
        print(f"  Failed, so some gaps stay unfilled: {error!r}")
        failed.append("the wikis")

    # Every entry needs a blurb and an image anyone may share. The rest are not saved.
    complete = []
    for work in works:
        found = evidence.get((work.source, work.source_id))
        if found and found.disputed:
            problem = "Wikidata lists it as copyrighted"
        elif not work.image_url:
            problem = "no image we may show"
        elif not work.blurb:
            problem = "no description"
        else:
            complete.append(work)
            continue
        print(f"Left out, {problem}: {work.title} ({work.museum})")
    db.save_works(complete)
    print(f"Saved {len(complete)} works.")
    find_duplicates.main()
    print("Next, run verify_works.py to check them.")
    if failed:
        raise SystemExit(f"Not everything worked: {', '.join(failed)}.")


if __name__ == "__main__":
    main()
