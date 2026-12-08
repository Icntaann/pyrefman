"""What a PDF says about itself becomes a reference — or the file is reported, not guessed."""

from __future__ import annotations

from pathlib import Path

import pypdf
from pdf_support import doi_kind
from pypdf.generic import DecodedStreamObject, NameObject
from pyrefman_pdf import PdfImporter

from pyrefman import ReferenceManager
from pyrefman.core.resolution import IdentifierKind
from pyrefman.plugins import Registry

XMP_WITH_DOI = b"""<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF
 xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/"
 xmlns:prism="http://prismstandard.org/namespaces/basic/2.0/"
>
<dc:title><rdf:Alt><rdf:li xml:lang="x-default">On Widgets</rdf:li></rdf:Alt></dc:title>
<dc:creator><rdf:Seq><rdf:li>Jane Smith</rdf:li><rdf:li>John Doe</rdf:li></rdf:Seq></dc:creator>
<dc:identifier>doi:10.1234/widgets</dc:identifier>
<dc:date><rdf:Seq><rdf:li>2020-05-01</rdf:li></rdf:Seq></dc:date>
</rdf:Description></rdf:RDF></x:xmpmeta>"""


def make_pdf(
    tmp_path: Path, name: str = "paper.pdf", xmp: bytes | None = None, docinfo: dict | None = None
) -> Path:
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=200, height=200)
    if docinfo:
        writer.add_metadata(docinfo)
    if xmp is not None:
        stream = DecodedStreamObject()
        stream.set_data(xmp)
        writer._root_object[NameObject("/Metadata")] = writer._add_object(stream)
    path = tmp_path / name
    with path.open("wb") as handle:
        writer.write(handle)
    return path


def manager_for(tmp_path: Path, kinds: list[IdentifierKind] | None = None) -> ReferenceManager:
    registry = Registry()
    registry.register("importers", PdfImporter())
    for kind in [doi_kind()] if kinds is None else kinds:
        registry.register("identifiers", kind)
    return ReferenceManager(tmp_path / "library", registry=registry)


def test_xmp_becomes_a_reference(tmp_path: Path) -> None:
    manager = manager_for(tmp_path)

    report = manager.import_from(make_pdf(tmp_path, xmp=XMP_WITH_DOI), enrich=False)

    assert len(report.added) == 1
    reference = manager.find("widgets")[0]
    assert reference.title == "On Widgets"
    assert reference.authors() == ["Jane Smith", "John Doe"]
    assert reference.year == "2020"
    assert reference.fields["DOI"] == "10.1234/widgets"


def test_each_field_says_it_came_from_xmp(tmp_path: Path) -> None:
    manager = manager_for(tmp_path)

    manager.import_from(make_pdf(tmp_path, xmp=XMP_WITH_DOI), enrich=False)

    reference = manager.find("widgets")[0]
    assert reference.provenance["title"]["source"] == "pdf-xmp"


XMP_TITLE_ONLY = b"""<x:xmpmeta xmlns:x=\"adobe:ns:meta/\"><rdf:RDF
 xmlns:rdf=\"http://www.w3.org/1999/02/22-rdf-syntax-ns#\">
<rdf:Description rdf:about=\"\" xmlns:dc=\"http://purl.org/dc/elements/1.1/\">
<dc:title><rdf:Alt><rdf:li xml:lang=\"x-default\">On Widgets</rdf:li></rdf:Alt></dc:title>
</rdf:Description></rdf:RDF></x:xmpmeta>"""


def test_a_field_keeps_the_source_it_was_read_from(tmp_path: Path) -> None:
    """XMP names the title, DocInfo the author: each value carries its own source."""
    manager = manager_for(tmp_path)
    pdf = make_pdf(tmp_path, xmp=XMP_TITLE_ONLY, docinfo={"/Author": "Smith, Jane"})

    manager.import_from(pdf, enrich=False)

    reference = manager.find("widgets")[0]
    assert reference.title == "On Widgets"
    assert reference.authors() == ["Smith, Jane"]
    assert reference.provenance["title"]["source"] == "pdf-xmp"
    assert reference.provenance["author"]["source"] == "pdf-docinfo"


def test_docinfo_is_the_fallback(tmp_path: Path) -> None:
    manager = manager_for(tmp_path)
    pdf = make_pdf(
        tmp_path,
        docinfo={
            "/Title": "A DocInfo Title",
            "/Author": "Roe, Mary",
            "/CreationDate": "D:20190501120000",
        },
    )

    manager.import_from(pdf, enrich=False)

    reference = manager.find("DocInfo")[0]
    assert reference.title == "A DocInfo Title"
    assert reference.provenance["title"]["source"] == "pdf-docinfo"
    assert reference.year == "", "/CreationDate is when the file was written"


def test_a_pdf_without_metadata_is_skipped_not_invented(tmp_path: Path) -> None:
    manager = manager_for(tmp_path)

    report = manager.import_from(make_pdf(tmp_path), enrich=False)

    assert report.added == []
    assert [Path(path).name for path in report.skipped] == ["paper.pdf"]
    assert any("no title" in warning for warning in report.warnings)
    assert manager.find("") == []


def test_an_unreadable_file_is_reported(tmp_path: Path) -> None:
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"not a pdf at all")
    manager = manager_for(tmp_path)

    report = manager.import_from(broken, enrich=False)

    assert [Path(path).name for path in report.skipped] == ["broken.pdf"]
    assert any("unreadable" in warning for warning in report.warnings)


def test_a_pdf_already_attached_resolves_to_its_reference(tmp_path: Path) -> None:
    manager = manager_for(tmp_path)
    pdf = make_pdf(tmp_path, xmp=XMP_WITH_DOI)
    created = manager.add({"title": "On Widgets"}, type="article", key="widgets2020")
    assert created is not None
    manager.attach("widgets2020", pdf)

    report = manager.import_from(pdf, enrich=False)

    assert report.added == []
    assert report.merged == [created.id]
    assert len(manager.find("widgets")) == 1


def test_an_xmp_doi_without_a_doi_kind_is_not_adopted(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[])

    report = manager.import_from(make_pdf(tmp_path, xmp=XMP_WITH_DOI), enrich=False)

    reference = manager.find("widgets")[0]
    assert "DOI" not in reference.fields
    assert any("no identifier" in warning for warning in report.warnings)


def test_the_entry_carries_the_warnings_the_scan_produced(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", doi_kind())
    importer = PdfImporter(registry=registry)
    pdf = make_pdf(tmp_path, docinfo={"/Title": "On Widgets"})

    entries, warnings = importer.load(pdf)

    assert warnings == []
    assert any("no identifier" in warning for warning in entries[0].warnings)


def test_the_importer_makes_no_network_call(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", doi_kind())
    importer = PdfImporter(registry=registry)
    pdf = make_pdf(tmp_path, xmp=XMP_WITH_DOI)

    entries, warnings = importer.load(pdf)

    assert warnings == []
    assert entries[0].fields["DOI"] == "10.1234/widgets"
