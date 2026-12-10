"""Reading a Zotero data directory as a Source: which items are records, and what they say.

Zotero keeps its library in one SQLite database next to a ``storage/`` tree. Reading it is
not reading a document: the database holds items that have no bibliography, the trash and
the feed libraries, and Zotero itself keeps the file open in WAL mode while it runs. This
module answers the questions that decide an import — which libraries, which items, what
each record carries and what could not be represented — over one read-only snapshot, and
reports what it left behind instead of raising for one item.

The mapping itself is :mod:`pyrefman_zotero.mapping`, shared with the RDF importer. What
is here is the database reading: one query per table — items, field values, creators and
tags — so a library of ten thousand items costs the same four queries as a library of one.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import replace
from pathlib import Path
from typing import Any
from urllib.parse import quote

from markdownify import markdownify

from pyrefman.core.importing import SourceFile, SourceReading, SourceRecord

from .mapping import (
    ACCESS_DATE,
    CREATOR_TYPES,
    DATE_FIELDS,
    FALLBACK_CREATOR,
    FALLBACK_TYPE,
    FIELDS,
    ITEM_TYPES,
    NON_RECORDS,
    date_parts,
)

#: Every note that hangs off an item, in the order its own ``itemID`` gives it. A note is
#: an item row plus this row, so the note's key comes from ``items``; a note with no
#: ``parentItemID`` is a stand-alone note and is read by :data:`_STANDALONE_NOTES`, and a
#: note in a feed library or in the trash is not an imported record's note. The text is
#: converted, never the ``title`` column: Zotero stores the first 120 characters of the
#: note there for its item list.
_ITEM_NOTES = """
SELECT n.itemID AS itemID,
       n.parentItemID AS parentItemID,
       n.note AS note,
       ni.key AS itemKey,
       EXISTS (SELECT 1 FROM deletedItems WHERE itemID = n.itemID) AS trashed
  FROM itemNotes n
  JOIN items ni ON ni.itemID = n.itemID
  JOIN items pi ON pi.itemID = n.parentItemID
  JOIN libraries l ON l.libraryID = pi.libraryID
 WHERE n.parentItemID IS NOT NULL
   AND l.type <> 'feed'
 ORDER BY n.parentItemID, n.itemID
"""

#: Zotero's own data directory, which is where a Source without an argument looks.
DEFAULT_DATA_DIRECTORY = Path("Zotero")

#: The database file inside a data directory (``dataDirectory.js:1100-1102``).
DATABASE_NAME = "zotero.sqlite"

#: Why an item was not a record, in the order the summary at the end of a read names them.
#: A category is counted once per item it costs, so the report says how many items were
#: skipped for which reason instead of only naming each one.
_SKIP_PHRASES = {
    "trash": "in the trash",
    "trashed-parent": "under an item in the trash",
    "untitled": "without a title",
}

#: What the report says about each name that had no CSL counterpart. The kind is the word
#: the line puts before the name, so the three kinds sort into a stable order.
_UNMAPPED_PHRASES = {
    "creator type": "has no CSL name variable; imported as contributor",
    "field": "has no CSL field; not imported",
    "item type": "has no CSL type; imported as article",
}

#: Every item of every non-feed library, with its trash state resolved the way Zotero's
#: own item query resolves it. The item's fields arrive separately, one query for the whole
#: library: Zotero stores a case's title in ``caseName``, so a tidier join here would be a
#: second title mapping next to the one the shared table already holds.
_ITEMS = """
SELECT i.itemID AS itemID,
       i.libraryID AS libraryID,
       i.key AS itemKey,
       it.typeName AS typeName,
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
 WHERE l.type <> 'feed'
 ORDER BY i.libraryID, i.itemID
"""

#: Every field value of every item, named the way a live database names it.
_ITEM_DATA = """
SELECT d.itemID AS itemID, f.fieldName AS fieldName, v.value AS value
  FROM itemData d
  JOIN fieldsCombined f ON f.fieldID = d.fieldID
  JOIN itemDataValues v ON v.valueID = d.valueID
 ORDER BY d.itemID
"""

#: Every creator credit, read in the order the item gives its creators.
_CREATORS = """
SELECT ic.itemID AS itemID,
       ct.creatorType AS creatorType,
       c.firstName AS firstName,
       c.lastName AS lastName,
       c.fieldMode AS fieldMode
  FROM itemCreators ic
  JOIN creators c ON c.creatorID = ic.creatorID
  JOIN creatorTypes ct ON ct.creatorTypeID = ic.creatorTypeID
 ORDER BY ic.itemID, ic.orderIndex
"""

#: Every tag of every item. Zotero stores no order for tags, so the reader imposes one.
_TAGS = """
SELECT it.itemID AS itemID, t.name AS name
  FROM itemTags it
  JOIN tags t ON t.tagID = it.tagID
 ORDER BY it.itemID
"""

#: Every membership of every item that survives the trash, as the full slash-separated
#: path of the collection it names. One recursive pass for the whole library: a path is
#: the chain of ``collectionName`` segments from the top, so ``Konferenzen/2024`` stays
#: distinguishable from a flat ``2024``. A collection in ``deletedCollections`` is dropped
#: from the tree with everything beneath it, which removes the membership without losing
#: the item's other memberships. The walk anchors at top-level collections, so a corrupt
#: cycle — every member of which has a parent — is never entered and contributes no path;
#: ``depth < 64`` truncates a chain deeper than that rather than recursing without bound.
_COLLECTIONS = """
WITH RECURSIVE tree(collectionID, path, depth) AS (
  SELECT c.collectionID, c.collectionName, 1
    FROM collections c
   WHERE c.parentCollectionID IS NULL
     AND c.collectionID NOT IN (SELECT collectionID FROM deletedCollections)
  UNION ALL
  SELECT c.collectionID, tree.path || '/' || c.collectionName, tree.depth + 1
    FROM collections c
    JOIN tree ON c.parentCollectionID = tree.collectionID
   WHERE tree.depth < 64
     AND c.collectionID NOT IN (SELECT collectionID FROM deletedCollections)
)
SELECT ci.itemID AS itemID, tree.path AS path
  FROM collectionItems ci
  JOIN tree ON tree.collectionID = ci.collectionID
 ORDER BY ci.itemID, tree.path
"""

#: Every attachment that hangs off a parent, with the attachment's own key, the parent's
#: type and the trash state of the parent and of the note-then-item chain. A stand-alone
#: attachment has no parent and is read by :data:`_STANDALONE_ATTACHMENTS`; the joins to
#: ``items`` are what make this a child-only read without a second query. A feed library is
#: left out here, so a feed note's image is never reported as an attachment of an imported
#: record.
_ATTACHMENTS = """
SELECT a.itemID AS itemID,
       a.parentItemID AS parentItemID,
       a.linkMode AS linkMode,
       a.path AS path,
       i.key AS itemKey,
       pt.typeName AS parentTypeName,
       EXISTS (SELECT 1 FROM deletedItems WHERE itemID = a.itemID) AS trashed,
       EXISTS (SELECT 1 FROM deletedItems WHERE itemID = a.parentItemID) AS parentTrashed,
       EXISTS (
           SELECT 1 FROM deletedItems
            WHERE itemID = COALESCE(
                      (SELECT parentItemID FROM itemNotes WHERE itemID = a.parentItemID),
                      a.parentItemID)
       ) AS grandparentTrashed
  FROM itemAttachments a
  JOIN items i ON i.itemID = a.itemID
  JOIN items p ON p.itemID = a.parentItemID
  JOIN itemTypesCombined pt ON pt.itemTypeID = p.itemTypeID
  JOIN libraries l ON l.libraryID = p.libraryID
 WHERE l.type <> 'feed'
 ORDER BY a.parentItemID, a.itemID
"""

#: Every note that hangs on no item. ``itemNotes.parentItemID`` is nullable
#: (``userdata.sql:194-201``), and ADR-0018 turns such a note into a File record of its
#: own instead of dropping it. A note with a parent is #86's.
_STANDALONE_NOTES = """
SELECT n.itemID AS itemID,
       n.note AS note,
       i.key AS itemKey,
       EXISTS (SELECT 1 FROM deletedItems WHERE itemID = n.itemID) AS trashed
  FROM itemNotes n
  JOIN items i ON i.itemID = n.itemID
  JOIN libraries l ON l.libraryID = i.libraryID
 WHERE n.parentItemID IS NULL
   AND l.type <> 'feed'
 ORDER BY n.itemID
"""

#: Every attachment that hangs on no item, with the ``linkMode`` and ``path`` the file
#: rules dispatch on. ``itemAttachments.parentItemID`` is nullable
#: (``userdata.sql:205-220``); the item row already carries the trash state, so a
#: parentless row is reported as untrashed here — it only reaches the file rules when the
#: item itself is not in the trash.
_STANDALONE_ATTACHMENTS = """
SELECT a.itemID AS itemID,
       a.linkMode AS linkMode,
       a.path AS path,
       i.key AS itemKey,
       0 AS trashed,
       0 AS parentTrashed,
       0 AS grandparentTrashed
  FROM itemAttachments a
  JOIN items i ON i.itemID = a.itemID
  JOIN libraries l ON l.libraryID = i.libraryID
 WHERE a.parentItemID IS NULL
   AND l.type <> 'feed'
 ORDER BY a.itemID
"""

#: Zotero's link modes (``attachments.js:35-39``). The integer is what the database
#: stores; the rule for each one is what this reader dispatches on.
_IMPORTED_FILE = 0
_IMPORTED_URL = 1
_LINKED_FILE = 2
_LINKED_URL = 3
_EMBEDDED_IMAGE = 4

#: The two path prefixes Zotero writes (``attachments.js:41,333-336``). A stored file is
#: relative to the data directory's ``storage/``; a linked file is either absolute or
#: relative to the base attachment path pref.
_STORAGE_PREFIX = "storage:"
_ATTACHMENTS_PREFIX = "attachments:"

#: Zotero keys an attachment item by eight upper-case letters or digits
#: (``attachments.js:2843``), which is also what its storage folder is named. A key
#: outside that shape is refused before it is joined into a path.
_STORAGE_KEY = re.compile(r"^[A-Z0-9]{8}$")

#: The pref a relative linked path resolves against (``defaults/preferences/zotero.js:10``).
#: It lives in Zotero's profile ``prefs.js``, not the database, which is why it is optional
#: here and why a caller may name the file explicitly.
_BASE_ATTACHMENT_PREF = "extensions.zotero.baseAttachmentPath"

#: One ``pref("name", "value");`` line of a Firefox ``prefs.js``. The value is a JS
#: string literal, decoded with :mod:`json` so an escaped quote or backslash survives.
_PREF_LINE = re.compile(
    r'^(?:user_pref|pref)\s*\(\s*"([^"]+)"\s*,\s*("(?:[^"\\]|\\.)*")\s*\)\s*;',
    re.MULTILINE,
)

#: One creator credit as the creator query returns it: type, given name, family name and
#: Zotero's single-field flag.
_Creator = tuple[str, str | None, str | None, int]


class ZoteroSource:
    """Reads every item of every non-feed library as a CSL record with its files.

    This is the metadata and file slice of a Zotero import: it decides which libraries and
    which items become records, maps the bibliographic substance of each one, hands the
    files its attachments point at to the record, and puts what could not be represented
    in the report. Each note an item carries arrives as a Markdown file on that record, so
    a child note is read but is still not a record of its own: a file an attachment under
    the note holds reaches no record, and an embedded image among them is reported once. A
    stand-alone attachment or note — one that hangs on no item — is a File record of its
    own, of CSL type ``document`` (ADR-0018). Collections are #88's and reach this Source
    through the model's own field rather than through the CSL fields.

    Attributes
    ----------
    name : str
        ``"zotero"``, the name ``import_source`` asks for.

    Notes
    -----
    The database is opened read-only through a ``mode=ro`` URI, with ``query_only`` set, in
    one deferred transaction, so a read sees one snapshot and a running Zotero never blocks.
    A read never writes to the data directory: the only file it may create is SQLite's own
    ``-shm`` companion of a WAL database. Each table the mapping needs is read once for the
    whole library and grouped in memory, so an item never costs a query of its own.

    The data directory is not the destination. The library the caller names is: a file this
    Source marks managed is copied into the record's directory under that root and stored
    relative to it, a file it only links keeps its absolute path and is recorded unmanaged,
    and Zotero's directory is never written into. Which directory a record gets, and whether
    a copied file keeps its name, is the Layout's decision, not this Source's — so the same
    read lands differently in two libraries, while the Zotero side stays untouched.

    A relative linked attachment (``attachments:<rel>``) resolves against Zotero's
    ``extensions.zotero.baseAttachmentPath`` pref, and that pref lives in the profile's
    ``prefs.js``, not in the data directory: modern Zotero keeps the two apart, so a caller
    whose library uses a Linked Attachment Base Directory should pass ``prefs_file``. When
    it does not, this Source checks the data directory for ``prefs.js`` and then its parent,
    which covers the legacy ``-datadir <profile>`` layout where the database sits in
    ``<profile>/zotero/``.

    Examples
    --------
    Zotero's default data directory, through the façade, which is all an ordinary import
    needs::

        from pyrefman import ReferenceManager

        manager = ReferenceManager("Library")
        report = manager.import_source("zotero")     # reads ~/Zotero/zotero.sqlite
        report.added, report.files, report.file_records, report.warnings

    A library somewhere else, or one whose linked files resolve through a profile; the
    Source is replaced on the manager's own registry, so its importers and exporters stay
    registered::

        from pyrefman_zotero import ZoteroSource

        manager.registry.register("sources", ZoteroSource("/home/me/Zotero"))
        manager.registry.register(
            "sources",
            ZoteroSource("/home/me/Zotero", prefs_file="/home/me/.zotero/zotero/abc.default"),
        )

    A one-off migration that leaves the old filing behind::

        manager.import_source("zotero", collections="ignore")

    A second run adds nothing, because identity and title decide::

        again = manager.import_source("zotero")
        again.added, again.merged      # (0, 7) for a seven-record library
    """

    name = "zotero"

    def __init__(
        self,
        data_directory: str | Path | None = None,
        *,
        prefs_file: str | Path | None = None,
    ) -> None:
        """Point the Source at a Zotero data directory.

        Parameters
        ----------
        data_directory : str or pathlib.Path, optional
            The directory holding ``zotero.sqlite`` and ``storage/``. Defaults to
            ``~/Zotero``, resolved when the library is read.
        prefs_file : str or pathlib.Path, optional
            Zotero's ``prefs.js``, or the profile directory that holds it. Modern Zotero
            keeps the profile outside the data directory, so this is how a Linked
            Attachment Base Directory is found; when it is omitted, ``<data>/prefs.js``
            and ``<data>/../prefs.js`` are tried, in that order.
        """
        self._data_directory = Path(data_directory) if data_directory is not None else None
        self._prefs_file = Path(prefs_file) if prefs_file is not None else None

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

    def read(self) -> SourceReading:
        """Read the whole library.

        Returns
        -------
        SourceReading
            ``records`` holds one entry per ordinary item that carries a title, in library
            and item order. A record carries the item's CSL type, the bibliographic
            substance its fields, creators and tags give it, and the files its attachments
            point at. A stored file is handed over managed so the library copies and
            digests it; a linked file is handed over unmanaged, at its absolute path, with
            its digest. Each note the item carries is a managed Markdown file of its own,
            named after the item's Zotero key. A stand-alone attachment or note — one that
            hangs on no item — is a File record of type ``document``, titled with its file
            name and carrying that file, in the same order. It says ``file_record=True``
            so the import report counts it apart from the items imported; an ordinary
            Zotero ``document`` item is not one.

            ``warnings`` on the reading holds what belongs to no single record: one line
            per item that was skipped, naming its key and the reason — in the trash, under
            a trashed item, or without a title — one line per name that had no CSL
            counterpart, once per library however many items carried it, and, when
            anything was skipped, how many items each reason cost as one closing line. It
            is empty when every item became a record and every name was mapped.

            A warning that is about one record travels on that record's ``warnings``
            instead, naming only the attachment or note it is about and never the item's
            key: the import adds the key it accepts the record under. That covers one line
            per attachment the import could not represent — a URL-only attachment, an
            embedded image, a stored file that is gone, a linked file that cannot be
            resolved or read — so one bad attachment never costs its item, and one line per
            note that carried no text, so an empty note is reported rather than attached as
            an empty file.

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
            (
                items,
                values,
                creators,
                tags,
                attachments,
                notes,
                standalone_attachments,
                standalone_notes,
                collections,
            ) = self._snapshot(path)
        except sqlite3.DatabaseError as error:
            raise ValueError(f"{path} could not be read as a Zotero database ({error})") from error

        records: list[SourceRecord] = []
        warnings: list[str] = []
        skipped: dict[str, int] = {}
        unmapped: set[tuple[int, str, str]] = set()
        reported_images: set[str] = set()
        attached_items: set[int] = set()
        base = _base_attachment_path(self.data_directory, self._prefs_file)
        for row in items:
            item_id = int(row["itemID"])
            key, category, reason, record = self._record(
                row, values, creators, tags, collections, unmapped
            )
            if record is not None:
                files, attachment_warnings = _attachment_files(
                    attachments.get(item_id, []), self.data_directory, base, values, reported_images
                )
                note_files, note_warnings = _note_files(notes.get(item_id, []), key)
                files.extend(note_files)
                records.append(
                    replace(
                        record,
                        files=tuple(files),
                        warnings=(*attachment_warnings, *note_warnings),
                    )
                )
                attached_items.add(item_id)
                continue
            if category is None or reason is None:
                # A child item is not a record of its own; a stand-alone one is a File
                # record. Both reach here with no category: the child stays silent, the
                # stand-alone item is decided below.
                record, file_warnings = self._file_record(
                    row,
                    standalone_attachments.get(item_id),
                    standalone_notes.get(item_id),
                    values,
                    base,
                    reported_images,
                    tuple(collections.get(item_id, ())),
                )
                if record is None:
                    # An item that names no file it could hand over: no record to carry
                    # the line, so the reading keeps it.
                    warnings.extend(file_warnings)
                else:
                    records.append(replace(record, warnings=tuple(file_warnings)))
                continue
            warnings.append(f"{key}: {reason}; skipped")
            skipped[category] = skipped.get(category, 0) + 1
        # An attachment under a child note has no record to join, because #86 makes the
        # note a file on its parent's record. A stand-alone note is a File record itself,
        # but its own children follow the same rule: a mode that names no file still gets
        # its normal line, an embedded image is reported once, and a trashed note's
        # children stay silent with it.
        for parent_id, rows in attachments.items():
            if parent_id in attached_items or not rows:
                continue
            if str(rows[0]["parentTypeName"]) != "note":
                continue
            _, note_warnings = _attachment_files(
                rows, self.data_directory, base, values, reported_images, collect_files=False
            )
            warnings.extend(note_warnings)
        warnings.extend(
            f"library {library_id}: {kind} {name!r} {phrase}"
            for library_id, kind, name, phrase in sorted(
                (library_id, kind, name, _UNMAPPED_PHRASES[kind])
                for library_id, kind, name in unmapped
            )
        )
        if skipped:
            warnings.append(self._summary(skipped))
        return SourceReading(records=tuple(records), warnings=tuple(warnings))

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

    def _snapshot(
        self, path: Path
    ) -> tuple[
        list[sqlite3.Row],
        dict[int, dict[str, str]],
        dict[int, list[_Creator]],
        dict[int, list[str]],
        dict[int, list[sqlite3.Row]],
        dict[int, list[sqlite3.Row]],
        dict[int, sqlite3.Row],
        dict[int, sqlite3.Row],
        dict[int, list[str]],
    ]:
        """Read every item, its metadata and its attachments in one snapshot.

        Parameters
        ----------
        path : pathlib.Path
            The database to read.

        Returns
        -------
        items : list of sqlite3.Row
            One row per item in a non-feed library, with its type, library and trash
            state.
        values : dict
            Item id to Zotero field name to that field's value.
        creators : dict
            Item id to its creator credits, in the order the item lists them.
        tags : dict
            Item id to its tag names, in whatever order the database returned them.
        attachments : dict
            Parent item id to the attachment rows that hang off it, in item order.
        notes : dict
            Parent item id to the note rows that hang off it, in note order.
        standalone_attachments : dict
            Item id to the attachment row of an attachment that hangs on no parent.
        standalone_notes : dict
            Item id to the note row of a note that hangs on no parent.
        collections : dict
            Item id to the full paths of the Collections it is filed in, in path order.
            An item filed in no collection is absent, and a collection in Zotero's trash
            contributes no path.
        """
        uri = f"file:{quote(str(path.resolve()))}?mode=ro"
        connection = sqlite3.connect(uri, uri=True)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA busy_timeout=5000")
            connection.execute("PRAGMA query_only=1")
            # One deferred read transaction: every query below sees the same snapshot, so a
            # writer committing in between cannot separate an item from its metadata.
            connection.execute("BEGIN")
            items = list(connection.execute(_ITEMS))
            values: dict[int, dict[str, str]] = {}
            for row in connection.execute(_ITEM_DATA):
                value = _optional(row["value"])
                if value is not None:
                    values.setdefault(int(row["itemID"]), {})[str(row["fieldName"])] = value
            creators: dict[int, list[_Creator]] = {}
            for row in connection.execute(_CREATORS):
                creators.setdefault(int(row["itemID"]), []).append(
                    (
                        str(row["creatorType"]),
                        _optional(row["firstName"]),
                        _optional(row["lastName"]),
                        int(row["fieldMode"] or 0),
                    )
                )
            tags: dict[int, list[str]] = {}
            for row in connection.execute(_TAGS):
                tags.setdefault(int(row["itemID"]), []).append(str(row["name"]))
            attachments: dict[int, list[sqlite3.Row]] = {}
            for row in connection.execute(_ATTACHMENTS):
                attachments.setdefault(int(row["parentItemID"]), []).append(row)
            notes: dict[int, list[sqlite3.Row]] = {}
            for row in connection.execute(_ITEM_NOTES):
                notes.setdefault(int(row["parentItemID"]), []).append(row)
            standalone_attachments: dict[int, sqlite3.Row] = {}
            for row in connection.execute(_STANDALONE_ATTACHMENTS):
                standalone_attachments[int(row["itemID"])] = row
            standalone_notes: dict[int, sqlite3.Row] = {}
            for row in connection.execute(_STANDALONE_NOTES):
                standalone_notes[int(row["itemID"])] = row
            collections: dict[int, list[str]] = {}
            for row in connection.execute(_COLLECTIONS):
                collections.setdefault(int(row["itemID"]), []).append(str(row["path"]))
            return (
                items,
                values,
                creators,
                tags,
                attachments,
                notes,
                standalone_attachments,
                standalone_notes,
                collections,
            )
        finally:
            connection.close()

    def _record(
        self,
        row: sqlite3.Row,
        values: dict[int, dict[str, str]],
        creators: dict[int, list[_Creator]],
        tags: dict[int, list[str]],
        collections: dict[int, list[str]],
        unmapped: set[tuple[int, str, str]],
    ) -> tuple[str, str | None, str | None, SourceRecord | None]:
        """Decide what one item becomes: a record, a reported skip, or nothing.

        Parameters
        ----------
        row : sqlite3.Row
            One row of :data:`_ITEMS`.
        values : dict
            Item id to Zotero field name to that field's value.
        creators : dict
            Item id to its creator credits.
        tags : dict
            Item id to its tag names.
        collections : dict
            Item id to the full paths of the Collections it is filed in.
        unmapped : set
            The library-scoped names that had no CSL counterpart, which this method adds
            to; the caller reports the set once at the end of the read.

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
        if type_name in NON_RECORDS:
            return key, None, None, None

        library_id = int(row["libraryID"])
        item_id = int(row["itemID"])
        fields, unnamed_fields = _mapped_fields(values.get(item_id, {}))
        unmapped.update((library_id, "field", name) for name in unnamed_fields)
        title = str(fields.get("title", "")).strip()
        if not title:
            return key, "untitled", "no title", None
        fields["title"] = title
        names, unnamed_creators = _creator_names(creators.get(item_id, []))
        unmapped.update((library_id, "creator type", name) for name in unnamed_creators)
        fields.update(names)
        keyword = _keyword(tags.get(item_id, []))
        if keyword:
            fields["keyword"] = keyword
        csl_type = ITEM_TYPES.get(type_name)
        if csl_type is None:
            csl_type = FALLBACK_TYPE
            unmapped.add((library_id, "item type", type_name))
        return (
            key,
            None,
            None,
            SourceRecord(
                fields=fields,
                source=self.name,
                type=csl_type,
                collections=tuple(collections.get(item_id, ())),
            ),
        )

    def _file_record(
        self,
        row: sqlite3.Row,
        attachment_row: sqlite3.Row | None,
        note_row: sqlite3.Row | None,
        values: dict[int, dict[str, str]],
        base_attachment_path: Path | None,
        reported_images: set[str],
        collections: tuple[str, ...],
    ) -> tuple[SourceRecord | None, list[str]]:
        """Turn a stand-alone attachment or note into a File record of its own.

        ADR-0018: the record has the CSL type ``document``, the file name as its title and
        no other bibliographic field, and the file it names as its Attachment. The key is
        left to the library, so the ordinary key function and ``ensure_unique`` decide it.

        Parameters
        ----------
        row : sqlite3.Row
            One row of :data:`_ITEMS`, already known not to be trashed.
        attachment_row : sqlite3.Row or None
            The item's :data:`_STANDALONE_ATTACHMENTS` row, or ``None`` when the item is
            not a stand-alone attachment.
        note_row : sqlite3.Row or None
            The item's :data:`_STANDALONE_NOTES` row, or ``None``.
        values : dict
            Item id to Zotero field name to value, for the URL a URL-only attachment is
            named by in the report.
        base_attachment_path : pathlib.Path or None
            The base attachment path a relative linked file resolves against.
        reported_images : set of str
            Attachment keys whose embedded image was already reported.
        collections : tuple of str
            The full paths of the Collections this item is filed in. Zotero forbids a
            child item any membership of its own, so every membership here is the
            stand-alone item's own.

        Returns
        -------
        record : SourceRecord or None
            The File record, or ``None`` when the item yields no file it could carry: an
            embedded image, an unknown link mode, a URL-only attachment, a stored or
            linked file that is gone, and a note with no text. ADR-0018 makes the file the
            record's Attachment, so an item that names no file it can hand over is
            reported and left out rather than invented as a file-less record.
        warnings : list of str
            One line per file the item names but could not hand over, one line for a mode
            that names no file (a URL-only attachment, an embedded image), and a note's
            own line when it has no text. The children of a stand-alone note are reported
            by the caller, not here.
        """
        key = str(row["itemKey"])
        if note_row is not None:
            note_files, note_warnings = _note_files([note_row], key)
            if not note_files:
                return None, note_warnings
            return (
                self._file_record_of(note_files[0].name, (note_files[0],), collections),
                note_warnings,
            )
        if attachment_row is None:
            return None, []

        source_file, warnings = _attachment_file(
            attachment_row, self.data_directory, base_attachment_path, values, reported_images
        )
        if source_file is None:
            return None, warnings
        assert source_file.path is not None
        return self._file_record_of(source_file.path.name, (source_file,), collections), warnings

    def _file_record_of(
        self, title: str, files: tuple[SourceFile, ...], collections: tuple[str, ...]
    ) -> SourceRecord:
        """Build the one shape a File record has: ``document``, titled with its file.

        Parameters
        ----------
        title : str
            The file name the record is titled with.
        files : tuple of SourceFile
            The file the record carries, which is what makes it a File record.
        collections : tuple of str
            The full paths of the Collections the record is filed in.

        Returns
        -------
        SourceRecord
            The record to hand to the import, which decides its key.
        """
        return SourceRecord(
            fields={"title": title},
            source=self.name,
            type="document",
            file_record=True,
            files=files,
            collections=collections,
        )


def _mapped_fields(values: dict[str, str]) -> tuple[dict[str, Any], set[str]]:
    """Map one item's stored fields onto CSL fields.

    Parameters
    ----------
    values : dict
        Zotero field name to value, as ``itemData`` stores them.

    Returns
    -------
    fields : dict
        CSL fields. An empty value is left out rather than stored as an empty string.
    unmapped : set of str
        The field names that have no CSL counterpart. A name in the date path or in
        :data:`FIELDS` counts as mapped even when its value does not parse.
    """
    fields: dict[str, Any] = {}
    unmapped: set[str] = set()
    for name, value in values.items():
        text = value.strip()
        if not text:
            continue
        if name in DATE_FIELDS:
            parts = date_parts(text)
            if parts:
                fields.setdefault("issued", {"date-parts": parts})
            continue
        if name == ACCESS_DATE:
            parts = date_parts(text)
            if parts:
                fields.setdefault("accessed", {"date-parts": parts})
            continue
        field = FIELDS.get(name)
        if field is None:
            unmapped.add(name)
            continue
        fields.setdefault(field, _without_doi_prefix(text) if field == "URL" else text)
    return fields, unmapped


def _without_doi_prefix(text: str) -> str:
    """A URL with Zotero's ``doi:`` prefix taken off, so CSL gets a URL."""
    return text[len("doi:") :].strip() if text.lower().startswith("doi:") else text


def _creator_names(
    credits: list[_Creator],
) -> tuple[dict[str, list[dict[str, str]]], set[str]]:
    """Map one item's creator credits onto CSL name variables.

    Parameters
    ----------
    credits : list of tuple
        Creator type, given name, family name and Zotero's single-field flag, in the order
        the item lists them.

    Returns
    -------
    names : dict
        CSL name variable to the names in it, in the item's order.
    unmapped : set of str
        The creator types that have no CSL name variable. A creator with no text at all
        is skipped rather than reported: Zotero stores that for an empty credit.
    """
    names: dict[str, list[dict[str, str]]] = {}
    unmapped: set[str] = set()
    for creator_type, first_name, last_name, field_mode in credits:
        name = _name(first_name, last_name, field_mode)
        if name is None:
            continue
        variable = CREATOR_TYPES.get(creator_type)
        if variable is None:
            variable = FALLBACK_CREATOR
            unmapped.add(creator_type)
        names.setdefault(variable, []).append(name)
    return names, unmapped


def _name(first_name: str | None, last_name: str | None, field_mode: int) -> dict[str, str] | None:
    """One creator as a CSL name, split or whole as Zotero stored it."""
    given = (first_name or "").strip()
    family = (last_name or "").strip()
    if field_mode == 1:
        return {"literal": family} if family else None
    name = {}
    if family:
        name["family"] = family
    if given:
        name["given"] = given
    return name or None


def _keyword(names: list[str]) -> str:
    """An item's tags as one CSL keyword string, deduplicated and sorted by name."""
    return ", ".join(sorted(dict.fromkeys(names), key=str.casefold))


def _optional(value: object) -> str | None:
    """A database column as text, or ``None`` when SQLite returned no value."""
    return None if value is None else str(value)


def _attachment_file(
    row: sqlite3.Row,
    data_directory: Path,
    base_attachment_path: Path | None,
    values: dict[int, dict[str, str]],
    reported_images: set[str],
) -> tuple[SourceFile | None, list[str]]:
    """What one attachment row hands over: at most one file, and what to report.

    Zotero's ``linkMode`` decides it: a stored file becomes a managed
    :class:`~pyrefman.core.importing.SourceFile`, a linked file an unmanaged one, and every
    mode that yields no file yields one report line instead. This is the one dispatch: a
    row reached through a parent item and a stand-alone row that becomes a File record are
    read the same way, so the two cannot drift apart.

    Parameters
    ----------
    row : sqlite3.Row
        One row of :data:`_ATTACHMENTS` or :data:`_STANDALONE_ATTACHMENTS`, already known
        not to be trashed.
    data_directory : pathlib.Path
        The Zotero data directory, which holds ``storage/``.
    base_attachment_path : pathlib.Path or None
        The ``baseAttachmentPath`` pref, or ``None`` when none can be found.
    values : dict
        Item id to Zotero field name to value, so a URL-only attachment can name its URL.
    reported_images : set of str
        Attachment keys whose embedded image was already reported. Zotero repeats the
        file name ``image.png`` across notes, so the key rather than the name deduplicates.

    Returns
    -------
    source_file : SourceFile or None
        The file the row names, or ``None`` when its mode names no file or the file it
        names cannot be read.
    warnings : list of str
        One line per reason this row contributed no file: a file that is missing or
        unreadable, a snapshot whose other assets were not copied, a URL-only attachment, an
        embedded image, or a link mode Zotero does not have.
    """
    key = str(row["itemKey"])
    mode = int(row["linkMode"] or 0)
    if mode == _IMPORTED_FILE or mode == _IMPORTED_URL:
        source_file, line = _stored_file(row, data_directory)
        if source_file is None:
            return None, [line] if line is not None else []
        assert source_file.path is not None
        if mode == _IMPORTED_URL and _has_snapshot_assets(source_file.path):
            line = (
                f"attachment {key}: snapshot: only {source_file.path.name} copied; "
                "the snapshot's other assets were not copied"
            )
            return source_file, [line]
        return source_file, []
    if mode == _LINKED_FILE:
        source_file, line = _linked_file(row, base_attachment_path)
        return source_file, [line] if line is not None else []
    if mode == _LINKED_URL:
        return None, [_url_only_warning(row, values)]
    if mode == _EMBEDDED_IMAGE:
        line = _embedded_image_warning(row, reported_images)
        return None, [line] if line is not None else []
    return None, [f"attachment {key}: unknown link mode {mode}"]


def _attachment_files(
    rows: list[sqlite3.Row],
    data_directory: Path,
    base_attachment_path: Path | None,
    values: dict[int, dict[str, str]],
    reported_images: set[str],
    *,
    collect_files: bool = True,
) -> tuple[list[SourceFile], list[str]]:
    """Turn one parent's attachment rows into Source files and report lines.

    Each row goes through :func:`_attachment_file`, which dispatches on Zotero's
    ``linkMode`` and reports a row that contributes no file. A trashed attachment, one
    whose parent is trashed, and one whose note-then-item chain is trashed are silently
    absent: #83 already owns that rule.

    Parameters
    ----------
    rows : list of sqlite3.Row
        The rows :data:`_ATTACHMENTS` returned for one parent item.
    data_directory : pathlib.Path
        The Zotero data directory, which holds ``storage/``.
    base_attachment_path : pathlib.Path or None
        The ``baseAttachmentPath`` pref, or ``None`` when none can be found.
    values : dict
        Item id to Zotero field name to value, so a URL-only attachment can name its URL.
    reported_images : set of str
        Attachment keys whose embedded image was already reported. Zotero repeats the
        file name ``image.png`` across notes, so the key rather than the name deduplicates.
    collect_files : bool, optional
        Whether the files are returned. ``False`` reports a note's children without
        handing their bytes on, because #86 owns those files. Default ``True``.

    Returns
    -------
    files : list of SourceFile
        The files the record owns, in attachment order. Empty when ``collect_files`` is
        ``False``.
    warnings : list of str
        One line per attachment that contributed no file.
    """
    files: list[SourceFile] = []
    warnings: list[str] = []
    for row in rows:
        if row["trashed"] or row["parentTrashed"] or row["grandparentTrashed"]:
            continue
        source_file, lines = _attachment_file(
            row, data_directory, base_attachment_path, values, reported_images
        )
        warnings.extend(lines)
        if source_file is not None and collect_files:
            files.append(source_file)
    return files, warnings


def _note_files(rows: list[sqlite3.Row], parent_key: str) -> tuple[list[SourceFile], list[str]]:
    """Convert one parent's notes into Markdown files and report lines.

    Each note's HTML is converted whole, as Zotero stored it: the wrapper ``div`` around
    the text costs nothing, because a ``div`` becomes a paragraph break and the document is
    stripped at the end. The ``title`` column is never read — Zotero keeps the note's first
    120 characters there for its own item list, not the note. A note with no text, such as
    the default note a new one starts as, is never written as an empty file; it is
    reported instead. A trashed note is silently absent, the way a trashed attachment is.
    Neither consumes a number, because the number counts the notes that became a file.

    Parameters
    ----------
    rows : list of sqlite3.Row
        The rows :data:`_ITEM_NOTES` returned for one parent item, in note order.
    parent_key : str
        The Zotero key of the item the notes hang on, which names their files.

    Returns
    -------
    files : list of SourceFile
        One managed file per note that has text, named ``<parent_key>-note.md`` for the
        first note written and ``<parent_key>-note-<n>.md`` for the *n*-th. The number
        counts the notes that became a file, so a trashed or empty note consumes none:
        the first note written is always the unnumbered one, however many notes before it
        Zotero stored without text.
    warnings : list of str
        One line per note that carried no text.
    """
    files: list[SourceFile] = []
    warnings: list[str] = []
    written = 0
    for row in rows:
        if row["trashed"]:
            continue
        markdown = markdownify(str(row["note"] or ""))
        if not markdown.strip():
            warnings.append(f"note {row['itemKey']}: no text; skipped")
            continue
        written += 1
        name = f"{parent_key}-note.md" if written == 1 else f"{parent_key}-note-{written}.md"
        files.append(SourceFile(name=name, content=markdown.encode()))
    return files, warnings


def _stored_file(row: sqlite3.Row, data_directory: Path) -> tuple[SourceFile | None, str | None]:
    """Resolve a stored ``storage:<leaf>`` path and hand the file over managed.

    Parameters
    ----------
    row : sqlite3.Row
        One attachment row.
    data_directory : pathlib.Path
        The Zotero data directory holding ``storage/``.

    Returns
    -------
    source_file : SourceFile or None
        The managed file when it exists, else ``None``.
    warning : str or None
        Why no file was handed over, or ``None`` when it was and when the leaf is one of
        Zotero's own ``.zotero*`` files, which are not attachments at all.
    """
    key = str(row["itemKey"])
    if not _STORAGE_KEY.match(key):
        return None, f"attachment {key}: invalid key"
    stored = _optional(row["path"])
    if not stored:
        return None, f"attachment {key}: no stored path"
    if not stored.startswith(_STORAGE_PREFIX):
        return None, f"attachment {key}: invalid stored path ({stored})"
    leaf = stored[len(_STORAGE_PREFIX) :]
    if not leaf:
        return None, f"attachment {key}: no stored path"
    if "/" in leaf or "\\" in leaf:
        return None, f"attachment {key}: invalid stored path ({leaf})"
    if leaf.startswith(".zotero"):
        return None, None
    location = Path(data_directory) / "storage" / key / leaf
    if not location.is_file():
        return None, f"attachment {key}: file missing ({leaf})"
    return SourceFile(path=location), None


def _has_snapshot_assets(entry: Path) -> bool:
    """Whether a stored URL snapshot holds anything besides its entry file.

    Zotero copies a snapshot as a whole directory, while ``attach()`` copies one file.
    The warning is only honest when there really is a second asset, so a snapshot that
    holds nothing but the entry file is silent.

    Parameters
    ----------
    entry : pathlib.Path
        The snapshot's entry file, ``<data>/storage/<key>/<leaf>``.

    Returns
    -------
    bool
        ``True`` when the entry's folder holds another file that is not Zotero's own.
    """
    try:
        siblings = list(entry.parent.iterdir())
    except OSError:
        return False
    return any(
        sibling.name != entry.name and not sibling.name.startswith(".zotero")
        for sibling in siblings
    )


def _linked_file(
    row: sqlite3.Row, base_attachment_path: Path | None
) -> tuple[SourceFile | None, str | None]:
    """Record a linked file where it lies, with the digest of its bytes.

    Parameters
    ----------
    row : sqlite3.Row
        One attachment row whose ``linkMode`` is ``2``.
    base_attachment_path : pathlib.Path or None
        The base attachment path a relative ``attachments:`` path resolves against.

    Returns
    -------
    source_file : SourceFile or None
        The unmanaged file, at its absolute path and with its sha256, or ``None`` when
        the path cannot be resolved or the file cannot be read.
    warning : str or None
        Why no file was handed over.
    """
    key = str(row["itemKey"])
    stored = _optional(row["path"])
    location = _resolve_linked(stored, base_attachment_path)
    if location is None or not location.is_file():
        return None, f"attachment {key}: linked file not found ({stored or ''})"
    try:
        digest = _digest(location)
    except OSError:
        return None, f"attachment {key}: linked file not found ({stored or ''})"
    return SourceFile(path=location, managed=False, sha256=digest), None


def _resolve_linked(stored: str | None, base_attachment_path: Path | None) -> Path | None:
    """The absolute path a linked attachment's ``path`` column names, or ``None``.

    A plain path is taken as it was stored: Zotero writes an absolute path there. An
    ``attachments:<rel>`` path is joined to the base attachment path and refused when no
    pref names one or the result climbs out of it, because inventing an absolute path
    would point the record at a file nobody chose.

    Parameters
    ----------
    stored : str or None
        The ``path`` column of a linked-file attachment.
    base_attachment_path : pathlib.Path or None
        The base attachment path pref, or ``None``.

    Returns
    -------
    pathlib.Path or None
        The path to check for a file, or ``None`` when it cannot be resolved.
    """
    if not stored:
        return None
    if not stored.startswith(_ATTACHMENTS_PREFIX):
        return Path(stored)
    if base_attachment_path is None:
        return None
    relative = stored[len(_ATTACHMENTS_PREFIX) :]
    candidate = base_attachment_path / relative
    try:
        candidate.resolve().relative_to(base_attachment_path.resolve())
    except ValueError:
        return None
    return candidate


def _url_only_warning(row: sqlite3.Row, values: dict[int, dict[str, str]]) -> str:
    """The report line for a ``linked_url`` attachment, naming its URL when it has one."""
    url = values.get(int(row["itemID"]), {}).get("url", "")
    return f"attachment {row['itemKey']}: URL only ({url})"


def _embedded_image_warning(row: sqlite3.Row, reported: set[str]) -> str | None:
    """The report line for an embedded image, once per attachment key.

    Parameters
    ----------
    row : sqlite3.Row
        One attachment row.
    reported : set of str
        Attachment keys already reported, which this function adds to.

    Returns
    -------
    str or None
        The line for the first occurrence of this key, otherwise ``None``; also ``None``
        for a trashed attachment, one under a trashed parent, or one whose note sits under
        a trashed item.
    """
    if row["trashed"] or row["parentTrashed"] or row["grandparentTrashed"]:
        return None
    key = str(row["itemKey"])
    if key in reported:
        return None
    reported.add(key)
    return f"attachment {key}: embedded image skipped"


def _base_attachment_path(data_directory: Path, prefs_file: Path | None = None) -> Path | None:
    """The ``baseAttachmentPath`` pref a relative linked attachment resolves against.

    The pref lives in Zotero's profile ``prefs.js``, not in the data directory: modern
    Zotero keeps the profile apart, so a caller names the file (or its profile directory)
    explicitly. Without one, the data directory's own ``prefs.js`` and then its parent's
    are tried, because the legacy ``-datadir <profile>`` layout keeps the database in
    ``<profile>/zotero/`` and the prefs one level up. A database alone cannot resolve a
    relative path, so every miss is simply ``None``.

    Parameters
    ----------
    data_directory : pathlib.Path
        The Zotero data directory holding ``storage/``.
    prefs_file : pathlib.Path or None, optional
        A ``prefs.js`` or the profile directory that holds one, given by the caller.

    Returns
    -------
    pathlib.Path or None
        The configured base path, or ``None`` when no non-empty pref names one.
    """
    if prefs_file is not None:
        candidates = [prefs_file / "prefs.js" if prefs_file.is_dir() else prefs_file]
    else:
        candidates = [Path(data_directory) / "prefs.js", Path(data_directory).parent / "prefs.js"]
    for candidate in candidates:
        if not candidate.is_file():
            continue
        try:
            text = candidate.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        value = _pref_value(text, _BASE_ATTACHMENT_PREF)
        if value:
            return Path(value)
    return None


def _pref_value(text: str, name: str) -> str | None:
    """The last value a ``prefs.js`` gives one pref, decoded as a JS string.

    Parameters
    ----------
    text : str
        The whole ``prefs.js``.
    name : str
        The pref's full name, such as ``extensions.zotero.baseAttachmentPath``.

    Returns
    -------
    str or None
        The value, or ``None`` when the file never names the pref or its literal cannot
        be decoded.
    """
    found: str | None = None
    for match in _PREF_LINE.finditer(text):
        if match.group(1) != name:
            continue
        try:
            value = json.loads(match.group(2))
        except json.JSONDecodeError:
            continue
        if isinstance(value, str):
            found = value
    return found


def _digest(path: Path) -> str:
    """sha256 of a file, read in chunks so a large PDF never lands in memory."""
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()
