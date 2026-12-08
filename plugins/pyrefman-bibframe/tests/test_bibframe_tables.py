"""The BIBFRAME tables, exercised row by row.

The ontology is far larger than this package maps, so the rows that matter are the relator
codes and the identifier elements: each is one small document on import, and one exported
document checked for the element the row promises. The shapes are the striped RDF/XML a
BIBFRAME 2.0 export uses.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from bibframe_support import manager_at
from pyrefman_bibframe import (
    _IDENTIFIERS,
    _ROLE_CODES,
    _ROLES,
    entries_from_text,
)

RDF_HEAD = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"'
    ' xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"'
    ' xmlns:bf="http://id.loc.gov/ontologies/bibframe/"'
    ' xmlns:bflc="http://id.loc.gov/ontologies/bflc/">\n'
)
BF = "http://id.loc.gov/ontologies/bibframe/"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"


def work(inner: str = "") -> str:
    return (
        RDF_HEAD
        + '<bf:Work rdf:about="https://example.org/w#Work">'
        + "<bf:title><bf:Title><bf:mainTitle>A Work</bf:mainTitle></bf:Title></bf:title>"
        + inner
        + "</bf:Work></rdf:RDF>\n"
    )


def contribution(code: str) -> str:
    return (
        "<bf:contribution><bf:Contribution><bf:agent>"
        "<bf:Agent><rdfs:label>Smith, Jane</rdfs:label></bf:Agent>"
        "</bf:agent><bf:role>"
        f'<bf:Role rdf:about="http://id.loc.gov/vocabulary/relators/{code}"/>'
        "</bf:role></bf:Contribution></bf:contribution>"
    )


def identified(element: str) -> str:
    return (
        "<bf:hasInstance><bf:Instance>"
        f"<bf:identifiedBy><bf:{element}><rdf:value>value</rdf:value>"
        f"</bf:{element}></bf:identifiedBy>"
        "</bf:Instance></bf:hasInstance>"
    )


@pytest.mark.parametrize("code,role", sorted(_ROLES.items()))
def test_every_relator_code_becomes_its_role(code: str, role: str) -> None:
    entries, _ = entries_from_text(work(contribution(code)))
    assert entries[0].fields[role] == [{"family": "Smith", "given": "Jane"}]


@pytest.mark.parametrize("element,csl", sorted(_IDENTIFIERS.items()))
def test_every_identifier_element_lands_on_its_csl_field(element: str, csl: str) -> None:
    entries, _ = entries_from_text(work(identified(element)))
    assert entries[0].fields[csl] == "value"


@pytest.mark.parametrize("role,code", sorted(_ROLE_CODES.items()))
def test_every_role_is_written_as_its_relator_code(tmp_path: Path, role: str, code: str) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {"title": "A Work", role: [{"family": "Smith", "given": "Jane"}]},
        type="book",
        key="work",
    )
    written = manager.export_to(tmp_path / "out.rdf", fmt="bibframe")

    root = ET.fromstring(written.read_text(encoding="utf-8"))
    role_element = root.find(f".//{{{BF}}}Role")
    assert role_element is not None
    assert role_element.get(f"{{{RDF}}}about", "").endswith(f"/{code}")


@pytest.mark.parametrize(
    "csl,element", sorted((field, name) for name, field in _IDENTIFIERS.items())
)
def test_every_identifier_is_written_as_its_element(tmp_path: Path, csl: str, element: str) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "A Work", csl: "value"}, type="book", key="work")
    written = manager.export_to(tmp_path / "out.rdf", fmt="bibframe")

    root = ET.fromstring(written.read_text(encoding="utf-8"))
    identifier = root.find(f".//{{{BF}}}{element}")
    assert identifier is not None
    value = identifier.find(f"{{{RDF}}}value")
    assert value is not None and value.text == "value"
