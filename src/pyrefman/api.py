"""The public façade: what callers use."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .adapters import DefaultLayout, DirectoryRepository
from .core.keys import KeyFn, default_key, ensure_unique
from .core.model import Reference
from .ports import Layout


class ReferenceManager:
    """A library of references under one root directory."""

    def __init__(
        self,
        root: str | Path,
        *,
        layout: Layout | None = None,
        key_fn: KeyFn = default_key,
    ) -> None:
        self.layout: Layout = layout or DefaultLayout(root)
        self.key_fn = key_fn
        self.repository = DirectoryRepository(self.layout)
        #: Set when a key had to change; carries ``(requested, used)``.
        self.last_collision: tuple[str, str] | None = None

    def add(
        self,
        fields: dict[str, Any],
        *,
        type: str = "article",
        key: str | None = None,
        source: str = "manual",
    ) -> Reference:
        """Create a reference, give it a unique key and write its record."""
        reference = Reference.create(
            type=type, citation_key=key or "", fields=fields, source=source
        )
        proposed = key or self.key_fn(reference, frozenset(self.repository.keys()))

        final_key, collided_with = ensure_unique(proposed, self.repository.keys())
        if collided_with is not None:
            self.last_collision = (collided_with, final_key)
        reference.citation_key = final_key

        self.repository.save(reference)
        return reference

    def find(self, query: str) -> list[Reference]:
        """References whose title, citation key or author matches the query."""
        needle = query.lower()
        return [
            reference
            for reference in self.repository.all()
            if needle in reference.title.lower()
            or needle in reference.citation_key.lower()
            or any(needle in author.lower() for author in reference.authors())
        ]
