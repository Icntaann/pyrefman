"""Ports: the contracts the core depends on, implemented by adapters and plugins."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from .core.importing import ImportedEntry
from .core.model import Reference
from .core.reconcile import ReconcileReport


@runtime_checkable
class Importer(Protocol):
    """Reads one file format into entries the core can take.

    An importer reads a file and returns what it found. It never writes to the
    library, never touches the network and never raises for a broken file: a file
    that cannot be understood is reported, because one bad file must not stop an
    import of many.

    Attributes
    ----------
    name : str
        Recorded as the provenance source of the fields it produces, unless an entry
        names a source per field.
    extensions : tuple of str
        Suffixes this importer answers for, such as ``(".pdf",)``.
    """

    name: str
    extensions: tuple[str, ...]

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one file.

        Parameters
        ----------
        path : pathlib.Path
            The file to read. It is opened read-only.

        Returns
        -------
        entries : list of ImportedEntry
            One entry per record found. An empty list means the file held nothing
            usable.
        warnings : list of str
            Human-readable reasons for what was skipped or guessed. Empty when
            everything was understood.
        """

        ...


@runtime_checkable
class Resolver(Protocol):
    """Turns an identifier into CSL fields.

    A resolver that cannot answer returns an error string instead of raising: an
    unresolvable identifier is normal, not exceptional. Fields may carry a
    ``custom`` dict for identifiers CSL has no field of its own for, such as an
    arXiv id. The model keeps its own keys under that name and reports anything it
    had to ignore.

    Attributes
    ----------
    name : str
        Recorded as the provenance source of the fields it returns.
    schemes : tuple of str
        Identifier schemes it accepts, such as ``("doi",)``. The library picks a
        resolver by scheme, not by name.
    """

    name: str
    schemes: tuple[str, ...]

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        """Look one identifier up.

        Parameters
        ----------
        identifier : str
            The bare identifier, without its scheme prefix.

        Returns
        -------
        fields : dict or None
            CSL fields, optionally including a ``custom`` payload. ``None`` when the
            lookup failed.
        error : str or None
            Why the lookup failed, for the caller to report. ``None`` on success.
        """

        ...


class Repository(Protocol):
    """Where records live.

    The core never assumes a file layout: everything to do with storage goes through
    this port. A question a repository cannot answer yields ``None`` or an empty
    collection rather than an exception.
    """

    def save(self, reference: Reference) -> None:
        """Store a reference, replacing what is stored under the same identity."""

        ...

    def all(self) -> list[Reference]:
        """Return every stored reference."""

        ...

    def get(self, reference_id: str) -> Reference | None:
        """Return one reference by identity, or ``None`` if there is none."""

        ...

    def delete(self, reference: Reference) -> None:
        """Remove a reference. Removing what is not stored is not an error."""

        ...

    def find_by_key(self, key: str) -> Reference | None:
        """Return the reference a citation key or alias names, or ``None``."""

        ...

    def keys(self) -> set[str]:
        """Return every key and alias in use, so a new key can avoid them."""

        ...

    def reconcile(self) -> ReconcileReport:
        """Report where the stored records and this repository disagree."""

        ...


@runtime_checkable
class Organizer(Protocol):
    """A repository whose records sit in files that can be moved.

    Kept apart from ``Repository`` on purpose: a remote or database-backed
    repository has no paths to hand out, so it simply does not implement this.
    """

    def organize(self, reference: Reference) -> tuple[Path, Path] | None:
        """Move one record onto the current layout.

        Parameters
        ----------
        reference : Reference
            The record to place. Nothing happens if it already sits where the layout
            says it belongs.

        Returns
        -------
        move : tuple of (pathlib.Path, pathlib.Path) or None
            Where the record was and where it went, or ``None`` when it did not have
            to move.
        """

        ...


@runtime_checkable
class AttachmentLayout(Protocol):
    """A layout that can place attachment files, not only records.

    Separate from ``Layout`` so an existing layout implementation keeps working: a
    layout that does not place attachments simply does not implement this.
    """

    def attachment_for(self, reference: Reference, source: Path) -> Path:
        """Name the destination of a file that is about to be copied in.

        Parameters
        ----------
        reference : Reference
            The record the file will belong to; it supplies the pattern's fields.
        source : pathlib.Path
            The file being attached; it supplies ``{original}`` and ``{ext}``.

        Returns
        -------
        pathlib.Path
            Where the copy belongs. This is the wanted name, not the final one: the
            library adds a suffix when other bytes already sit under that name.
        """

        ...


class Layout(Protocol):
    """Where a record sits and what its files are called.

    A layout is a plugin: swapping it must not require touching the core.

    Attributes
    ----------
    root : pathlib.Path
        The library's root directory. Every record path lies beneath it.
    """

    root: Path

    def directory_for(self, reference: Reference) -> Path:
        """Return the directory that belongs to one record."""

        ...

    def record_for(self, reference: Reference) -> Path:
        """Return the file that holds one record."""

        ...
