"""Moving records onto the layout in force, with an account of what moved."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .model import Reference


@dataclass(frozen=True)
class Move:
    """One record that changed place.

    Attributes
    ----------
    old : pathlib.Path
        Where it was.
    new : pathlib.Path
        Where it went.
    """

    old: Path
    new: Path


@dataclass
class OrganizeReport:
    """What ``organize()`` did, empty when every record already sat where it belongs.

    Attributes
    ----------
    moves : list of Move
        Records that changed directory.
    renames : list of Move
        Attachments given the name the layout asks for. Empty under a layout that does
        not name attachments.
    """

    moves: list[Move] = field(default_factory=list)
    #: Attachments given the name the layout asks for, planned and then carried out.
    renames: list[Move] = field(default_factory=list)

    @property
    def moved(self) -> int:
        """How many records changed place.

        Returns
        -------
        int
            The number of entries in :attr:`moves`, not counting renames.
        """
        return len(self.moves)


@dataclass(kw_only=True)
class UpdateReport:
    """What ``update()`` returned: the saved reference and the paths it moved.

    Attributes
    ----------
    reference : Reference
        The saved reference, carrying the updated fields, type, key and attachment
        paths.
    moves : list of Move
        Records whose path changed through the save.
    renames : list of Move
        Managed attachments whose path changed through the save. Unmanaged files
        stay where they are and are not listed.
    """

    reference: Reference
    moves: list[Move] = field(default_factory=list)
    renames: list[Move] = field(default_factory=list)
