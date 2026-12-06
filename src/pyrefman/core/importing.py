"""What an import produces."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ImportedEntry:
    """One entry an importer read, already shaped for the core.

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
    fields : dict
        CSL fields. Identity and ``custom`` are ignored if present.
    warnings : tuple of str
        What was skipped or guessed while reading this one entry.
    source : str
        Where the values came from, when an importer knows better than its own name —
        ``pdf-xmp`` and ``pdf-docinfo`` are different sources with different trust.
    field_sources : dict
        Per-field overrides of ``source``, for an importer that read each field
        somewhere else.
    """

    key: str
    type: str
    fields: dict[str, Any]
    warnings: tuple[str, ...] = ()
    #: Where the values came from, when an importer knows better than its own name —
    #: ``pdf-xmp`` and ``pdf-docinfo`` are different sources with different trust.
    source: str = ""
    #: Per-field overrides of ``source``, for an importer that read each field elsewhere.
    field_sources: dict[str, str] = field(default_factory=dict)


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
