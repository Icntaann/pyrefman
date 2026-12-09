"""What an import produces."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .payload import FieldPayload


@dataclass(frozen=True, kw_only=True)
class SourceFile:
    """One file a Source handed over with a record.

    Exactly one of :attr:`path` and :attr:`content` says where the bytes are. A file the
    Source found on disk carries ``path``; a file it produced itself, such as a note
    converted to Markdown, carries ``content`` and the ``name`` to store it under.

    Attributes
    ----------
    path : pathlib.Path or None
        Where the bytes are on disk, or ``None`` when the Source supplies them as
        ``content`` instead.
    content : bytes or None
        The bytes themselves, for a file that is not on disk. ``None`` when the file is
        read from ``path``.
    name : str
        The file name to give the copy. Required with ``content``; with ``path`` the
        name of the path is used when this is empty.
    managed : bool
        Whether the library copies the file into itself. ``False`` records an unmanaged
        attachment that points at ``path``, so organising never moves somebody else's
        file. Default ``True``.
    sha256 : str
        Hex digest of the bytes. Computed from ``path`` or ``content`` when empty, which
        is what decides whether the same bytes are attached twice.
    """

    path: Path | None = None
    content: bytes | None = None
    name: str = ""
    managed: bool = True
    sha256: str = ""

    def __post_init__(self) -> None:
        if (self.path is None) == (self.content is None):
            raise ValueError("a SourceFile needs exactly one of path or content")
        if self.content is not None and not self.name:
            raise ValueError("a SourceFile whose bytes are in memory needs a name")
        if not self.managed and self.path is None:
            raise ValueError("an unmanaged SourceFile must name the path it stays at")


@dataclass(frozen=True, kw_only=True)
class SourceRecord(FieldPayload):
    """One record a Source handed over, with its files and its filing.

    A Source says what the record is and where its files are, and stops there: it does
    not know the library, the layout or the index. The core decides whether the record
    is new, what its key becomes and where its files live.

    Attributes
    ----------
    key : str
        The citation key the Source suggests, or ``""`` to let the library derive one.
    type : str
        CSL item type. A File record carries ``document``, but the type alone does not make
        one: an ordinary item may be a document, so :attr:`file_record` says which records
        are File records.
    file_record : bool
        Whether this record is a File record: a file the Source held without a
        bibliography, which carries the file as its Attachment. A Source says so
        explicitly because ``document`` is also an ordinary item type, and the report
        counts these records separately. Default ``False``.
    files : tuple of SourceFile
        The files that belong to this record. Empty when it has none.
    collections : tuple of str
        Slash-separated paths of the Collections the record is filed in. The core stores
        them unless the caller passed ``collections="ignore"``.
    """

    key: str = ""
    type: str = "article"
    file_record: bool = False
    files: tuple[SourceFile, ...] = ()
    collections: tuple[str, ...] = ()


@dataclass(frozen=True, kw_only=True)
class ImportedEntry(FieldPayload):
    """One entry an importer read: a payload plus the identity the file gave it.

    An importer returns these and stops there: it does not know the library, the layout
    or the index. Everything about deciding whether the entry is new belongs to the
    core, which keeps every importer small enough to audit.

    Attributes
    ----------
    key : str
        The key the file gave. It may collide with one already in the library, in which
        case the core renames it and the old key stays as an alias.
    type : str
        CSL item type.
    warnings : tuple of str
        What was skipped or guessed while reading this one entry.
    """

    key: str
    type: str
    warnings: tuple[str, ...] = ()


@dataclass(kw_only=True)
class ImportReport:
    """The account of an import: what came in, what folded, what was skipped.

    Attributes
    ----------
    source : pathlib.Path or None
        The file or directory the import read, or ``None`` when a Source was read.
    source_name : str
        The name of the Source that was read, empty for a file import.
    added : list of str
        Identities of the records that were created.
    merged : list of str
        Identities of the records that matched one already in the library and were
        folded into it instead of added.
    skipped : list of str
        Files that carried nothing usable. The reason is in :attr:`warnings`.
    files : list of str
        Files the import attached, as each record stores its path. Empty when the import
        brought no files or the layout placed none.
    warnings : list of str
        Everything worth telling the caller, including what was skipped and why.
    file_records : list of str
        Identities of the File records among :attr:`added`: the stand-alone attachments
        and notes a Source turned into records of their own. A File record that folded
        into one the library already held is in :attr:`merged` instead, because this
        import created nothing. Empty for a file import.
    """

    source: Path | None = None
    source_name: str = ""
    added: list[str] = field(default_factory=list)
    merged: list[str] = field(default_factory=list)
    #: Files that carried nothing usable, with the reason in ``warnings``.
    skipped: list[str] = field(default_factory=list)
    #: Files the import attached, as the record stores each path.
    files: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    #: File records created by this import, a subset of ``added``. Appended last so every
    #: positional construction that predates it keeps its binding.
    file_records: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        """How many records the import accounted for.

        Returns
        -------
        int
            Added plus merged. A skipped file is not a record and is not counted.
        """
        return len(self.added) + len(self.merged)
