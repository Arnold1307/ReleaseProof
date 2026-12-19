"""The one database: releases and their components in a single SQLite file."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from releaseproof.sbom import Component

_SCHEMA = """
CREATE TABLE IF NOT EXISTS releases(
  seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL, revision INTEGER NOT NULL,
  hash TEXT NOT NULL, has_sbom INTEGER NOT NULL, evidence TEXT NOT NULL, UNIQUE(id, revision));
CREATE TABLE IF NOT EXISTS components(
  seq INTEGER NOT NULL REFERENCES releases(seq), purl TEXT, name TEXT, version TEXT);
"""


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._open()) as db:
            db.executescript(_SCHEMA)

    def _open(self):
        return sqlite3.connect(self.path)

    def next_revision(self, release_id: str) -> int:
        with closing(self._open()) as db:
            return db.execute("SELECT coalesce(max(revision), 0) + 1 FROM releases WHERE id = ?",
                              (release_id,)).fetchone()[0]

    def last_hash(self) -> str | None:
        with closing(self._open()) as db:
            row = db.execute("SELECT hash FROM releases ORDER BY seq DESC LIMIT 1").fetchone()
            return row[0] if row else None

    def save(self, evidence: dict, components: list[Component] | None) -> None:
        with closing(self._open()) as db, db:
            cursor = db.execute(
                "INSERT INTO releases(id, revision, hash, has_sbom, evidence) VALUES (?,?,?,?,?)",
                (evidence["release"]["id"], evidence["release"]["revision"], evidence["integrity"]["hash"],
                 components is not None, json.dumps(evidence, ensure_ascii=False)))
            db.executemany("INSERT INTO components VALUES (?,?,?,?)",
                           [(cursor.lastrowid, c.purl, c.name, c.version) for c in components or []])

    def latest_releases(self) -> list[tuple[str, list[Component] | None]]:
        """Newest revision of every release; None where no SBOM was recorded."""
        with closing(self._open()) as db:
            rows = db.execute("SELECT id, has_sbom, max(seq) FROM releases GROUP BY id ORDER BY max(seq)").fetchall()
            return [
                (release_id, [Component(*c) for c in db.execute(
                    "SELECT purl, name, version FROM components WHERE seq = ?", (seq,))] if has_sbom else None)
                for release_id, has_sbom, seq in rows
            ]
