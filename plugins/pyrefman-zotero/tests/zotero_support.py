"""A synthetic Zotero data directory the library tests read, and the helpers they share.

The tables and rows mirror ``sources/zotero/resource/schema/userdata.sql`` and the seed IDs
in ``system-107.sql``: a personal, a group, a publications and a feed library, an ordinary
item in the first three, a trashed book with a child attachment, and an item without a
title. The database is never Zotero's own, and every row here is a literal a test asserts
against rather than a value it recomputes.

Only the tables the reader joins are created; a foreign key needs its combined table even
where the reader queries the plain one, so both spellings exist.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from pyrefman_zotero import ZoteroSource

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

#: The schema, in the shape Zotero's own ``userdata`` file creates it. Columns a reader
#: never names are left out on purpose: SQLite does not mind, and drift is what the reader
#: has to survive anyway.
_SCHEMA = """
CREATE TABLE libraries (
    libraryID INTEGER PRIMARY KEY,
    type TEXT NOT NULL,
    editable INT NOT NULL,
    filesEditable INT NOT NULL,
    version INT NOT NULL DEFAULT 0,
    storageVersion INT NOT NULL DEFAULT 0,
    archived INT NOT NULL DEFAULT 0
);
CREATE TABLE groups (
    groupID INTEGER PRIMARY KEY,
    libraryID INT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    version INT NOT NULL
);
CREATE TABLE feeds (
    libraryID INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    refreshInterval INT NOT NULL
);
CREATE TABLE itemTypes (
    itemTypeID INTEGER PRIMARY KEY,
    typeName TEXT,
    display INT DEFAULT 1
);
CREATE TABLE itemTypesCombined (
    itemTypeID INTEGER PRIMARY KEY,
    typeName TEXT NOT NULL,
    custom INT NOT NULL
);
CREATE TABLE fields (
    fieldID INTEGER PRIMARY KEY,
    fieldName TEXT
);
CREATE TABLE fieldsCombined (
    fieldID INTEGER PRIMARY KEY,
    fieldName TEXT NOT NULL,
    custom INT NOT NULL
);
CREATE TABLE baseFieldMappingsCombined (
    itemTypeID INT NOT NULL,
    baseFieldID INT NOT NULL,
    fieldID INT NOT NULL,
    PRIMARY KEY (itemTypeID, baseFieldID, fieldID)
);
CREATE TABLE items (
    itemID INTEGER PRIMARY KEY,
    itemTypeID INT NOT NULL,
    libraryID INT NOT NULL,
    key TEXT NOT NULL,
    dateAdded TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    dateModified TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    version INT NOT NULL DEFAULT 0,
    UNIQUE (libraryID, key)
);
CREATE TABLE itemData (
    itemID INT NOT NULL,
    fieldID INT NOT NULL,
    valueID INT NOT NULL,
    PRIMARY KEY (itemID, fieldID)
);
CREATE TABLE itemDataValues (
    valueID INTEGER PRIMARY KEY,
    value UNIQUE,
    valueNormalized TEXT
);
CREATE TABLE deletedItems (
    itemID INTEGER PRIMARY KEY,
    dateDeleted TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE itemAttachments (
    itemID INTEGER PRIMARY KEY,
    parentItemID INT,
    linkMode INT,
    contentType TEXT,
    path TEXT
);
CREATE TABLE itemNotes (
    itemID INTEGER PRIMARY KEY,
    parentItemID INT,
    note TEXT,
    title TEXT
);
CREATE TABLE creatorTypes (
    creatorTypeID INTEGER PRIMARY KEY,
    creatorType TEXT NOT NULL
);
CREATE TABLE itemTypeCreatorTypes (
    itemTypeID INT NOT NULL,
    creatorTypeID INT NOT NULL,
    primaryField INT NOT NULL DEFAULT 0,
    PRIMARY KEY (itemTypeID, creatorTypeID)
);
CREATE TABLE creators (
    creatorID INTEGER PRIMARY KEY,
    firstName TEXT,
    lastName TEXT,
    fieldMode INT DEFAULT 0,
    firstNameNormalized TEXT,
    lastNameNormalized TEXT,
    UNIQUE (lastName, firstName, fieldMode)
);
CREATE TABLE itemCreators (
    itemID INT NOT NULL,
    creatorID INT NOT NULL,
    creatorTypeID INT NOT NULL DEFAULT 1,
    orderIndex INT NOT NULL DEFAULT 0,
    PRIMARY KEY (itemID, creatorID, creatorTypeID, orderIndex),
    UNIQUE (itemID, orderIndex)
);
CREATE TABLE tags (
    tagID INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    nameNormalized TEXT
);
CREATE TABLE itemTags (
    itemID INT NOT NULL,
    tagID INT NOT NULL,
    type INT NOT NULL,
    PRIMARY KEY (itemID, tagID)
);
CREATE TABLE collections (
    collectionID INTEGER PRIMARY KEY,
    collectionName TEXT NOT NULL,
    parentCollectionID INT DEFAULT NULL,
    libraryID INT NOT NULL,
    key TEXT NOT NULL,
    UNIQUE (libraryID, key)
);
CREATE TABLE collectionItems (
    collectionID INT NOT NULL,
    itemID INT NOT NULL,
    orderIndex INT NOT NULL DEFAULT 0,
    PRIMARY KEY (collectionID, itemID)
);
"""

#: System item types (``system-107.sql:1,2,4,14,17,33,34``), with the ``display`` flag
#: Zotero gives the child types.
_ITEM_TYPES = """INSERT INTO itemTypes (itemTypeID, typeName, display) VALUES
  (1, 'note', 0), (2, 'book', 1), (4, 'journalArticle', 1), (14, 'attachment', 0),
  (17, 'case', 1), (27, 'annotation', 0), (33, 'conferencePaper', 1), (34, 'document', 1)
"""

_ITEM_TYPES_COMBINED = """INSERT INTO itemTypesCombined (itemTypeID, typeName, custom) VALUES
  (1, 'note', 0), (2, 'book', 0), (4, 'journalArticle', 0), (14, 'attachment', 0),
  (17, 'case', 0), (27, 'annotation', 0), (33, 'conferencePaper', 0), (34, 'document', 0)
"""

#: ``system-107.sql:128-131`` and ``:771-773``: ``title`` is 110, and case, statute and
#: email store theirs in a specific field that the combined table maps onto the base one.
_FIELDS = """INSERT INTO fields (fieldID, fieldName) VALUES
  (110, 'title'), (111, 'caseName'), (112, 'nameOfAct'), (113, 'subject')
"""

_FIELDS_COMBINED = """INSERT INTO fieldsCombined (fieldID, fieldName, custom) VALUES
  (110, 'title', 0), (111, 'caseName', 0), (112, 'nameOfAct', 0), (113, 'subject', 0)
"""

_MAPPINGS = """INSERT INTO baseFieldMappingsCombined (itemTypeID, baseFieldID, fieldID) VALUES
  (17, 110, 111), (15, 110, 112), (29, 110, 113)
"""


def database(data_directory: Path) -> Path:
    """The Zotero database file of a data directory.

    Parameters
    ----------
    data_directory : pathlib.Path
        The directory Zotero keeps its database and ``storage/`` in.

    Returns
    -------
    pathlib.Path
        ``<data_directory>/zotero.sqlite``.
    """
    return Path(data_directory) / "zotero.sqlite"


def create_database(root: Path) -> Path:
    """Create a Zotero database with its tables and no rows, and return its directory.

    A library with nothing in it is the case that proves a read reports nothing rather
    than reporting a count of zero.

    Parameters
    ----------
    root : pathlib.Path
        The directory to create the data directory in. It is created if missing.

    Returns
    -------
    pathlib.Path
        The data directory, holding an empty ``zotero.sqlite``.
    """
    data_directory = Path(root)
    data_directory.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database(data_directory))
    try:
        connection.executescript(_SCHEMA)
        connection.commit()
    finally:
        connection.close()
    return data_directory


def build_data_directory(root: Path) -> Path:
    """Create a synthetic Zotero data directory and return it.

    The result is a database holding a personal, a group, a publications and a feed
    library, plus the ``storage/`` tree of the item that owns a stored attachment. What a
    test then asserts on is fixed by the rows below: ``AAAA1111``, ``DDDD4444``,
    ``GGGG7777`` and ``NNNN8888`` are the records, ``BBBB2222`` is trashed, ``CCCC3333``
    is its child, ``EEEE5555`` is a feed item titled ``A Nature Article`` and ``FFFF6666``
    has no title.

    Parameters
    ----------
    root : pathlib.Path
        The directory to create the data directory in. It is created if missing.

    Returns
    -------
    pathlib.Path
        The data directory, holding ``zotero.sqlite`` and ``storage/``.
    """
    data_directory = create_database(root)
    connection = sqlite3.connect(database(data_directory))
    try:
        # libraryID 1 is the user's own, 4 the publications library (schema.js:3050-3051),
        # 3 a group and 5 a feed, whose items sit in `items` like any other.
        connection.executescript(
            "INSERT INTO libraries (libraryID, type, editable, filesEditable) VALUES"
            " (1, 'user', 1, 1), (4, 'publications', 1, 1), (3, 'group', 1, 1),"
            " (5, 'feed', 0, 0)"
        )
        connection.executescript(
            "INSERT INTO groups VALUES (1, 3, 'Lesekreis', '', 0);"
            "INSERT INTO feeds VALUES (5, 'Nature', 'https://example.invalid/nature', 30)"
        )
        connection.executescript(_ITEM_TYPES)
        connection.executescript(_ITEM_TYPES_COMBINED)
        connection.executescript(_FIELDS)
        connection.executescript(_FIELDS_COMBINED)
        connection.executescript(_MAPPINGS)
        connection.executescript(
            "INSERT INTO items (itemID, itemTypeID, libraryID, key) VALUES"
            " (1, 4, 1, 'AAAA1111'),"
            " (2, 2, 1, 'BBBB2222'),"
            " (3, 14, 1, 'CCCC3333'),"
            " (4, 33, 3, 'DDDD4444'),"
            " (5, 4, 5, 'EEEE5555'),"
            " (6, 4, 1, 'FFFF6666'),"
            " (7, 17, 1, 'GGGG7777'),"
            " (8, 34, 4, 'NNNN8888')"
        )
        connection.executescript(
            "INSERT INTO itemAttachments (itemID, parentItemID, linkMode, contentType, path)"
            " VALUES (3, 2, 0, 'application/pdf', 'storage:paper.pdf')"
        )
        connection.executescript(
            "INSERT INTO itemDataValues (valueID, value) VALUES"
            " (10, 'On the Origin of Species'), (12, 'A Conference Paper'),"
            " (13, 'Marbury v. Madison'), (14, 'A Datasheet'), (15, 'A Nature Article')"
        )
        connection.executescript(
            "INSERT INTO itemData (itemID, fieldID, valueID) VALUES"
            " (1, 110, 10), (4, 110, 12), (5, 110, 15), (7, 111, 13), (8, 110, 14)"
        )
        connection.executescript("INSERT INTO deletedItems (itemID) VALUES (2)")
        connection.commit()
    finally:
        connection.close()
    storage_attachment(data_directory, "CCCC3333", "paper.pdf").write_bytes(b"%PDF paper")
    return data_directory


def storage_attachment(data_directory: Path, item_key: str, name: str) -> Path:
    """The path of a stored file, ``<dataDir>/storage/<ITEMKEY>/<filename>``.

    The file is not created; the tree is.

    Parameters
    ----------
    data_directory : pathlib.Path
        The directory Zotero keeps ``storage/`` in.
    item_key : str
        The eight-character key of the item that owns the file.
    name : str
        The file name inside that item's storage folder.

    Returns
    -------
    pathlib.Path
        Where the file would sit.
    """
    folder = Path(data_directory) / "storage" / item_key
    folder.mkdir(parents=True, exist_ok=True)
    return folder / name


def add_item(
    data_directory: Path,
    *,
    item_id: int,
    key: str,
    item_type: int,
    type_name: str,
    title: str | None = None,
    library_id: int = 1,
    parent_item_id: int | None = None,
) -> None:
    """Add one item and its title to a built data directory.

    A type name the table of CSL types does not know is inserted as a custom type, with a
    thousand-range id, which is where Zotero starts user-defined types.

    Parameters
    ----------
    data_directory : pathlib.Path
        The directory :func:`build_data_directory` created.
    item_id : int
        The item's row id, which must not be taken yet.
    key : str
        The item key.
    item_type : int
        The item type id, which must already exist in the type tables.
    type_name : str
        The type's name, as ``itemTypesCombined`` spells it.
    title : str, optional
        The value of field 110, or of the type's own title field when the type maps one.
        ``None`` adds no ``itemData`` row, which is what Zotero stores for an empty field.
    library_id : int, optional
        The library the item belongs to. Defaults to the personal library, ``1``.
    parent_item_id : int, optional
        The item this one hangs off, recorded in ``itemAttachments`` for an attachment and
        in ``itemNotes`` for a note. Defaults to ``None``, a stand-alone item.
    """
    if item_type >= 1000:
        connection = sqlite3.connect(database(data_directory))
        try:
            connection.executescript(
                "INSERT INTO itemTypes (itemTypeID, typeName, display)"
                f" VALUES ({item_type}, '{type_name}', 1);"
                "INSERT INTO itemTypesCombined (itemTypeID, typeName, custom)"
                f" VALUES ({item_type}, '{type_name}', 1)"
            )
            connection.commit()
        finally:
            connection.close()

    connection = sqlite3.connect(database(data_directory))
    try:
        insert_item(
            connection,
            item_id=item_id,
            key=key,
            item_type=item_type,
            type_name=type_name,
            title=title,
            library_id=library_id,
            parent_item_id=parent_item_id,
        )
        connection.commit()
    finally:
        connection.close()


def insert_item(
    connection: sqlite3.Connection,
    *,
    item_id: int,
    key: str,
    item_type: int = 4,
    type_name: str = "journalArticle",
    title: str | None = None,
    library_id: int = 1,
    parent_item_id: int | None = None,
) -> None:
    """Add one item and its title on a connection the caller controls.

    The connection is what makes a writer test possible: the caller decides whether the
    row is committed at once or held in an open transaction.

    Parameters
    ----------
    connection : sqlite3.Connection
        An open connection to the data directory's database.
    item_id : int
        The item's row id, which must not be taken yet.
    key : str
        The item key.
    item_type : int, optional
        The item type id, which must already exist in the type tables. Defaults to ``4``,
        ``journalArticle``.
    type_name : str, optional
        The type's name, which decides which table records a parent. Defaults to
        ``"journalArticle"``.
    title : str, optional
        The value of field 110, or of the type's own title field when the type maps one.
        ``None`` adds no ``itemData`` row, which is what Zotero stores for an empty field.
    library_id : int, optional
        The library the item belongs to. Defaults to the personal library, ``1``.
    parent_item_id : int, optional
        The item this one hangs off, recorded in ``itemAttachments`` for an attachment and
        in ``itemNotes`` for a note. Defaults to ``None``, a stand-alone item.
    """
    connection.execute(
        "INSERT INTO items (itemID, itemTypeID, libraryID, key) VALUES (?, ?, ?, ?)",
        (item_id, item_type, library_id, key),
    )
    if parent_item_id is not None:
        table = "itemNotes" if type_name == "note" else "itemAttachments"
        connection.execute(
            f"INSERT INTO {table} (itemID, parentItemID) VALUES (?, ?)",
            (item_id, parent_item_id),
        )
    if title is None:
        return
    value_id = connection.execute(
        "SELECT COALESCE(MAX(valueID), 100) + 1 FROM itemDataValues"
    ).fetchone()[0]
    connection.execute(
        "INSERT INTO itemDataValues (valueID, value) VALUES (?, ?)", (value_id, title)
    )
    field_id = connection.execute(
        "SELECT COALESCE("
        " (SELECT fieldID FROM baseFieldMappingsCombined"
        "  WHERE itemTypeID = ? AND baseFieldID = 110), 110)",
        (item_type,),
    ).fetchone()[0]
    connection.execute(
        "INSERT INTO itemData (itemID, fieldID, valueID) VALUES (?, ?, ?)",
        (item_id, field_id, value_id),
    )


def add_fields(data_directory: Path, item_id: int, values: dict[str, str]) -> None:
    """Store field values on an item, adding a field name the schema lacks.

    A name the fixture's ``fieldsCombined`` table does not know is inserted with a fresh
    id, which is what Zotero does for a user-defined field; a reader must therefore read
    ``fieldID`` rather than assume one. The same string may not be stored twice, because
    ``itemDataValues.value`` is ``UNIQUE``, so every value a test adds is distinctive.

    Parameters
    ----------
    data_directory : pathlib.Path
        The directory :func:`build_data_directory` created.
    item_id : int
        The item to give the values to.
    values : dict
        Zotero field name to value, in the order to insert them.
    """
    connection = sqlite3.connect(database(data_directory))
    try:
        for name, value in values.items():
            field_id = _field_id(connection, name)
            value_id = connection.execute(
                "SELECT COALESCE(MAX(valueID), 100) + 1 FROM itemDataValues"
            ).fetchone()[0]
            connection.execute(
                "INSERT INTO itemDataValues (valueID, value) VALUES (?, ?)",
                (value_id, value),
            )
            connection.execute(
                "INSERT INTO itemData (itemID, fieldID, valueID) VALUES (?, ?, ?)",
                (item_id, field_id, value_id),
            )
        connection.commit()
    finally:
        connection.close()


def _field_id(connection: sqlite3.Connection, name: str) -> int:
    """The id of a field name, inserting the name when the schema lacks it."""
    row = connection.execute(
        "SELECT fieldID FROM fieldsCombined WHERE fieldName = ?", (name,)
    ).fetchone()
    if row is not None:
        return int(row[0])
    field_id = connection.execute("SELECT COALESCE(MAX(fieldID), 200) + 1 FROM fields").fetchone()[
        0
    ]
    connection.execute("INSERT INTO fields (fieldID, fieldName) VALUES (?, ?)", (field_id, name))
    connection.execute(
        "INSERT INTO fieldsCombined (fieldID, fieldName, custom) VALUES (?, ?, 1)",
        (field_id, name),
    )
    return int(field_id)


def add_creator(
    data_directory: Path,
    item_id: int,
    *,
    creator_type: str,
    last_name: str,
    first_name: str = "",
    field_mode: int = 0,
    order_index: int = 0,
) -> None:
    """Put one creator on an item, in the order the item lists them.

    Parameters
    ----------
    data_directory : pathlib.Path
        The directory :func:`build_data_directory` created.
    item_id : int
        The item that credits the creator.
    creator_type : str
        The Zotero creator type name, such as ``author`` or ``translator``. A name the
        fixture lacks is inserted as a custom type.
    last_name : str
        The family name, or the whole name when ``field_mode`` is ``1``.
    first_name : str, optional
        The given name. Empty for a single-field name.
    field_mode : int, optional
        Zotero's flag: ``0`` splits the name, ``1`` keeps it whole. Defaults to ``0``.
    order_index : int, optional
        The position among the item's creators. Defaults to ``0``.
    """
    connection = sqlite3.connect(database(data_directory))
    try:
        type_id = connection.execute(
            "SELECT creatorTypeID FROM creatorTypes WHERE creatorType = ?", (creator_type,)
        ).fetchone()
        if type_id is None:
            new_id = connection.execute(
                "SELECT COALESCE(MAX(creatorTypeID), 0) + 1 FROM creatorTypes"
            ).fetchone()[0]
            connection.execute(
                "INSERT INTO creatorTypes (creatorTypeID, creatorType) VALUES (?, ?)",
                (new_id, creator_type),
            )
        else:
            new_id = type_id[0]
        connection.execute(
            "INSERT OR IGNORE INTO creators (firstName, lastName, fieldMode) VALUES (?, ?, ?)",
            (first_name, last_name, field_mode),
        )
        creator_id = connection.execute(
            "SELECT creatorID FROM creators WHERE firstName = ? AND lastName = ? AND fieldMode = ?",
            (first_name, last_name, field_mode),
        ).fetchone()[0]
        connection.execute(
            "INSERT INTO itemCreators (itemID, creatorID, creatorTypeID, orderIndex)"
            " VALUES (?, ?, ?, ?)",
            (item_id, creator_id, new_id, order_index),
        )
        connection.commit()
    finally:
        connection.close()


def add_tags(data_directory: Path, item_id: int, *names: str) -> None:
    """Tag an item with every name, half of them automatic and half manual.

    Zotero stores a tag's origin in ``itemTags.type`` and both kinds count as tags, so
    one name of each kind is enough to prove a reader does not filter on it.

    Parameters
    ----------
    data_directory : pathlib.Path
        The directory :func:`build_data_directory` created.
    item_id : int
        The item to tag.
    names : str
        The tag names, in the order to store them.
    """
    connection = sqlite3.connect(database(data_directory))
    try:
        for position, name in enumerate(names):
            row = connection.execute("SELECT tagID FROM tags WHERE name = ?", (name,)).fetchone()
            if row is None:
                tag_id = connection.execute(
                    "SELECT COALESCE(MAX(tagID), 0) + 1 FROM tags"
                ).fetchone()[0]
                connection.execute("INSERT INTO tags (tagID, name) VALUES (?, ?)", (tag_id, name))
            else:
                tag_id = row[0]
            connection.execute(
                "INSERT INTO itemTags (itemID, tagID, type) VALUES (?, ?, ?)",
                (item_id, tag_id, position % 2),
            )
        connection.commit()
    finally:
        connection.close()


def add_collection(
    data_directory: Path,
    item_id: int,
    name: str,
    *,
    parent_collection_id: int | None = None,
    library_id: int = 1,
) -> int:
    """File an item in a named collection and return the collection id.

    Parameters
    ----------
    data_directory : pathlib.Path
        The directory :func:`build_data_directory` created.
    item_id : int
        The item to file; the item stays where it is on disk.
    name : str
        The collection's name, one component of its path.
    parent_collection_id : int, optional
        The collection this one sits inside, which makes a nested path.
    library_id : int, optional
        The library that owns the collection. Defaults to the personal library, ``1``.

    Returns
    -------
    int
        The new collection's id, for a child collection to point at.
    """
    connection = sqlite3.connect(database(data_directory))
    try:
        collection_id = connection.execute(
            "SELECT COALESCE(MAX(collectionID), 0) + 1 FROM collections"
        ).fetchone()[0]
        key = f"COLL{collection_id:04d}"
        connection.execute(
            "INSERT INTO collections"
            " (collectionID, collectionName, parentCollectionID, libraryID, key)"
            " VALUES (?, ?, ?, ?, ?)",
            (collection_id, name, parent_collection_id, library_id, key),
        )
        connection.execute(
            "INSERT INTO collectionItems (collectionID, itemID) VALUES (?, ?)",
            (collection_id, item_id),
        )
        connection.commit()
        return int(collection_id)
    finally:
        connection.close()


def trash(data_directory: Path, *item_ids: int) -> None:
    """Move items to Zotero's trash.

    Parameters
    ----------
    data_directory : pathlib.Path
        The directory :func:`build_data_directory` created.
    item_ids : int
        The items to trash. Zotero writes a row for the item itself and none for its
        children, which is why a child is detected through its parent pointer.
    """
    connection = sqlite3.connect(database(data_directory))
    try:
        connection.executemany(
            "INSERT INTO deletedItems (itemID) VALUES (?)", [(item_id,) for item_id in item_ids]
        )
        connection.commit()
    finally:
        connection.close()


def writer_connection(data_directory: Path) -> sqlite3.Connection:
    """Open a connection that writes as Zotero does, left in WAL mode.

    Parameters
    ----------
    data_directory : pathlib.Path
        The directory :func:`build_data_directory` created.

    Returns
    -------
    sqlite3.Connection
        An open connection the caller closes. Nothing is written until the caller commits.
    """
    connection = sqlite3.connect(database(data_directory))
    connection.execute("PRAGMA journal_mode=WAL").fetchone()
    return connection


def manager_at(root: Path, source: ZoteroSource) -> ReferenceManager:
    """A manager whose only plugin is the Zotero Source under test.

    Parameters
    ----------
    root : pathlib.Path
        Where the library is created.
    source : ZoteroSource
        The Source ``import_source("zotero")`` reads.

    Returns
    -------
    pyrefman.ReferenceManager
        A manager with the Source registered under its own name.
    """
    registry = Registry()
    registry.register("sources", source)
    return ReferenceManager(root, registry=registry)
