"""A hostile or thin PDF is reported, never raised; enrichment speaks up."""

from __future__ import annotations

from pathlib import Path

import pypdf
from pdf_support import doi_kind
from pypdf.generic import DecodedStreamObject, NameObject
from pyrefman_pdf import PdfImporter

from pyrefman import ReferenceManager
from pyrefman.core.importing import ImportedEntry
from pyrefman.plugins import Registry

XMP = b"""<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF
 xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
<rdf:Description rdf:about=""
 xmlns:dc="http://purl.org/dc/elements/1.1/"
 xmlns:prism="http://prismstandard.org/namespaces/basic/2.0/">
<dc:title><rdf:Alt><rdf:li xml:lang="x-default">On Widgets</rdf:li></rdf:Alt></dc:title>
<dc:creator><rdf:Seq><rdf:li>Jane Smith</rdf:li></rdf:Seq></dc:creator>
<dc:identifier>doi:10.1234/widgets</dc:identifier>
<dc:date><rdf:Seq><rdf:li>2020-05-01</rdf:li></rdf:Seq></dc:date>
</rdf:Description></rdf:RDF></x:xmpmeta>"""


def make_pdf(tmp_path: Path, name: str = "paper.pdf", xmp: bytes | None = XMP) -> Path:
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=200, height=200)
    if xmp is not None:
        stream = DecodedStreamObject()
        stream.set_data(xmp)
        writer._root_object[NameObject("/Metadata")] = writer._add_object(stream)
    path = tmp_path / name
    with path.open("wb") as handle:
        writer.write(handle)
    return path


class StubImporter:
    """An importer that never asks to be enriched, for the rule about who may go online."""

    name = "stub"
    extensions: tuple[str, ...] = (".txt",)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        return [ImportedEntry(key="k", type="article", fields={"title": "X"})], []


def manager_for(tmp_path: Path, resolvers: list | None = None) -> ReferenceManager:
    registry = Registry()
    registry.register("importers", PdfImporter())
    registry.register("importers", StubImporter())
    registry.register("identifiers", doi_kind())
    for resolver in resolvers or []:
        registry.register("resolvers", resolver)
    return ReferenceManager(tmp_path / "library", registry=registry)


class StubResolver:
    name = "crossref"
    schemes = ("doi",)

    def __init__(self, fields=None, error=None):
        self.fields = fields
        self.error = error

    def resolve(self, identifier: str):
        return self.fields, self.error


def test_oversized_metadata_is_reported_not_raised(tmp_path: Path) -> None:
    huge = b"<x:xmpmeta>" + b"<rdf:Description>" * 200_000 + b"</x:xmpmeta>"
    manager = manager_for(tmp_path)

    report = manager.import_from(make_pdf(tmp_path, xmp=huge), enrich=False)

    assert [Path(path).name for path in report.skipped] == ["paper.pdf"]
    assert any("unreadable" in warning for warning in report.warnings)


def test_per_field_sources_are_recorded(tmp_path: Path) -> None:
    manager = manager_for(tmp_path)

    manager.import_from(make_pdf(tmp_path), enrich=False)

    reference = manager.find("widgets")[0]
    assert reference.provenance["title"]["source"] == "pdf-xmp"
    assert reference.provenance["DOI"]["source"] == "pdf-xmp"


def test_a_failing_resolver_is_reported(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, [StubResolver(error="DOI not found")])

    report = manager.import_from(make_pdf(tmp_path), enrich=True)

    assert len(report.added) == 1
    assert any("DOI not found" in warning for warning in report.warnings)


def test_enrichment_merges_what_the_resolver_knows(tmp_path: Path) -> None:
    manager = manager_for(
        tmp_path,
        [StubResolver(fields={"DOI": "10.1234/widgets", "page": "1-10", "title": "On Widgets"})],
    )

    manager.import_from(make_pdf(tmp_path), enrich=True)

    reference = manager.find("widgets")[0]
    assert reference.fields["page"] == "1-10"
    assert reference.provenance["page"]["source"] == "crossref"


def test_an_importer_that_asks_for_no_enrichment_stays_local(tmp_path: Path) -> None:
    source = tmp_path / "in.txt"
    source.write_text("X", encoding="utf-8")
    manager = manager_for(tmp_path, [StubResolver(error="should not be asked")])

    report = manager.import_from(source)

    assert len(report.added) == 1
    assert not any("should not be asked" in warning for warning in report.warnings)
