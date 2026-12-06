"""A repository that keeps references in SQLite instead of files.

ADR-0001 makes files the record and the index disposable; ADR-0004 records why this
adapter exists anyway and what a caller gives up by choosing it.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Self

from ..core.model import Reference
from ..core.reconcile import Finding, ReconcileReport

SCHEMA = """
CREATE TABLE IF NOT EXISTS bib_references (
    id            TEXT PRIMARY KEY,
    citation_key  TEXT NOT NULL,
    type          TEXT NOT NULL,
    document      TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS bib_reference_keys (
    key           TEXT PRIMARY KEY,
    reference_id  TEXT NOT NULL,
    is_alias      INTEGER NOT NULL
);
"""


class SqliteRepository:
    """References as rows. The whole CSL document is the payload, so nothing is lost.

    The same ``Repository`` port as the directory store, for a library that is a single
    file: no per-record paths, no attachments on disk, and no drift to reconcile.

    Parameters
    ----------
    path : str or pathlib.Path
        The database file. Its directory is created when missing, and the schema is
        brought up to date on open.

    Attributes
    ----------
    path : pathlib.Path
        The database file this repository writes to.

    Notes
    -----
    Keys live in their own table, so a lookup by key does not read every document.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(str(self.path))
        self._connection.executescript(SCHEMA)
        self._connection.commit()

    # --- Repository ----------------------------------------------------------
    def save(self, reference: Reference) -> None:
        """Write a record and its keys in one transaction.

        Parameters
        ----------
        reference : Reference
            The record to write. An existing row with the same identity is replaced, and
            the key table is rewritten, so a renamed record stops answering to its old
            key only if that key is no longer in ``all_keys()``.
        """
        with self._connection:
            self._connection.execute(
                "INSERT INTO bib_references (id, citation_key, type, document) "
                "VALUES (?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET citation_key=excluded.citation_key, "
                "type=excluded.type, document=excluded.document",
                (
                    reference.id,
                    reference.citation_key,
                    reference.type,
                    json.dumps(reference.to_csl(), ensure_ascii=False),
                ),
            )
            # Keys get their own table so a lookup does not read every document.
            self._connection.execute(
                "DELETE FROM bib_reference_keys WHERE reference_id = ?", (reference.id,)
            )
            for key in reference.all_keys():
                self._connection.execute(
                    "INSERT OR REPLACE INTO bib_reference_keys (key, reference_id, is_alias) "
                    "VALUES (?, ?, ?)",
                    (key, reference.id, int(key != reference.citation_key)),
                )

    def all(self) -> list[Reference]:
        """Every stored record.

        Returns
        -------
        list of Reference
            A row whose document no longer parses is skipped here and reported by
            :meth:`reconcile` instead of taking the whole call down.
        """
        rows = self._connection.execute("SELECT document FROM bib_references").fetchall()
        return [reference for reference in map(self._decode, rows) if reference is not None]

    def get(self, reference_id: str) -> Reference | None:
        """One record, by identity, from a single row.

        Parameters
        ----------
        reference_id : str
            The identity to look up.

        Returns
        -------
        Reference or None
            ``None`` when no row carries that identity or its document no longer parses.
        """
        row = self._connection.execute(
            "SELECT document FROM bib_references WHERE id = ?", (reference_id,)
        ).fetchone()
        return self._decode(row) if row else None

    def find_by_key(self, key: str) -> Reference | None:
        """The record a citation key or alias names.

        Parameters
        ----------
        key : str
            A current key or an alias.

        Returns
        -------
        Reference or None
            ``None`` when the key table has no row for it.
        """
        row = self._connection.execute(
            "SELECT reference_id FROM bib_reference_keys WHERE key = ?", (key,)
        ).fetchone()
        return self.get(row[0]) if row else None

    def keys(self) -> set[str]:
        """Every key and alias in use, from the key table alone.

        Returns
        -------
        set of str
            Without reading a single document, which is why the table exists.
        """
        rows = self._connection.execute("SELECT key FROM bib_reference_keys").fetchall()
        return {row[0] for row in rows}

    def delete(self, reference: Reference) -> None:
        """Remove a record and its keys in one transaction.

        Parameters
        ----------
        reference : Reference
            The record to remove. Removing one that is not stored is not an error, so a
            caller can delete twice without checking first.
        """
        with self._connection:
            self._connection.execute("DELETE FROM bib_references WHERE id = ?", (reference.id,))
            self._connection.execute(
                "DELETE FROM bib_reference_keys WHERE reference_id = ?", (reference.id,)
            )

    def reconcile(self) -> ReconcileReport:
        """Report rows that no longer parse.

        A store cannot drift from itself, but a row can stop being readable.
        ``missing``, ``changed`` and ``adopted`` have no meaning without files; what does
        occur is a document that no longer parses, and that is reported as orphaned.

        Returns
        -------
        ReconcileReport
            With at most ``orphaned`` filled: one finding per unreadable row, pointing
            at the database file.
        """
        report = ReconcileReport()
        rows = self._connection.execute("SELECT id, document FROM bib_references").fetchall()
        for reference_id, document in rows:
            if self._decode((document,)) is None:
                report.orphaned.append(Finding(path=self.path, reference_id=reference_id))
        return report

    # --- housekeeping --------------------------------------------------------
    def _decode(self, row: tuple[str]) -> Reference | None:
        try:
            return Reference.from_csl(json.loads(row[0]))
        except (TypeError, ValueError, KeyError, AttributeError):
            return None

    def close(self) -> None:
        """Close the connection.

        Returns
        -------
        None
            Called for you when the repository is used as a context manager. A second
            close is harmless.
        """
        self._connection.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
