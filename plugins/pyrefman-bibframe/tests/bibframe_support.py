"""Helpers the BIBFRAME tests share, so one change to the setup does not break two files."""

from __future__ import annotations

from pathlib import Path

from pyrefman_bibframe import BibframeExporter, BibframeImporter

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry


def manager_at(root: Path, *others: object) -> ReferenceManager:
    """A manager with the BIBFRAME importer and exporter registered."""
    registry = Registry()
    for importer in others:
        registry.register("importers", importer)
    registry.register("importers", BibframeImporter())
    registry.register("exporters", BibframeExporter())
    return ReferenceManager(root, registry=registry)


def write(path: Path, body: str) -> Path:
    """Write UTF-8 text to a path and return it, for chaining into ``import_from``."""
    path.write_text(body, encoding="utf-8")
    return path
