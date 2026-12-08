"""The CSV column list, exercised row by row.

The header is the contract: a report built on these cells must keep working, so each
column gets a case that fills exactly that column and reads it back from the written file.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from csv_support import manager_at, read_rows
from pyrefman_csv import COLUMNS

#: What each column must contain when the record carries the field behind it.
FILLS: dict[str, tuple[dict[str, object], str]] = {
    "citation-key": ({}, "work"),
    "type": ({}, "article-journal"),
    "title": ({}, "A Work"),
    "author": (
        {"author": [{"family": "Smith", "given": "Jane"}, {"literal": "A Consortium"}]},
        "Smith, Jane; A Consortium",
    ),
    "year": ({"issued": {"date-parts": [[2020, 5, 1]]}}, "2020"),
    "container-title": ({"container-title": "The Journal"}, "The Journal"),
    "publisher": ({"publisher": "A Press"}, "A Press"),
    "volume": ({"volume": "12"}, "12"),
    "issue": ({"issue": "3"}, "3"),
    "page": ({"page": "2309-2327"}, "2309-2327"),
    "DOI": ({"DOI": "10.1234/widgets"}, "10.1234/widgets"),
    "URL": ({"URL": "https://example.com/widgets"}, "https://example.com/widgets"),
}


def row_for(tmp_path: Path, fields: dict[str, object]) -> tuple[list[str], list[str]]:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "A Work", **fields}, type="article-journal", key="work")
    written = manager.export_to(tmp_path / "out.csv", fmt="csv")
    header, row = read_rows(written)[:2]
    return header, row


def test_the_header_is_exactly_the_column_table(tmp_path: Path) -> None:
    header, _ = row_for(tmp_path, {})
    assert header == list(COLUMNS)


@pytest.mark.parametrize("column", [name for name in COLUMNS if name in FILLS])
def test_every_column_carries_the_field_behind_it(tmp_path: Path, column: str) -> None:
    fields, expected = FILLS[column]
    header, row = row_for(tmp_path, fields)
    assert dict(zip(header, row, strict=True))[column] == expected


def test_the_id_column_carries_the_record_id(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    reference = manager.add({"title": "A Work"}, type="article-journal", key="work")
    written = manager.export_to(tmp_path / "out.csv", fmt="csv")
    header, row = read_rows(written)[:2]
    assert dict(zip(header, row, strict=True))["id"] == reference.id
