"""PROTOTYPE — persistence: layout + repository (ADR 0001, Q4, Q9)."""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

import yaml

from .model import Reference

RECORD_NAME = "refman.csl.yaml"


class DefaultLayout:
    """One directory per record: <root>/<year>-<key>/refman.csl.yaml."""

    def __init__(self, root: str | Path, pattern: str = "{year}-{key}") -> None:
        self.root = Path(root)
        self.pattern = pattern

    def dir_for(self, ref: Reference) -> Path:
        return self.root / self.pattern.format(year=ref.year, key=ref.citation_key)

    def record_for(self, ref: Reference) -> Path:
        return self.dir_for(ref) / RECORD_NAME


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


class InMemoryRepository:
    """Second adapter: no I/O, for tests."""

    def __init__(self) -> None:
        self._items: dict[str, Reference] = {}

    def save(self, ref: Reference) -> None:
        self._items[ref.id] = ref

    def get(self, ref_id: str) -> Reference | None:
        return self._items.get(ref_id)

    def all(self) -> list[Reference]:
        return list(self._items.values())

    def delete(self, ref_id: str) -> None:
        self._items.pop(ref_id, None)

    def keys(self) -> set[str]:
        out: set[str] = set()
        for ref in self._items.values():
            out.add(ref.citation_key)
            out.update(ref.aliases)
        return out

    def find_by_key(self, key: str) -> Reference | None:
        for ref in self._items.values():
            if ref.citation_key == key or key in ref.aliases:
                return ref
        return None

    def reconcile(self) -> dict:
        return {"missing": [], "changed": [], "adopted": [], "orphaned": []}


class DirectoryRepository(InMemoryRepository):
    """Records on disk, index in memory (stands in for SQLite)."""

    def __init__(self, layout: DefaultLayout) -> None:
        super().__init__()
        self.layout = layout
        self._paths: dict[str, Path] = {}
        self._hashes: dict[str, str] = {}

    # --- write --------------------------------------------------------------
    def save(self, ref: Reference) -> None:
        path = self.layout.record_for(ref)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(yaml.safe_dump(ref.to_csl(), allow_unicode=True, sort_keys=False), encoding="utf-8")
        os.replace(tmp, path)
        # A key change moves the layout path; the old file must not stay behind.
        old = self._paths.get(ref.id)
        if old is not None and old != path and old.exists():
            old.unlink()
            try:
                old.parent.rmdir()
            except OSError:
                pass
        super().save(ref)
        self._paths[ref.id] = path
        self._hashes[ref.id] = _sha(path)

    def organize(self, ref: Reference) -> tuple[Path, Path] | None:
        """Move a record onto its layout path. Returns (old, new)."""
        target = self.layout.record_for(ref)
        current = self._paths.get(ref.id)
        if current is None or current == target:
            return None
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(current), str(target))
        try:
            current.parent.rmdir()
        except OSError:
            pass
        self._paths[ref.id] = target
        self._hashes[ref.id] = _sha(target)
        return current, target

    # --- read ---------------------------------------------------------------
    def load(self) -> list[Reference]:
        self.root_scan()
        return self.all()

    def root_scan(self) -> None:
        for path in sorted(self.layout.root.rglob(RECORD_NAME)):
            try:
                doc = yaml.safe_load(path.read_text(encoding="utf-8"))
                ref = Reference.from_csl(doc)
            except Exception:  # noqa: BLE001 - a corrupt file must not kill the scan
                continue
            super().save(ref)
            self._paths[ref.id] = path
            self._hashes[ref.id] = _sha(path)

    # --- reconcile ----------------------------------------------------------
    def reconcile(self) -> dict:
        report = {"missing": [], "changed": [], "adopted": [], "orphaned": []}

        for ref_id, path in list(self._paths.items()):
            if not path.exists():
                report["missing"].append((ref_id, str(path)))
            elif _sha(path) != self._hashes.get(ref_id):
                report["changed"].append((ref_id, str(path)))
                doc = yaml.safe_load(path.read_text(encoding="utf-8"))
                ref = Reference.from_csl(doc)
                self._items[ref.id] = ref
                self._hashes[ref.id] = _sha(path)

        for path in sorted(self.layout.root.rglob(RECORD_NAME)):
            if path in self._paths.values():
                continue
            try:
                ref = Reference.from_csl(yaml.safe_load(path.read_text(encoding="utf-8")))
            except Exception:  # noqa: BLE001 - no readable metadata
                report["orphaned"].append(str(path))
                continue
            if ref.id in self._items:
                report["changed"].append((ref.id, str(path)))
                continue
            report["adopted"].append((ref.id, str(path)))
            super().save(ref)
            self._paths[ref.id] = path
            self._hashes[ref.id] = _sha(path)

        return report
