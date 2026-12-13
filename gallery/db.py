"""Local store of text records and image links. Image files are not kept here (see images.py)."""

import json
import sqlite3
from contextlib import closing
from dataclasses import asdict, fields
from pathlib import Path

from .browse import describe
from .duplicates import group
from .paths import DATABASE as DB_PATH
from .work import Work

# New fields are added to an existing table by themselves. Raise this for any other
# change: everything here can be fetched again, so the table is simply replaced.
SCHEMA_VERSION = 4

COLUMNS = [f.name for f in fields(Work)]
JSON_COLUMNS = ("attribution", "provenance", "wiki_links")


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    with conn:
        if conn.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
            conn.execute("DROP TABLE IF EXISTS works")
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        # One row per museum object: importing it again updates its row.
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS works ({', '.join(COLUMNS)}, PRIMARY KEY (source, source_id))"
        )
        existing = {row["name"] for row in conn.execute("PRAGMA table_info(works)")}
        for column in COLUMNS:
            if column not in existing:
                conn.execute(f"ALTER TABLE works ADD COLUMN {column}")
        # The latest check of each work, as JSON (see verify.py).
        conn.execute(
            "CREATE TABLE IF NOT EXISTS checks"
            " (source, source_id, checked_at, result, PRIMARY KEY (source, source_id))"
        )
        # Short fingerprints of images, for finding duplicates (see fingerprint.py), and
        # their sizes, which the wall needs before the images have loaded.
        conn.execute("CREATE TABLE IF NOT EXISTS images (image_url PRIMARY KEY, fingerprint, width, height)")
    return conn


def _save(conn: sqlite3.Connection, work: Work) -> None:
    row = asdict(work)
    for column in JSON_COLUMNS:
        row[column] = json.dumps(row[column], ensure_ascii=False)
    values = ", ".join(f":{name}" for name in COLUMNS)
    conn.execute(f"INSERT OR REPLACE INTO works ({', '.join(COLUMNS)}) VALUES ({values})", row)


def save_works(works: list[Work], path: Path = DB_PATH) -> None:
    with closing(connect(path)) as conn, conn:
        for work in works:
            _save(conn, work)


def save_check(work: Work, result: dict, path: Path = DB_PATH) -> None:
    """Save a checked work together with its result."""
    with closing(connect(path)) as conn, conn:
        _save(conn, work)
        conn.execute(
            "INSERT OR REPLACE INTO checks VALUES (?, ?, ?, ?)",
            (work.source, work.source_id, result["checked_at"], json.dumps(result, ensure_ascii=False)),
        )


def remove_work(work: Work, path: Path = DB_PATH) -> None:
    with closing(connect(path)) as conn, conn:
        for table in ("works", "checks"):
            conn.execute(f"DELETE FROM {table} WHERE source = ? AND source_id = ?", (work.source, work.source_id))


def load_fingerprints(path: Path = DB_PATH) -> dict[str, str]:
    with closing(connect(path)) as conn:
        return dict(conn.execute("SELECT image_url, fingerprint FROM images").fetchall())


def save_fingerprint(image_url: str, value: str, width: int, height: int, path: Path = DB_PATH) -> None:
    with closing(connect(path)) as conn, conn:
        conn.execute("INSERT OR REPLACE INTO images VALUES (?, ?, ?, ?)", (image_url, value, width, height))


def drop_unused_fingerprints(path: Path = DB_PATH) -> None:
    with closing(connect(path)) as conn, conn:
        conn.execute("DELETE FROM images WHERE image_url NOT IN (SELECT image_url FROM works)")


def load_works(path: Path = DB_PATH) -> list[Work]:
    with closing(connect(path)) as conn:
        rows = conn.execute("SELECT * FROM works ORDER BY title, source, source_id").fetchall()
    works = []
    for row in rows:
        values = dict(row)
        for column in JSON_COLUMNS:
            values[column] = json.loads(values[column])
        works.append(Work(**values))
    return works


def shown_works(path: Path = DB_PATH) -> list[Work]:
    """The record each entry is shown from. Only these have their images on the page."""
    return [work for work, _ in group(load_works(path), load_fingerprints(path))]


def list_works(path: Path = DB_PATH) -> list[dict]:
    """Every entry as the page needs it: duplicates merged, grouped, linked and with its latest check."""
    with closing(connect(path)) as conn:
        checks = {(row["source"], row["source_id"]): row for row in conn.execute("SELECT * FROM checks")}
        sizes = {row["image_url"]: row for row in conn.execute("SELECT * FROM images")}
    entries = group(load_works(path), load_fingerprints(path))
    result = []
    for (work, others), facts in zip(entries, describe([work for work, _ in entries])):
        if work.image_url in sizes:
            size = sizes[work.image_url]
            work.image_width, work.image_height = size["width"], size["height"]
        check = checks.get((work.source, work.source_id))
        # A check made before the latest import says nothing about the new data.
        current = check is not None and check["checked_at"] >= work.fetched_at
        result.append(asdict(work) | facts | {
            "check": json.loads(check["result"]) if current else None,
            "also": [asdict(other) | {"reason": reason} for other, reason in others],
        })
    return result
