"""ISI import at the façade: what it reports, what it skips and the encodings it reads."""

from __future__ import annotations

from pathlib import Path

from pyrefman_tagged import IsiImporter, entries_from_text
from tagged_support import manager_at, write

UNKNOWN_TAG = """\
PT J
TI The first record
XY one value
ER

PT J
TI The second record
XY another value
ER
"""

NO_TITLE = """\
PT J
AU Anonymous, A
UT INSPEC:111
ER

PT J
TI The record that survives
ER
"""

ENCODED = """\
PT J
AU Müller, Jörg
TI Über die Größe der Dinge
SO Zeitschrift für Physik
PY 2006
ER
"""


def test_an_unknown_tag_is_named_once_per_file_not_once_per_record(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.isi", UNKNOWN_TAG))

    assert len(report.added) == 2, report.warnings
    assert report.warnings == ["export.isi: unmapped ISI tag(s) not imported: XY"]


def test_a_record_without_a_title_is_reported_and_not_imported(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.isi", NO_TITLE))

    assert [reference.title for reference in manager.find("")] == ["The record that survives"]
    assert len(report.added) == 1
    assert any("record 1" in line and "no title" in line for line in report.warnings), (
        report.warnings
    )


def test_a_document_with_no_records_is_reported_not_read_as_an_empty_library(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(
        write(tmp_path / "export.isi", "FN ISI Export Format\nVR 1.0\nEF\n")
    )

    assert report.added == []
    assert any("no ISI records found" in line for line in report.warnings), report.warnings


def test_an_empty_file_is_reported_rather_than_raised(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.isi", ""))

    assert report.added == []
    assert any("empty file" in line for line in report.warnings), report.warnings


def test_entries_from_text_parses_the_same_records_as_load(tmp_path: Path) -> None:
    path = write(tmp_path / "export.isi", UNKNOWN_TAG)

    entries, warnings = entries_from_text(UNKNOWN_TAG)
    loaded, load_warnings = IsiImporter().load(path)

    assert entries == loaded, "the text function is the same parse as load()"
    assert warnings == ["unmapped ISI tag(s) not imported: XY"]
    assert load_warnings == [f"{path.name}: {warnings[0]}"], (
        "load() adds the file name; the text function does not"
    )


def test_a_utf16_export_imports(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    path = tmp_path / "export.isi"
    path.write_bytes(ENCODED.encode("utf-16"))

    manager.import_from(path)

    reference = manager.find("Größe")[0]
    assert reference.fields["title"] == "Über die Größe der Dinge"
    assert reference.fields["author"] == [{"family": "Müller", "given": "Jörg"}]


def test_a_windows_1252_export_imports(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    path = tmp_path / "export.isi"
    path.write_bytes(ENCODED.encode("cp1252"))

    manager.import_from(path)

    reference = manager.find("Größe")[0]
    assert reference.fields["title"] == "Über die Größe der Dinge"
    assert reference.fields["container-title"] == "Zeitschrift für Physik"
