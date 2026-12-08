"""The plainer RDF vocabularies: Dublin Core and Bibliontology.

Zotero can export the same library as unqualified Dublin Core or as Bibliontology RDF.
The document declares which vocabulary it uses, and the reader chooses by that declaration
rather than by which plugin happened to be installed first.
"""

from __future__ import annotations

from pathlib import Path

from pyrefman_zotero_rdf import ZoteroRdfImporter, entries_from_text
from zotero_rdf_support import write

from pyrefman import ReferenceManager
from pyrefman.core.importing import ImportedEntry
from pyrefman.plugins import Registry

DUBLIN_CORE = """\
<?xml version="1.0" encoding="UTF-8"?>
<rdf:RDF
 xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
 xmlns:dc="http://purl.org/dc/elements/1.1/">
  <rdf:Description rdf:about="urn:isbn:9780000000001">
    <dc:title>A Dublin Core book</dc:title>
    <dc:creator>Doe, Jane</dc:creator>
    <dc:date>1999-05-01</dc:date>
    <dc:identifier>DOI 10.1000/dublin</dc:identifier>
  </rdf:Description>
</rdf:RDF>
"""

BIBLIONTOLOGY = """\
<?xml version="1.0" encoding="UTF-8"?>
<rdf:RDF
 xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
 xmlns:bibo="http://purl.org/ontology/bibo/"
 xmlns:dcterms="http://purl.org/dc/terms/"
 xmlns:foaf="http://xmlns.com/foaf/0.1/">
  <bibo:AcademicArticle rdf:about="#paper">
    <dcterms:title>A Bibliontology article</dcterms:title>
    <bibo:authorList>
      <rdf:Seq>
        <rdf:li rdf:resource="#author"/>
      </rdf:Seq>
    </bibo:authorList>
    <dcterms:issued>2011</dcterms:issued>
    <dcterms:isPartOf>
      <bibo:Journal>
        <dcterms:title>Journal of Tests</dcterms:title>
      </bibo:Journal>
    </dcterms:isPartOf>
  </bibo:AcademicArticle>
  <foaf:Person rdf:about="#author">
    <foaf:surname>Lovelace</foaf:surname>
    <foaf:givenName>Ada</foaf:givenName>
  </foaf:Person>
</rdf:RDF>
"""

MIXED = """\
<?xml version="1.0" encoding="UTF-8"?>
<rdf:RDF
 xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
 xmlns:z="http://www.zotero.org/namespaces/export#"
 xmlns:bib="http://purl.org/net/biblio#"
 xmlns:dc="http://purl.org/dc/elements/1.1/"
 xmlns:dcterms="http://purl.org/dc/terms/">
  <bib:Article rdf:about="#zotero">
    <z:itemType>journalArticle</z:itemType>
    <dc:title>A Zotero item</dc:title>
  </bib:Article>
  <rdf:Description rdf:about="#plain">
    <dc:title>A plain item</dc:title>
    <dcterms:subject>Testing</dcterms:subject>
  </rdf:Description>
</rdf:RDF>
"""


class _BibframeImporter:
    """A stand-in for the BIBFRAME reader that claims the same suffixes."""

    name = "bibframe"
    extensions: tuple[str, ...] = (".rdf", ".xml")
    priority = 0

    def sniff(self, head: str) -> bool:
        """Recognise a BIBFRAME document by its own namespace."""
        return "http://bibframe.org" in head

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Never chosen for the documents this file writes."""
        return [ImportedEntry(key="", type="book", fields={"title": "wrong reader"})], []


def _manager(tmp_path: Path) -> ReferenceManager:
    """A manager whose registry holds the RDF reader and a competing importer."""
    registry = Registry()
    registry.register("importers", _BibframeImporter())
    registry.register("importers", ZoteroRdfImporter())
    return ReferenceManager(tmp_path / "library", registry=registry)


def test_dublin_core_imports_title_creator_date_and_identifier(tmp_path: Path) -> None:
    manager = _manager(tmp_path)

    report = manager.import_from(write(tmp_path / "dublin.rdf", DUBLIN_CORE))

    assert len(report.added) == 1, report.warnings
    record = manager.find("Dublin Core book")[0]
    assert record.fields["title"] == "A Dublin Core book"
    assert record.fields["author"] == [{"family": "Doe", "given": "Jane"}]
    assert record.fields["issued"] == {"date-parts": [[1999, 5, 1]]}
    assert record.fields["DOI"] == "10.1000/dublin"


def test_bibliontology_imports_title_authors_date_and_container(tmp_path: Path) -> None:
    manager = _manager(tmp_path)

    report = manager.import_from(write(tmp_path / "bibliontology.rdf", BIBLIONTOLOGY))

    assert len(report.added) == 1, report.warnings
    record = manager.find("Bibliontology article")[0]
    assert record.fields["title"] == "A Bibliontology article"
    assert record.fields["author"] == [{"family": "Lovelace", "given": "Ada"}]
    assert record.fields["issued"] == {"date-parts": [[2011]]}
    assert record.fields["container-title"] == "Journal of Tests"
    assert record.type == "article-journal"


def test_each_vocabulary_is_chosen_by_what_the_document_declares() -> None:
    dublin, dublin_warnings = entries_from_text(DUBLIN_CORE)
    biblio, biblio_warnings = entries_from_text(BIBLIONTOLOGY)

    assert [entry.fields["title"] for entry in dublin] == ["A Dublin Core book"]
    assert dublin_warnings == []
    assert [entry.fields["title"] for entry in biblio] == ["A Bibliontology article"]
    assert biblio_warnings == []


def test_a_mixed_document_imports_what_it_can_and_reports_the_rest(tmp_path: Path) -> None:
    manager = _manager(tmp_path)

    report = manager.import_from(write(tmp_path / "mixed.rdf", MIXED))

    assert manager.find("A Zotero item")[0].fields["title"] == "A Zotero item"
    assert manager.find("A plain item")[0].fields["title"] == "A plain item"
    assert any("subject" in warning for warning in report.warnings), report.warnings


def test_a_document_with_no_declared_vocabulary_still_names_the_format() -> None:
    entries, warnings = entries_from_text(
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about="#x"><rdf:value>nothing</rdf:value>'
        "</rdf:Description></rdf:RDF>"
    )

    assert entries == []
    assert len(warnings) == 1
    assert "Zotero RDF" in warnings[0]
