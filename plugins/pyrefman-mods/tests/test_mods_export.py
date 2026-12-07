"""MODS export: one collection document the package's own importer reads back."""

from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree

import pytest
from mods_support import manager_at
from pyrefman_mods import ModsExporter


def _local(tag: object) -> str:
    """An element name without its namespace, so the assertion does not pin a prefix."""
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _records(path: Path) -> list[ElementTree.Element]:
    """The ``mods`` elements in an exported document."""
    root = ElementTree.parse(path).getroot()
    assert _local(root.tag) == "modsCollection", "the export is one collection document"
    return [child for child in root if _local(child.tag) == "mods"]


def _host_of(path: Path) -> ElementTree.Element:
    """The single ``relatedItem type=\"host\"`` in an exported one-record document."""
    records = _records(path)
    assert len(records) == 1
    hosts = [
        child
        for child in records[0]
        if _local(child.tag) == "relatedItem" and child.get("type") == "host"
    ]
    assert len(hosts) == 1, "the container is one host related item"
    return hosts[0]


def _text_of(element: ElementTree.Element, *path: str) -> str:
    """The text at a namespace-agnostic path below an element."""
    found = element
    for name in path:
        found = next(child for child in found if _local(child.tag) == name)
    return "".join(found.itertext()).strip()


def test_a_reference_with_a_container_writes_a_host_related_item_and_reads_it_back(
    tmp_path: Path,
) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {
            "title": "Benthic response to ice-edge-induced particle flux",
            "container-title": "Polar Biology",
            "volume": "26",
            "issue": "9",
            "page": "610-620",
            "issued": {"date-parts": [[2003]]},
        },
        type="article-journal",
        key="schewe2003",
    )

    written = library.export_to(tmp_path / "out.xml", fmt="mods")

    assert len(list(tmp_path.glob("*.xml"))) == 1, "one collection file, not one per record"
    host = _host_of(written)
    assert _text_of(host, "titleInfo", "title") == "Polar Biology"
    assert _text_of(host, "part", "detail", "number") == "26"
    assert _text_of(host, "part", "extent", "start") == "610"
    assert _text_of(host, "part", "extent", "end") == "620"

    inbox = manager_at(tmp_path / "inbox")
    report = inbox.import_from(written)

    assert len(report.added) == 1, report.warnings
    assert report.warnings == [], "the host item is not a second record and adds no warning"
    record = inbox.find("Benthic response")[0]
    assert record.fields["container-title"] == "Polar Biology"
    assert record.fields["volume"] == "26"
    assert record.fields["issue"] == "9"
    assert record.fields["page"] == "610-620"
    assert record.type == "article-journal"


def test_the_exporter_answers_to_mods_and_writes_xml() -> None:
    exporter = ModsExporter()

    assert exporter.name == "mods"
    assert exporter.extensions == (".xml",)


@pytest.mark.parametrize(
    "item_type",
    [
        "article-journal",
        "book",
        "chapter",
        "paper-conference",
        "report",
        "thesis",
        "webpage",
    ],
)
def test_the_item_type_survives_the_round_trip(tmp_path: Path, item_type: str) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "A work"}, type=item_type, key="work")

    written = library.export_to(tmp_path / "out.xml", fmt="mods")
    inbox = manager_at(tmp_path / "inbox")
    inbox.import_from(written)

    assert inbox.find("A work")[0].type == item_type


def test_a_title_with_xml_special_characters_survives(tmp_path: Path) -> None:
    title = 'Über "Widgets": a #study of A & B <C>'
    library = manager_at(tmp_path / "library")
    library.add({"title": title}, type="book", key="odd")

    written = library.export_to(tmp_path / "out.xml", fmt="mods")
    inbox = manager_at(tmp_path / "inbox")
    inbox.import_from(written)

    assert inbox.find("Über")[0].title == title


def test_every_reference_becomes_one_mods_element_in_a_single_collection(
    tmp_path: Path,
) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "First Work"}, type="book", key="first")
    library.add({"title": "Second Work"}, type="article-journal", key="second")

    written = library.export_to(tmp_path / "out.xml", fmt="mods")

    assert written == tmp_path / "out.xml"
    assert len(_records(written)) == 2, "one mods element per reference"


def test_export_then_import_returns_the_same_titles_names_dates_and_identifiers(
    tmp_path: Path,
) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {
            "title": "A new microcosm",
            "author": [
                {"family": "Mock", "given": "T"},
                {"literal": "Indiana University"},
            ],
            "editor": [{"family": "Pebworth", "given": "Ted-Larry"}],
            "issued": {"date-parts": [[2019, 5, 17]]},
            "DOI": "10.1007/s00300-003-0526-8",
            "ISBN": "0-632-05808-0",
            "ISSN": "0722-4060",
            "URL": "https://example.com/microcosm",
            "abstract": "An introduction to its physics and chemistry.",
            "language": "English",
            "note": "Marine\nReviewed",
            "publisher": "Springer",
            "publisher-place": "Heidelberg",
        },
        type="book",
        key="mock2019",
    )

    written = library.export_to(tmp_path / "out.xml", fmt="mods")
    inbox = manager_at(tmp_path / "inbox")
    report = inbox.import_from(written)

    assert len(report.added) == 1, report.warnings
    assert report.warnings == [], "only elements the importer knows were written"
    record = inbox.find("A new microcosm")[0]
    assert record.title == "A new microcosm"
    assert record.type == "book"
    assert record.fields["author"] == [
        {"family": "Mock", "given": "T"},
        {"literal": "Indiana University"},
    ]
    assert record.fields["editor"] == [{"family": "Pebworth", "given": "Ted-Larry"}]
    assert record.fields["issued"] == {"date-parts": [[2019, 5, 17]]}
    assert record.fields["DOI"] == "10.1007/s00300-003-0526-8"
    assert record.fields["ISBN"] == "0-632-05808-0"
    assert record.fields["ISSN"] == "0722-4060"
    assert record.fields["URL"] == "https://example.com/microcosm"
    assert record.fields["abstract"] == "An introduction to its physics and chemistry."
    assert record.fields["language"] == "English"
    assert record.fields["note"] == "Marine\nReviewed"
    assert record.fields["publisher"] == "Springer"
    assert record.fields["publisher-place"] == "Heidelberg"
