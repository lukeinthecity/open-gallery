"""The user's choices, kept in a small file beside the collection."""

import json
import os
from pathlib import Path

from .paths import SETTINGS

# Nothing is saved to the computer unless the user asks for it.
DEFAULTS = {"keep_images": False, "large_images": False}


def load(path: Path = SETTINGS) -> dict[str, bool]:
    """The saved choices. One that is missing, damaged or not a yes or no gets its default."""
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = None
    if not isinstance(saved, dict):
        saved = {}
    return {
        name: saved[name] if isinstance(saved.get(name), bool) else default
        for name, default in DEFAULTS.items()
    }


def save(choices: dict[str, bool], path: Path = SETTINGS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write beside it and swap, so an interruption can't leave half a file.
    new = path.with_suffix(".new")
    new.write_text(json.dumps(choices), encoding="utf-8")
    os.replace(new, path)
