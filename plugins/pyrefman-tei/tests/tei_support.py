"""Helpers the TEI tests share, so one change to the setup does not break two files."""

from __future__ import annotations

from pathlib import Path

from pyrefman_tei import TeiExporter

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry


def manager_at(root: Path) -> ReferenceManager:
    """A manager with the TEI exporter registered."""
    registry = Registry()
    registry.register("exporters", TeiExporter())
    return ReferenceManager(root, registry=registry)
