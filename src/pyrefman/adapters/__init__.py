"""Adapters: the directory-backed repository and the default layout."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

import yaml

from ..core.model import Reference
from ..core.reconcile import Finding, ReconcileReport
from ..ports import Layout

RECORD_NAME = "refman.csl.yaml"

#: Where the repository remembers what it saw last time. Deleting it costs nothing
#: but one round of reports — the records are the truth, this is a memo.
INDEX_NAME = ".refman-index.json"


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
        #: What the previous run saw: reference id -> {path, digest}.
        self._known: dict[str, dict[str, str]] = self._read_index()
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
        self._note(reference.id)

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
        self._note(reference.id)
        return current, target

    def reconcile(self) -> ReconcileReport:
        """Compare the records on disk with what the last run saw.

        The comparison is against the cached index, not against this process's own
        memory, so a record deleted or edited while the tool was closed is a difference
        too. Reports, never repairs by guessing: a missing record stays reported until
        someone puts the file back, and an unreadable one is left alone.
        """
        report = ReconcileReport()

        for reference_id, entry in self._known.items():
            known_path = self._resolve(entry.get("path", ""))
            if not entry.get("path") or not known_path.exists():
                report.missing.append(Finding(path=known_path, reference_id=reference_id))
                continue
            try:
                digest = _digest(known_path)
            except OSError:
                report.orphaned.append(Finding(path=known_path, reference_id=reference_id))
                continue
            if digest == entry.get("digest"):
                self._paths.setdefault(reference_id, known_path)
                self._digests.setdefault(reference_id, digest)
                continue

            reference = self._read(known_path)
            if reference is None:
                report.orphaned.append(Finding(path=known_path, reference_id=reference_id))
                continue
            if reference.id != reference_id:
                # The identity was edited outside the tool: the cached entry is a ghost.
                self._forget(reference_id)
            self._remember_digest(reference.id, known_path, digest)
            report.changed.append(Finding(path=known_path, reference_id=reference.id))

        # Records on disk that the cache has never seen, including one left by another
        # machine or a hand copy.
        known_paths = {
            self._resolve(entry["path"]) for entry in self._known.values() if entry.get("path")
        }
        for path in sorted(self.layout.root.rglob(RECORD_NAME)):
            if path in known_paths:
                continue
            reference = self._read(path)
            if reference is None:
                report.orphaned.append(Finding(path=path))
                continue
            try:
                digest = _digest(path)
            except OSError:
                report.orphaned.append(Finding(path=path, reference_id=reference.id))
                continue
            self._remember_digest(reference.id, path, digest)
            report.adopted.append(Finding(path=path, reference_id=reference.id))

        self._known = self._snapshot(report)
        self._write_index()
        return report

    def _snapshot(self, report: ReconcileReport) -> dict[str, dict[str, str]]:
        """What to remember: everything on disk, plus what is still reported missing.

        A reference whose record was deleted keeps its entry, so the loss stays visible
        until someone restores the file. Anything else that vanished from the index —
        a ghost whose identity was edited elsewhere — is dropped rather than carried.
        """
        remembered = {
            reference_id: {
                "path": self._store(path),
                "digest": self._digests.get(reference_id, ""),
            }
            for reference_id, path in self._paths.items()
        }
        for finding in report.missing:
            if finding.reference_id is not None:
                entry = self._known.get(finding.reference_id)
                remembered[finding.reference_id] = entry or {
                    "path": self._store(finding.path),
                    "digest": "",
                }
        return remembered

    def _note(self, reference_id: str) -> None:
        """Record one reference in the cache and persist it."""
        path = self._paths.get(reference_id)
        if path is None:
            return
        self._known[reference_id] = {
            "path": self._store(path),
            "digest": self._digests.get(reference_id, ""),
        }
        self._write_index()

    def _read_index(self) -> dict[str, dict[str, str]]:
        """Read the cache, ignoring anything that is not a usable entry.

        A corrupt cache costs one round of reports; it must never stop a library from
        opening.
        """
        try:
            data = json.loads(self._index_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        return {
            str(reference_id): {"path": str(entry["path"]), "digest": str(entry.get("digest", ""))}
            for reference_id, entry in data.items()
            if isinstance(entry, dict) and isinstance(entry.get("path"), str)
        }

    def _store(self, path: Path) -> str:
        """A path as the cache holds it: relative to the library root when possible."""
        try:
            return path.relative_to(self.layout.root).as_posix()
        except ValueError:
            return str(path)

    def _resolve(self, stored: str) -> Path:
        candidate = Path(stored)
        return candidate if candidate.is_absolute() else self.layout.root / candidate

    def _write_index(self) -> None:
        try:
            temporary = self._index_path().with_suffix(".tmp")
            temporary.write_text(
                json.dumps(self._known, indent=2, sort_keys=True, ensure_ascii=False),
                encoding="utf-8",
            )
            os.replace(temporary, self._index_path())
        except OSError:
            pass  # a read-only library still works, without cross-run detection

    def _index_path(self) -> Path:
        return self.layout.root / INDEX_NAME

    def _remember_digest(self, reference_id: str, path: Path, digest: str) -> None:
        """Re-read a record from disk: the in-memory copy is the stale one."""
        reference = self._read(path)
        if reference is None:
            return
        self._items[reference.id] = reference
        self._paths[reference.id] = path
        self._digests[reference.id] = digest

    def _read(self, path: Path) -> Reference | None:
        """A record, or ``None`` when the file carries no readable metadata."""
        try:
            return Reference.from_csl(yaml.safe_load(path.read_text(encoding="utf-8")))
        except (OSError, UnicodeDecodeError, yaml.YAMLError, KeyError, TypeError, AttributeError):
            return None

    def _remember(self, reference: Reference, path: Path) -> None:
        """Register what was just read, without touching the cached baseline.

        Refreshing the baseline here would erase exactly the difference reconcile is
        supposed to find.
        """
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
        # A merged-away reference must not be reported missing for the rest of time.
        self._known.pop(reference.id, None)
        self._write_index()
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
