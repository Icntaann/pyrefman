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
    """A file that exists and is unchanged, but not where its layout wants it.

    Attributes
    ----------
    reference_id : str
        The record the file belongs to.
    expected : pathlib.Path
        Where the layout says it goes.
    actual : pathlib.Path
        Where it sits now.
    reason : str
        Why it counts as misplaced: the record itself sits in the wrong directory, the
        file is not inside its record's directory, or its name does not match the
        attachment pattern.
    """

    reference_id: str
    expected: Path
    actual: Path
    reason: str


@dataclass
class ConformanceReport:
    """What the layout check found. Nothing here is an event — it is a state.

    Attributes
    ----------
    misplaced : list of Misplaced
        Files that exist but sit or are named wrongly.
    unknown : list of pathlib.Path
        Files inside a record's directory that the library neither wrote nor attached.
        Reported, never touched: they may be someone's notes.
    """

    misplaced: list[Misplaced] = field(default_factory=list)
    #: Files inside a record's directory that the library neither wrote nor attached.
    unknown: list[Path] = field(default_factory=list)

    @property
    def total(self) -> int:
        """How many findings the check produced.

        Returns
        -------
        int
            Misplaced files plus unknown files.
        """
        return len(self.misplaced) + len(self.unknown)

    @property
    def clean(self) -> bool:
        """Whether the library follows its layout.

        Returns
        -------
        bool
            ``True`` when nothing was found, which is what a test asserts on.
        """
        return self.total == 0
