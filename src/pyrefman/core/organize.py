"""Moving records onto the layout in force, with an account of what moved."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Move:
    """One record that changed place."""

    old: Path
    new: Path


@dataclass
class OrganizeReport:
    """What ``organize()`` did — empty when every record already sat where it belongs."""

    moves: list[Move] = field(default_factory=list)
    #: Attachments given the name the layout asks for — planned, then carried out.
    renames: list[Move] = field(default_factory=list)

    @property
    def moved(self) -> int:
        return len(self.moves)
