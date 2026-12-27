"""MARCXML from a library catalogue imports into CSL-shaped records.

The files here are lifted from the German National Library's SRU responses and from
JabRef's MARCXML test resources, so the envelopes are the ones catalogues really send.
"""

from __future__ import annotations

from pathlib import Path

from marc_support import manager_at, write
from pyrefman_marc import MarcImporter, entries_from_text

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

COLLECTION = """\
<?xml version="1.0" encoding="UTF-8"?>
<collection xmlns="http://www.loc.gov/MARC21/slim">
    <record>
        <leader>00000nam a2200000 a 4500</leader>
        <controlfield tag="008">230626s2023    xx            000 0 eng d</controlfield>
        <datafield tag="245" ind1="1" ind2="0">
            <subfield code="a">The first record</subfield>
        </datafield>
    </record>
    <record>
        <leader>00000nam a2200000 a 4500</leader>
        <controlfield tag="008">19980626s1998    xx            000 0 ger d</controlfield>
        <datafield tag="245" ind1="1" ind2="0">
            <subfield code="a">The second record</subfield>
        </datafield>
    </record>
</collection>
"""


#: The DNB's SRU answer for one book, as the German National Library sends it: no
#: namespace declarations at all, a bare ``<record>`` inside ``zs:recordData``. Its 008 is
#: shorter than MARC's 40 fixed positions, as the DNB fixture is.
DNB_BOOK = """\
<zs:searchRetrieveResponse>
    <zs:version>1.1</zs:version>
    <zs:numberOfRecords>1</zs:numberOfRecords>
    <zs:records>
        <zs:record>
            <zs:recordSchema>info:srw/schema/1/marcxml-v1.1</zs:recordSchema>
            <zs:recordPacking>xml</zs:recordPacking>
            <zs:recordData>
                <record>
                    <leader>07543nmm a2200397zc 4500</leader>
                    <controlfield tag="001">BV049020376</controlfield>
                    <controlfield tag="008">230626s2023 |||| o||u| ||||||eng d</controlfield>
                    <datafield tag="020" ind1=" " ind2=" ">
                        <subfield code="a">9781800567566</subfield>
                        <subfield code="9">978-1-80056-756-6</subfield>
                    </datafield>
                    <datafield tag="100" ind1="1" ind2=" ">
                        <subfield code="a">Caraballo, Margarita J.</subfield>
                        <subfield code="e">Verfasser</subfield>
                        <subfield code="4">aut</subfield>
                    </datafield>
                    <datafield tag="245" ind1="1" ind2="0">
                        <subfield code="a">Marketing Automation with Mailchimp</subfield>
                        <subfield code="b">Expert Tips, Techniques, and Best Practices</subfield>
                    </datafield>
                    <datafield tag="250" ind1=" " ind2=" ">
                        <subfield code="a">1st ed</subfield>
                    </datafield>
                    <datafield tag="264" ind1=" " ind2="1">
                        <subfield code="a">Birmingham</subfield>
                        <subfield code="b">Packt Publishing, Limited</subfield>
                        <subfield code="c">2023</subfield>
                    </datafield>
                    <datafield tag="264" ind1=" " ind2="4">
                        <subfield code="c">\u00a92023</subfield>
                    </datafield>
                </record>
            </zs:recordData>
            <zs:recordPosition>1</zs:recordPosition>
        </zs:record>
    </zs:records>
</zs:searchRetrieveResponse>
"""


#: A component part of a Festschrift: the host item is a 773, not a second record.
DNB_ARTICLE = """\
<zs:searchRetrieveResponse>
    <zs:version>1.1</zs:version>
    <zs:numberOfRecords>1</zs:numberOfRecords>
    <zs:records>
        <zs:record>
            <zs:recordSchema>info:srw/schema/1/marcxml-v1.1</zs:recordSchema>
            <zs:recordPacking>xml</zs:recordPacking>
            <zs:recordData>
                <record>
                    <leader>00864naa a2200253 c 4500</leader>
                    <controlfield tag="001">BV048976418</controlfield>
                    <controlfield tag="008">230526s1992 |||| 00||| eng d</controlfield>
                    <datafield tag="041" ind1="0" ind2=" ">
                        <subfield code="a">eng</subfield>
                    </datafield>
                    <datafield tag="100" ind1="1" ind2=" ">
                        <subfield code="a">Bello, Emmanuel G.</subfield>
                        <subfield code="d">1939-</subfield>
                        <subfield code="4">aut</subfield>
                    </datafield>
                    <datafield tag="245" ind1="1" ind2="0">
                        <subfield code="a">Article 22 of the African Charter on Human and Peoples' Rights</subfield>
                        <subfield code="c">Emmanuel G. Bello</subfield>
                    </datafield>
                    <datafield tag="264" ind1=" " ind2="1">
                        <subfield code="c">1992</subfield>
                    </datafield>
                    <datafield tag="773" ind1="1" ind2="8">
                        <subfield code="g">pages:447-473</subfield>
                    </datafield>
                    <datafield tag="773" ind1="0" ind2="8">
                        <subfield code="t">Essays in honour of Judge Taslim Olawale Elias; 1. Contemporary international law and human rights</subfield>
                        <subfield code="d">Dordrecht [u.a.], 1992</subfield>
                        <subfield code="g">Seite 447-473</subfield>
                        <subfield code="w">(DE-604)BV013223576</subfield>
                    </datafield>
                </record>
            </zs:recordData>
            <zs:recordPosition>1</zs:recordPosition>
        </zs:record>
    </zs:records>
</zs:searchRetrieveResponse>
"""


#: The smallest complete article: a bare ``record`` in the MARC21 slim namespace.
NAMESPACED_ARTICLE = """\
<?xml version="1.0" encoding="UTF-8"?>
<record xmlns="http://www.loc.gov/MARC21/slim">
    <leader>00000naa a2200000 a 4500</leader>
    <controlfield tag="001">article-001</controlfield>
    <controlfield tag="008">230526s1992    xx            000 0 eng d</controlfield>
    <datafield tag="041" ind1="0" ind2=" ">
        <subfield code="a">eng</subfield>
    </datafield>
    <datafield tag="100" ind1="1" ind2=" ">
        <subfield code="a">Bello, Emmanuel G.</subfield>
        <subfield code="4">aut</subfield>
    </datafield>
    <datafield tag="245" ind1="1" ind2="0">
        <subfield code="a">Article 22 of the African Charter</subfield>
    </datafield>
    <datafield tag="264" ind1=" " ind2="1">
        <subfield code="c">1992</subfield>
    </datafield>
    <datafield tag="773" ind1="0" ind2="8">
        <subfield code="7">|||s</subfield>
        <subfield code="t">Journal of African Law</subfield>
        <subfield code="x">0021-8553</subfield>
        <subfield code="g">pages:447-473</subfield>
    </datafield>
</record>
"""

#: A record with a fulltext link and an abstract, the shape a repository sends.
LINKED_RECORD = """\
<collection xmlns:marc="http://www.loc.gov/MARC21/slim">
    <marc:record>
        <marc:controlfield tag="008">240101s2024    gw |||| o||u| ||||||ger d</marc:controlfield>
        <marc:datafield tag="245" ind1="1" ind2="0">
            <marc:subfield code="a">Ein Bericht</marc:subfield>
        </marc:datafield>
        <marc:datafield tag="520" ind1=" " ind2=" ">
            <marc:subfield code="a">Der Bericht fasst zusammen.</marc:subfield>
        </marc:datafield>
        <marc:datafield tag="856" ind1="4" ind2=" ">
            <marc:subfield code="q">application/pdf</marc:subfield>
            <marc:subfield code="u">https://example.org/report.pdf</marc:subfield>
            <marc:subfield code="3">Volltext</marc:subfield>
        </marc:datafield>
    </marc:record>
</collection>
"""


#: Two occurrences of one unmapped tag plus a second unmapped tag: the report names each
#: once for the record, not once per occurrence.
UNMAPPED_TAGS = """\
<collection xmlns="http://www.loc.gov/MARC21/slim">
    <record>
        <leader>00000nam a2200000 a 4500</leader>
        <controlfield tag="008">230626s2023    gw |||| o||u| ||||||eng d</controlfield>
        <datafield tag="245" ind1="1" ind2="0">
            <subfield code="a">A record with tags we do not map</subfield>
        </datafield>
        <datafield tag="250" ind1=" " ind2=" ">
            <subfield code="a">2nd ed.</subfield>
        </datafield>
        <datafield tag="505" ind1="8" ind2=" ">
            <subfield code="a">Chapter one</subfield>
        </datafield>
        <datafield tag="505" ind1="8" ind2=" ">
            <subfield code="a">Chapter two</subfield>
        </datafield>
        <datafield tag="505" ind1="8" ind2=" ">
            <subfield code="a">Chapter three</subfield>
        </datafield>
    </record>
</collection>
"""

#: One record without a 245 and one with: the bad record is reported, the good one imports.
ONE_TITLELESS = """\
<collection xmlns="http://www.loc.gov/MARC21/slim">
    <record>
        <leader>00000nam a2200000 a 4500</leader>
        <controlfield tag="008">230626s2023    gw |||| o||u| ||||||eng d</controlfield>
        <datafield tag="100" ind1="1" ind2=" ">
            <subfield code="a">Caraballo, Margarita J.</subfield>
        </datafield>
    </record>
    <record>
        <leader>00000nam a2200000 a 4500</leader>
        <controlfield tag="008">230626s2023    gw |||| o||u| ||||||eng d</controlfield>
        <datafield tag="245" ind1="1" ind2="0">
            <subfield code="a">A title that is there</subfield>
        </datafield>
    </record>
</collection>
"""


#: The smallest useful record, for the encoding and detection tests.
SIMPLE = """\
<?xml version="1.0" encoding="UTF-8"?>
<record xmlns="http://www.loc.gov/MARC21/slim">
    <leader>00000nam a2200000 a 4500</leader>
    <controlfield tag="008">230626s2006    gw |||| o||u| ||||||ger d</controlfield>
    <datafield tag="245" ind1="1" ind2="0">
        <subfield code="a">1000 Jahre M\u00f6rschbach</subfield>
    </datafield>
    <datafield tag="264" ind1=" " ind2="1">
        <subfield code="a">M\u00f6rschbach</subfield>
        <subfield code="b">Gemeinde</subfield>
        <subfield code="c">2006</subfield>
    </datafield>
    <datafield tag="020" ind1=" " ind2=" ">
        <subfield code="a">3-570-18478-1</subfield>
    </datafield>
    <datafield tag="020" ind1=" " ind2=" ">
        <subfield code="a">978-3-570-18478-3</subfield>
    </datafield>
</record>
"""


class OtherXmlImporter:
    """A second ``.xml`` importer, so detection has to decide rather than the suffix."""

    name = "other"
    extensions: tuple[str, ...] = (".xml",)

    def load(self, path: Path) -> tuple[list[object], list[str]]:
        """Fail loudly: the MARCXML file must never reach this importer."""
        raise AssertionError(f"the MARCXML file was handed to {self.name}")


def test_a_collection_of_marcxml_records_imports_one_entry_per_record(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.xml", COLLECTION))

    assert len(report.added) == 2, report.warnings
    # The first record has a year and derives 2023; the second has neither author nor
    # year, derives anon, and 2023 sorts before anon.
    assert [reference.fields["title"] for reference in manager.find("record")] == [
        "The first record",
        "The second record",
    ]


def test_a_catalogue_record_keeps_its_bibliographic_data(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "book.xml", DNB_BOOK))

    reference = manager.find("Marketing Automation")[0]
    assert reference.type == "book"
    assert reference.fields["title"] == (
        "Marketing Automation with Mailchimp: Expert Tips, Techniques, and Best Practices"
    )
    assert reference.fields["author"] == [{"family": "Caraballo", "given": "Margarita J."}]
    assert reference.fields["publisher-place"] == "Birmingham"
    assert reference.fields["publisher"] == "Packt Publishing, Limited"
    assert reference.fields["ISBN"] == "9781800567566"
    assert reference.fields["language"] == "en"
    assert reference.fields["issued"] == {"date-parts": [[2023]]}, (
        "the copyright year 264 ind2=4 must not override the publication year"
    )


def test_a_host_item_keeps_the_parent_as_container_information(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "article.xml", DNB_ARTICLE))

    assert len(report.added) == 1, report.warnings
    reference = manager.find("African Charter")[0]
    assert reference.type == "article-journal"
    assert reference.fields["container-title"] == (
        "Essays in honour of Judge Taslim Olawale Elias; 1. Contemporary international law "
        "and human rights"
    )
    assert reference.fields["author"] == [{"family": "Bello", "given": "Emmanuel G."}]
    assert reference.fields["page"] == "447-473"
    assert reference.fields["language"] == "en"
    assert reference.fields["note"] == "Emmanuel G. Bello"
    assert reference.fields["issued"] == {"date-parts": [[1992]]}


def test_a_namespaced_record_reads_its_host_issn_and_pages(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "article.xml", NAMESPACED_ARTICLE))

    reference = manager.find("African Charter")[0]
    assert reference.type == "article-journal"
    assert reference.fields["title"] == "Article 22 of the African Charter"
    assert reference.fields["container-title"] == "Journal of African Law"
    assert reference.fields["ISSN"] == "0021-8553"
    assert reference.fields["page"] == "447-473"
    assert reference.fields["language"] == "en"


def test_a_double_hyphen_page_range_keeps_both_ends(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = NAMESPACED_ARTICLE.replace("pages:447-473", "pages 447--473")

    manager.import_from(write(tmp_path / "range.xml", body))

    reference = manager.find("African Charter")[0]
    assert reference.fields["page"] == "447-473", (
        "MARC writes a range with a double hyphen; the end page must not be lost"
    )


def test_the_date_is_the_first_dollar_c_that_yields_a_year(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
<record xmlns="http://www.loc.gov/MARC21/slim">
    <leader>00000nam a2200000 a 4500</leader>
    <controlfield tag="008">230626s2023    gw |||| o||u| ||||||eng d</controlfield>
    <datafield tag="245" ind1="1" ind2="0">
        <subfield code="a">A date from the second statement</subfield>
    </datafield>
    <datafield tag="264" ind1=" " ind2="1">
        <subfield code="c">no year here</subfield>
    </datafield>
    <datafield tag="264" ind1=" " ind2="1">
        <subfield code="c">1999</subfield>
    </datafield>
</record>
"""

    manager.import_from(write(tmp_path / "dates.xml", body))

    reference = manager.find("second statement")[0]
    assert reference.fields["issued"] == {"date-parts": [[1999]]}, (
        "a later $c with a year wins over 008, as the README promises"
    )


def test_additional_041_language_codes_are_mapped_and_reported(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
<record xmlns="http://www.loc.gov/MARC21/slim">
    <leader>00000nam a2200000 a 4500</leader>
    <controlfield tag="008">230626s2023    gw |||| o||u| ||||||eng d</controlfield>
    <datafield tag="041" ind1="0" ind2=" ">
        <subfield code="a">eng</subfield>
        <subfield code="a">ger</subfield>
    </datafield>
    <datafield tag="245" ind1="1" ind2="0">
        <subfield code="a">A record in two languages</subfield>
    </datafield>
</record>
"""

    report = manager.import_from(write(tmp_path / "languages.xml", body))

    reference = manager.find("two languages")[0]
    assert reference.fields["language"] == "en", "the first 041 $a is the CSL language"
    assert report.warnings == [
        "languages.xml: record 1: additional 041 $a language code(s) not imported: ger"
    ], "the code that CSL has no room for is not lost silently"


def test_entries_from_text_parses_the_same_records_as_load(tmp_path: Path) -> None:
    path = write(tmp_path / "article.xml", NAMESPACED_ARTICLE)

    entries, warnings = entries_from_text(NAMESPACED_ARTICLE)
    loaded, load_warnings = MarcImporter().load(path)

    assert entries == loaded, "the text function is the same parse as load()"
    assert load_warnings == [f"{path.name}: {warning}" for warning in warnings], (
        "load() adds the file name; the text function does not"
    )


def test_a_record_keeps_its_url_abstract_and_008_language(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "linked.xml", LINKED_RECORD))

    reference = manager.find("Ein Bericht")[0]
    assert reference.fields["URL"] == "https://example.org/report.pdf"
    assert reference.fields["abstract"] == "Der Bericht fasst zusammen."
    assert reference.fields["language"] == "de"
    assert reference.fields["issued"] == {"date-parts": [[2024]]}


def test_unmapped_tags_are_reported_once_per_record(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "tags.xml", UNMAPPED_TAGS))

    mentions = [warning for warning in report.warnings if "505" in warning or "250" in warning]
    assert len(mentions) == 1, report.warnings
    assert "250, 505" in mentions[0]


def test_a_record_without_a_title_is_reported_and_skipped(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "mixed.xml", ONE_TITLELESS))

    assert len(report.added) == 1, report.warnings
    assert any("record 1" in warning and "245" in warning for warning in report.warnings), (
        report.warnings
    )
    assert manager.find("A title that is there")[0].title == "A title that is there"


def test_a_utf16_file_imports(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    path = tmp_path / "utf16.xml"
    path.write_bytes(SIMPLE.encode("utf-16"))

    report = manager.import_from(path)

    assert len(report.added) == 1, report.warnings
    assert manager.find("M\u00f6rschbach")[0].fields["title"] == "1000 Jahre M\u00f6rschbach"


def test_a_windows_1252_file_imports(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    path = tmp_path / "cp1252.xml"
    path.write_bytes(SIMPLE.encode("cp1252"))

    report = manager.import_from(path)

    assert len(report.added) == 1, report.warnings
    assert manager.find("M\u00f6rschbach")[0].fields["publisher-place"] == "M\u00f6rschbach"


def test_an_isbn13_wins_over_an_isbn10_whatever_its_position(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "isbn.xml", SIMPLE))

    assert manager.find("M\u00f6rschbach")[0].fields["ISBN"] == "978-3-570-18478-3"


def test_a_260_carries_the_publication_data_for_older_catalogues(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = SIMPLE.replace('tag="264" ind1=" " ind2="1"', 'tag="260" ind1=" " ind2=" "')

    manager.import_from(write(tmp_path / "old.xml", body))

    reference = manager.find("M\u00f6rschbach")[0]
    assert reference.fields["publisher-place"] == "M\u00f6rschbach"
    assert reference.fields["publisher"] == "Gemeinde"
    assert reference.fields["issued"] == {"date-parts": [[2006]]}


def test_a_file_that_is_not_xml_is_reported_rather_than_raised(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "broken.xml", "<record><datafield"))

    assert report.added == []
    assert any("not MARCXML" in warning for warning in report.warnings), report.warnings


def test_an_xml_file_without_a_marc_record_is_reported(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "empty.xml", "<foo><bar/></foo>"))

    assert report.added == []
    assert any("no MARC record" in warning for warning in report.warnings), report.warnings


def test_an_sru_answer_is_recognised_beside_another_xml_importer(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("importers", MarcImporter())
    registry.register("importers", OtherXmlImporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    report = manager.import_from(write(tmp_path / "sru.xml", DNB_BOOK))

    assert len(report.added) == 1, report.warnings
