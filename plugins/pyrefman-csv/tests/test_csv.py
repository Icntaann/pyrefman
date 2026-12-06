"""CSV export: a fixed header, RFC 4180 quoting, and a table a spreadsheet can open."""

from __future__ import annotations

import csv
from pathlib import Path

from pyrefman_csv import CsvExporter

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

COLUMNS = [
    "citation-key",
    "type",
    "title",
    "author",
    "year",
    "container-title",
    "publisher",
    "volume",
    "issue",
    "page",
    "DOI",
    "URL",
    "id",
]


def manager_at(root: Path) -> ReferenceManager:
    registry = Registry()
    registry.register("exporters", CsvExporter())
    return ReferenceManager(root, registry=registry)


def read_rows(path: Path) -> list[list[str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle))


def test_the_header_is_written_once_with_the_agreed_columns(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "On Widgets"}, type="article", key="smith2020")

    written = manager.export_to(tmp_path / "out.csv", fmt="csv")

    rows = read_rows(written)
    assert rows[0] == COLUMNS
    assert sum(1 for row in rows if row == COLUMNS) == 1, "the header appears only at the top"


def test_a_record_becomes_a_row_of_its_fields(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    reference = manager.add(
        {
            "title": "On Widgets",
            "container-title": "Journal of Widgets",
            "publisher": "Widget Press",
            "volume": "12",
            "issue": "3",
            "page": "1-10",
            "DOI": "10.1234/widgets",
            "URL": "https://example.com/widgets",
            "issued": {"date-parts": [[2020]]},
        },
        type="article-journal",
        key="smith2020",
    )

    written = manager.export_to(tmp_path / "out.csv", fmt="csv")

    assert read_rows(written)[1] == [
        "smith2020",
        "article-journal",
        "On Widgets",
        "",
        "2020",
        "Journal of Widgets",
        "Widget Press",
        "12",
        "3",
        "1-10",
        "10.1234/widgets",
        "https://example.com/widgets",
        reference.id,
    ]


def test_authors_share_one_cell_joined_with_semicolons(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {
            "title": "On Widgets",
            "author": [
                {"family": "Smith", "given": "Jane"},
                {"family": "Doe", "given": "John"},
                {"literal": "The Widget Consortium"},
            ],
        },
        key="smith2020",
    )

    written = manager.export_to(tmp_path / "out.csv", fmt="csv")

    assert read_rows(written)[1][3] == "Smith, Jane; Doe, John; The Widget Consortium"


def test_a_comma_in_a_title_cannot_break_the_table(tmp_path: Path) -> None:
    title = "Widgets, gadgets, and more"
    manager = manager_at(tmp_path / "library")
    manager.add({"title": title}, key="smith2020")

    written = manager.export_to(tmp_path / "out.csv", fmt="csv")

    row = read_rows(written)[1]
    assert row[2] == title, "the comma stayed inside its cell"
    assert len(row) == len(COLUMNS), "no column was split in two"


def test_a_quote_and_a_newline_inside_a_cell_survive(tmp_path: Path) -> None:
    title = 'He said "widgets"\nand then left'
    manager = manager_at(tmp_path / "library")
    manager.add({"title": title}, key="smith2020")

    written = manager.export_to(tmp_path / "out.csv", fmt="csv")

    row = read_rows(written)[1]
    assert row[2] == title
    assert len(row) == len(COLUMNS)


def test_a_non_ascii_title_is_written_as_utf8(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "Über Widgets"}, key="muller2020")

    written = manager.export_to(tmp_path / "out.csv", fmt="csv")

    assert "Über Widgets" in written.read_text(encoding="utf-8")
    assert read_rows(written)[1][2] == "Über Widgets"


def test_the_format_name_needs_no_suffix_on_the_path(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "On Widgets"}, key="smith2020")

    written = manager.export_to(tmp_path / "table", fmt="csv")

    assert read_rows(written)[1][0] == "smith2020"


def test_missing_fields_are_empty_cells(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "On Widgets"}, type="article", key="smith2020")

    written = manager.export_to(tmp_path / "out.csv", fmt="csv")

    row = read_rows(written)[1]
    assert row[3:12] == [""] * 9, "author, year and the seven bibliographic fields are blank"
