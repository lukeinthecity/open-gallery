"""Where the collection is kept.

Run from source, it is data/gallery.db in the project. An installed program can't
count on writing to its own folder, so there it is copied to the user's folder.
"""

import hashlib
import os
import shutil
import sys
from pathlib import Path

PROGRAM_DIR = Path(__file__).resolve().parent.parent
INSTALLED = getattr(sys, "frozen", False)  # set by PyInstaller
SHIPPED_DATABASE = PROGRAM_DIR / "data" / "gallery.db"
USER_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Open Gallery"
DATABASE = USER_DIR / "gallery.db" if INSTALLED else SHIPPED_DATABASE
IMAGES = DATABASE.parent / "images"  # copies of images, if the user keeps any
SETTINGS = DATABASE.parent / "settings.json"  # the user's choices


def install_collection(shipped: Path = SHIPPED_DATABASE, database: Path = DATABASE) -> bool:
    """Copy the shipped collection, unless this one is already in place. True if copied."""
    marker = database.with_name("shipped-collection.txt")
    identity = hashlib.sha256(shipped.read_bytes()).hexdigest()
    if database.exists() and marker.exists() and marker.read_text() == identity:
        return False
    database.parent.mkdir(parents=True, exist_ok=True)
    # Copy beside the old file and swap, so an interruption can't leave half a database.
    new = database.with_suffix(".new")
    shutil.copyfile(shipped, new)
    try:
        os.replace(new, database)
    except PermissionError:
        # Another window has the old collection open. It will do for now.
        new.unlink()
        if database.exists():
            return False
        raise
    marker.write_text(identity)
    return True
