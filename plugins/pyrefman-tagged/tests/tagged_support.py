"""Helpers the tagged-text tests share, so one change to the setup does not break two files."""

from __future__ import annotations

from pathlib import Path

from pyrefman_tagged import IsiImporter, ReferImporter

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry


def manager_with(root: Path, *importers: object) -> ReferenceManager:
    """A manager with exactly the named importers registered, in that order."""
    registry = Registry()
    for importer in importers:
        registry.register("importers", importer)
    return ReferenceManager(root, registry=registry)


def manager_at(root: Path) -> ReferenceManager:
    """A manager with the ISI importer registered."""
    return manager_with(root, IsiImporter())


def refer_manager_at(root: Path) -> ReferenceManager:
    """A manager with the Refer importer registered."""
    registry = Registry()
    registry.register("importers", ReferImporter())
    return ReferenceManager(root, registry=registry)


def write(path: Path, body: str) -> Path:
    """Write text to a path and return it, for chaining into ``import_from``."""
    path.write_text(body, encoding="utf-8")
    return path
