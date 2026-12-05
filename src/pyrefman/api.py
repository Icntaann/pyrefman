"""The public façade: what callers use."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .adapters import DefaultLayout, DirectoryRepository
from .core.keys import KeyFn, default_key, ensure_unique
from .core.matching import identifier_of, normalise_title
from .core.merge import MergeReport
from .core.merge import merge as merge_references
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
        #: The account of the last merge, when ``add()`` folded into an existing work.
        self.last_merge: MergeReport | None = None

    def add(
        self,
        fields: dict[str, Any],
        *,
        type: str = "article",
        key: str | None = None,
        source: str = "manual",
    ) -> Reference:
        """Create a reference, or fold it into the one that already describes the work.

        Duplicates are recognised by identifier first and by normalised title second.
        Two references sharing a key would share a record path, and the second write
        would destroy the first, so uniqueness is enforced unless switched off.
        """
        self.last_collision = None
        self.last_merge = None

        incoming = Reference.create(type=type, citation_key=key or "", fields=fields, source=source)
        duplicate = self._duplicate_of(incoming)
        if duplicate is not None:
            self.last_merge = merge_references(duplicate, incoming)
            self.repository.save(duplicate)
            return duplicate

        taken = frozenset(self.repository.keys())
        requested = key or self.key_fn(incoming, taken)
        if self.unique_keys:
            used, collided_with = ensure_unique(requested, taken)
            if collided_with is not None:
                self.last_collision = (collided_with, used)
        else:
            used = requested

        incoming.citation_key = used
        self.repository.save(incoming)
        return incoming

    def _duplicate_of(self, incoming: Reference) -> Reference | None:
        identifier = identifier_of(incoming.fields)
        if identifier is not None:
            name, value = identifier
            for reference in self.repository.all():
                candidate = reference.fields.get(name)
                if isinstance(candidate, str) and candidate.strip().lower() == value:
                    return reference

        title = normalise_title(incoming.title)
        if title:
            for reference in self.repository.all():
                if normalise_title(reference.title) == title:
                    return reference
        return None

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

    def merge(self, keep_key: str, other_key: str) -> MergeReport:
        """Fold one reference into another that describes the same work."""
        keep = self.repository.find_by_key(keep_key)
        other = self.repository.find_by_key(other_key)
        if keep is None:
            raise KeyError(keep_key)
        if other is None:
            raise KeyError(other_key)
        if keep.id == other.id:
            raise ValueError("cannot merge a reference into itself")

        report = merge_references(keep, other)
        self.repository.delete(other)
        self.repository.save(keep)
        self.last_merge = report
        return report
