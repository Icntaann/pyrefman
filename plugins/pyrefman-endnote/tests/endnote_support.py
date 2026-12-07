"""Helpers the EndNote tests share, so one change to the setup does not break two files."""

from __future__ import annotations

from pathlib import Path

from pyrefman_endnote import EndnoteExporter, EndnoteImporter

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry


def manager_at(root: Path) -> ReferenceManager:
    """A manager with the EndNote importer and exporter registered."""
    registry = Registry()
    registry.register("importers", EndnoteImporter())
    registry.register("exporters", EndnoteExporter())
    return ReferenceManager(root, registry=registry)


def write(path: Path, body: str) -> Path:
    """Write text to a path and return it, for chaining into ``import_from``."""
    path.write_text(body, encoding="utf-8")
    return path
