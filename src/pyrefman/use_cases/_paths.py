"""Capturing record and attachment paths and turning changes into moves.

Internal to the use cases: ``update()`` and ``organize()`` report the same kind of path
changes and read them through the same seams.
"""

from __future__ import annotations

from pathlib import Path

from ..core.model import Reference
from ..core.organize import Move
from ..ports import AttachmentLayout, Layout, Repository


def record_path(repository: Repository, reference: Reference) -> Path | None:
    """Where a store says a record currently sits, or ``None`` without paths.

    Parameters
    ----------
    repository : Repository
        The store in use.
    reference : Reference
        The record to locate.

    Returns
    -------
    pathlib.Path or None
        The file on disk, or ``None`` for a store without paths or a record it never
        read.
    """
    path_of = getattr(repository, "path_of", None)
    return path_of(reference) if path_of is not None else None


def attachment_paths(layout: Layout, reference: Reference) -> list[tuple[Path, bool]]:
    """Each attachment's current path and whether the library manages it.

    Parameters
    ----------
    layout : Layout
        The layout in force; one that does not place attachments yields an empty list.
    reference : Reference
        The record whose attachments to capture.

    Returns
    -------
    list of tuple of (pathlib.Path, bool)
        One entry per attachment, in record order.
    """
    if not isinstance(layout, AttachmentLayout):
        return []
    return [
        (layout.root / attachment.path, attachment.managed) for attachment in reference.attachments
    ]


def record_move(before: Path | None, after: Path | None) -> list[Move]:
    """A record move, or no move when either path is unknown or unchanged.

    Parameters
    ----------
    before : pathlib.Path or None
        Where the record was.
    after : pathlib.Path or None
        Where it went.

    Returns
    -------
    list of Move
        The single move, or an empty list.
    """
    if before is not None and after is not None and before != after:
        return [Move(old=before, new=after)]
    return []


def attachment_moves(
    layout: Layout, before: list[tuple[Path, bool]], after: Reference
) -> list[Move]:
    """Managed attachments whose stored path differs from the captured path.

    Parameters
    ----------
    layout : Layout
        The layout in force; one that does not place attachments yields no moves.
    before : list of tuple of (pathlib.Path, bool)
        Paths captured before the operation, paired with their ``managed`` flag.
    after : Reference
        The reference after the operation, carrying the new attachment paths.

    Returns
    -------
    list of Move
        One move per managed attachment whose path changed.
    """
    if not isinstance(layout, AttachmentLayout):
        return []
    moves: list[Move] = []
    for (old, managed), attachment in zip(before, after.attachments, strict=True):
        if not managed:
            continue
        new = layout.root / attachment.path
        if old != new:
            moves.append(Move(old=old, new=new))
    return moves
