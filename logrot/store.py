"""sqlite bookkeeping for rotated files."""

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS rotations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    archive TEXT NOT NULL,
    bytes_in INTEGER NOT NULL,
    rotated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_rotations_source ON rotations(source);
"""


class RotationStore:
    """Small wrapper around the sqlite file that lists archives."""

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self):
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    def record(self, source, archive, bytes_in, rotated_at):
        cur = self._conn.execute(
            "INSERT INTO rotations (source, archive, bytes_in, rotated_at)"
            " VALUES (?, ?, ?, ?)",
            (str(source), str(archive), int(bytes_in), str(rotated_at)),
        )
        self._conn.commit()
        return cur.lastrowid

    def archives_for(self, source):
        rows = self._conn.execute(
            "SELECT archive FROM rotations WHERE source = ?"
            " ORDER BY rotated_at DESC, id DESC",
            (str(source),),
        ).fetchall()
        return [row[0] for row in rows]

    def total_bytes(self, source):
        row = self._conn.execute(
            "SELECT COALESCE(SUM(bytes_in), 0) FROM rotations WHERE source = ?",
            (str(source),),
        ).fetchone()
        return int(row[0])

    def prune(self, source, keep):
        """Delete the oldest archives beyond keep and return their paths."""
        rows = self._conn.execute(
            "SELECT id, archive FROM rotations WHERE source = ?"
            " ORDER BY rotated_at DESC, id DESC",
            (str(source),),
        ).fetchall()
        doomed = rows[keep:]
        for row_id, archive in doomed:
            self._conn.execute("DELETE FROM rotations WHERE id = ?", (row_id,))
            Path(archive).unlink(missing_ok=True)
        self._conn.commit()
        return [archive for _, archive in doomed]
