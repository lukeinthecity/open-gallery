"""Check every saved work against its live museum record, its image and the wikis.

Usage: python verify_works.py [--source met]
"""

import argparse
import sys

from gallery import db
from gallery.sources import SOURCES
from gallery.verify import verify


def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # a title may have letters this console can't show
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", choices=SOURCES, action="append", help="only this museum (repeatable)")
    args = parser.parse_args()

    works = [work for work in db.load_works() if not args.source or work.source in args.source]
    print(f"Checking {len(works)} works. This takes several minutes, to respect the servers' limits.")
    checked = changed = flagged = problems = removed = 0
    for outcome in verify(works):
        work, result = outcome.work, outcome.result
        name = f"{work.title} ({work.museum})"
        if result is None:
            db.remove_work(work)
            removed += 1
            print(f"Removed: {name}: {outcome.removed_because}")
            continue

        db.save_check(work, result)
        if result["error"]:
            problems += 1
            print(f"Not checked: {name}: {result['error']}")
            continue
        checked += 1
        updates = [section for section, field in result["fields"].items() if field["status"] == "changed"]
        if updates:
            changed += 1
            print(f"Updated: {name}: {', '.join(updates)}")
        if result["image"]:
            problems += 1
            print(f"Image problem: {name}: {result['image']}")
        disagreements = [note["text"] for note in result["rights"] if note["agrees"] is False]
        if disagreements:
            flagged += 1
            print(f"Rights differ: {name}: {' '.join(disagreements)}")

    print(f"{checked} checked, {changed} updated, {flagged} with rights that differ,"
          f" {problems} problems, {removed} removed.")


if __name__ == "__main__":
    main()
