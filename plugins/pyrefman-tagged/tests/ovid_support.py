"""Helpers the Ovid tests share, so one change to the setup does not break two files."""

from __future__ import annotations

from pathlib import Path

from pyrefman_tagged import OvidImporter

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry


def manager_at(root: Path, *others: object) -> ReferenceManager:
    """A manager with the Ovid importer and any other importer registered."""
    registry = Registry()
    for importer in (OvidImporter(), *others):
        registry.register("importers", importer)
    return ReferenceManager(root, registry=registry)


def write(path: Path, body: str, encoding: str = "utf-8") -> Path:
    """Write text to a path in one encoding and return it, for chaining."""
    path.write_bytes(body.encode(encoding))
    return path
