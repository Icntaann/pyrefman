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


@dataclass(frozen=True, kw_only=True)
class SearchStatus:
    """What answers a query, and whether what it reads is current.

    Attributes
    ----------
    mode : str
        ``"scan"`` when every stored record is evaluated, ``"text"`` when the store
        narrows from its folded search text, or ``"trigram"`` when an index over that
        text answers.
    current : bool
        Whether what the answer is built from is up to date.
    problem : str or None
        Why the answer is narrower than it could be, or why what it is built from is not
        current: the index is unavailable, or the rows and fold version that made the
        text stale. ``None`` when there is nothing to report.
    """

    mode: str
    current: bool
    problem: str | None = None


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
    search : SearchStatus or None
        What answers a query and whether it is current, when the repository can say.
        ``None`` when it cannot answer that question.
    """

    misplaced: list[Misplaced] = field(default_factory=list)
    #: Files inside a record's directory that the library neither wrote nor attached.
    unknown: list[Path] = field(default_factory=list)
    #: What answers a query, and whether the text it reads is current.
    search: SearchStatus | None = None

    @property
    def total(self) -> int:
        """How many layout findings the check produced.

        Returns
        -------
        int
            Misplaced files plus unknown files. The search status is not a finding and
            does not count here.
        """
        return len(self.misplaced) + len(self.unknown)

    @property
    def clean(self) -> bool:
        """Whether the library follows its layout.

        Returns
        -------
        bool
            ``True`` when nothing was found, which is what a test asserts on. A stale
            search text is reported on :attr:`search` and does not make this false.
        """
        return self.total == 0
