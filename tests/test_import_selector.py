"""Choosing an importer by name with ``fmt=``.

The escape hatch from detection: a caller who knows the format names the importer
instead of letting a suffix, a signature or a sniff decide. Nothing else runs.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pyrefman import ReferenceManager
from pyrefman.core.importing import ImportedEntry
from pyrefman.plugins import Registry


class StubImporter:
    """An importer that yields one entry, labelled with the importer's own name."""

    def __init__(self, name: str, extensions: tuple[str, ...], title: str) -> None:
        self.name = name
        self.extensions = extensions
        self._title = title

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        return (
            [ImportedEntry(key=self.name, type="article", fields={"title": self._title})],
            [],
        )


def manager_with(tmp_path: Path, *importers: StubImporter) -> ReferenceManager:
    registry = Registry()
    for importer in importers:
        registry.register("importers", importer)
    return ReferenceManager(tmp_path / "library", registry=registry)


def test_fmt_selects_between_two_importers_for_the_same_suffix(tmp_path: Path) -> None:
    first = StubImporter("alpha", (".txt",), "From alpha")
    second = StubImporter("beta", (".txt",), "From beta")
    manager = manager_with(tmp_path, first, second)
    source = tmp_path / "in.txt"
    source.write_text("", encoding="utf-8")

    report = manager.import_from(source, fmt="beta")

    assert [reference.title for reference in manager.find("")] == ["From beta"]
    assert len(report.added) == 1


def test_an_unknown_fmt_lists_the_importer_names(tmp_path: Path) -> None:
    manager = manager_with(
        tmp_path,
        StubImporter("alpha", (".txt",), "From alpha"),
        StubImporter("beta", (".txt",), "From beta"),
    )
    source = tmp_path / "in.txt"
    source.write_text("", encoding="utf-8")

    with pytest.raises(ValueError) as raised:
        manager.import_from(source, fmt="gamma")

    message = str(raised.value)
    assert "gamma" in message
    assert "alpha" in message
    assert "beta" in message


def test_fmt_selects_an_importer_that_declares_no_signatures(tmp_path: Path) -> None:
    bare = StubImporter("bare", (), "From bare")
    manager = manager_with(tmp_path, bare)
    source = tmp_path / "unknown.dat"
    source.write_text("", encoding="utf-8")

    report = manager.import_from(source, fmt="bare")

    assert [reference.title for reference in manager.find("")] == ["From bare"]
    assert len(report.added) == 1
