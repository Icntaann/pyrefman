"""BIBFRAME import: one record per Work, its Instance data, and what the report names.

The documents here are excerpts of the shapes a BIBFRAME 2.0 striped RDF/XML export has:
a top-level ``bf:Work`` linked to a ``bf:Instance`` by ``bf:hasInstance`` and
``bf:instanceOf``. The ontology is far larger than a record, so the tests also pin down
what happens to everything outside the mapped core.
"""

from __future__ import annotations

from pathlib import Path

from bibframe_support import manager_at, write

RDF_HEAD = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"'
    ' xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"'
    ' xmlns:bf="http://id.loc.gov/ontologies/bibframe/"'
    ' xmlns:bflc="http://id.loc.gov/ontologies/bflc/">\n'
)

BOOK = (
    RDF_HEAD
    + """\
  <bf:Work rdf:about="https://example.org/book#Work">
    <bf:adminMetadata>
      <bf:AdminMetadata>
        <bf:identifiedBy>
          <bf:Local>
            <rdf:value>book-001</rdf:value>
          </bf:Local>
        </bf:identifiedBy>
      </bf:AdminMetadata>
    </bf:adminMetadata>
    <rdf:type rdf:resource="http://id.loc.gov/ontologies/bibframe/Monograph"/>
    <bf:title>
      <bf:Title>
        <bf:mainTitle>Marketing Automation with Mailchimp</bf:mainTitle>
      </bf:Title>
    </bf:title>
    <bf:contribution>
      <bf:Contribution>
        <bf:agent>
          <bf:Agent rdf:about="https://example.org/book#Agent">
            <rdf:type rdf:resource="http://id.loc.gov/ontologies/bibframe/Person"/>
            <rdfs:label>Caraballo, Margarita J.</rdfs:label>
          </bf:Agent>
        </bf:agent>
        <bf:role>
          <bf:Role rdf:about="http://id.loc.gov/vocabulary/relators/aut"/>
        </bf:role>
      </bf:Contribution>
    </bf:contribution>
    <bf:subject>
      <bf:Topic>
        <rdfs:label>Marketing</rdfs:label>
      </bf:Topic>
    </bf:subject>
    <bf:subject>
      <bf:Topic>
        <rdfs:label>Automation</rdfs:label>
      </bf:Topic>
    </bf:subject>
    <bf:summary>
      <bf:Summary>
        <rdfs:label>A guide to marketing automation.</rdfs:label>
      </bf:Summary>
    </bf:summary>
    <bf:hasInstance rdf:resource="https://example.org/book#Instance"/>
  </bf:Work>
  <bf:Instance rdf:about="https://example.org/book#Instance">
    <bf:issuance rdf:resource="http://id.loc.gov/vocabulary/issuance/mono"/>
    <bf:provisionActivity>
      <bf:ProvisionActivity>
        <rdf:type rdf:resource="http://id.loc.gov/ontologies/bibframe/Publication"/>
        <bf:date rdf:datatype="http://id.loc.gov/datatypes/edtf">2023-06-26</bf:date>
        <bf:place rdf:resource="http://id.loc.gov/vocabulary/countries/xx"/>
        <bflc:simplePlace>Birmingham</bflc:simplePlace>
        <bflc:simpleAgent>Packt Publishing</bflc:simpleAgent>
      </bf:ProvisionActivity>
    </bf:provisionActivity>
    <bf:identifiedBy>
      <bf:Isbn>
        <rdf:value>9781800567566</rdf:value>
      </bf:Isbn>
    </bf:identifiedBy>
    <bf:identifiedBy>
      <bf:Doi>
        <rdf:value>10.1234/book.001</rdf:value>
      </bf:Doi>
    </bf:identifiedBy>
    <bf:editionStatement>2nd ed.</bf:editionStatement>
    <bf:electronicLocator rdf:resource="https://example.org/book"/>
    <bf:instanceOf rdf:resource="https://example.org/book#Work"/>
  </bf:Instance>
</rdf:RDF>
"""
)

TWO_WORKS = (
    RDF_HEAD
    + """\
  <bf:Work rdf:about="https://example.org/alpha#Work">
    <bf:title><bf:Title><bf:mainTitle>Alpha Methods</bf:mainTitle></bf:Title></bf:title>
    <bf:hasInstance>
      <bf:Instance rdf:about="https://example.org/alpha#Instance">
        <bf:provisionActivity>
          <bf:ProvisionActivity>
            <bf:date>2001</bf:date>
          </bf:ProvisionActivity>
        </bf:provisionActivity>
        <bf:identifiedBy><bf:Isbn><rdf:value>111</rdf:value></bf:Isbn></bf:identifiedBy>
        <bf:instanceOf rdf:resource="https://example.org/alpha#Work"/>
      </bf:Instance>
    </bf:hasInstance>
  </bf:Work>
  <bf:Work rdf:about="https://example.org/beta#Work">
    <bf:title><bf:Title><bf:mainTitle>Beta Results</bf:mainTitle></bf:Title></bf:title>
    <bf:hasInstance>
      <bf:Instance rdf:about="https://example.org/beta#Instance">
        <bf:provisionActivity>
          <bf:ProvisionActivity>
            <bf:date>2002</bf:date>
          </bf:ProvisionActivity>
        </bf:provisionActivity>
        <bf:identifiedBy><bf:Doi><rdf:value>10.1/beta</rdf:value></bf:Doi></bf:identifiedBy>
        <bf:instanceOf rdf:resource="https://example.org/beta#Work"/>
      </bf:Instance>
    </bf:hasInstance>
  </bf:Work>
</rdf:RDF>
"""
)


def test_one_work_imports_title_creator_date_and_identifiers(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "book.rdf", BOOK))

    assert len(report.added) == 1, report.warnings
    record = manager.find("Marketing Automation")[0]
    assert record.fields["title"] == "Marketing Automation with Mailchimp"
    assert record.fields["author"] == [{"family": "Caraballo", "given": "Margarita J."}]
    assert record.fields["issued"] == {"date-parts": [[2023, 6, 26]]}
    assert record.fields["ISBN"] == "9781800567566"
    assert record.fields["DOI"] == "10.1234/book.001"
    assert record.fields["publisher"] == "Packt Publishing"
    assert record.fields["publisher-place"] == "Birmingham"
    assert record.type == "book"


def test_a_title_and_identifier_are_read_through_the_instance(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "book.rdf", BOOK))

    record = manager.find("Marketing Automation")[0]
    assert record.fields["issued"] == {"date-parts": [[2023, 6, 26]]}, (
        "the date lives on the Instance, not the Work"
    )
    assert record.fields["ISBN"] == "9781800567566"


def test_a_file_with_several_works_imports_one_record_per_work(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "two.rdf", TWO_WORKS))

    assert len(report.added) == 2, report.warnings
    alpha = manager.find("Alpha Methods")[0]
    beta = manager.find("Beta Results")[0]
    assert alpha.fields["issued"] == {"date-parts": [[2001]]}
    assert alpha.fields["ISBN"] == "111"
    assert beta.fields["issued"] == {"date-parts": [[2002]]}
    assert beta.fields["DOI"] == "10.1/beta"


def test_elements_outside_the_mapped_core_are_named_once_per_file(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "book.rdf", BOOK))

    lines = [line for line in report.warnings if "outside the mapped core" in line]
    assert len(lines) == 1, report.warnings
    line = lines[0]
    assert "bf:subject (2)" in line, "two subjects are counted once each, in one line"
    assert "bf:summary (1)" in line
    assert "bf:adminMetadata (1)" in line
    assert "bf:editionStatement (1)" in line
    assert line.count("bf:subject") == 1, "the file is reported once, not once per element"


def test_a_root_level_item_outside_the_core_is_named(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = BOOK.replace(
        "</rdf:RDF>",
        '  <bf:Item rdf:about="https://example.org/book#Item">\n'
        "    <bf:heldBy>Library</bf:heldBy>\n"
        "  </bf:Item>\n</rdf:RDF>",
    )

    report = manager.import_from(write(tmp_path / "book.rdf", body))

    line = next(line for line in report.warnings if "outside the mapped core" in line)
    assert "bf:Item (1)" in line, line


def test_a_document_that_is_not_bibframe_fails_with_a_message_naming_the_format(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")
    path = write(
        tmp_path / "zotero.rdf",
        '<?xml version="1.0"?>\n'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"'
        ' xmlns:z="http://www.zotero.org/namespaces/export#">\n'
        "  <z:Item/>\n"
        "</rdf:RDF>\n",
    )

    report = manager.import_from(path, fmt="bibframe")

    assert report.added == []
    assert report.skipped == [str(path)]
    assert "BIBFRAME" in " ".join(report.warnings), report.warnings


def test_malformed_xml_fails_with_a_bibframe_message_not_a_traceback(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    path = write(tmp_path / "broken.rdf", "<rdf:RDF><bf:Work>")

    report = manager.import_from(path, fmt="bibframe")

    assert report.added == []
    assert report.skipped == [str(path)]
    assert "BIBFRAME" in " ".join(report.warnings), report.warnings
