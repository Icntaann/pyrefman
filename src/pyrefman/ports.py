"""Ports: the contracts the core depends on, implemented by adapters and plugins."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from .core.model import Reference


class Repository(Protocol):
    """Where records live."""

    def save(self, reference: Reference) -> None: ...

    def all(self) -> list[Reference]: ...

    def get(self, reference_id: str) -> Reference | None: ...

    def delete(self, reference: Reference) -> None: ...

    def organize(self, reference: Reference) -> tuple[Path, Path] | None: ...

    def find_by_key(self, key: str) -> Reference | None: ...

    def keys(self) -> set[str]: ...


class Layout(Protocol):
    """Where a record sits and what its files are called.

    A layout is a plugin: swapping it must not require touching the core.
    """

    root: Path

    def directory_for(self, reference: Reference) -> Path: ...

    def record_for(self, reference: Reference) -> Path: ...
