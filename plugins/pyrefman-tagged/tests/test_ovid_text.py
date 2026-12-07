"""Ovid text handling: encodings and the report lines a real export can produce."""

from __future__ import annotations

from pathlib import Path

from pyrefman_tagged import OvidImporter
from tagged_support import manager_with, write

ONE_RECORD = """\
<1>
Title
  A title with an umlaut: Über
Source
  Journal. 1(2):3-4, 2015.
"""


def test_a_utf16_file_imports(tmp_path: Path) -> None:
    manager = manager_with(tmp_path / "library", OvidImporter())

    manager.import_from(write(tmp_path / "in.txt", ONE_RECORD, "utf-16"))

    assert [reference.title for reference in manager.find("")] == ["A title with an umlaut: Über"]


def test_a_windows1252_file_imports(tmp_path: Path) -> None:
    manager = manager_with(tmp_path / "library", OvidImporter())

    manager.import_from(write(tmp_path / "in.txt", ONE_RECORD, "cp1252"))

    assert [reference.title for reference in manager.find("")] == ["A title with an umlaut: Über"]


def test_a_record_without_a_title_is_a_report_line(tmp_path: Path) -> None:
    manager = manager_with(tmp_path / "library", OvidImporter())
    body = "<1>\nAuthor\n  Doe, Jane\n\n<2>\nTitle\n  Kept\n"

    report = manager.import_from(write(tmp_path / "in.txt", body))

    assert [reference.title for reference in manager.find("")] == ["Kept"]
    assert any("no title; skipped" in line for line in report.warnings), report.warnings


def test_an_unknown_field_is_named_once_per_file(tmp_path: Path) -> None:
    manager = manager_with(tmp_path / "library", OvidImporter())
    body = "<1>\nTitle\n  One\nMystery\n  x\n\n<2>\nTitle\n  Two\nMystery\n  y\n"

    report = manager.import_from(write(tmp_path / "in.txt", body))

    assert sum("unmapped OVID" in line for line in report.warnings) == 1, report.warnings
    assert any("Mystery" in line for line in report.warnings), report.warnings


def test_a_file_without_records_is_a_report_line(tmp_path: Path) -> None:
    manager = manager_with(tmp_path / "library", OvidImporter())

    report = manager.import_from(write(tmp_path / "in.txt", "just prose\n"))

    assert report.added == []
    assert any("no OVID records found" in line for line in report.warnings), report.warnings
