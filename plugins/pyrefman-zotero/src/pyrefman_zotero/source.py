"""Reading a Zotero data directory as a Source: which items are records, and what they say.

Zotero keeps its library in one SQLite database next to a ``storage/`` tree. Reading it is
not reading a document: the database holds items that have no bibliography, the trash and
the feed libraries, and Zotero itself keeps the file open in WAL mode while it runs. This
module answers the three questions that decide an import — which libraries, which items and
which title — over one read-only snapshot, and reports what it left behind instead of
raising for one item.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from urllib.parse import quote

from pyrefman.core.importing import SourceRecord

from .zotero import _CSL_TYPES

#: Zotero's own data directory, which is where a Source without an argument looks.
DEFAULT_DATA_DIRECTORY = Path("Zotero")

#: The database file inside a data directory (``dataDirectory.js:1100-1102``).
DATABASE_NAME = "zotero.sqlite"

#: The item types that are an item's children rather than bibliography: a note, an
#: attachment and an annotation. They carry no title of their own and are read as a
#: parent's files, so this reader leaves them to the pass that owns them.
_CHILD_TYPES = frozenset({"note", "attachment", "annotation"})

#: Why an item was not a record, in the order the summary at the end of a read names them.
#: A category is counted once per item it costs, so the report says how many items were
#: skipped for which reason instead of only naming each one.
_SKIP_PHRASES = {
    "trash": "in the trash",
    "trashed-parent": "under an item in the trash",
    "untitled": "without a title",
    "unrepresentable": "of an item type CSL cannot represent",
}

#: Every item of every non-feed library, with its title resolved through the base→specific
#: field mapping and its trash state resolved the way Zotero's own item query resolves it.
#: ``case``, ``statute`` and ``email`` keep their title in a field of their own, so a bare
#: ``fieldID = 110`` would report those three as untitled (``itemFields.js:640-673``).
_ITEMS = """
SELECT i.itemID AS itemID,
       i.key AS itemKey,
       it.typeName AS typeName,
       v.value AS title,
       EXISTS (SELECT 1 FROM deletedItems WHERE itemID = i.itemID) AS trashed,
       EXISTS (
           SELECT 1 FROM deletedItems
            WHERE itemID = COALESCE(
                      (SELECT parentItemID FROM itemAttachments WHERE itemID = i.itemID),
                      (SELECT parentItemID FROM itemNotes WHERE itemID = i.itemID),
                      i.itemID)
       ) AS parentTrashed
  FROM items i
  JOIN libraries l ON l.libraryID = i.libraryID
  JOIN itemTypesCombined it ON it.itemTypeID = i.itemTypeID
  LEFT JOIN baseFieldMappingsCombined bm
         ON bm.itemTypeID = i.itemTypeID
        AND bm.baseFieldID = (SELECT fieldID FROM fieldsCombined WHERE fieldName = 'title')
  LEFT JOIN itemData d
         ON d.itemID = i.itemID
        AND d.fieldID = COALESCE(
                bm.fieldID,
                (SELECT fieldID FROM fieldsCombined WHERE fieldName = 'title'))
  LEFT JOIN itemDataValues v ON v.valueID = d.valueID
 WHERE l.type <> 'feed'
 ORDER BY i.libraryID, i.itemID
"""


class ZoteroSource:
    """Reads every item of every non-feed library as a record with its type and title.

    This is the first slice of a Zotero import: it decides which libraries and which items
    become records, and hands the rest to the report. Attachments, notes, tags and
    collections are not read here; a record carries the item's CSL type and its title, and
    the library derives the rest.

    Attributes
    ----------
    name : str
        ``"zotero"``, the name ``import_source`` asks for.

    Notes
    -----
    The database is opened read-only through a ``mode=ro`` URI, with ``query_only`` set, in
    one deferred transaction, so a read sees one snapshot and a running Zotero never blocks.
    A read never writes to the data directory: the only file it may create is SQLite's own
    ``-shm`` companion of a WAL database.
    """

    name = "zotero"

    def __init__(self, data_directory: str | Path | None = None) -> None:
        self._data_directory = Path(data_directory) if data_directory is not None else None

    def __repr__(self) -> str:
        return f"ZoteroSource({self._data_directory or 'default data directory'!r})"

    @property
    def data_directory(self) -> Path:
        """The data directory this Source reads.

        Returns
        -------
        pathlib.Path
            The directory given at construction, the parent of a ``storage/`` directory
            that was given instead (``dataDirectory.js:654-659``), or Zotero's default
            ``~/Zotero`` when neither was. Resolved on every access, because a Source is
            constructed by the plugin loader before a library exists.
        """
        directory = self._data_directory
        if directory is None:
            return Path.home() / DEFAULT_DATA_DIRECTORY
        if directory.name == "storage" and (directory.parent / DATABASE_NAME).is_file():
            return directory.parent
        return directory

    @property
    def database(self) -> Path:
        """The database file this Source reads.

        Returns
        -------
        pathlib.Path
            ``<data_directory>/zotero.sqlite``, whether or not it exists yet.
        """
        return self.data_directory / DATABASE_NAME

    def read(self) -> tuple[list[SourceRecord], list[str]]:
        """Read the whole library.

        Returns
        -------
        records : list of SourceRecord
            One per ordinary item that carries a title, in library and item order. The CSL
            type comes from Zotero's item type and the title from the item's own title
            field, trimmed.
        warnings : list of str
            One line per item that was skipped, naming its key and the reason: in the
            trash, under a trashed item, without a title, or of an item type CSL cannot
            represent. When anything was skipped, how many items each reason cost follows
            as one closing line. Empty when every item became a record.

        Raises
        ------
        FileNotFoundError
            If the data directory holds no ``zotero.sqlite``.
        ValueError
            If the file cannot be read as a Zotero database: it is not SQLite, it lacks the
            tables one read needs, or another connection held its lock past the busy
            timeout.
        """
        path = self.database
        if not path.is_file():
            raise FileNotFoundError(
                f"{path} does not exist; point the Zotero Source at a data directory "
                f"holding {DATABASE_NAME}"
            )
        try:
            rows = self._rows(path)
        except sqlite3.DatabaseError as error:
            raise ValueError(f"{path} could not be read as a Zotero database ({error})") from error

        records: list[SourceRecord] = []
        warnings: list[str] = []
        skipped: dict[str, int] = {}
        for row in rows:
            key, category, reason, record = self._classify(row)
            if record is not None:
                records.append(record)
                continue
            if category is None or reason is None:
                continue
            warnings.append(f"{key}: {reason}; skipped")
            skipped[category] = skipped.get(category, 0) + 1
        if skipped:
            warnings.append(self._summary(skipped))
        return records, warnings

    def _summary(self, skipped: dict[str, int]) -> str:
        """Count what a read left behind, one phrase per reason it left it for.

        Parameters
        ----------
        skipped : dict
            The number of items each skip category cost.

        Returns
        -------
        str
            A line such as ``"3 items skipped: 1 in the trash, 1 under an item in the
            trash, 1 without a title"``, in the order :data:`_SKIP_PHRASES` names them.
        """
        total = sum(skipped.values())
        counted = [
            f"{skipped[category]} {phrase}"
            for category, phrase in _SKIP_PHRASES.items()
            if skipped.get(category)
        ]
        return f"{total} {'item' if total == 1 else 'items'} skipped: {', '.join(counted)}"

    def _rows(self, path: Path) -> list[sqlite3.Row]:
        """Read every candidate item in one snapshot.

        Parameters
        ----------
        path : pathlib.Path
            The database to read.

        Returns
        -------
        list of sqlite3.Row
            One row per item in a non-feed library, with its type, title and trash state.
        """
        uri = f"file:{quote(str(path.resolve()))}?mode=ro"
        connection = sqlite3.connect(uri, uri=True)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA busy_timeout=5000")
            connection.execute("PRAGMA query_only=1")
            # One deferred read transaction: every query below sees the same snapshot, so a
            # writer committing in between cannot separate an item from its title.
            connection.execute("BEGIN")
            return list(connection.execute(_ITEMS))
        finally:
            connection.close()

    def _classify(
        self, row: sqlite3.Row
    ) -> tuple[str, str | None, str | None, SourceRecord | None]:
        """Decide what one item becomes: a record, a reported skip, or nothing.

        Parameters
        ----------
        row : sqlite3.Row
            One row of :data:`_ITEMS`.

        Returns
        -------
        key : str
            The item's Zotero key, for the report.
        category : str or None
            The skip category the summary counts this item under, or ``None`` when it is
            a record and when it is a child item this slice does not read.
        reason : str or None
            Why the item is not a record, for its own line in the report.
        record : SourceRecord or None
            The record the item becomes, or ``None``.
        """
        key = str(row["itemKey"])
        if row["trashed"]:
            return key, "trash", "in the trash", None
        if row["parentTrashed"]:
            return key, "trashed-parent", "under an item in the trash", None

        type_name = str(row["typeName"])
        if type_name in _CHILD_TYPES:
            return key, None, None, None
        csl_type = _CSL_TYPES.get(type_name)
        if csl_type is None:
            return key, "unrepresentable", f"item type {type_name!r} has no CSL type", None
        title = str(row["title"] or "").strip()
        if not title:
            return key, "untitled", "no title", None
        return (
            key,
            None,
            None,
            SourceRecord(fields={"title": title}, source=self.name, type=csl_type),
        )
