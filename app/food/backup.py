"""Backups: one zip with a consistent copy of the database and every uploaded photo.

  On the droplet (nightly, by deploy/backup.sh):  python -m app.food.backup > food-backup.zip
  From the owner dashboard: GET /admin/food/backup  (same zip, to keep a copy off the server)
"""

import io
import os
import sqlite3
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path


def db_copy(conn: sqlite3.Connection) -> bytes:
    """A consistent snapshot through SQLite's online backup API (safe while the app is writing)."""
    fd, tmp = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        dest = sqlite3.connect(tmp)
        try:
            conn.backup(dest)
        finally:
            dest.close()
        return Path(tmp).read_bytes()
    finally:
        os.unlink(tmp)


def archive(conn: sqlite3.Connection, photos: Path) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("food.db", db_copy(conn))
        if photos.is_dir():
            for f in sorted(photos.rglob("*")):
                if f.is_file():
                    z.write(f, "photos/" + f.relative_to(photos).as_posix(), compress_type=zipfile.ZIP_STORED)
        z.writestr("README.txt", "Kruaaroi food backup " + datetime.now(timezone.utc).isoformat(timespec="seconds") +
                   "\nRestore: stop the app, put food.db at DB_PATH and photos/ beside it, start the app.\n")
    return out.getvalue()


def main() -> None:
    from ..config import load_settings
    path = Path(load_settings().db_path).resolve()
    if not path.exists():
        sys.exit(f"no database at {path}")
    conn = sqlite3.connect(path)
    try:
        sys.stdout.buffer.write(archive(conn, path.parent / "photos"))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
