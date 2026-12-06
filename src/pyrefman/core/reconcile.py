"""The account of comparing records on disk with what the index believes."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Finding:
    """One record that does not match what the index expected.

    Attributes
    ----------
    path : pathlib.Path
        The record file the finding is about.
    reference_id : str or None
        The identity the index holds for it, when it holds one. ``None`` for a record
        the index never knew.
    """

    path: Path
    reference_id: str | None = None


@dataclass
class ReconcileReport:
    """What drifted apart, reported rather than repaired by guesswork.

    ``missing`` — the index knows a reference whose record is gone.
    ``changed`` — the record was edited outside the tool and has been reloaded.
    ``adopted`` — a valid record the index did not know, now part of the library.
    ``orphaned`` — a record-shaped file without readable metadata; left untouched.

    Attributes
    ----------
    missing : list of Finding
        Record files that were there last time and are gone now.
    changed : list of Finding
        Records whose bytes differ from what the index remembered.
    adopted : list of Finding
        Records found on disk that the index did not know.
    orphaned : list of Finding
        Files in a record's place that cannot be read as a record.
    """

    missing: list[Finding] = field(default_factory=list)
    changed: list[Finding] = field(default_factory=list)
    adopted: list[Finding] = field(default_factory=list)
    orphaned: list[Finding] = field(default_factory=list)

    @property
    def total(self) -> int:
        """How many findings the comparison produced.

        Returns
        -------
        int
            All four kinds added up.
        """
        return len(self.missing) + len(self.changed) + len(self.adopted) + len(self.orphaned)

    @property
    def clean(self) -> bool:
        """Whether records and index still agree.

        Returns
        -------
        bool
            ``True`` when nothing drifted.
        """
        return self.total == 0
