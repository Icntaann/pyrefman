"""Does the library still follow its own layout?

A second question, asked separately from ``reconcile``: that one reports what happened
(missing, changed, adopted, orphaned); this one reports where a file sits and what it is
called versus where the layout would put it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Misplaced:
    """A file that exists and is unchanged, but not where its layout wants it."""

    reference_id: str
    expected: Path
    actual: Path
    reason: str


@dataclass
class ConformanceReport:
    """What the layout check found. Nothing here is an event — it is a state."""

    misplaced: list[Misplaced] = field(default_factory=list)
    #: Files inside a record's directory that the library neither wrote nor attached.
    unknown: list[Path] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.misplaced) + len(self.unknown)

    @property
    def clean(self) -> bool:
        return self.total == 0
