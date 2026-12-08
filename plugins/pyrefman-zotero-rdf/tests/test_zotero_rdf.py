"""Zotero RDF import: one record per item and the citation data the export carries."""

from __future__ import annotations

from pathlib import Path

from pyrefman_zotero_rdf import ZoteroRdfImporter, entries_from_text
from zotero_rdf_support import manager_at, write

SIMPLE = """\
<?xml version="1.0" encoding="UTF-8"?>
<rdf:RDF
 xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
 xmlns:z="http://www.zotero.org/namespaces/export#"
 xmlns:dc="http://purl.org/dc/elements/1.1/">
  <bib:Article rdf:about="#item_1" xmlns:bib="http://purl.org/net/biblio#">
    <z:itemType>journalArticle</z:itemType>
    <dc:title>A new microcosm to investigate oxygen dynamics</dc:title>
  </bib:Article>
</rdf:RDF>
"""


ARTICLE = """\
<?xml version="1.0" encoding="UTF-8"?>
<rdf:RDF
 xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
 xmlns:z="http://www.zotero.org/namespaces/export#"
 xmlns:link="http://purl.org/rss/1.0/modules/link/"
 xmlns:dc="http://purl.org/dc/elements/1.1/"
 xmlns:dcterms="http://purl.org/dc/terms/"
 xmlns:bib="http://purl.org/net/biblio#"
 xmlns:foaf="http://xmlns.com/foaf/0.1/"
 xmlns:prism="http://prismstandard.org/namespaces/1.2/basic/">
  <bib:Article rdf:about="#item_1">
    <z:itemType>journalArticle</z:itemType>
    <bib:authors>
      <rdf:Seq>
        <rdf:li rdf:resource="#item_2"/>
        <rdf:li rdf:resource="#item_3"/>
      </rdf:Seq>
    </bib:authors>
    <link:link rdf:resource="#item_4"/>
    <dc:title>A new microcosm to investigate oxygen dynamics</dc:title>
    <dc:date>2003</dc:date>
    <bib:pages>197-205</bib:pages>
    <dcterms:isPartOf rdf:resource="#item_5"/>
    <dc:identifier>
      <dcterms:URI><rdf:value>https://example.org/oxygen</rdf:value></dcterms:URI>
    </dc:identifier>
  </bib:Article>
  <foaf:Person rdf:about="#item_2">
    <foaf:surname>Mock</foaf:surname>
    <foaf:givenName>T</foaf:givenName>
  </foaf:Person>
  <foaf:Person rdf:about="#item_3">
    <foaf:surname>Kruse</foaf:surname>
    <foaf:givenName>M</foaf:givenName>
  </foaf:Person>
  <z:Attachment rdf:about="#item_4">
    <z:itemType>attachment</z:itemType>
    <z:path rdf:resource="files/4/oxygen.pdf"/>
    <dc:title>Full Text PDF</dc:title>
  </z:Attachment>
  <bib:Journal rdf:about="#item_5">
    <dc:title>Marine Ecology Progress Series</dc:title>
    <dc:identifier>ISSN 0171-8630</dc:identifier>
    <dc:identifier>DOI 10.3354/meps030197</dc:identifier>
    <prism:volume>30</prism:volume>
    <prism:number>2</prism:number>
  </bib:Journal>
</rdf:RDF>
"""


def test_a_zotero_item_imports_as_one_reference(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "zotero.rdf", SIMPLE))

    assert report.added != [], report.warnings
    record = manager.find("oxygen dynamics")[0]
    assert record.fields["title"] == "A new microcosm to investigate oxygen dynamics"
    assert record.type == "article-journal", "the Zotero itemType decides the CSL type"


def test_creator_lists_keep_family_and_given_names(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "article.rdf", ARTICLE))

    record = manager.find("oxygen dynamics")[0]
    assert record.fields["author"] == [
        {"family": "Mock", "given": "T"},
        {"family": "Kruse", "given": "M"},
    ]


def test_the_issued_date_becomes_csl_date_parts(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "article.rdf", ARTICLE))

    record = manager.find("oxygen dynamics")[0]
    assert record.fields["issued"] == {"date-parts": [[2003]]}


def test_container_title_volume_issue_and_pages_survive(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "article.rdf", ARTICLE))

    record = manager.find("oxygen dynamics")[0]
    assert record.fields["container-title"] == "Marine Ecology Progress Series"
    assert record.fields["volume"] == "30"
    assert record.fields["issue"] == "2"
    assert record.fields["page"] == "197-205"


def test_the_container_doi_and_issn_survive(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "article.rdf", ARTICLE))

    record = manager.find("oxygen dynamics")[0]
    assert record.fields["DOI"] == "10.3354/meps030197"
    assert record.fields["ISSN"] == "0171-8630"


def test_the_item_url_written_as_a_uri_identifier_survives(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "article.rdf", ARTICLE))

    record = manager.find("oxygen dynamics")[0]
    assert record.fields["URL"] == "https://example.org/oxygen"


def test_an_attachment_is_named_in_the_report_and_never_becomes_an_attachment(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "article.rdf", ARTICLE))

    assert len(report.added) == 1, "the attachment is not a second record"
    record = manager.find("oxygen dynamics")[0]
    assert record.attachments == []
    assert any("Full Text PDF" in warning for warning in report.warnings)
    assert any("files/4/oxygen.pdf" in warning for warning in report.warnings)


NOT_ZOTERO = """\
<?xml version="1.0" encoding="UTF-8"?>
<rdf:RDF
 xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
 xmlns:dc="http://purl.org/dc/elements/1.1/">
  <rdf:Description rdf:about="#other">
    <dc:title>Some other RDF</dc:title>
  </rdf:Description>
</rdf:RDF>
"""


def test_a_non_zotero_rdf_document_is_refused_by_name(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    source = write(tmp_path / "other.rdf", NOT_ZOTERO)

    report = manager.import_from(source)

    assert report.added == []
    assert report.skipped == [str(source)]
    assert len(report.warnings) == 1
    assert "Zotero RDF" in report.warnings[0]
    assert "not well-formed" not in report.warnings[0], "the file is valid RDF, just not Zotero's"


BROKEN = '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><x></rdf:RDF>'


def test_a_malformed_xml_file_is_reported_not_raised(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    source = write(tmp_path / "broken.rdf", BROKEN)

    report = manager.import_from(source)

    assert report.added == []
    assert report.skipped == [str(source)]
    assert len(report.warnings) == 1
    assert "Zotero RDF" in report.warnings[0]


TWO_ITEMS = """\
<?xml version="1.0" encoding="UTF-8"?>
<rdf:RDF
 xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
 xmlns:z="http://www.zotero.org/namespaces/export#"
 xmlns:dc="http://purl.org/dc/elements/1.1/"
 xmlns:bib="http://purl.org/net/biblio#">
  <bib:Book rdf:about="#item_1">
    <z:itemType>book</z:itemType>
    <dc:title>First book</dc:title>
  </bib:Book>
  <bib:Book rdf:about="#item_2">
    <z:itemType>book</z:itemType>
    <dc:title>Second book</dc:title>
  </bib:Book>
  <z:Attachment rdf:about="#item_3">
    <z:itemType>attachment</z:itemType>
    <dc:title>Reading notes</dc:title>
  </z:Attachment>
</rdf:RDF>
"""


def test_one_record_is_created_per_item_and_none_for_an_attachment(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "two.rdf", TWO_ITEMS))

    assert len(report.added) == 2
    assert manager.find("First book")[0].fields["title"] == "First book"
    assert manager.find("Second book")[0].fields["title"] == "Second book"
    assert manager.find("Reading notes") == [], "the attachment is not a record"


TITLELESS = """\
<rdf:RDF
 xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
 xmlns:z="http://www.zotero.org/namespaces/export#"
 xmlns:bib="http://purl.org/net/biblio#">
  <bib:Book rdf:about="#item_1">
    <z:itemType>book</z:itemType>
  </bib:Book>
</rdf:RDF>
"""


def test_an_item_without_a_title_is_reported_and_skipped(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    source = write(tmp_path / "titleless.rdf", TITLELESS)

    report = manager.import_from(source)

    assert report.added == []
    assert report.skipped == [str(source)]
    assert report.warnings == ["titleless.rdf: item 1: no title; skipped"]


def test_entries_from_text_parses_the_same_records_as_load(tmp_path: Path) -> None:
    path = write(tmp_path / "article.rdf", ARTICLE)

    entries, warnings = entries_from_text(ARTICLE)
    loaded, load_warnings = ZoteroRdfImporter().load(path)

    assert entries == loaded, "the text function is the same parse as load()"
    assert load_warnings == [f"{path.name}: {warning}" for warning in warnings]
    assert warnings == ["attachment not imported: Full Text PDF (files/4/oxygen.pdf)"]
