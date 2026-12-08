"""Helpers the CSV tests share, so one change to the setup does not break two files."""

from __future__ import annotations

import csv
from pathlib import Path

from pyrefman_csv import CsvExporter

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry


def manager_at(root: Path) -> ReferenceManager:
    """A manager with the CSV exporter registered."""
    registry = Registry()
    registry.register("exporters", CsvExporter())
    return ReferenceManager(root, registry=registry)


def read_rows(path: Path) -> list[list[str]]:
    """The written file as rows, header first."""
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle))
