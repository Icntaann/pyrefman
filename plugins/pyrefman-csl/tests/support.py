"""Helpers the CSL tests share, so one change to the setup does not break two files."""

from __future__ import annotations

from pathlib import Path

from pyrefman_csl import (
    CslJsonExporter,
    CslJsonImporter,
    CslYamlExporter,
    CslYamlImporter,
)

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry


def manager_at(root: Path) -> ReferenceManager:
    """A manager with every importer and exporter this plugin ships registered."""
    registry = Registry()
    registry.register("importers", CslJsonImporter())
    registry.register("importers", CslYamlImporter())
    registry.register("exporters", CslJsonExporter())
    registry.register("exporters", CslYamlExporter())
    return ReferenceManager(root, registry=registry)


def write(path: Path, body: str) -> Path:
    """Write text to a path and return it, for chaining into ``import_from``."""
    path.write_text(body, encoding="utf-8")
    return path
