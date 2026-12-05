"""Adapters: the directory-backed repository and the default layout."""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

import yaml

from ..core.model import Reference
from ..core.reconcile import Finding, ReconcileReport
from ..ports import Layout

RECORD_NAME = "refman.csl.yaml"


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class DefaultLayout:
    """One directory per record: ``<root>/<year>-<key>/refman.csl.yaml``."""

    def __init__(self, root: str | Path, pattern: str = "{year}-{key}") -> None:
        self.root = Path(root)
        self.pattern = pattern

    def directory_for(self, reference: Reference) -> Path:
        return self.root / self.pattern.format(year=reference.year, key=reference.citation_key)

    def record_for(self, reference: Reference) -> Path:
        return self.directory_for(reference) / RECORD_NAME


class DirectoryRepository:
    """Records on disk, an index in memory. The index is rebuilt by scanning."""

    def __init__(self, layout: Layout) -> None:
        self.layout = layout
        self._items: dict[str, Reference] = {}
        #: Where each record currently sits, so a key change can drop the old file.
        self._paths: dict[str, Path] = {}
        #: What each record looked like when we last read or wrote it.
        self._digests: dict[str, str] = {}
        self.load()

    def load(self) -> None:
        """Read every record. A corrupt one is skipped, not fatal for the library."""
        for path in sorted(self.layout.root.rglob(RECORD_NAME)):
            reference = self._read(path)
            if reference is None or reference.id in self._items:
                continue
            self._remember(reference, path)

    def save(self, reference: Reference) -> None:
        path = self.layout.record_for(reference)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(
            yaml.safe_dump(reference.to_csl(), allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        os.replace(temporary, path)
        previous = self._paths.get(reference.id)
        if previous is not None and previous != path and previous.exists():
            previous.unlink()
            try:
                previous.parent.rmdir()
            except OSError:
                pass
        self._items[reference.id] = reference
        self._paths[reference.id] = path
        self._digests[reference.id] = _digest(path)

    def all(self) -> list[Reference]:
        return list(self._items.values())

    def get(self, reference_id: str) -> Reference | None:
        return self._items.get(reference_id)

    def organize(self, reference: Reference) -> tuple[Path, Path] | None:
        """Move a record onto its layout path. Returns ``(old, new)`` when it moved.

        Moves only. A record the index does not know is left alone: organising must not
        invent records, and a caller who wants it written can call ``save``.
        """
        target = self.layout.record_for(reference)
        current = self._paths.get(reference.id)
        if current is None or current == target:
            return None

        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(current), str(target))
        try:
            current.parent.rmdir()
        except OSError:
            pass  # attachments still live there; the directory stays
        self._paths[reference.id] = target
        self._digests[reference.id] = _digest(target)
        return current, target

    def reconcile(self) -> ReconcileReport:
        """Compare the records on disk with what the index believes.

        Reports, never repairs by guessing: a missing record leaves its reference in
        place, and an unreadable file is left untouched.
        """
        report = ReconcileReport()

        for reference_id, path in list(self._paths.items()):
            if not path.exists():
                report.missing.append(Finding(path=path, reference_id=reference_id))
                continue
            try:
                digest = _digest(path)
            except OSError:
                report.orphaned.append(Finding(path=path, reference_id=reference_id))
                continue
            if digest == self._digests.get(reference_id):
                continue
            reference = self._read(path)
            if reference is None:
                report.orphaned.append(Finding(path=path, reference_id=reference_id))
                continue
            if reference.id != reference_id:
                # The identity was edited outside the tool: the old entry is a ghost.
                self._forget(reference_id)
            self._items[reference.id] = reference
            self._paths[reference.id] = path
            self._digests[reference.id] = digest
            report.changed.append(Finding(path=path, reference_id=reference.id))

        known_paths = set(self._paths.values())
        for path in sorted(self.layout.root.rglob(RECORD_NAME)):
            if path in known_paths:
                continue
            reference = self._read(path)
            if reference is None:
                report.orphaned.append(Finding(path=path))
                continue
            if reference.id in self._items:
                report.changed.append(Finding(path=path, reference_id=reference.id))
                continue
            self._remember(reference, path)
            report.adopted.append(Finding(path=path, reference_id=reference.id))

        return report

    def _read(self, path: Path) -> Reference | None:
        """A record, or ``None`` when the file carries no readable metadata."""
        try:
            return Reference.from_csl(yaml.safe_load(path.read_text(encoding="utf-8")))
        except (OSError, UnicodeDecodeError, yaml.YAMLError, KeyError, TypeError, AttributeError):
            return None

    def _remember(self, reference: Reference, path: Path) -> None:
        """Register a record and the state it was read in."""
        self._items[reference.id] = reference
        self._paths[reference.id] = path
        self._digests[reference.id] = _digest(path)

    def _forget(self, reference_id: str) -> None:
        self._items.pop(reference_id, None)
        self._paths.pop(reference_id, None)
        self._digests.pop(reference_id, None)

    def delete(self, reference: Reference) -> None:
        """Forget a reference and remove its record."""
        path = self._paths.pop(reference.id, None)
        self._items.pop(reference.id, None)
        self._digests.pop(reference.id, None)
        if path is not None and path.exists():
            path.unlink()
            try:
                path.parent.rmdir()
            except OSError:
                pass  # attachments still live there; the directory stays

    def find_by_key(self, key: str) -> Reference | None:
        for reference in self._items.values():
            if key in reference.all_keys():
                return reference
        return None

    def keys(self) -> set[str]:
        collected: set[str] = set()
        for reference in self._items.values():
            collected.update(reference.all_keys())
        return collected
