"""Helpers the tagged-text tests share, so one change to the setup does not break two files."""

from __future__ import annotations

from pathlib import Path

from pyrefman_tagged import IsiImporter, ReferImporter, RefworksImporter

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
    return manager_with(root, ReferImporter())


def refworks_manager_at(root: Path) -> ReferenceManager:
    """A manager with the RefWorks importer registered."""
    return manager_with(root, RefworksImporter())


def write(path: Path, body: str, encoding: str = "utf-8") -> Path:
    """Write text to a path in one encoding and return it, for chaining."""
    path.write_bytes(body.encode(encoding))
    return path
