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

import sqlite3
from pathlib import Path
from typing import Any
from urllib.parse import quote

from pyrefman.core.importing import SourceRecord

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

#: One creator credit as the creator query returns it: type, given name, family name and
#: Zotero's single-field flag.
_Creator = tuple[str, str | None, str | None, int]


class ZoteroSource:
    """Reads every item of every non-feed library as a CSL record with its files.

    This is the metadata slice of a Zotero import: it decides which libraries and which
    items become records, maps the bibliographic substance of each one, and hands what it
    could not represent to the report. Attachments and notes are not read here and a
    record carries no files yet; collections are #88's and reach this Source through the
    model's own field rather than through the CSL fields.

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
            One per ordinary item that carries a title, in library and item order. A record
            carries the item's CSL type and the bibliographic substance its fields,
            creators and tags give it; an item type or field with no CSL counterpart is
            reported rather than dropped.
        warnings : list of str
            One line per item that was skipped, naming its key and the reason: in the
            trash, under a trashed item, or without a title. Then one line per name that
            had no CSL counterpart, once per library however many items carried it. When
            anything was skipped, how many items each reason cost follows as one closing
            line. Empty when every item became a record and every name was mapped.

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
            items, values, creators, tags = self._snapshot(path)
        except sqlite3.DatabaseError as error:
            raise ValueError(f"{path} could not be read as a Zotero database ({error})") from error

        records: list[SourceRecord] = []
        warnings: list[str] = []
        skipped: dict[str, int] = {}
        unmapped: set[tuple[int, str, str]] = set()
        for row in items:
            key, category, reason, record = self._record(row, values, creators, tags, unmapped)
            if record is not None:
                records.append(record)
                continue
            if category is None or reason is None:
                continue
            warnings.append(f"{key}: {reason}; skipped")
            skipped[category] = skipped.get(category, 0) + 1
        warnings.extend(
            f"library {library_id}: {kind} {name!r} {phrase}"
            for library_id, kind, name, phrase in sorted(
                (library_id, kind, name, _UNMAPPED_PHRASES[kind])
                for library_id, kind, name in unmapped
            )
        )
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

    def _snapshot(
        self, path: Path
    ) -> tuple[
        list[sqlite3.Row],
        dict[int, dict[str, str]],
        dict[int, list[_Creator]],
        dict[int, list[str]],
    ]:
        """Read every item and its metadata in one snapshot.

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
            return items, values, creators, tags
        finally:
            connection.close()

    def _record(
        self,
        row: sqlite3.Row,
        values: dict[int, dict[str, str]],
        creators: dict[int, list[_Creator]],
        tags: dict[int, list[str]],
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
        return key, None, None, SourceRecord(fields=fields, source=self.name, type=csl_type)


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
