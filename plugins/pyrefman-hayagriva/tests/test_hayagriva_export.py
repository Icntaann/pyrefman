"""Hayagriva export: keyed entries the importer reads back into the same records."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import yaml
from hayagriva_support import manager_at
from pyrefman_hayagriva import HayagrivaExporter

from pyrefman import ReferenceManager


def exported(tmp_path: Path, manager: ReferenceManager) -> dict[str, object]:
    path = manager.export_to(tmp_path / "out.yaml", fmt="hayagriva")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_every_record_becomes_a_keyed_entry_in_library_order(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "First Work"}, type="article", key="first")
    manager.add({"title": "Second Work"}, type="book", key="second")

    document = exported(tmp_path, manager)

    assert list(document) == ["first", "second"], "one entry per record, in library order"
    assert document["first"]["type"] == "Article"
    assert document["second"]["type"] == "Book"


def test_a_journal_article_writes_a_parent_block_with_venue_and_publisher(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {
            "title": "On Widgets",
            "container-title": "Journal of Widgets",
            "publisher": "Widget Press",
        },
        type="article-journal",
        key="smith2020",
    )

    entry = exported(tmp_path, manager)["smith2020"]

    assert entry["type"] == "Article"
    assert "container-title" not in entry, "a Hayagriva entry has no container-title field"
    assert entry["parent"] == {
        "type": "Periodical",
        "title": "Journal of Widgets",
        "publisher": "Widget Press",
    }


def test_a_chapter_writes_a_parent_block_for_its_book(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {"title": "The Chapter", "container-title": "The Book", "publisher": "Book Press"},
        type="chapter",
        key="chapter",
    )

    entry = exported(tmp_path, manager)["chapter"]

    assert entry["type"] == "Chapter"
    assert entry["parent"] == {
        "type": "Book",
        "title": "The Book",
        "publisher": "Book Press",
    }


def test_identifiers_pages_and_dates_use_hayagriva_shapes(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {
            "title": "Everything",
            "issued": {"date-parts": [[2020, 5, 1]]},
            "page": "2309-2327",
            "DOI": "10.1234/widgets",
            "ISBN": "978-1-4503-5085-3",
            "ISSN": "2412-3129",
            "URL": "https://example.com/widgets",
            "note": "A note",
            "publisher-place": "New York",
            "edition": "2",
            "volume": "12",
            "issue": "3",
        },
        type="article",
        key="all",
    )

    entry = exported(tmp_path, manager)["all"]

    assert entry["serial-number"] == {
        "doi": "10.1234/widgets",
        "isbn": "978-1-4503-5085-3",
        "issn": "2412-3129",
    }
    assert entry["page-range"] == "2309--2327", "Hayagriva writes a range with a double hyphen"
    assert entry["date"] == date(2020, 5, 1)
    assert entry["url"] == "https://example.com/widgets"
    assert entry["note"] == "A note"
    assert entry["location"] == "New York"
    assert entry["edition"] == "2"
    assert entry["volume"] == "12"
    assert entry["issue"] == "3"


def test_dates_keep_the_precision_the_record_has(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "Year", "issued": {"date-parts": [[2017]]}}, key="year")
    manager.add({"title": "Month", "issued": {"date-parts": [[2020, 5]]}}, key="month")
    manager.add({"title": "Day", "issued": {"date-parts": [[2020, 5, 1]]}}, key="day")

    document = exported(tmp_path, manager)

    assert document["year"]["date"] == 2017
    assert document["month"]["date"] == "2020-05"
    assert document["day"]["date"] == date(2020, 5, 1)


def test_names_are_written_as_the_strings_the_importer_reads(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {
            "title": "Names",
            "author": [
                {"family": "Smith", "given": "Jane"},
                {"literal": "The Widget Consortium"},
            ],
            "editor": [{"family": "Pebworth", "given": "Ted-Larry"}],
        },
        key="names",
    )

    entry = exported(tmp_path, manager)["names"]

    assert entry["author"] == ["Smith, Jane", "The Widget Consortium"]
    assert entry["editor"] == ["Pebworth, Ted-Larry"]


def test_a_page_is_written_with_a_double_hyphen_and_a_single_page_is_kept(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "Range", "page": "2309–2327"}, key="range")
    manager.add({"title": "Single", "page": "e12345"}, key="single")

    document = exported(tmp_path, manager)

    assert document["range"]["page-range"] == "2309--2327", "an en dash is a range too"
    assert document["single"]["page-range"] == "e12345"


def test_csl_types_map_onto_their_hayagriva_counterparts(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    pairs = [
        ("article", "Article"),
        ("article-journal", "Article"),
        ("paper-conference", "Article"),
        ("book", "Book"),
        ("chapter", "Chapter"),
        ("webpage", "Web"),
        ("report", "Report"),
        ("thesis", "Thesis"),
        ("software", "Software"),
        ("dataset", "Misc"),
    ]
    for index, (csl_type, _) in enumerate(pairs):
        manager.add({"title": f"Title {index}"}, type=csl_type, key=f"key{index}")

    document = exported(tmp_path, manager)

    assert [document[f"key{index}"]["type"] for index in range(len(pairs))] == [
        hayagriva_type for _, hayagriva_type in pairs
    ]


def test_a_field_with_no_value_is_omitted(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {"title": "Bare", "volume": "", "DOI": "", "publisher": ""}, type="book", key="bare"
    )

    entry = exported(tmp_path, manager)["bare"]

    assert entry == {"type": "Book", "title": "Bare"}


def test_the_entry_keys_are_written_in_a_stable_order(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {
            "title": "Ordered",
            "author": [{"family": "Smith", "given": "Jane"}],
            "issued": {"date-parts": [[2020]]},
            "page": "1-2",
            "DOI": "10.1234/x",
            "URL": "https://example.com/x",
            "note": "Note",
            "publisher-place": "Place",
            "edition": "1",
            "volume": "1",
            "issue": "1",
        },
        type="article",
        key="ordered",
    )

    entry = exported(tmp_path, manager)["ordered"]

    assert list(entry) == [
        "type",
        "title",
        "author",
        "date",
        "page-range",
        "serial-number",
        "url",
        "note",
        "location",
        "edition",
        "volume",
        "issue",
    ]


def test_a_parent_kind_restores_the_specific_article_type(tmp_path: Path) -> None:
    pairs = [
        ("article-journal", "Periodical"),
        ("article-newspaper", "Newspaper"),
        ("paper-conference", "Proceedings"),
    ]
    library = manager_at(tmp_path / "library")
    for index, (csl_type, _) in enumerate(pairs):
        library.add(
            {"title": f"Title {index}", "container-title": f"Container {index}"},
            type=csl_type,
            key=f"key{index}",
        )

    written = library.export_to(tmp_path / "out.yaml", fmt="hayagriva")
    document = yaml.safe_load(written.read_text(encoding="utf-8"))
    inbox = manager_at(tmp_path / "inbox")
    report = inbox.import_from(written)

    assert [document[f"key{index}"]["parent"]["type"] for index in range(len(pairs))] == [
        parent_type for _, parent_type in pairs
    ]
    assert len(report.added) == 3, report.warnings
    assert [record.type for record in inbox.find("")] == [csl_type for csl_type, _ in pairs]


def test_a_plain_article_without_a_parent_stays_article(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "Loose Article"}, type="article", key="loose")

    written = library.export_to(tmp_path / "out.yaml", fmt="hayagriva")
    inbox = manager_at(tmp_path / "inbox")
    inbox.import_from(written)

    assert inbox.find("Loose Article")[0].type == "article"


def test_export_then_import_returns_the_same_type_title_venue_and_year(
    tmp_path: Path,
) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {
            "title": "A transversely isotropic composite",
            "container-title": "Journal of the Mechanics and Physics of Solids",
            "publisher": "Elsevier",
            "issued": {"date-parts": [[2004]]},
            "page": "2309-2327",
            "DOI": "10.1016/j.jmps.2004.03.010",
            "author": [{"family": "Federico", "given": "S."}],
        },
        type="article",
        key="federico2004",
    )
    library.add(
        {
            "title": "A chapter",
            "container-title": "A Book",
            "publisher": "Book Press",
            "issued": {"date-parts": [[2019]]},
        },
        type="chapter",
        key="chapter",
    )
    library.add({"title": "A book", "issued": {"date-parts": [[1995]]}}, type="book", key="book")

    written = library.export_to(tmp_path / "out.yaml", fmt="hayagriva")
    inbox = manager_at(tmp_path / "inbox")
    report = inbox.import_from(written)

    assert len(report.added) == 3, report.warnings
    records = {record.citation_key: record for record in inbox.find("")}
    assert [records[key].type for key in ("federico2004", "chapter", "book")] == [
        "article",
        "chapter",
        "book",
    ]
    article = records["federico2004"]
    assert article.title == "A transversely isotropic composite"
    assert article.fields["container-title"] == ("Journal of the Mechanics and Physics of Solids")
    assert article.year == "2004"
    assert article.fields["publisher"] == "Elsevier"
    assert article.fields["page"] == "2309-2327"
    assert article.fields["DOI"] == "10.1016/j.jmps.2004.03.010"
    assert article.fields["author"] == [{"family": "Federico", "given": "S."}]
    assert records["chapter"].fields["container-title"] == "A Book"
    assert records["chapter"].year == "2019"


def test_non_ascii_and_yaml_special_characters_survive_a_round_trip(tmp_path: Path) -> None:
    title = 'Über "Widgets": a #study of A & B'
    library = manager_at(tmp_path / "library")
    library.add({"title": title}, type="book", key="odd")

    written = library.export_to(tmp_path / "out.yaml", fmt="hayagriva")

    assert yaml.safe_load(written.read_text(encoding="utf-8"))["odd"]["title"] == title, (
        "the file is valid YAML and keeps the title's characters"
    )
    inbox = manager_at(tmp_path / "inbox")
    inbox.import_from(written)
    assert inbox.find("Über")[0].title == title


def test_a_bare_number_is_written_as_a_bare_serial_number(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "A report", "number": "RFC 2845"}, type="report", key="rfc")

    entry = exported(tmp_path, manager)["rfc"]

    assert entry["serial-number"] == "RFC 2845"


def test_the_exporter_answers_to_hayagriva_and_writes_yaml() -> None:
    exporter = HayagrivaExporter()

    assert exporter.name == "hayagriva"
    assert exporter.extensions == (".yaml",)
