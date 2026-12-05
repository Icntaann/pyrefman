"""The account of comparing records on disk with what the index believes."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Finding:
    """One record that does not match what the index expected."""

    path: Path
    reference_id: str | None = None


@dataclass
class ReconcileReport:
    """What drifted apart, reported rather than repaired by guesswork.

    ``missing`` — the index knows a reference whose record is gone.
    ``changed`` — the record was edited outside the tool and has been reloaded.
    ``adopted`` — a valid record the index did not know, now part of the library.
    ``orphaned`` — a record-shaped file without readable metadata; left untouched.
    """

    missing: list[Finding] = field(default_factory=list)
    changed: list[Finding] = field(default_factory=list)
    adopted: list[Finding] = field(default_factory=list)
    orphaned: list[Finding] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.missing) + len(self.changed) + len(self.adopted) + len(self.orphaned)

    @property
    def clean(self) -> bool:
        return self.total == 0
