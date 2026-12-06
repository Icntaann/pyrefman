"""What an import produces."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ImportedEntry:
    """One entry an importer read, already shaped for the core."""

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
    """The account of an import: what came in, what folded, what was skipped."""

    source: Path
    added: list[str] = field(default_factory=list)
    merged: list[str] = field(default_factory=list)
    #: Files that carried nothing usable, with the reason in ``warnings``.
    skipped: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.added) + len(self.merged)
