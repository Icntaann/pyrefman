"""BIBFRAME export: a document the package's own importer reads back unchanged.

The exporter is a plugin of the same package as the importer, so the round trip is the
proof of the mapping: whatever the Work and Instance structure loses on the way out shows
up as a different record on the way back in.
"""

from __future__ import annotations

import importlib.metadata
from pathlib import Path
from xml.etree import ElementTree

import pytest
from bibframe_support import manager_at
from pyrefman_bibframe import BFLC_NAMESPACE, BIBFRAME_NAMESPACE, BibframeExporter

RDF_NAMESPACE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
RDFS_NAMESPACE = "http://www.w3.org/2000/01/rdf-schema#"


def _tag(namespace: str, name: str) -> str:
    """A fully qualified element name, so the assertions pin the namespace too."""
    return f"{{{namespace}}}{name}"


def _local(tag: object) -> str:
    """An element name without its namespace."""
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _text(element: ElementTree.Element) -> str:
    """All text under an element, whitespace-collapsed."""
    return " ".join("".join(element.itertext()).split())


def _root_of(path: Path) -> ElementTree.Element:
    """The root element of an exported document."""
    return ElementTree.parse(path).getroot()


def _required(element: ElementTree.Element, *path: str) -> ElementTree.Element:
    """The element at a path of fully qualified names, failing loudly when absent."""
    found = element
    for name in path:
        child = found.find(name)
        assert child is not None, f"{element.tag} has no {name}"
        found = child
    return found


def test_the_exporter_is_registered_under_the_bibframe_format_name() -> None:
    assert BibframeExporter.name == "bibframe"
    assert BibframeExporter.extensions == (".rdf",), "a BIBFRAME document is RDF/XML"

    registered = importlib.metadata.entry_points(group="pyrefman.exporters", name="bibframe")

    assert [entry.value for entry in registered] == ["pyrefman_bibframe:BibframeExporter"]


def test_export_then_import_returns_the_same_title_creator_date_and_identifier(
    tmp_path: Path,
) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {
            "title": "The C Programming Language",
            "author": [{"family": "Kernighan", "given": "Brian W."}],
            "issued": {"date-parts": [[1988, 4, 1]]},
            "ISBN": "0-13-110362-8",
            "DOI": "10.1000/kernighan",
        },
        type="book",
        key="kernighan1988",
    )

    written = library.export_to(tmp_path / "out.rdf", fmt="bibframe")

    assert written == tmp_path / "out.rdf"
    inbox = manager_at(tmp_path / "inbox")
    report = inbox.import_from(written)

    assert len(report.added) == 1, report.warnings
    assert report.warnings == [], "the exporter writes only what the importer maps"
    record = inbox.find("The C Programming Language")[0]
    assert record.fields["title"] == "The C Programming Language"
    assert record.fields["author"] == [{"family": "Kernighan", "given": "Brian W."}]
    assert record.fields["issued"] == {"date-parts": [[1988, 4, 1]]}
    assert record.fields["ISBN"] == "0-13-110362-8"
    assert record.fields["DOI"] == "10.1000/kernighan"


def test_the_document_is_rdf_xml_in_the_bibframe_vocabulary(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {
            "title": "Linked data in libraries",
            "author": [{"family": "Doe", "given": "Jane"}],
            "issued": {"date-parts": [[2019, 5, 17]]},
            "publisher": "Springer",
            "publisher-place": "Heidelberg",
            "ISBN": "978-3-319-00000-1",
            "ISSN": "0722-4060",
            "DOI": "10.1007/example",
        },
        type="book",
        key="doe2019",
    )

    written = library.export_to(tmp_path / "out.rdf", fmt="bibframe")

    text = written.read_text(encoding="utf-8")
    assert f'xmlns:bf="{BIBFRAME_NAMESPACE}"' in text
    assert f'xmlns:bflc="{BFLC_NAMESPACE}"' in text
    root = _root_of(written)
    assert root.tag == _tag(RDF_NAMESPACE, "RDF")
    namespaces = {
        element.tag.partition("}")[0].removeprefix("{")
        for element in root.iter()
        if isinstance(element.tag, str)
    }
    assert namespaces <= {RDF_NAMESPACE, RDFS_NAMESPACE, BIBFRAME_NAMESPACE, BFLC_NAMESPACE}, (
        "every element comes from the BIBFRAME, bflc, RDF or RDFS vocabulary"
    )

    works = root.findall(_tag(BIBFRAME_NAMESPACE, "Work"))
    instances = root.findall(_tag(BIBFRAME_NAMESPACE, "Instance"))
    assert len(works) == 1
    assert len(instances) == 1
    work, instance = works[0], instances[0]
    about = work.get(_tag(RDF_NAMESPACE, "about"))
    assert about, "a Work is a resource others can link to"
    assert _required(work, _tag(BIBFRAME_NAMESPACE, "hasInstance")).get(
        _tag(RDF_NAMESPACE, "resource")
    ) == instance.get(_tag(RDF_NAMESPACE, "about"))
    assert (
        _required(instance, _tag(BIBFRAME_NAMESPACE, "instanceOf")).get(
            _tag(RDF_NAMESPACE, "resource")
        )
        == about
    )
    assert (
        _text(
            _required(
                work,
                _tag(BIBFRAME_NAMESPACE, "title"),
                _tag(BIBFRAME_NAMESPACE, "Title"),
                _tag(BIBFRAME_NAMESPACE, "mainTitle"),
            )
        )
        == "Linked data in libraries"
    )

    contribution = _required(
        work, _tag(BIBFRAME_NAMESPACE, "contribution"), _tag(BIBFRAME_NAMESPACE, "Contribution")
    )
    assert (
        _text(
            _required(
                contribution,
                _tag(BIBFRAME_NAMESPACE, "agent"),
                _tag(BIBFRAME_NAMESPACE, "Agent"),
                _tag(RDFS_NAMESPACE, "label"),
            )
        )
        == "Doe, Jane"
    )
    role = _required(
        contribution, _tag(BIBFRAME_NAMESPACE, "role"), _tag(BIBFRAME_NAMESPACE, "Role")
    )
    assert role.get(_tag(RDF_NAMESPACE, "about")) == ("http://id.loc.gov/vocabulary/relators/aut")

    activity = _required(
        instance,
        _tag(BIBFRAME_NAMESPACE, "provisionActivity"),
        _tag(BIBFRAME_NAMESPACE, "ProvisionActivity"),
    )
    date = _required(activity, _tag(BIBFRAME_NAMESPACE, "date"))
    assert _text(date) == "2019-05-17"
    assert date.get(_tag(RDF_NAMESPACE, "datatype")) == "http://id.loc.gov/datatypes/edtf"
    assert _text(_required(activity, _tag(BFLC_NAMESPACE, "simplePlace"))) == "Heidelberg"
    assert _text(_required(activity, _tag(BFLC_NAMESPACE, "simpleAgent"))) == "Springer"

    identifiers = {}
    for block in instance.findall(_tag(BIBFRAME_NAMESPACE, "identifiedBy")):
        for identifier in block:
            identifiers[_local(identifier.tag)] = _text(
                _required(identifier, _tag(RDF_NAMESPACE, "value"))
            )
    assert identifiers == {
        "Isbn": "978-3-319-00000-1",
        "Issn": "0722-4060",
        "Doi": "10.1007/example",
    }


@pytest.mark.parametrize(
    "date_parts", [[1988], [1988, 4], [1988, 4, 1]], ids=["year", "month", "day"]
)
def test_the_date_is_written_at_the_precision_the_record_has(
    tmp_path: Path, date_parts: list[int]
) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "A work", "issued": {"date-parts": [date_parts]}}, type="book", key="w")

    written = library.export_to(tmp_path / "out.rdf", fmt="bibframe")
    inbox = manager_at(tmp_path / "inbox")
    inbox.import_from(written)

    assert inbox.find("A work")[0].fields["issued"] == {"date-parts": [date_parts]}


def _two_record_export(tmp_path: Path) -> tuple[str, Path]:
    """A library with a text-heavy book and a serial, exported once."""
    title = 'Über "Widgets": a #study of A & B <C>'
    library = manager_at(tmp_path / "library")
    library.add(
        {
            "title": title,
            "author": [{"literal": "Indiana University"}],
            "editor": [{"family": "Pebworth", "given": "Ted-Larry"}],
        },
        type="book",
        key="odd",
    )
    library.add({"title": "Benthic response"}, type="article-journal", key="second")
    return title, library.export_to(tmp_path / "out.rdf", fmt="bibframe")


def test_every_reference_becomes_one_work_and_instance(tmp_path: Path) -> None:
    _title, written = _two_record_export(tmp_path)
    root = _root_of(written)

    assert len(root.findall(_tag(BIBFRAME_NAMESPACE, "Work"))) == 2, "one Work per reference"
    assert len(root.findall(_tag(BIBFRAME_NAMESPACE, "Instance"))) == 2


def test_exported_text_and_names_import_unchanged(tmp_path: Path) -> None:
    title, written = _two_record_export(tmp_path)
    inbox = manager_at(tmp_path / "inbox")

    report = inbox.import_from(written)

    assert report.warnings == [], report.warnings
    record = inbox.find("Über")[0]
    assert record.title == title
    assert record.fields["author"] == [{"literal": "Indiana University"}]
    assert record.fields["editor"] == [{"family": "Pebworth", "given": "Ted-Larry"}]


def test_a_serial_keeps_its_type_through_the_round_trip(tmp_path: Path) -> None:
    _title, written = _two_record_export(tmp_path)
    inbox = manager_at(tmp_path / "inbox")

    inbox.import_from(written)

    assert inbox.find("Benthic response")[0].type == "article-journal", (
        "a serial keeps its type through the Work's rdf:type"
    )
