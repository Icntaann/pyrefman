"""The Zotero RDF tables, exercised row by row.

Zotero names a record's type twice — in its own ``z:itemType`` and in the RDF class — and
names a creator list by the property it hangs under. Each row is one small RDF/XML item on
import, and one exported document checked for the literal or property the row promises.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from pyrefman_zotero import entries_from_text
from pyrefman_zotero.mapping import ITEM_TYPES
from pyrefman_zotero.namespaces import ZOTERO
from pyrefman_zotero.zotero import (
    _CREATOR_PROPERTIES,
    _ITEM_CLASSES,
    _ITEM_TYPES,
    _NON_RECORDS,
    CREATOR_LISTS,
)
from zotero_rdf_support import manager_at

HEAD = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"'
    ' xmlns:z="http://www.zotero.org/namespaces/export#"'
    ' xmlns:bib="http://purl.org/net/biblio#"'
    ' xmlns:dc="http://purl.org/dc/elements/1.1/"'
    ' xmlns:foaf="http://xmlns.com/foaf/0.1/">'
)
RDF_TYPE = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}type"
RDF_RESOURCE = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}resource"
Z = "{http://www.zotero.org/namespaces/export#}"

PERSON = (
    '<foaf:Person rdf:about="#person"><foaf:surname>Smith</foaf:surname>'
    "<foaf:givenName>Jane</foaf:givenName></foaf:Person>"
)


def item(item_type: str, inner: str = "", title: bool = True) -> str:
    title_element = "<dc:title>A Work</dc:title>" if title else ""
    return (
        HEAD
        + '<bib:Book rdf:about="urn:item">'
        + f"<z:itemType>{item_type}</z:itemType>"
        + title_element
        + inner
        + "</bib:Book></rdf:RDF>"
    )


def item_with_person(item_type: str, property_name: str) -> str:
    """An item whose creator list names a person declared beside it."""
    return (
        HEAD
        + '<bib:Book rdf:about="urn:item">'
        + f"<z:itemType>{item_type}</z:itemType>"
        + "<dc:title>A Work</dc:title>"
        + f'<{property_name}><rdf:Seq><rdf:li rdf:resource="#person"/>'
        + f"</rdf:Seq></{property_name}>"
        + "</bib:Book>"
        + PERSON
        + "</rdf:RDF>"
    )


def namespace_of(name: str) -> str:
    return name.split("}")[0].lstrip("{")


def prefix_for(namespace: str) -> str:
    return "z" if namespace == ZOTERO else "bib"


CREATOR_CASES = [
    (prefix_for(namespace_of(property_)), str(property_).rsplit("}", 1)[-1], role)
    for property_, role in CREATOR_LISTS.items()
]


@pytest.mark.parametrize("item_type,csl", sorted(ITEM_TYPES.items()))
def test_every_item_type_reads_as_its_csl_type(item_type: str, csl: str) -> None:
    # Walking the shared table is what proves the RDF reader consults it: an item type
    # this reader still mapped on its own would disagree on bill, hearing or blogPost.
    entries, _ = entries_from_text(item(item_type))
    assert entries[0].type == csl


@pytest.mark.parametrize("item_type", sorted(_NON_RECORDS))
def test_a_non_record_item_type_never_becomes_a_record(item_type: str) -> None:
    entries, _ = entries_from_text(item(item_type))
    assert entries == []


@pytest.mark.parametrize("prefix,property_name,role", CREATOR_CASES)
def test_every_creator_list_property_fills_its_role(
    prefix: str, property_name: str, role: str
) -> None:
    entries, _ = entries_from_text(item_with_person("book", f"{prefix}:{property_name}"))
    assert entries[0].fields[role] == [{"family": "Smith", "given": "Jane"}]


@pytest.mark.parametrize("csl,item_type", sorted(_ITEM_TYPES.items()))
def test_every_csl_type_is_written_as_its_item_type(
    tmp_path: Path, csl: str, item_type: str
) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "A Work"}, type=csl, key="work")
    written = manager.export_to(tmp_path / "out.rdf", fmt="zotero-rdf")

    root = ET.fromstring(written.read_text(encoding="utf-8"))
    element = root.find(f".//{Z}itemType")
    assert element is not None and element.text == item_type


@pytest.mark.parametrize("role,property_name", sorted(_CREATOR_PROPERTIES.items()))
def test_every_role_is_written_under_its_creator_list_property(
    tmp_path: Path, role: str, property_name: str
) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {"title": "A Work", role: [{"family": "Smith", "given": "Jane"}]},
        type="book",
        key="work",
    )
    written = manager.export_to(tmp_path / "out.rdf", fmt="zotero-rdf")

    root = ET.fromstring(written.read_text(encoding="utf-8"))
    creator_list = root.find(f".//{property_name}")
    assert creator_list is not None
    item = creator_list.find(".//{http://www.w3.org/1999/02/22-rdf-syntax-ns#}li")
    assert item is not None
    about = item.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}resource")
    person = root.find(
        f".//foaf:Person[@rdf:about='{about}']",
        {
            "foaf": "http://xmlns.com/foaf/0.1/",
            "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
        },
    )
    assert person is not None
    surname = person.find("{http://xmlns.com/foaf/0.1/}surname")
    assert surname is not None and surname.text == "Smith"


@pytest.mark.parametrize(
    "csl,item_type,own_class",
    sorted(
        (csl, item_type, _ITEM_CLASSES[item_type][0])
        for csl, item_type in _ITEM_TYPES.items()
        if item_type in _ITEM_CLASSES and _ITEM_CLASSES[item_type][0]
    ),
)
def test_an_item_types_own_class_is_the_one_written(
    tmp_path: Path, csl: str, item_type: str, own_class: str
) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "A Work", "container-title": "The Venue"}, type=csl, key="work")
    written = manager.export_to(tmp_path / "out.rdf", fmt="zotero-rdf")

    root = ET.fromstring(written.read_text(encoding="utf-8"))
    classes = {
        element.tag
        for element in root.iter()
        if element.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about")
    }
    assert own_class in classes


@pytest.mark.parametrize(
    "csl,item_type",
    [
        ("bill", "bill"),
        ("hearing", "hearing"),
        ("post-weblog", "blogPost"),
        ("document", "document"),
    ],
)
def test_a_type_the_shared_table_produces_survives_export_and_reimport(
    tmp_path: Path, csl: str, item_type: str
) -> None:
    # The import table gained these types; without an export row a bill or a hearing
    # would leave as an article and come back as one, fixing only half of Zotero.
    library = manager_at(tmp_path / "library")
    library.add({"title": "A Work"}, type=csl, key="work")

    written = library.export_to(tmp_path / "out.rdf", fmt="zotero-rdf")

    root = ET.fromstring(written.read_text(encoding="utf-8"))
    element = root.find(f".//{Z}itemType")
    assert element is not None and element.text == item_type
    inbox = manager_at(tmp_path / "inbox")
    report = inbox.import_from(written)

    (reimported,) = inbox.find("A Work")
    assert report.added == [reimported.id]
    assert reimported.type == csl
