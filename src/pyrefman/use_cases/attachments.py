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

    def attach(
        self, key: str, path: str | Path, origin: str = "manual", *, name: str | None = None
    ) -> Attachment:
        """Copy a file into the library and record it as belonging to a reference.

        Parameters
        ----------
        key : str
            Citation key or alias of the reference the file belongs to.
        path : str or pathlib.Path
            The file to copy. It is read, never moved or modified.
        origin : str, optional
            How the file arrived, recorded as its origin. Default ``"manual"``.
        name : str, optional
            Store the copy under this name instead of the source file's own. It supplies
            the original name and suffix the layout renders. Default ``None``.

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
        reference = self._reference(key)
        location = Path(path)
        named = Path(name) if name else location
        return self._copy(reference, named, origin, location)

    def attach_bytes(
        self, key: str, name: str, content: bytes, origin: str = "manual"
    ) -> Attachment:
        """Copy bytes the library produced into itself as an attachment.

        The same rules as :meth:`attach` apply: the digest decides whether these bytes
        are already attached, the layout names the destination, and a collision is
        broken rather than overwritten.

        Parameters
        ----------
        key : str
            Citation key or alias of the reference the file belongs to.
        name : str
            The file name to store under, such as ``"ABCD1234-note.md"``. It supplies
            the original name and suffix the layout renders.
        content : bytes
            The bytes to write. They are not on disk yet.
        origin : str, optional
            How the file arrived, recorded as its origin. Default ``"manual"``.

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
            If the name would become a file the library keeps for itself.
        NotImplementedError
            If the layout in force cannot place attachments.
        """
        reference = self._reference(key)
        return self._copy(reference, Path(name), origin, content)

    def link(
        self, key: str, path: str | Path, origin: str = "manual", *, sha256: str = ""
    ) -> Attachment:
        """Record a file that stays where it is as an unmanaged attachment.

        The library owns no copy, so ``organize()`` and ``delete()`` leave the file
        alone. The digest still decides whether the file is already attached to the
        reference.

        Parameters
        ----------
        key : str
            Citation key or alias of the reference the file belongs to.
        path : str or pathlib.Path
            The file to point at. It is read for its digest and never modified.
        origin : str, optional
            How the file arrived, recorded as its origin. Default ``"manual"``.
        sha256 : str, optional
            A digest the caller already took. Computed from the file when empty.

        Returns
        -------
        Attachment
            The new attachment, or the existing one when these bytes are already
            attached.

        Raises
        ------
        KeyError
            If no reference carries ``key``.
        OSError
            If the file cannot be read for its digest.
        """
        reference = self._reference(key)
        location = Path(path)
        digest = sha256 or _file_digest(location)
        existing = self._existing(reference, digest)
        if existing is not None:
            return existing
        return self._record(
            reference,
            Attachment(
                path=str(location.resolve()),
                sha256=digest,
                added=now(),
                origin=origin,
                managed=False,
            ),
        )

    def _reference(self, key: str) -> Reference:
        """The stored reference a key or alias names."""
        reference = self._context.repository.find_by_key(key)
        if reference is None:
            raise KeyError(key)
        return reference

    def _existing(self, reference: Reference, digest: str) -> Attachment | None:
        """The attachment these bytes already are, if the reference holds one."""
        for existing in reference.attachments:
            if existing.sha256 == digest:
                return existing
        return None

    def _copy(
        self,
        reference: Reference,
        named: Path,
        origin: str,
        payload: Path | bytes,
    ) -> Attachment:
        """Place one managed copy, from a file on disk or from bytes."""
        if not isinstance(self._context.layout, AttachmentLayout):
            raise NotImplementedError("this layout does not place attachments")
        digest = (
            hashlib.sha256(payload).hexdigest()
            if isinstance(payload, bytes)
            else _file_digest(payload)
        )
        existing = self._existing(reference, digest)
        if existing is not None:
            return existing

        destination = self._attachment_target(reference, named, digest)
        destination.parent.mkdir(parents=True, exist_ok=True)
        partial = destination.with_name(destination.name + ".part")
        try:
            with partial.open("wb") as target:
                if isinstance(payload, bytes):
                    target.write(payload)
                else:
                    with payload.open("rb") as source_file:
                        shutil.copyfileobj(source_file, target, length=1 << 20)
            os.replace(partial, destination)
        finally:
            partial.unlink(missing_ok=True)

        return self._record(
            reference,
            Attachment(
                path=self._relative_to_library(destination),
                sha256=digest,
                added=now(),
                origin=origin,
                managed=True,
            ),
        )

    def _record(self, reference: Reference, attachment: Attachment) -> Attachment:
        """Store one attachment on its reference."""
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
        resolved = target.resolve()
        if not resolved.is_relative_to(root):
            raise ValueError(f"attachment target {target} escapes the library at {root}")
        directory_for = getattr(layout, "directory_for", None)
        if directory_for is not None:
            record_dir = directory_for(reference).resolve()
            if resolved.parent != record_dir:
                raise ValueError(
                    f"attachment target {target} leaves the record directory {record_dir}"
                )
        return free_path(target, digest)

    def _relative_to_library(self, path: Path) -> str:
        root = self._context.layout.root.resolve()
        try:
            return path.resolve().relative_to(root).as_posix()
        except ValueError:
            return str(path)
