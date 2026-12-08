"""Helpers the Zotero RDF tests share, so one change to the setup breaks one file."""

from __future__ import annotations

from pathlib import Path

from pyrefman_zotero_rdf import ZoteroRdfExporter, ZoteroRdfImporter

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry


def manager_at(root: Path) -> ReferenceManager:
    """A manager with the Zotero RDF importer and exporter registered."""
    registry = Registry()
    registry.register("importers", ZoteroRdfImporter())
    registry.register("exporters", ZoteroRdfExporter())
    return ReferenceManager(root, registry=registry)


def write(path: Path, body: str) -> Path:
    """Write UTF-8 text to a path and return it, for chaining into ``import_from``."""
    path.write_text(body, encoding="utf-8")
    return path
