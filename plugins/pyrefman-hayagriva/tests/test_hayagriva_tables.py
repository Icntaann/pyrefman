"""The Hayagriva tables, exercised row by row.

The format is read and written through the same package, so each row is checked at the
seam the package offers: a minimal YAML entry for the reader, a one-record export for the
writer. The type names come from Hayagriva's own vocabulary; the round-trip case keeps the
two directions of the table in agreement.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from hayagriva_support import manager_at
from pyrefman_hayagriva import (
    _ARTICLE_PARENTS,
    _CSL_TYPES,
    _EXPORT_FIELDS,
    _FIELDS,
    _PARENT_TYPES,
    _SERIALS,
    _TYPES,
    HayagrivaImporter,
)


def read(tmp_path: Path, body: str):
    path = tmp_path / "in.yaml"
    path.write_text(body, encoding="utf-8")
    return HayagrivaImporter().load(path)


def exported(tmp_path: Path, csl_type: str, fields: dict[str, object] | None = None) -> dict:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "A Work", **(fields or {})}, type=csl_type, key="work")
    written = manager.export_to(tmp_path / "out.yaml", fmt="hayagriva")
    return yaml.safe_load(written.read_text(encoding="utf-8"))["work"]


@pytest.mark.parametrize("hayagriva,csl", sorted(_TYPES.items()))
def test_every_type_reads_as_its_csl_type(tmp_path: Path, hayagriva: str, csl: str) -> None:
    entries, warnings = read(tmp_path, f"work:\n  type: {hayagriva}\n  title: A Work\n")
    assert entries[0].type == csl
    assert warnings == []


@pytest.mark.parametrize("parent,csl", sorted(_ARTICLE_PARENTS.items()))
def test_an_article_parent_decides_the_article_type(tmp_path: Path, parent: str, csl: str) -> None:
    body = (
        "work:\n  type: article\n  title: A Work\n"
        f"  parent:\n    type: {parent}\n    title: The Venue\n"
    )
    entries, _ = read(tmp_path, body)
    assert entries[0].type == csl


@pytest.mark.parametrize("hayagriva,csl", sorted(_FIELDS.items()))
def test_every_field_row_lands_on_its_csl_field(tmp_path: Path, hayagriva: str, csl: str) -> None:
    body = f"work:\n  type: book\n  title: A Work\n  {hayagriva}: value\n"
    entries, warnings = read(tmp_path, body)
    assert entries[0].fields[csl] == "value"
    assert warnings == []


@pytest.mark.parametrize("hayagriva,csl", sorted(_SERIALS.items()))
def test_every_serial_number_lands_on_its_csl_field(
    tmp_path: Path, hayagriva: str, csl: str
) -> None:
    body = f"work:\n  type: book\n  title: A Work\n  serial-number:\n    {hayagriva}: 10.1234/x\n"
    entries, _ = read(tmp_path, body)
    assert entries[0].fields[csl] == "10.1234/x"


@pytest.mark.parametrize("csl,hayagriva", sorted(_CSL_TYPES.items()))
def test_every_csl_type_is_written_as_its_hayagriva_type(
    tmp_path: Path, csl: str, hayagriva: str
) -> None:
    assert exported(tmp_path, csl)["type"] == hayagriva


@pytest.mark.parametrize("csl,parent", sorted(_PARENT_TYPES.items()))
def test_the_parent_kind_follows_the_csl_type(tmp_path: Path, csl: str, parent: str) -> None:
    entry = exported(tmp_path, csl, {"container-title": "The Venue"})
    assert entry["parent"]["type"] == parent


@pytest.mark.parametrize("csl,hayagriva", _EXPORT_FIELDS)
def test_every_exported_field_is_written_under_its_hayagriva_name(
    tmp_path: Path, csl: str, hayagriva: str
) -> None:
    assert exported(tmp_path, "book", {csl: "value"})[hayagriva] == "value"


@pytest.mark.parametrize(
    "csl,hayagriva",
    sorted((csl, name) for csl, name in _CSL_TYPES.items() if csl != "misc"),
)
def test_an_exported_record_reads_back_as_a_type_of_the_same_kind(
    tmp_path: Path, csl: str, hayagriva: str
) -> None:
    written = manager_at(tmp_path / "library")
    written.add({"title": "A Work", "container-title": "The Venue"}, type=csl, key="work")
    path = written.export_to(tmp_path / "out.yaml", fmt="hayagriva")
    entries, _ = HayagrivaImporter().load(path)
    assert _CSL_TYPES[entries[0].type] == hayagriva


def test_misc_reads_back_as_the_catch_all(tmp_path: Path) -> None:
    written = manager_at(tmp_path / "library")
    written.add({"title": "A Work"}, type="misc", key="work")
    path = written.export_to(tmp_path / "out.yaml", fmt="hayagriva")
    entries, _ = HayagrivaImporter().load(path)
    assert entries[0].type == "article"
