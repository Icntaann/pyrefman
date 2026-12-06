"""What an import produces."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .payload import FieldPayload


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

    key: str = ""
    type: str = "article"
    warnings: tuple[str, ...] = ()


@dataclass
class ImportReport:
    """The account of an import: what came in, what folded, what was skipped.

    Attributes
    ----------
    source : pathlib.Path
        The file or directory the import read.
    added : list of str
        Keys of the records that were created.
    merged : list of str
        Keys of the records that matched one already in the library and were folded
        into it instead of added.
    skipped : list of str
        Files that carried nothing usable. The reason is in :attr:`warnings`.
    warnings : list of str
        Everything worth telling the caller, including what was skipped and why.
    """

    source: Path
    added: list[str] = field(default_factory=list)
    merged: list[str] = field(default_factory=list)
    #: Files that carried nothing usable, with the reason in ``warnings``.
    skipped: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        """How many records the import accounted for.

        Returns
        -------
        int
            Added plus merged. A skipped file is not a record and is not counted.
        """
        return len(self.added) + len(self.merged)
