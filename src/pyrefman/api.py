"""The public façade: what callers use."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .adapters import DefaultLayout, DirectoryRepository
from .core.keys import KeyFn, default_key
from .core.model import Reference


class ReferenceManager:
    """A library of references under one root directory."""

    def __init__(
        self,
        root: str | Path,
        *,
        layout: DefaultLayout | None = None,
        key_fn: KeyFn = default_key,
    ) -> None:
        self.layout = layout or DefaultLayout(root)
        self.key_fn = key_fn
        self.repository = DirectoryRepository(self.layout)

    def add(
        self,
        fields: dict[str, Any],
        *,
        type: str = "article",
        key: str | None = None,
        source: str = "manual",
    ) -> Reference:
        """Create a reference and write its record."""
        reference = Reference.create(
            type=type, citation_key=key or "", fields=fields, source=source
        )
        if not key:
            reference.citation_key = self.key_fn(reference, frozenset(self.repository.keys()))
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
