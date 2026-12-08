"""The CFF tables, exercised row by row.

A CFF file is one entry, so each case is a small document with the row's key and nothing
else. The literals are CFF's own type and key vocabulary; the two directions are checked
separately because CFF has more types than CSL and fewer than BibLaTeX.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from cff_support import manager_at
from pyrefman_cff import _CSL_TYPES, _FIELDS, _TYPES, CffImporter


def read(tmp_path: Path, body: str):
    path = tmp_path / "CITATION.cff"
    path.write_text(body, encoding="utf-8")
    return CffImporter().load(path)


def document(cff_type: str, extra: str = "") -> str:
    return f"cff-version: 1.2.0\ntype: {cff_type}\ntitle: A Work\n{extra}"


@pytest.mark.parametrize("cff,csl", sorted(_TYPES.items()))
def test_every_type_reads_as_its_csl_type(tmp_path: Path, cff: str, csl: str) -> None:
    entries, warnings = read(tmp_path, document(cff))
    assert entries[0].type == csl
    assert warnings == []


def test_an_unknown_type_is_reported_and_read_as_misc(tmp_path: Path) -> None:
    entries, warnings = read(tmp_path, document("something-new"))
    assert entries[0].type == "misc"
    assert any("something-new" in warning for warning in warnings)


@pytest.mark.parametrize("cff,csl", sorted(_FIELDS.items()))
def test_every_field_row_lands_on_its_csl_field(tmp_path: Path, cff: str, csl: str) -> None:
    entries, warnings = read(tmp_path, document("software", f"{cff}: value\n"))
    assert entries[0].fields[csl] == "value"
    assert warnings == []


@pytest.mark.parametrize("csl,cff", sorted(_CSL_TYPES.items()))
def test_every_csl_type_is_written_as_its_cff_type(tmp_path: Path, csl: str, cff: str) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {"title": "A Work", "author": [{"family": "Smith", "given": "Jane"}]},
        type=csl,
        key="work",
    )
    written = manager.export_to(tmp_path / "out.cff", fmt="cff")

    document = yaml.safe_load(written.read_text(encoding="utf-8"))
    entry = document.get("preferred-citation", document)
    assert entry["type"] == cff


@pytest.mark.parametrize("csl", ["chapter", "webpage"])
def test_a_csl_type_without_a_cff_counterpart_is_written_as_misc(tmp_path: Path, csl: str) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {"title": "A Work", "author": [{"family": "Smith", "given": "Jane"}]},
        type=csl,
        key="work",
    )
    written = manager.export_to(tmp_path / "out.cff", fmt="cff")

    document = yaml.safe_load(written.read_text(encoding="utf-8"))
    entry = document.get("preferred-citation", document)
    assert entry["type"] == "misc"
