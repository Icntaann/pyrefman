"""The CSV column list, exercised row by row.

The header is the contract: a report built on these cells must keep working, so each
column gets a case that fills exactly that column and reads it back from the written file.
"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest
from pyrefman_csv import COLUMNS, CsvExporter

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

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


def manager_at(root: Path) -> ReferenceManager:
    registry = Registry()
    registry.register("exporters", CsvExporter())
    return ReferenceManager(root, registry=registry)


def row_for(tmp_path: Path, fields: dict[str, object]) -> tuple[list[str], list[str]]:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "A Work", **fields}, type="article-journal", key="work")
    written = manager.export_to(tmp_path / "out.csv", fmt="csv")
    with written.open(encoding="utf-8", newline="") as handle:
        header, row = list(csv.reader(handle))[:2]
    return header, row


def test_the_header_is_exactly_the_column_table(tmp_path: Path) -> None:
    header, _ = row_for(tmp_path, {})
    assert header == list(COLUMNS)


@pytest.mark.parametrize("column", COLUMNS)
def test_every_column_appears_once(tmp_path: Path, column: str) -> None:
    header, _ = row_for(tmp_path, {})
    assert header.count(column) == 1


@pytest.mark.parametrize("column", [name for name in COLUMNS if name in FILLS])
def test_every_column_carries_the_field_behind_it(tmp_path: Path, column: str) -> None:
    fields, expected = FILLS[column]
    header, row = row_for(tmp_path, fields)
    assert dict(zip(header, row, strict=True))[column] == expected


def test_the_id_column_carries_the_record_id(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    reference = manager.add({"title": "A Work"}, type="article-journal", key="work")
    written = manager.export_to(tmp_path / "out.csv", fmt="csv")
    with written.open(encoding="utf-8", newline="") as handle:
        header, row = list(csv.reader(handle))[:2]
    assert dict(zip(header, row, strict=True))["id"] == reference.id
