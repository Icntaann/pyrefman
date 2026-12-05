"""Ports: the contracts the core depends on, implemented by adapters and plugins."""

from __future__ import annotations

from typing import Protocol

from .core.model import Reference


class Repository(Protocol):
    """Where records live."""

    def save(self, reference: Reference) -> None: ...

    def all(self) -> list[Reference]: ...

    def get(self, reference_id: str) -> Reference | None: ...

    def find_by_key(self, key: str) -> Reference | None: ...

    def keys(self) -> set[str]: ...
