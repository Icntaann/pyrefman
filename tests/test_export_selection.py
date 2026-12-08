"""Which exporter ``export_to`` reaches for, and what it is handed.

``test_plugins`` pins that a registered exporter writes and that an empty registry is
reported. These pin the selection between several exporters and the error a caller sees
when the format they asked for is the one that is missing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pytest
from support import WIDGETS

from pyrefman import Reference, ReferenceManager
from pyrefman.plugins import Registry


@dataclass
class RecordingExporter:
    """An exporter that remembers what it was asked to write.

    Attributes
    ----------
    name : str
        The format it answers to.
    seen : list of Reference
        Every reference handed to :meth:`write`, in the order it arrived.
    writes : list of pathlib.Path
        Every destination it was given.
    """

    name: str
    extensions: tuple[str, ...] = (".txt",)
    seen: list[Reference] = field(default_factory=list)
    writes: list[Path] = field(default_factory=list)

    def write(self, references: list[Reference], path: Path) -> Path:
        """Write the references and record the call.

        Parameters
        ----------
        references : list of Reference
            The records to write.
        path : pathlib.Path
            The destination file.

        Returns
        -------
        pathlib.Path
            The file written.
        """
        self.seen = list(references)
        self.writes.append(path)
        path.write_text(self.name, encoding="utf-8")
        return path


def manager_with(tmp_path: Path, *exporters: RecordingExporter) -> ReferenceManager:
    registry = Registry()
    for exporter in exporters:
        registry.register("exporters", exporter)
    return ReferenceManager(tmp_path / "library", registry=registry)


def test_export_hands_every_stored_reference_to_the_exporter(tmp_path: Path) -> None:
    exporter = RecordingExporter(name="txt")
    manager = manager_with(tmp_path, exporter)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.add(
        {
            "title": "Widgets Elsewhere",
            "author": [{"family": "Roe", "given": "M."}],
            "issued": {"date-parts": [[2021]]},
        },
        type="article-journal",
        key="roe2021",
    )

    manager.export_to(tmp_path / "out.txt", fmt="txt")

    assert sorted(reference.citation_key for reference in exporter.seen) == [
        "roe2021",
        "smith2020",
    ]


def test_export_selects_the_exporter_registered_under_the_named_format(tmp_path: Path) -> None:
    selected = RecordingExporter(name="txt")
    other = RecordingExporter(name="csv")
    manager = manager_with(tmp_path, selected, other)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    written = manager.export_to(tmp_path / "out.csv", fmt="csv")

    assert written.read_text(encoding="utf-8") == "csv"
    assert [reference.citation_key for reference in other.seen] == ["smith2020"]
    assert selected.seen == [], "the exporter whose format was not named must not run"


def test_export_defaults_to_bibtex(tmp_path: Path) -> None:
    bibtex = RecordingExporter(name="bibtex", extensions=(".bib",))
    manager = manager_with(tmp_path, bibtex)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    written = manager.export_to(tmp_path / "out.bib")

    assert written.read_text(encoding="utf-8") == "bibtex"
    assert [reference.citation_key for reference in bibtex.seen] == ["smith2020"]


def test_the_missing_exporter_error_names_the_installed_formats(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, RecordingExporter(name="csv"), RecordingExporter(name="ris"))

    with pytest.raises(ValueError, match="no exporter for 'bibtex': csv, ris"):
        manager.export_to(tmp_path / "out.bib")
