"""Ports: the contracts the core depends on, implemented by adapters and plugins."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from .core.importing import ImportedEntry
from .core.model import Reference
from .core.reconcile import ReconcileReport


@runtime_checkable
class Importer(Protocol):
    """Reads one file format into entries the core can take."""

    name: str
    extensions: tuple[str, ...]

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]: ...


@runtime_checkable
class Resolver(Protocol):
    """Turns an identifier into CSL fields.

    A resolver that cannot answer returns an error string instead of raising: an
    unresolvable identifier is normal, not exceptional. Fields may carry a ``custom``
    dict — identifiers CSL has no field for, such as an arXiv id. The model keeps its own
    keys under that name and reports anything it had to ignore.
    """

    name: str
    schemes: tuple[str, ...]

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]: ...


class Repository(Protocol):
    """Where records live."""

    def save(self, reference: Reference) -> None: ...

    def all(self) -> list[Reference]: ...

    def get(self, reference_id: str) -> Reference | None: ...

    def delete(self, reference: Reference) -> None: ...

    def find_by_key(self, key: str) -> Reference | None: ...

    def keys(self) -> set[str]: ...

    def reconcile(self) -> ReconcileReport: ...


@runtime_checkable
class Organizer(Protocol):
    """A repository whose records sit in files that can be moved.

    Kept apart from ``Repository`` on purpose: a remote or database-backed repository
    has no paths to hand out, so it simply does not implement this.
    """

    def organize(self, reference: Reference) -> tuple[Path, Path] | None: ...


@runtime_checkable
class AttachmentLayout(Protocol):
    """A layout that can place attachment files, not only records.

    Separate from ``Layout`` so an existing layout implementation keeps working: a layout
    that does not place attachments simply does not implement this.
    """

    def attachment_for(self, reference: Reference, source: Path) -> Path: ...


class Layout(Protocol):
    """Where a record sits and what its files are called.

    A layout is a plugin: swapping it must not require touching the core.
    """

    root: Path

    def directory_for(self, reference: Reference) -> Path: ...

    def record_for(self, reference: Reference) -> Path: ...
