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
        unique_keys: bool = True,
    ) -> None:
        self.layout: Layout = layout or DefaultLayout(root)
        self.key_fn = key_fn
        self.unique_keys = unique_keys
        self.repository = DirectoryRepository(self.layout)
        #: ``(requested, used)`` when the last ``add()`` had to change a key.
        self.last_collision: tuple[str, str] | None = None

    def add(
        self,
        fields: dict[str, Any],
        *,
        type: str = "article",
        key: str | None = None,
        source: str = "manual",
    ) -> Reference:
        """Create a reference, give it a key and write its record.

        Two references sharing a key would share a record path, and the second
        write would destroy the first, so uniqueness is enforced unless switched off.
        """
        self.last_collision = None
        reference = Reference.create(
            type=type, citation_key=key or "", fields=fields, source=source
        )

        taken = frozenset(self.repository.keys())
        requested = key or self.key_fn(reference, taken)
        if self.unique_keys:
            used, collided_with = ensure_unique(requested, taken)
            if collided_with is not None:
                self.last_collision = (collided_with, used)
        else:
            used = requested

        reference.citation_key = used
        self.repository.save(reference)
        return reference

    def find(self, query: str) -> list[Reference]:
        """References whose title, any key or an author matches the query."""
        return [reference for reference in self.repository.all() if reference.matches(query)]

    def rename(self, current_key: str, new_key: str) -> Reference:
        """Change a reference's citation key, keeping the old one as an alias.

        Refuses a key another reference already holds: silently suffixing what the
        caller typed would hide that the request could not be honoured.
        """
        reference = self.repository.find_by_key(current_key)
        if reference is None:
            raise KeyError(current_key)

        taken = self.repository.keys() - set(reference.all_keys())
        if new_key in taken:
            raise ValueError(f"citation key {new_key!r} is already taken")

        # Record first, index second: a failed write must not leave the index ahead.
        renamed = reference.with_key(new_key)
        self.repository.save(renamed)
        return renamed
