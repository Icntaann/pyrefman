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
    FieldQuery,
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
#: columns is repaired on open instead of failing to read an older database. Version 2
#: adds the key/value side table and the trigram projection over the stored text.
STRUCTURE_VERSION = 2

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
CREATE TABLE IF NOT EXISTS bib_meta (
    key           TEXT PRIMARY KEY,
    value         TEXT NOT NULL
);
"""

#: The FTS5 table that projects each row's folded text. It is an accelerator only: an extra
#: row merely adds a candidate the core then rejects, and a missing row is a bug the
#: differential test catches, so it is rebuilt from ``bib_references.search_text`` as soon
#: as it cannot be trusted (ADR-0020).
SEARCH_INDEX = "bib_search"

#: The keys under which the projection remembers the fold and structure that filled it.
#: Either disagreeing is the signal to rebuild from the stored text.
INDEX_FOLD_KEY = "search_index_fold_version"
INDEX_STRUCTURE_KEY = "search_index_structure_version"

#: The projection, created only where SQLite provides FTS5 and the trigram tokenizer.
#: Creating it is the availability test: a build without either raises
#: ``sqlite3.OperationalError``, which is caught on open and leaves every query answered
#: by comparing the same text.
SEARCH_INDEX_SCHEMA = f"""
CREATE VIRTUAL TABLE IF NOT EXISTS {SEARCH_INDEX}
USING fts5(reference_id UNINDEXED, search_text, tokenize='trigram')
"""

#: The triggers that keep the projection current on every write path. An update replaces
#: the row rather than adding a second one, so a rewritten record stops answering to its
#: old text, and a delete removes it.
SEARCH_INDEX_TRIGGERS = (
    (
        f"CREATE TRIGGER IF NOT EXISTS {SEARCH_INDEX}_ai AFTER INSERT ON bib_references "
        f"BEGIN INSERT INTO {SEARCH_INDEX}(reference_id, search_text) "
        "VALUES (new.id, new.search_text); END"
    ),
    (
        f"CREATE TRIGGER IF NOT EXISTS {SEARCH_INDEX}_au AFTER UPDATE OF search_text "
        f"ON bib_references BEGIN DELETE FROM {SEARCH_INDEX} WHERE reference_id = old.id; "
        f"INSERT INTO {SEARCH_INDEX}(reference_id, search_text) "
        "VALUES (new.id, new.search_text); END"
    ),
    (
        f"CREATE TRIGGER IF NOT EXISTS {SEARCH_INDEX}_ad AFTER DELETE ON bib_references "
        f"BEGIN DELETE FROM {SEARCH_INDEX} WHERE reference_id = old.id; END"
    ),
)


class SqliteRepository:
    """References as rows. The whole CSL document is the payload, so nothing is lost.

    The same ``Repository`` port as the directory store, for a library that is a single
    file: no per-record paths, no attachments on disk, and no drift to reconcile.

    Parameters
    ----------
    path : str or pathlib.Path
        The database file. Its directory is created when missing, and the schema is
        brought up to date on open.
    trigram : bool, default: True
        Whether to keep an FTS5 trigram projection over the folded search text. ``True``
        still falls back to comparing the text when the SQLite build has no FTS5 or no
        trigram tokenizer; ``False`` skips the projection deliberately, which is how a
        test puts the fallback in front of every query. Either way the answers are the
        ones the scan gives.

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
    Where SQLite provides FTS5, the same folded text is projected into a trigram table
    kept current by triggers; it only ever narrows, and it is rebuilt from the stored
    text whenever its version or its row count says it cannot be trusted.
    """

    def __init__(self, path: str | Path, *, trigram: bool = True) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._trigram_requested = trigram
        self._trigram_available = False
        self._connection = sqlite3.connect(str(self.path))
        self._connection.executescript(SCHEMA)
        self._repair_structure()
        self._connection.commit()
        repaired = self._rebuild_stale_text()
        self._open_search_index(text_repaired=repaired)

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
            Mode ``"trigram"`` when the FTS5 projection answers and the text is current,
            or mode ``"text"`` when queries compare the stored text instead. ``current``
            is false when a row's text came from another fold version or was blanked
            while the record still folds to something, and ``problem`` names those rows
            and the version the text should carry. Without FTS5 ``problem`` says the
            index is unavailable, which is a capability of the environment and not a
            stale row.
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
        if not stale and self._trigram_available:
            return SearchStatus(mode="trigram", current=True)
        if not stale:
            return SearchStatus(
                mode="text",
                current=True,
                problem=(
                    "the trigram index is unavailable (FTS5 is disabled or this SQLite "
                    "build lacks its trigram tokenizer); queries compare the stored "
                    "search text"
                ),
            )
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

    def _rebuild_stale_text(self) -> bool:
        """Recompute the stored text of every row that cannot be trusted.

        A row is rebuilt when the fold that produced its text is not this version's, and
        when its text is empty although the record folds to something: deleting the text
        is a repair job, not an instruction to answer every query with nothing.

        Returns
        -------
        bool
            Whether any row was rewritten, which is also a reason to rebuild the index
            from the repaired text.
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
            return False
        with self._connection:
            self._connection.executemany(
                "UPDATE bib_references SET search_text = ?, fold_version = ? WHERE id = ?",
                updates,
            )
        return True

    def _open_search_index(self, *, text_repaired: bool) -> None:
        """Create the projection and its triggers where the environment provides them.

        Creating the virtual table is the availability test. A build without FTS5 or
        without the trigram tokenizer raises ``sqlite3.OperationalError``; the triggers
        are then dropped, because one naming a table SQLite cannot open would make every
        write fail, and the projection is forgotten so that reopening where it is
        available rebuilds it from the stored text.

        Parameters
        ----------
        text_repaired : bool
            Whether stored text changed on this open. The triggers did not exist while
            that repair ran, so the projection must be rebuilt from the repaired text.
        """
        if not self._trigram_requested:
            self._remove_search_triggers()
            self._forget_search_index()
            return
        try:
            with self._connection:
                self._connection.execute(SEARCH_INDEX_SCHEMA)
                # An entry in sqlite_master is not enough: a table written where FTS5
                # existed must still open here, and querying it proves that it can.
                self._connection.execute(f"SELECT count(*) FROM {SEARCH_INDEX}").fetchone()
                for statement in SEARCH_INDEX_TRIGGERS:
                    self._connection.execute(statement)
        except sqlite3.OperationalError:
            self._remove_search_triggers()
            self._forget_search_index()
            return
        self._trigram_available = True
        if text_repaired or self._search_index_is_stale():
            self._rebuild_search_index()

    def _remove_search_triggers(self) -> None:
        """Drop the projection's triggers, which a write would otherwise trip over."""
        with self._connection:
            for suffix in ("ai", "au", "ad"):
                self._connection.execute(f"DROP TRIGGER IF EXISTS {SEARCH_INDEX}_{suffix}")

    def _forget_search_index(self) -> None:
        """Record that the projection cannot be trusted, so a later open rebuilds it."""
        with self._connection:
            self._connection.execute(
                "DELETE FROM bib_meta WHERE key IN (?, ?)",
                (INDEX_FOLD_KEY, INDEX_STRUCTURE_KEY),
            )

    def _search_index_is_stale(self) -> bool:
        """Whether the projection disagrees with the text it was built from.

        Returns
        -------
        bool
            ``True`` when the fold or the structure changed since the projection was
            filled, or when its row count no longer matches the record table — the case
            of a table deleted and recreated empty.
        """
        meta = dict(self._connection.execute("SELECT key, value FROM bib_meta").fetchall())
        if meta.get(INDEX_FOLD_KEY) != str(FOLD_VERSION):
            return True
        if meta.get(INDEX_STRUCTURE_KEY) != str(STRUCTURE_VERSION):
            return True
        indexed = int(
            self._connection.execute(f"SELECT count(*) FROM {SEARCH_INDEX}").fetchone()[0]
        )
        stored = int(self._connection.execute("SELECT count(*) FROM bib_references").fetchone()[0])
        return indexed != stored

    def _rebuild_search_index(self) -> None:
        """Refill the projection from the folded text beside each record.

        A rebuild is not a second fold: it copies the text the scan compares, so the two
        paths cannot disagree about it. The version that filled the projection is
        written last, in the same transaction.
        """
        if not self._trigram_available:
            return
        with self._connection:
            self._connection.execute(f"DELETE FROM {SEARCH_INDEX}")
            self._connection.execute(
                f"INSERT INTO {SEARCH_INDEX}(reference_id, search_text) "
                "SELECT id, search_text FROM bib_references"
            )
            self._connection.executemany(
                "INSERT OR REPLACE INTO bib_meta (key, value) VALUES (?, ?)",
                [
                    (INDEX_FOLD_KEY, str(FOLD_VERSION)),
                    (INDEX_STRUCTURE_KEY, str(STRUCTURE_VERSION)),
                ],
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
        elif isinstance(query, FieldQuery):
            needle = _field_needle(query)
        else:
            return None
        if needle is None or len(needle) < SHORTEST_INDEXED:
            return None
        if self._trigram_available:
            rows = self._connection.execute(
                f"SELECT reference_id FROM {SEARCH_INDEX} WHERE {SEARCH_INDEX} MATCH ?",
                (_fts_phrase(needle),),
            ).fetchall()
        else:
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


def _fts_phrase(needle: str) -> str:
    """Quote folded text as one FTS5 phrase, so every character is searched literally.

    Parameters
    ----------
    needle : str
        A folded value of at least :data:`SHORTEST_INDEXED` characters.

    Returns
    -------
    str
        The phrase an FTS5 ``MATCH`` takes; an embedded quote is doubled the way FTS5
        spells one.
    """
    return '"' + needle.replace('"', '""') + '"'


def _field_needle(query: FieldQuery) -> str | None:
    """The folded text a matching field query cannot avoid containing.

    Parameters
    ----------
    query : FieldQuery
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
    """The repository's own searcher: a superset from the stored text and its index.

    The trigram projection narrows where the SQLite build provides one; otherwise the
    same folded text is compared directly. Either path returns a superset and the core
    decides, so the answer is always the scan's.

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
