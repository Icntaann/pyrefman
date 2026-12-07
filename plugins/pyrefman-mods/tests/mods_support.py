"""Helpers the MODS tests share, so one change to the setup does not break two files."""

from __future__ import annotations

from pathlib import Path

from pyrefman_mods import ModsExporter, ModsImporter

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry


def manager_at(root: Path) -> ReferenceManager:
    """A manager with the MODS importer and exporter registered."""
    registry = Registry()
    registry.register("importers", ModsImporter())
    registry.register("exporters", ModsExporter())
    return ReferenceManager(root, registry=registry)


def write(path: Path, body: str) -> Path:
    """Write UTF-8 text to a path and return it, for chaining into ``import_from``."""
    path.write_text(body, encoding="utf-8")
    return path


def write_encoded(path: Path, body: str, encoding: str) -> Path:
    """Write text in the given encoding and return the path."""
    path.write_bytes(body.encode(encoding))
    return path
