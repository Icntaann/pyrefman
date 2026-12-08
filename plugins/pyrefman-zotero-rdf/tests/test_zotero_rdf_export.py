"""Zotero RDF export: the vocabulary Zotero writes, and a round trip through the reader."""

from __future__ import annotations

import importlib.metadata
from pathlib import Path
from xml.etree import ElementTree

from pyrefman_zotero_rdf import ZoteroRdfExporter
from zotero_rdf_support import manager_at

RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
ZOTERO = "http://www.zotero.org/namespaces/export#"
BIBLIO = "http://purl.org/net/biblio#"
DC = "http://purl.org/dc/elements/1.1/"
DCTERMS = "http://purl.org/dc/terms/"
FOAF = "http://xmlns.com/foaf/0.1/"
LINK = "http://purl.org/rss/1.0/modules/link/"


def _tag(namespace: str, name: str) -> str:
    """A fully qualified RDF element name, so the assertions pin the namespace too."""
    return f"{{{namespace}}}{name}"


def _subjects(written: Path) -> dict[str, ElementTree.Element]:
    """Every node element of the exported document, by its ``rdf:about``."""
    root = ElementTree.parse(written).getroot()
    return {str(child.get(_tag(RDF, "about"))): child for child in root}


def _text(element: ElementTree.Element, namespace: str, name: str) -> str:
    """The text of the single child element of that name, failing loudly when absent."""
    found = element.find(_tag(namespace, name))
    assert found is not None, f"{element.tag} has no {name}"
    return "".join(found.itertext())


def test_the_exporter_is_registered_under_the_zotero_format_name() -> None:
    assert ZoteroRdfExporter.name == "zotero-rdf"
    assert ZoteroRdfExporter.extensions == (".rdf", ".xml")

    registered = importlib.metadata.entry_points(group="pyrefman.exporters", name="zotero-rdf")

    assert [entry.value for entry in registered] == ["pyrefman_zotero_rdf:ZoteroRdfExporter"]


def test_export_to_reaches_the_exporter_by_its_format_name(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "First Work"}, type="book", key="first")

    written = library.export_to(tmp_path / "library.rdf", fmt="zotero-rdf")

    assert written == tmp_path / "library.rdf", "the requested path is the file written"
    root = ElementTree.parse(written).getroot()
    assert root.tag == _tag(RDF, "RDF"), "the document root is rdf:RDF"


def test_an_item_carries_zoteros_item_type_and_class_and_a_foaf_creator_list(
    tmp_path: Path,
) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {"title": "First Work", "author": [{"family": "Mock", "given": "T"}]},
        type="book",
        key="first",
    )

    written = library.export_to(tmp_path / "library.rdf", fmt="zotero-rdf")

    subjects = _subjects(written)
    books = [subject for subject in subjects.values() if subject.tag == _tag(BIBLIO, "Book")]
    assert len(books) == 1, "the reference is one item typed in the Bibliontology"
    assert _text(books[0], ZOTERO, "itemType") == "book", "z:itemType names the Zotero type"

    sequence = books[0].find(_tag(BIBLIO, "authors"))
    assert sequence is not None and sequence[0].tag == _tag(RDF, "Seq"), (
        "bib:authors holds an rdf:Seq, as Zotero writes a creator list"
    )
    members = sequence[0].findall(_tag(RDF, "li"))
    assert len(members) == 1
    creator = subjects[str(members[0].get(_tag(RDF, "resource")))]
    assert creator.tag == _tag(FOAF, "Person")
    assert _text(creator, FOAF, "surname") == "Mock"
    assert _text(creator, FOAF, "givenName") == "T"


def test_export_then_import_returns_title_authors_date_container_doi_and_url(
    tmp_path: Path,
) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {
            "title": "A new microcosm to investigate oxygen dynamics",
            "author": [
                {"family": "Mock", "given": "T"},
                {"family": "Kruse", "given": "M"},
            ],
            "issued": {"date-parts": [[2003, 5, 1]]},
            "container-title": "Marine Ecology Progress Series",
            "volume": "30",
            "issue": "2",
            "page": "197-205",
            "DOI": "10.3354/meps030197",
            "ISSN": "0171-8630",
            "URL": "https://example.org/oxygen",
        },
        type="article-journal",
        key="mock2003",
    )

    written = library.export_to(tmp_path / "out.rdf", fmt="zotero-rdf")

    inbox = manager_at(tmp_path / "inbox")
    report = inbox.import_from(written)

    assert len(report.added) == 1, report.warnings
    reference = inbox.find("oxygen dynamics")[0]
    assert reference.type == "article-journal"
    assert reference.fields["title"] == "A new microcosm to investigate oxygen dynamics"
    assert reference.fields["author"] == [
        {"family": "Mock", "given": "T"},
        {"family": "Kruse", "given": "M"},
    ]
    assert reference.fields["issued"] == {"date-parts": [[2003, 5, 1]]}
    assert reference.fields["container-title"] == "Marine Ecology Progress Series"
    assert reference.fields["volume"] == "30"
    assert reference.fields["issue"] == "2"
    assert reference.fields["page"] == "197-205"
    assert reference.fields["DOI"] == "10.3354/meps030197"
    assert reference.fields["ISSN"] == "0171-8630"
    assert reference.fields["URL"] == "https://example.org/oxygen"


def test_an_attachment_is_written_as_a_link_and_an_attachment_subject(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "Attached Work"}, type="book", key="attached")
    source = tmp_path / "scan.pdf"
    source.write_bytes(b"%PDF-1.4 reading notes")
    attachment = library.attach("attached", source)

    written = library.export_to(tmp_path / "out.rdf", fmt="zotero-rdf")

    subjects = _subjects(written)
    book = next(subject for subject in subjects.values() if subject.tag == _tag(BIBLIO, "Book"))
    link = book.find(_tag(LINK, "link"))
    assert link is not None, "the item links to its attachment, as Zotero writes it"
    attachment_subject = subjects[str(link.get(_tag(RDF, "resource")))]
    assert attachment_subject.tag == _tag(ZOTERO, "Attachment")
    assert _text(attachment_subject, ZOTERO, "itemType") == "attachment"
    assert _text(attachment_subject, DC, "title") == "scan.pdf"
    path = attachment_subject.find(_tag(ZOTERO, "path"))
    assert path is not None and path.get(_tag(RDF, "resource")) == attachment.path


def test_a_record_without_attachments_writes_no_attachment_link(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "Bare Work"}, type="book", key="bare")

    written = library.export_to(tmp_path / "out.rdf", fmt="zotero-rdf")

    root = ElementTree.parse(written).getroot()
    assert root.findall(f".//{_tag(LINK, 'link')}") == [], "no attachment link without one"
    assert root.findall(f".//{_tag(ZOTERO, 'Attachment')}") == [], (
        "no attachment subject for a record that has none"
    )
