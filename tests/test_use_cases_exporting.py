"""The exporting collaborator's own contract.

The subject is ``use_cases.exporting.Exporting`` driven through the context it is given,
not the façade: ``ReferenceManager.export_to`` is covered by the façade suites and would
hide which half a missing exporter belongs to.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from support import context_at

from pyrefman.core.model import Reference
from pyrefman.plugins import Registry
from pyrefman.use_cases.context import LibraryContext
from pyrefman.use_cases.exporting import Exporting
from pyrefman.use_cases.records import Records


class RecordingExporter:
    """An exporter that writes the keys it was handed, in the order it saw them."""

    name = "txt"

    def __init__(self) -> None:
        self.seen: list[str] = []

    def write(self, references: list[Reference], path: Path) -> Path:
        self.seen = [reference.citation_key for reference in references]
        path.write_text("\n".join(self.seen), encoding="utf-8")
        return path


def library(registry: Registry, tmp_path: Path) -> LibraryContext:
    """A store holding two records, and the registry a collaborator reads."""
    context = context_at(tmp_path / "library", registry)
    records = Records(context)
    records.add({"title": "On Widgets"}, key="smith2020")
    records.add({"title": "On Gadgets", "issued": {"date-parts": [[2019]]}}, key="jones2019")
    return context


def test_every_stored_reference_goes_to_the_registered_exporter(tmp_path: Path) -> None:
    exporter = RecordingExporter()
    registry = Registry()
    registry.register("exporters", exporter)
    context = library(registry, tmp_path)
    destination = tmp_path / "out.txt"

    written = Exporting(context).export_to(destination, "txt")

    assert written == destination
    assert exporter.seen == ["smith2020", "jones2019"]
    assert destination.read_text(encoding="utf-8") == "smith2020\njones2019"


def test_an_unregistered_format_names_the_ones_that_are(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("exporters", RecordingExporter())

    with pytest.raises(ValueError, match="no exporter for 'bibtex': txt"):
        Exporting(library(registry, tmp_path)).export_to(tmp_path / "out.bib", "bibtex")


def test_an_installation_with_no_exporter_says_so(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no exporter for 'bibtex': none installed"):
        Exporting(library(Registry(), tmp_path)).export_to(tmp_path / "out.bib", "bibtex")
