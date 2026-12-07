"""Refer import at the façade: what it reports, what it skips and the encodings it reads."""

from __future__ import annotations

from pathlib import Path

from pyrefman_tagged import ReferImporter
from pyrefman_tagged.refer import entries_from_text
from tagged_support import refer_manager_at, write

UNKNOWN_TAG = """\
%0 Journal Article
%T The first record
%Z one value

%0 Book
%T The second record
%Z another value
"""

NO_TITLE = """\
%0 Journal Article
%A Anonymous, A
%P 1-2

%0 Book
%T The record that survives
"""

ENCODED = """\
%0 Journal Article
%A Müller, Jörg
%T Über die Größe der Dinge
%J Zeitschrift für Physik
%D 2006
"""


def test_an_unknown_tag_is_named_once_per_file_not_once_per_record(tmp_path: Path) -> None:
    manager = refer_manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.txt", UNKNOWN_TAG))

    assert len(report.added) == 2, report.warnings
    assert report.warnings == ["export.txt: unmapped REFER tag(s) not imported: Z"]


def test_a_record_without_a_title_is_reported_and_not_imported(tmp_path: Path) -> None:
    manager = refer_manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.txt", NO_TITLE))

    assert [reference.title for reference in manager.find("")] == ["The record that survives"]
    assert len(report.added) == 1
    assert any("record 1" in line and "no title" in line for line in report.warnings), (
        report.warnings
    )


def test_a_document_with_no_records_is_reported_not_read_as_an_empty_library(
    tmp_path: Path,
) -> None:
    manager = refer_manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.txt", "prose without tags\n"))

    assert report.added == []
    assert any("no REFER records found" in line for line in report.warnings), report.warnings


def test_an_empty_file_is_reported_rather_than_raised(tmp_path: Path) -> None:
    manager = refer_manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.txt", ""))

    assert report.added == []
    assert any("empty file" in line for line in report.warnings), report.warnings


def test_entries_from_text_parses_the_same_records_as_load(tmp_path: Path) -> None:
    path = write(tmp_path / "export.txt", UNKNOWN_TAG)

    entries, warnings = entries_from_text(UNKNOWN_TAG)
    loaded, load_warnings = ReferImporter().load(path)

    assert entries == loaded, "the text function is the same parse as load()"
    assert warnings == ["unmapped REFER tag(s) not imported: Z"]
    assert load_warnings == [f"{path.name}: {warnings[0]}"], (
        "load() adds the file name; the text function does not"
    )


def test_a_utf16_export_imports(tmp_path: Path) -> None:
    manager = refer_manager_at(tmp_path / "library")
    path = tmp_path / "export.txt"
    path.write_bytes(ENCODED.encode("utf-16"))

    manager.import_from(path)

    reference = manager.find("Größe")[0]
    assert reference.fields["title"] == "Über die Größe der Dinge"
    assert reference.fields["author"] == [{"family": "Müller", "given": "Jörg"}]


def test_a_windows_1252_export_imports(tmp_path: Path) -> None:
    manager = refer_manager_at(tmp_path / "library")
    path = tmp_path / "export.txt"
    path.write_bytes(ENCODED.encode("cp1252"))

    manager.import_from(path)

    reference = manager.find("Größe")[0]
    assert reference.fields["title"] == "Über die Größe der Dinge"
    assert reference.fields["container-title"] == "Zeitschrift für Physik"
