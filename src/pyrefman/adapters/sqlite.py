"""A repository that keeps references in SQLite instead of files.

ADR-0001 makes files the record and the index disposable; ADR-0004 records why this
adapter exists anyway and what a caller gives up by choosing it.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Self

from ..core.conformance import SearchStatus
from ..core.model import Reference
from ..core.query import (
    FOLD_VERSION,
    And,
    Field,
    MatchAll,
    Not,
    Or,
    Query,
    Term,
    field_spec,
    fold,
    search_text,
)
from ..core.reconcile import Finding, ReconcileReport
from ..ports import Searcher

#: The version of the table this module writes. Raising it is how a future change to the
#: columns is repaired on open instead of failing to read an older database.
STRUCTURE_VERSION = 1

#: The shortest folded needle the stored text answers by substring. Below this a term is
#: compared over the whole candidate set, which is the rule the trigram index of the next
#: step relies on (ADR-0020).
SHORTEST_INDEXED = 3

#: Field kinds whose comparison is a substring test over the folded atoms the search text
#: already holds. A date or a number is left out: ``2020-3`` equals ``2020-03`` without
#: occurring in it, so the text cannot answer it soundly.
INDEXED_KINDS = frozenset({"text", "name", "key", "type", "attachment", "collection"})

#: Comparisons whose match implies the folded value occurs in the search text.
INDEXED_COMPARISONS = frozenset({"", "==", "^"})

#: How many ids one ``IN`` clause names. SQLite takes a few hundred parameters, not the
#: thousands a broad query in a large library selects.
ID_BATCH = 500

#: The columns this version adds over the one before it. An older table gets them on
#: open, so the mechanism that repairs a future change exists before it is needed.
ADDED_COLUMNS = {
    "search_text": "TEXT NOT NULL DEFAULT ''",
    "fold_version": "INTEGER NOT NULL DEFAULT 0",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS bib_references (
    id            TEXT PRIMARY KEY,
    citation_key  TEXT NOT NULL,
    type          TEXT NOT NULL,
    document      TEXT NOT NULL,
    search_text   TEXT NOT NULL DEFAULT '',
    fold_version  INTEGER NOT NULL DEFAULT 0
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
    Keys live in their own table, so a lookup by key does not read every document. The
    folded search text lives beside each document, with the version of the fold that
    produced it, so :meth:`searcher` can narrow without reading a document and a record
    written under an older fold is rebuilt rather than trusted (ADR-0020, ADR-0021).
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(str(self.path))
        self._connection.executescript(SCHEMA)
        self._repair_structure()
        self._connection.commit()
        self._rebuild_stale_text()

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
                "INSERT INTO bib_references "
                "(id, citation_key, type, document, search_text, fold_version) "
                "VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET citation_key=excluded.citation_key, "
                "type=excluded.type, document=excluded.document, "
                "search_text=excluded.search_text, fold_version=excluded.fold_version",
                (
                    reference.id,
                    reference.citation_key,
                    reference.type,
                    json.dumps(reference.to_csl(), ensure_ascii=False),
                    search_text(reference),
                    FOLD_VERSION,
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

    def search_status(self) -> SearchStatus:
        """Report what answers a query and whether the stored text is current.

        Returns
        -------
        SearchStatus
            Mode ``"text"``. ``current`` is false when a row's text came from another
            fold version or was blanked while the record still folds to something, and
            ``problem`` names those rows and the version the text should carry.
        """
        rows = self._connection.execute(
            "SELECT id, citation_key, search_text, fold_version, document "
            "FROM bib_references ORDER BY citation_key, id"
        ).fetchall()
        stale: list[str] = []
        for reference_id, key, stored, version, document in rows:
            reference = self._decode((document,))
            if reference is None:
                continue
            if _stale_text(stored, version, search_text(reference)):
                stale.append(f"{key} ({reference_id})")
        if not stale:
            return SearchStatus(mode="text", current=True)
        named = ", ".join(stale[:3])
        more = "" if len(stale) <= 3 else f" and {len(stale) - 3} more"
        return SearchStatus(
            mode="text",
            current=False,
            problem=(
                f"{len(stale)} record(s) carry search text that is not current "
                f"(fold version {FOLD_VERSION}): {named}{more}"
            ),
        )

    def searcher(self) -> Searcher:
        """Return a searcher bound to this repository's connection.

        Returns
        -------
        Searcher
            Narrows the candidates from the stored folded text. It may return too many
            and never too few, so the core evaluates the same query over what comes back
            and the answer is the one the scan gives.
        """
        return _SqliteSearcher(self)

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
    def _repair_structure(self) -> None:
        """Bring a table written by an older version up to this one.

        ``CREATE TABLE IF NOT EXISTS`` cannot add a column to a table that already
        exists, so the missing ones are added by hand and the structure version records
        that the repair happened. Opening an older database is a repair, not a failure.
        """
        version = self._connection.execute("PRAGMA user_version").fetchone()[0]
        if version >= STRUCTURE_VERSION:
            return
        present = {row[1] for row in self._connection.execute("PRAGMA table_info(bib_references)")}
        for name, declaration in ADDED_COLUMNS.items():
            if name not in present:
                self._connection.execute(
                    f"ALTER TABLE bib_references ADD COLUMN {name} {declaration}"
                )
        self._connection.execute(f"PRAGMA user_version = {STRUCTURE_VERSION}")

    def _rebuild_stale_text(self) -> None:
        """Recompute the stored text of every row that cannot be trusted.

        A row is rebuilt when the fold that produced its text is not this version's, and
        when its text is empty although the record folds to something: deleting the text
        is a repair job, not an instruction to answer every query with nothing.
        """
        rows = self._connection.execute(
            "SELECT id, search_text, fold_version, document FROM bib_references"
        ).fetchall()
        updates: list[tuple[str, int, str]] = []
        for reference_id, stored, version, document in rows:
            reference = self._decode((document,))
            if reference is None:
                continue
            fresh = search_text(reference)
            if _stale_text(stored, version, fresh):
                updates.append((fresh, FOLD_VERSION, reference_id))
        if not updates:
            return
        with self._connection:
            self._connection.executemany(
                "UPDATE bib_references SET search_text = ?, fold_version = ? WHERE id = ?",
                updates,
            )

    def _candidates(self, query: Query) -> list[Reference]:
        """Decode the rows a query's narrowing left, or every row when it left all."""
        ids = self._narrow(query)
        if ids is None:
            return self.all()
        references: list[Reference] = []
        ordered = list(ids)
        for start in range(0, len(ordered), ID_BATCH):
            chunk = ordered[start : start + ID_BATCH]
            placeholders = ",".join("?" * len(chunk))
            rows = self._connection.execute(
                f"SELECT document FROM bib_references WHERE id IN ({placeholders})",
                tuple(chunk),
            ).fetchall()
            references.extend(
                reference for reference in map(self._decode, rows) if reference is not None
            )
        return references

    def _narrow(self, query: Query) -> set[str] | None:
        """The ids a query cannot match outside, or ``None`` for every row.

        A union is all rows as soon as one child is, an intersection drops the children
        that narrowed nothing, and a negation narrows nothing at all: a narrow answer may
        never depend on what a negative child would have excluded.
        """
        if isinstance(query, (MatchAll, Not)):
            return None
        if isinstance(query, (And, Or)):
            children = [self._narrow(child) for child in query.children]
            if isinstance(query, And):
                narrowed: set[str] | None = None
                for ids in children:
                    if ids is None:
                        continue
                    narrowed = ids if narrowed is None else narrowed & ids
                return narrowed
            if any(ids is None for ids in children):
                return None
            union: set[str] = set()
            for ids in children:
                assert ids is not None
                union |= ids
            return union
        if isinstance(query, Term):
            needle: str | None = query.text
        elif isinstance(query, Field):
            needle = _field_needle(query)
        else:
            return None
        if needle is None or len(needle) < SHORTEST_INDEXED:
            return None
        rows = self._connection.execute(
            "SELECT id FROM bib_references WHERE instr(search_text, ?) > 0", (needle,)
        ).fetchall()
        return {row[0] for row in rows}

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


def _stale_text(stored: str, version: int, fresh: str) -> bool:
    """Whether stored search text cannot be trusted for a record folding to ``fresh``."""
    return version != FOLD_VERSION or (not stored and bool(fresh))


def _field_needle(query: Field) -> str | None:
    """The folded text a matching field query cannot avoid containing.

    Parameters
    ----------
    query : Field
        The field comparison.

    Returns
    -------
    str or None
        The folded value when a match implies it occurs in the record's search text, or
        ``None`` when the comparison cannot be answered from that text — a regular
        expression, an ordering comparison, or a date or number that compares by value
        rather than spelling.
    """
    spec = field_spec(query.name)
    if spec is None or query.operator not in INDEXED_COMPARISONS:
        return None
    if spec.kind not in INDEXED_KINDS:
        return None
    if spec.kind == "collection":
        return fold(query.value.strip().rstrip("/"))
    return fold(query.value)


class _SqliteSearcher:
    """The repository's own searcher: a superset from the stored text, then the core.

    Parameters
    ----------
    repository : SqliteRepository
        The store whose connection and stored search text it reads.
    """

    def __init__(self, repository: SqliteRepository) -> None:
        self._repository = repository

    def candidates(self, query: Query) -> list[Reference]:
        """Return every row the query could match, in no particular order.

        Parameters
        ----------
        query : Query
            The question the core will evaluate.

        Returns
        -------
        list of Reference
            The rows the stored text left, decoded; the core filters and orders them.
        """
        return self._repository._candidates(query)
