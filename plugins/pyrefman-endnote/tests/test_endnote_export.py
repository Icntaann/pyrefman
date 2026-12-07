"""EndNote XML export: the importer reads back what the exporter writes."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from endnote_support import manager_at


def test_export_writes_one_record_per_reference_in_library_order(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "First Work"}, type="article-journal", key="first")
    manager.add({"title": "Second Work"}, type="book", key="second")

    written = manager.export_to(tmp_path / "out.xml", fmt="endnote")

    root = ET.parse(written).getroot()
    assert root.tag == "xml"
    assert [element.text for element in root.findall("./records/record/titles/title")] == [
        "First Work",
        "Second Work",
    ]


def test_export_then_import_returns_the_same_record(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {
            "title": "A transversely isotropic composite",
            "container-title": "Journal of the Mechanics and Physics of Solids",
            "volume": "52",
            "issue": "10",
            "page": "2309-2327",
            "issued": {"date-parts": [[2004]]},
            "DOI": "10.1016/j.jmps.2004.03.010",
            "URL": "https://example.com/article",
            "abstract": "A geometrical approach to overall properties.",
            "keyword": "Composite, Inclusions",
            "author": [
                {"family": "Federico", "given": "S."},
                {"family": "Grillo", "given": "A."},
                {"literal": "The Composite Consortium"},
            ],
        },
        type="article-journal",
        key="federico2004",
    )
    written = library.export_to(tmp_path / "out.xml", fmt="endnote")

    inbox = manager_at(tmp_path / "inbox")
    report = inbox.import_from(written)

    assert report.warnings == []
    assert len(report.added) == 1
    reference = inbox.find("transversely")[0]
    assert reference.type == "article-journal"
    assert reference.title == "A transversely isotropic composite"
    assert reference.fields["author"] == [
        {"family": "Federico", "given": "S."},
        {"family": "Grillo", "given": "A."},
        {"literal": "The Composite Consortium"},
    ]
    assert reference.fields["container-title"] == "Journal of the Mechanics and Physics of Solids"
    assert reference.year == "2004"
    assert reference.fields["volume"] == "52"
    assert reference.fields["issue"] == "10"
    assert reference.fields["page"] == "2309-2327"
    assert reference.fields["DOI"] == "10.1016/j.jmps.2004.03.010"
    assert reference.fields["URL"] == "https://example.com/article"
    assert reference.fields["abstract"] == "A geometrical approach to overall properties."
    assert reference.fields["keyword"] == "Composite, Inclusions"
    assert reference.citation_key == "federico2004"


def test_a_reference_without_authors_or_a_year_still_round_trips(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "An undated anonymous note", "page": "7"}, type="article", key="note")
    written = library.export_to(tmp_path / "out.xml", fmt="endnote")

    inbox = manager_at(tmp_path / "inbox")
    report = inbox.import_from(written)

    assert report.warnings == []
    reference = inbox.find("undated anonymous")[0]
    assert reference.title == "An undated anonymous note"
    assert reference.fields["page"] == "7"
    assert "author" not in reference.fields
    assert "issued" not in reference.fields


def test_editors_publisher_and_place_round_trip(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {
            "title": "Wave Energy Conversion",
            "editor": [
                {"family": "Bhattacharyya", "given": "R."},
                {"family": "McCormick", "given": "M. E."},
            ],
            "publisher": "Elsevier Science",
            "publisher-place": "Amsterdam",
            "ISBN": "9780080442129",
            "issued": {"date-parts": [[2013]]},
        },
        type="book",
        key="wave2013",
    )
    written = library.export_to(tmp_path / "out.xml", fmt="endnote")

    inbox = manager_at(tmp_path / "inbox")
    report = inbox.import_from(written)

    assert report.warnings == []
    reference = inbox.find("Wave Energy Conversion")[0]
    assert reference.type == "book"
    assert reference.fields["editor"] == [
        {"family": "Bhattacharyya", "given": "R."},
        {"family": "McCormick", "given": "M. E."},
    ]
    assert reference.fields["publisher"] == "Elsevier Science"
    assert reference.fields["publisher-place"] == "Amsterdam"
    assert reference.fields["ISBN"] == "9780080442129"


def test_record_types_that_endnote_names_round_trip(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    pairs = [
        ("article-journal", "Journal Article"),
        ("book", "Book"),
        ("chapter", "Book Section"),
        ("paper-conference", "Conference Paper"),
        ("thesis", "Thesis"),
        ("report", "Report"),
        ("webpage", "Web Page"),
        ("dataset", "Dataset"),
        ("graphic", "Artwork"),
    ]
    for index, (csl_type, _) in enumerate(pairs):
        library.add({"title": f"Title {index}"}, type=csl_type, key=f"key{index}")
    written = library.export_to(tmp_path / "out.xml", fmt="endnote")

    root = ET.parse(written).getroot()
    assert [element.get("name") for element in root.findall("./records/record/ref-type")] == [
        name for _, name in pairs
    ]
    inbox = manager_at(tmp_path / "inbox")
    report = inbox.import_from(written)
    assert report.warnings == []
    assert [reference.type for reference in inbox.find("Title")] == [
        csl_type for csl_type, _ in pairs
    ]


def test_a_type_without_an_endnote_name_falls_back_without_a_warning(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "A program"}, type="software", key="program")
    written = library.export_to(tmp_path / "out.xml", fmt="endnote")

    inbox = manager_at(tmp_path / "inbox")
    report = inbox.import_from(written)

    assert report.warnings == []
    assert [reference.type for reference in inbox.find("A program")] == ["article"]


def test_special_characters_are_escaped_and_read_back_unchanged(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    title = 'Atoms & Molecules <small> in "quotes"'
    library.add({"title": title}, type="article", key="atoms")
    written = library.export_to(tmp_path / "out.xml", fmt="endnote")

    text = written.read_text(encoding="utf-8")
    assert 'Atoms &amp; Molecules &lt;small&gt; in "quotes"' in text
    inbox = manager_at(tmp_path / "inbox")
    report = inbox.import_from(written)
    assert report.warnings == []
    assert inbox.find("Atoms")[0].title == title


def test_keywords_are_written_one_element_per_keyword(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {"title": "Keywords", "keyword": "Composite, Inclusions"},
        type="article",
        key="keywords",
    )
    written = library.export_to(tmp_path / "out.xml", fmt="endnote")

    root = ET.parse(written).getroot()
    assert [element.text for element in root.findall("./records/record/keywords/keyword")] == [
        "Composite",
        "Inclusions",
    ]


def test_a_reference_without_a_title_writes_no_title_element(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "A titled record"}, type="article", key="titled")
    library.add({"container-title": "An untitled record"}, type="article", key="untitled")
    written = library.export_to(tmp_path / "out.xml", fmt="endnote")

    root = ET.parse(written).getroot()

    assert [element.text for element in root.findall("./records/record/titles/title")] == [
        "A titled record"
    ]


def test_a_list_of_keywords_is_written_one_element_per_keyword(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {"title": "Keywords", "keyword": ["Composite", "Inclusions"]},
        type="article",
        key="keywords",
    )
    written = library.export_to(tmp_path / "out.xml", fmt="endnote")

    root = ET.parse(written).getroot()

    assert [element.text for element in root.findall("./records/record/keywords/keyword")] == [
        "Composite",
        "Inclusions",
    ]


def test_a_list_in_a_scalar_field_is_omitted_instead_of_written_as_a_repr(
    tmp_path: Path,
) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "Pages", "page": ["1", "2"]}, type="article", key="pages")
    written = library.export_to(tmp_path / "out.xml", fmt="endnote")

    root = ET.parse(written).getroot()

    assert [element.text for element in root.findall("./records/record/pages")] == []


def test_the_exporter_is_reachable_by_its_format_name(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "Reachable"}, type="article", key="reachable")

    written = manager.export_to(tmp_path / "out.xml", fmt="endnote")

    root = ET.parse(written).getroot()
    assert written == tmp_path / "out.xml"
    assert [element.text for element in root.findall("./records/record/titles/title")] == [
        "Reachable"
    ]
    assert written.read_text(encoding="utf-8").startswith("<?xml")
