"""Choosing an importer by name with ``fmt=``.

The escape hatch from detection: a caller who knows the format names the importer
instead of letting a suffix, a signature or a sniff decide. Nothing else runs.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from support import StubImporter, manager_with, write

from pyrefman.core.selection import Signature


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


def test_fmt_beats_a_signature_decision(tmp_path: Path) -> None:
    mods = StubImporter(
        "mods",
        (".xml",),
        "MODS record",
        signatures=(Signature(kind="xml-root", value="mods"),),
    )
    endnote = StubImporter(
        "endnote",
        (".xml",),
        "EndNote record",
        signatures=(Signature(kind="xml-root", value="endnote"),),
    )
    manager = manager_with(tmp_path, mods, endnote)
    source = write(tmp_path, "mods.xml", "<mods><titleInfo/></mods>")

    manager.import_from(source, fmt="endnote")

    assert [reference.title for reference in manager.find("EndNote record")] == ["EndNote record"]
    assert manager.find("MODS record") == []
