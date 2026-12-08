"""The EndNote tables, exercised row by row.

EndNote speaks two dialects — tagged text and XML — and each has its own type table, so a
row is checked in the dialect that carries it. Export names a type and a number; the same
records come back as the CSL type the row says.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from endnote_support import manager_at
from pyrefman_endnote import entries_from_text
from pyrefman_endnote.export import _REF_TYPES
from pyrefman_endnote.tagged import _SINGLE_FIELDS, _TYPE_NAMES
from pyrefman_endnote.xml import _REF_TYPE_NAMES, _REF_TYPE_NUMBERS


def tagged(type_name: str | None = None, tag: str | None = None, value: str = "value") -> str:
    lines = []
    if type_name is not None:
        lines.append(f"%0 {type_name}")
    lines.append("%T A Work" if tag != "T" else f"%T {value}")
    if tag is not None and tag != "T":
        lines.append(f"%{tag} {value}")
    return "\n".join(lines) + "\n"


def xml_body(ref_name: str = "Generic", number: str = "", inner: str = "") -> str:
    return (
        "<xml><records><record>"
        f'<ref-type name="{ref_name}">{number}</ref-type>'
        f"<titles><title>A Work</title></titles>{inner}"
        "</record></records></xml>"
    )


@pytest.mark.parametrize("name,csl", sorted(_TYPE_NAMES.items()))
def test_every_tagged_type_name_reads_as_its_csl_type(name: str, csl: str) -> None:
    entries, warnings = entries_from_text(tagged(name))
    assert entries[0].type == csl
    assert warnings == []


@pytest.mark.parametrize("name,csl", sorted(_REF_TYPE_NAMES.items()))
def test_every_xml_type_name_reads_as_its_csl_type(name: str, csl: str) -> None:
    entries, warnings = entries_from_text(xml_body(name))
    assert entries[0].type == csl
    assert warnings == []


@pytest.mark.parametrize("number,csl", sorted(_REF_TYPE_NUMBERS.items()))
def test_an_unknown_xml_type_name_falls_back_to_its_number(number: str, csl: str) -> None:
    entries, _ = entries_from_text(xml_body("Not A Known Name", number))
    assert entries[0].type == csl


@pytest.mark.parametrize("tag,csl", sorted(_SINGLE_FIELDS.items()))
def test_every_tagged_field_tag_lands_on_its_csl_field(tag: str, csl: str) -> None:
    entries, warnings = entries_from_text(tagged("Journal Article", tag))
    assert entries[0].fields[csl] == "value"
    assert warnings == []


@pytest.mark.parametrize("csl,names", sorted(_REF_TYPES.items()))
def test_every_csl_type_is_written_with_its_endnote_name(
    tmp_path: Path, csl: str, names: tuple[str, str]
) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "A Work"}, type=csl, key="work")
    written = manager.export_to(tmp_path / "out.xml", fmt="endnote")

    record = ET.fromstring(written.read_text(encoding="utf-8")).find(".//record")
    ref_type = record.find("ref-type")
    assert ref_type is not None and ref_type.get("name") == names[0]


@pytest.mark.parametrize("csl,names", sorted(_REF_TYPES.items()))
def test_an_exported_record_reads_back_as_its_csl_type(
    tmp_path: Path, csl: str, names: tuple[str, str]
) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "A Work"}, type=csl, key="work")
    written = manager.export_to(tmp_path / "out.xml", fmt="endnote")

    entries, _ = entries_from_text(written.read_text(encoding="utf-8"))
    assert entries[0].type == csl
