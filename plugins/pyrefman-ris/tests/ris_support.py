"""Helpers the RIS tests share, so one change to the setup does not break two files."""

from __future__ import annotations

from pathlib import Path

from pyrefman_ris import RisExporter, RisImporter

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry


def manager_at(root: Path) -> ReferenceManager:
    """A manager with the RIS importer and exporter registered."""
    registry = Registry()
    registry.register("importers", RisImporter())
    registry.register("exporters", RisExporter())
    return ReferenceManager(root, registry=registry)


def write_ris(tmp_path: Path, text: str) -> Path:
    """Write one RIS document to ``inbox.ris`` and return its path."""
    path = tmp_path / "inbox.ris"
    path.write_text(text, encoding="utf-8")
    return path
