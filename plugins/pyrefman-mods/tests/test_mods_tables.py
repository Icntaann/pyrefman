"""The MODS tables, exercised row by row.

Each row is a literal another catalogue uses, so the case is one small ``mods`` document
with that literal and a title, and an export that must write the literal back. The host
rows need a ``relatedItem``, because that is where MODS puts a container's genre.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from mods_support import manager_at
from pyrefman_mods import (
    _CONTAINER_TYPES,
    _GENRE_TYPES,
    _HOST_GENRES,
    _IDENTIFIERS,
    _RESOURCE_TYPES,
    _ROLES,
    _TYPE_GENRES,
    _TYPE_RESOURCES,
    entries_from_text,
)

NS = "http://www.loc.gov/mods/v3"


def document(inner: str) -> str:
    return (
        f'<mods xmlns="{NS}" version="3.6">'
        "<titleInfo><title>A Work</title></titleInfo>"
        f"{inner}</mods>"
    )


def host(genre: str) -> str:
    return f'<relatedItem type="host"><genre>{genre}</genre></relatedItem>'


@pytest.mark.parametrize("genre,csl", sorted(_GENRE_TYPES.items()))
def test_every_genre_literal_reads_as_its_csl_type(genre: str, csl: str) -> None:
    entries, _ = entries_from_text(document(f"<genre>{genre}</genre>"))
    assert entries[0].type == csl


@pytest.mark.parametrize("resource,csl", sorted(_RESOURCE_TYPES.items()))
def test_every_type_of_resource_reads_as_its_csl_type(resource: str, csl: str) -> None:
    entries, _ = entries_from_text(document(f"<typeOfResource>{resource}</typeOfResource>"))
    assert entries[0].type == csl


@pytest.mark.parametrize("genre,csl", sorted(_CONTAINER_TYPES.items()))
def test_every_host_genre_decides_the_type_of_what_sits_in_it(genre: str, csl: str) -> None:
    entries, _ = entries_from_text(document(host(genre)))
    assert entries[0].type == csl


@pytest.mark.parametrize("code,role", sorted(_ROLES.items()))
def test_every_marcrelator_code_becomes_its_role(code: str, role: str) -> None:
    name = (
        '<name><namePart type="family">Smith</namePart>'
        '<namePart type="given">Jane</namePart>'
        f'<role><roleTerm authority="marcrelator">{code}</roleTerm></role></name>'
    )
    entries, _ = entries_from_text(document(name))
    assert entries[0].fields[role] == [{"family": "Smith", "given": "Jane"}]


@pytest.mark.parametrize("kind,csl", sorted(_IDENTIFIERS.items()))
def test_every_identifier_kind_lands_on_its_csl_field(kind: str, csl: str) -> None:
    entries, _ = entries_from_text(document(f'<identifier type="{kind}">10.1234/x</identifier>'))
    assert entries[0].fields[csl] == "10.1234/x"


@pytest.mark.parametrize("csl,genre", sorted(_TYPE_GENRES.items()))
def test_every_csl_type_is_written_as_its_genre(tmp_path: Path, csl: str, genre: str) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "A Work"}, type=csl, key="work")
    written = manager.export_to(tmp_path / "out.xml", fmt="mods")

    root = ET.fromstring(written.read_text(encoding="utf-8"))
    assert [element.text for element in root.findall(f".//{{{NS}}}genre")] == [genre]


@pytest.mark.parametrize("csl,resource", sorted(_TYPE_RESOURCES.items()))
def test_a_csl_type_without_a_genre_is_written_as_its_resource(
    tmp_path: Path, csl: str, resource: str
) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "A Work"}, type=csl, key="work")
    written = manager.export_to(tmp_path / "out.xml", fmt="mods")

    root = ET.fromstring(written.read_text(encoding="utf-8"))
    element = root.find(f".//{{{NS}}}typeOfResource")
    assert element is not None and element.text == resource


@pytest.mark.parametrize("csl,genre", sorted(_HOST_GENRES.items()))
def test_the_host_genre_follows_the_csl_type(tmp_path: Path, csl: str, genre: str) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "A Work", "container-title": "The Venue"}, type=csl, key="work")
    written = manager.export_to(tmp_path / "out.xml", fmt="mods")

    root = ET.fromstring(written.read_text(encoding="utf-8"))
    related = root.find(f".//{{{NS}}}relatedItem[@type='host']")
    assert related is not None
    element = related.find(f"{{{NS}}}genre")
    assert element is not None and element.text == genre
