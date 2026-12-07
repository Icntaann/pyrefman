"""MODS import: titles, names, type, origin information and what the report names.

The records here are small excerpts of JabRef's and Zotero's MODS test files, so the
shapes are the ones a repository export really has: a default namespace, a
``modsCollection`` with one ``mods`` per record, and a body that carries more than the
supported subset.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from mods_support import manager_at, write, write_encoded
from pyrefman_mods import ModsImporter, entries_from_text

from pyrefman import ReferenceManager
from pyrefman.core.selection import Signature
from pyrefman.plugins import Registry

REAL = """\
<?xml version="1.0" encoding="UTF-8"?>
<mods xmlns="http://www.loc.gov/mods/v3" version="3.6">
  <titleInfo>
    <title>A new microcosm to investigate oxygen dynamics</title>
    <subtitle>a methods paper</subtitle>
  </titleInfo>
  <name type="personal">
    <namePart type="family">Mock</namePart>
    <namePart type="given">T</namePart>
    <role>
      <roleTerm authority="marcrelator" type="text">author</roleTerm>
    </role>
  </name>
  <name type="personal">
    <namePart type="family">Kruse</namePart>
    <namePart type="given">M</namePart>
  </name>
  <name type="corporate">
    <namePart>Indiana University</namePart>
  </name>
  <typeOfResource>text</typeOfResource>
  <genre authority="local">journalArticle</genre>
  <originInfo>
    <dateIssued>2003</dateIssued>
    <publisher>Inter-Research</publisher>
    <place>
      <placeTerm type="text">Oldendorf/Luhe</placeTerm>
    </place>
  </originInfo>
</mods>
"""


def test_a_mods_record_imports_title_names_type_date_publisher_and_place(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "record.xml", REAL))

    assert len(report.added) == 1, report.warnings
    record = manager.find("oxygen dynamics")[0]
    assert record.fields["title"] == (
        "A new microcosm to investigate oxygen dynamics: a methods paper"
    )
    assert record.type == "article-journal", "the genre says journalArticle"
    assert record.fields["author"] == [
        {"family": "Mock", "given": "T"},
        {"family": "Kruse", "given": "M"},
        {"literal": "Indiana University"},
    ]
    assert record.fields["issued"] == {"date-parts": [[2003]]}
    assert record.fields["publisher"] == "Inter-Research"
    assert record.fields["publisher-place"] == "Oldendorf/Luhe"


HOST = """\
<?xml version="1.0" encoding="UTF-8"?>
<mods xmlns="http://www.loc.gov/mods/v3" version="3.6">
  <titleInfo>
    <title>Benthic response to ice-edge-induced particle flux</title>
  </titleInfo>
  <name type="personal">
    <namePart type="family">Schewe</namePart>
    <namePart type="given">I</namePart>
  </name>
  <originInfo>
    <dateIssued>2003</dateIssued>
  </originInfo>
  <relatedItem type="host">
    <titleInfo>
      <title>Polar Biology</title>
    </titleInfo>
    <originInfo>
      <dateIssued>2003</dateIssued>
      <publisher>Springer-Verlag</publisher>
      <place>
        <placeTerm type="text">Heidelberg</placeTerm>
      </place>
    </originInfo>
    <genre authority="marc">periodical</genre>
    <part>
      <detail type="volume">
        <number>26</number>
      </detail>
      <detail type="issue">
        <number>9</number>
      </detail>
      <extent unit="page">
        <start>610</start>
        <end>620</end>
      </extent>
    </part>
    <identifier type="issn">0722-4060</identifier>
  </relatedItem>
</mods>
"""


def test_a_host_item_becomes_container_information_rather_than_a_second_record(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "host.xml", HOST))

    assert len(report.added) == 1, "the host item is no record of its own"
    record = manager.find("Benthic response")[0]
    assert record.fields["container-title"] == "Polar Biology"
    assert record.fields["volume"] == "26"
    assert record.fields["issue"] == "9"
    assert record.fields["page"] == "610-620"
    assert record.fields["ISSN"] == "0722-4060"
    assert record.type == "article-journal", "the host genre says periodical"
    assert record.fields["publisher"] == "Springer-Verlag"
    assert record.fields["publisher-place"] == "Heidelberg"


IDENTIFIERS = """\
<?xml version="1.0" encoding="UTF-8"?>
<mods xmlns="http://www.loc.gov/mods/v3">
  <titleInfo>
    <title>Sea ice</title>
  </titleInfo>
  <identifier type="doi">10.1007/s00300-003-0526-8</identifier>
  <identifier type="isbn">0-632-05808-0</identifier>
  <identifier type="issn">0722-4060</identifier>
  <location>
    <url>http://int-res.com/abstracts/ame/v30/n2/p197-205.html</url>
  </location>
</mods>
"""


def test_a_host_item_with_a_plural_pages_extent_keeps_the_page_range(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = HOST.replace('unit="page"', 'unit="pages"')

    report = manager.import_from(write(tmp_path / "host.xml", body))

    assert report.warnings == [], "a plural pages extent is the normal repository export"
    assert manager.find("Benthic response")[0].fields["page"] == "610-620"


def test_identifiers_and_the_location_url_survive(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "identifiers.xml", IDENTIFIERS))

    record = manager.find("Sea ice")[0]
    assert record.fields["DOI"] == "10.1007/s00300-003-0526-8"
    assert record.fields["ISBN"] == "0-632-05808-0"
    assert record.fields["ISSN"] == "0722-4060"
    assert record.fields["URL"] == ("http://int-res.com/abstracts/ame/v30/n2/p197-205.html")


TEXT = """\
<?xml version="1.0" encoding="UTF-8"?>
<mods xmlns="http://www.loc.gov/mods/v3">
  <titleInfo>
    <title>Sea ice</title>
  </titleInfo>
  <abstract>An introduction to its physics and chemistry.</abstract>
  <language>
    <languageTerm type="text">English</languageTerm>
  </language>
  <note>Marine</note>
  <note>Reviewed</note>
</mods>
"""


def test_abstract_language_and_notes_survive(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "text.xml", TEXT))

    record = manager.find("Sea ice")[0]
    assert record.fields["abstract"] == "An introduction to its physics and chemistry."
    assert record.fields["language"] == "English"
    assert record.fields["note"] == "Marine\nReviewed"


OUTSIDE = """\
<?xml version="1.0" encoding="UTF-8"?>
<mods xmlns="http://www.loc.gov/mods/v3">
  <titleInfo>
    <title>Mock</title>
  </titleInfo>
  <titleInfo type="alternative">
    <title>Alt</title>
  </titleInfo>
  <name type="personal">
    <namePart type="family">Mock</namePart>
    <role>
      <roleTerm type="text">translator</roleTerm>
    </role>
  </name>
  <subject>
    <topic>Ice</topic>
  </subject>
  <subject>
    <topic>Water</topic>
  </subject>
  <physicalDescription>
    <extent unit="page">
      <total>402</total>
    </extent>
  </physicalDescription>
  <recordInfo>
    <recordIdentifier>P07803</recordIdentifier>
  </recordInfo>
</mods>
"""


def test_an_element_outside_the_subset_is_named_once_in_the_report(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "outside.xml", OUTSIDE))

    assert len(report.added) == 1, "the supported fields still import"
    assert "author" not in manager.find("Mock")[0].fields, "a translator is not an author"
    assert report.warnings == [
        (
            "outside.xml: element(s) outside the supported subset not imported: "
            "name (role=translator) (1), physicalDescription (1), recordInfo (1), "
            "subject (2), titleInfo (type=alternative) (1)"
        )
    ]


COLLECTION = """\
<?xml version="1.0" encoding="UTF-8"?>
<modsCollection xmlns="http://www.loc.gov/mods/v3">
  <mods ID="Mock++2003">
    <titleInfo>
      <title>A new microcosm</title>
    </titleInfo>
  </mods>
  <mods ID="Thomas+Dieckmann2003">
    <titleInfo>
      <title>Sea ice</title>
    </titleInfo>
    <genre authority="marc">book</genre>
  </mods>
</modsCollection>
"""


def test_a_record_inside_a_collection_imports_as_one_entry_per_mods_element(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "collection.xml", COLLECTION))

    assert len(report.added) == 2, report.warnings
    assert manager.find("microcosm")[0].fields["title"] == "A new microcosm"
    assert manager.find("Sea ice")[0].fields["title"] == "Sea ice"
    assert manager.find("Sea ice")[0].type == "book", "the genre still decides the type"


MINIMAL = """\
<?xml version="1.0" encoding="UTF-8"?>
<modsCollection xmlns="http://www.loc.gov/mods/v3">
  <mods version="3.6">
  </mods>
</modsCollection>
"""


def test_an_empty_mods_element_produces_no_entry(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    source = write(tmp_path / "minimal.xml", MINIMAL)

    report = manager.import_from(source)

    assert report.added == []
    assert report.skipped == [str(source)]
    assert report.warnings == ["minimal.xml: mods 1: empty record; skipped"]


ENCODED = """\
<?xml version="1.0" encoding="Windows-1252"?>
<mods xmlns="http://www.loc.gov/mods/v3">
  <titleInfo>
    <title>Grüße aus München</title>
  </titleInfo>
  <originInfo>
    <publisher>Verlag „Wissen“</publisher>
  </originInfo>
</mods>
"""


@pytest.mark.parametrize("encoding", ["utf-16", "cp1252"])
def test_the_importer_reads_a_utf16_and_a_windows_1252_file(tmp_path: Path, encoding: str) -> None:
    manager = manager_at(tmp_path / "library")
    source = write_encoded(tmp_path / "encoded.xml", ENCODED, encoding)

    manager.import_from(source)

    record = manager.find("Grüße")[0]
    assert record.fields["title"] == "Grüße aus München"
    assert record.fields["publisher"] == "Verlag „Wissen“"


PREFIXED = """\
<?xml version="1.0" encoding="UTF-8"?>
<mods:modsCollection xmlns:mods="http://www.loc.gov/mods/v3">
  <mods:mods>
    <mods:titleInfo>
      <mods:title>Prefixed</mods:title>
    </mods:titleInfo>
    <mods:name type="corporate">
      <mods:namePart>Indiana University</mods:namePart>
    </mods:name>
    <mods:genre>book</mods:genre>
  </mods:mods>
</mods:modsCollection>
"""


def test_a_prefixed_namespace_is_read_like_the_default_one(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "prefixed.xml", PREFIXED))

    record = manager.find("Prefixed")[0]
    assert record.type == "book"
    assert record.fields["author"] == [{"literal": "Indiana University"}]


GENRE_ONLY = """\
<?xml version="1.0" encoding="UTF-8"?>
<modsCollection xmlns="http://www.loc.gov/mods/v3">
  <mods version="3.3">
    <genre authority="gmgpc">Conference Publication</genre>
    <identifier type="citekey">TestPublication</identifier>
  </mods>
</modsCollection>
"""


def test_a_genre_alone_does_not_create_a_titleless_record(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    source = write(tmp_path / "genre.xml", GENRE_ONLY)

    report = manager.import_from(source)

    assert report.added == [], "a record without a title is skipped, as in EndNote and MEDLINE"
    assert report.skipped == [str(source)]
    assert report.warnings == [
        "genre.xml: mods 1: no title; skipped",
        (
            "genre.xml: element(s) outside the supported subset not imported: "
            "identifier (type=citekey) (1)"
        ),
    ]


def test_an_empty_publisher_is_not_written_as_an_empty_field(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
<mods xmlns="http://www.loc.gov/mods/v3">
  <titleInfo>
    <title>A record without a named publisher</title>
  </titleInfo>
  <originInfo>
    <publisher></publisher>
    <place>
      <placeTerm type="text">Heidelberg</placeTerm>
    </place>
  </originInfo>
</mods>
"""

    manager.import_from(write(tmp_path / "publisher.xml", body))

    record = manager.find("without a named publisher")[0]
    assert "publisher" not in record.fields, "an empty element is not a publisher"
    assert record.fields["publisher-place"] == "Heidelberg"


def test_entries_from_text_parses_the_same_records_as_load(tmp_path: Path) -> None:
    path = write(tmp_path / "outside.xml", OUTSIDE)

    entries, warnings = entries_from_text(OUTSIDE)
    loaded, load_warnings = ModsImporter().load(path)

    assert entries == loaded, "the text function is the same parse as load()"
    assert load_warnings == [f"{path.name}: {warning}" for warning in warnings], (
        "load() adds the file name; the text function does not"
    )


BROKEN = '<mods xmlns="http://www.loc.gov/mods/v3"><titleInfo><title>x</titleInfo></mods>'


def test_a_malformed_file_is_reported_not_raised(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    source = write(tmp_path / "broken.xml", BROKEN)

    report = manager.import_from(source)

    assert report.added == []
    assert report.skipped == [str(source)]
    assert len(report.warnings) == 1
    assert report.warnings[0].startswith("broken.xml: not well-formed XML")


class _RecordsImporter:
    """Claims ``.xml`` files rooted in ``records``, the shape an EndNote export has."""

    name = "records"
    extensions: tuple[str, ...] = (".xml",)
    signatures: tuple[Signature, ...] = (Signature(kind="xml-root", value="records"),)

    def load(self, path: Path) -> tuple[list[object], list[str]]:
        raise AssertionError("an EndNote-shaped importer was asked to read a MODS file")


@pytest.mark.parametrize(
    ("name", "body"),
    [
        ("single", REAL),
        (
            "collection",
            (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<modsCollection xmlns="http://www.loc.gov/mods/v3">\n'
                "  <mods><titleInfo><title>In a collection</title></titleInfo></mods>\n"
                "</modsCollection>\n"
            ),
        ),
    ],
)
def test_the_root_element_selects_mods_among_the_xml_importers(
    tmp_path: Path, name: str, body: str
) -> None:
    registry = Registry()
    registry.register("importers", _RecordsImporter())
    registry.register("importers", ModsImporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    report = manager.import_from(write(tmp_path / f"{name}.xml", body))

    assert len(report.added) == 1, report.warnings


CREATOR = """\
<?xml version="1.0" encoding="UTF-8"?>
<mods xmlns="http://www.loc.gov/mods/v3">
  <titleInfo>
    <title>Created by hand</title>
  </titleInfo>
  <name type="personal">
    <namePart type="family">Mock</namePart>
    <role>
      <roleTerm authority="marcrelator" type="text">creator</roleTerm>
    </role>
  </name>
  <originInfo>
    <dateIssued>2019-05-17</dateIssued>
  </originInfo>
</mods>
"""


def test_a_creator_role_imports_as_an_author(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "creator.xml", CREATOR))

    assert manager.find("Created by hand")[0].fields["author"] == [{"family": "Mock"}]


def test_a_full_date_keeps_month_and_day(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "creator.xml", CREATOR))

    record = manager.find("Created by hand")[0]
    assert record.fields["issued"] == {"date-parts": [[2019, 5, 17]]}
