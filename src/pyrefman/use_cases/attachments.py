"""Attaching files to a record, as bytes the library owns."""

from __future__ import annotations

import hashlib
import os
import shutil
from dataclasses import replace
from pathlib import Path

from ..adapters import RESERVED_NAMES, free_path
from ..core.model import Attachment, Reference, now
from ..ports import AttachmentLayout
from .context import LibraryContext


def _file_digest(path: Path) -> str:
    """sha256 of a file, read in chunks so a large PDF never lands in memory."""
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


class Attachments:
    """Copying a file into the library and recording that it belongs to a reference.

    The store and the layout are read from the context on every call, so a caller who
    swaps either one between calls gets the new one.

    Parameters
    ----------
    context : LibraryContext
        The live state the manager shares with its use cases.
    """

    def __init__(self, context: LibraryContext) -> None:
        self._context = context

    def attach(self, key: str, path: str | Path, source: str = "manual") -> Attachment:
        """Copy a file into the library and record it as belonging to a reference.

        Parameters
        ----------
        key : str
            Citation key or alias of the reference the file belongs to.
        path : str or pathlib.Path
            The file to copy. It is read, never moved or modified.
        source : str, optional
            How the file arrived, recorded in its provenance. Default ``"manual"``.

        Returns
        -------
        Attachment
            The new attachment, or the existing one when these bytes are already
            attached.

        Raises
        ------
        KeyError
            If no reference carries ``key``.
        ValueError
            If the destination would take a name the library keeps for itself.
        NotImplementedError
            If the layout in force cannot place attachments.
        """
        reference = self._context.repository.find_by_key(key)
        if reference is None:
            raise KeyError(key)
        if not isinstance(self._context.layout, AttachmentLayout):
            raise NotImplementedError("this layout does not place attachments")

        location = Path(path)
        digest = _file_digest(location)
        for existing in reference.attachments:
            if existing.sha256 == digest:
                return existing

        destination = self._attachment_target(reference, location, digest)
        destination.parent.mkdir(parents=True, exist_ok=True)
        partial = destination.with_name(destination.name + ".part")
        try:
            with location.open("rb") as source_file, partial.open("wb") as target:
                shutil.copyfileobj(source_file, target, length=1 << 20)
            os.replace(partial, destination)
        finally:
            partial.unlink(missing_ok=True)

        attachment = Attachment(
            path=self._relative_to_library(destination),
            sha256=digest,
            added=now(),
            source=source,
            managed=True,
        )
        updated = replace(reference, attachments=[*reference.attachments, attachment])
        self._context.repository.save(updated)
        return attachment

    def _attachment_target(self, reference: Reference, location: Path, digest: str) -> Path:
        """Where the copy goes, with the library's own names refused and collisions broken."""
        layout = self._context.layout
        assert isinstance(layout, AttachmentLayout)
        target = layout.attachment_for(reference, location)
        if target.name in RESERVED_NAMES:
            raise ValueError(
                f"{target.name!r} is the library's own file and cannot be used for an attachment"
            )
        root = layout.root.resolve()
        if not target.resolve().is_relative_to(root):
            raise ValueError(f"attachment target {target} escapes the library at {root}")
        return free_path(target, digest)

    def _relative_to_library(self, path: Path) -> str:
        root = self._context.layout.root.resolve()
        try:
            return path.resolve().relative_to(root).as_posix()
        except ValueError:
            return str(path)
