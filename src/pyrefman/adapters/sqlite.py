"""A repository that keeps references in SQLite instead of files.

ADR-0001 makes files the record and the index disposable. This adapter is the
deliberate exception: it exists to prove that the ``Repository`` port carries, and a
caller who chooses it gives up the properties that come with files — plain-text
diffability, ``reconcile`` against a folder, and a library that survives without the
tool.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Self

from ..core.model import Reference
from ..core.reconcile import ReconcileReport

SCHEMA = """
CREATE TABLE IF NOT EXISTS bib_references (
    id            TEXT PRIMARY KEY,
    citation_key  TEXT NOT NULL,
    type          TEXT NOT NULL,
    document      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS bib_references_by_key ON bib_references (citation_key);
"""


class SqliteRepository:
    """References as rows. The whole CSL document is the payload, so nothing is lost."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._connection = sqlite3.connect(str(self.path))
        self._connection.executescript(SCHEMA)
        self._connection.commit()

    # --- Repository ----------------------------------------------------------
    def save(self, reference: Reference) -> None:
        self._connection.execute(
            "INSERT INTO bib_references (id, citation_key, type, document) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET citation_key=excluded.citation_key, "
            "type=excluded.type, document=excluded.document",
            (
                reference.id,
                reference.citation_key,
                reference.type,
                json.dumps(reference.to_csl(), ensure_ascii=False),
            ),
        )
        self._connection.commit()

    def all(self) -> list[Reference]:
        rows = self._connection.execute("SELECT document FROM bib_references").fetchall()
        return [Reference.from_csl(json.loads(row[0])) for row in rows]

    def get(self, reference_id: str) -> Reference | None:
        row = self._connection.execute(
            "SELECT document FROM bib_references WHERE id = ?", (reference_id,)
        ).fetchone()
        return Reference.from_csl(json.loads(row[0])) if row else None

    def find_by_key(self, key: str) -> Reference | None:
        for reference in self.all():
            if key in reference.all_keys():
                return reference
        return None

    def keys(self) -> set[str]:
        collected: set[str] = set()
        for reference in self.all():
            collected.update(reference.all_keys())
        return collected

    def delete(self, reference: Reference) -> None:
        self._connection.execute("DELETE FROM bib_references WHERE id = ?", (reference.id,))
        self._connection.commit()

    def reconcile(self) -> ReconcileReport:
        """Nothing to compare: the store is the record, so it cannot drift from itself."""
        return ReconcileReport()

    # --- housekeeping --------------------------------------------------------
    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
