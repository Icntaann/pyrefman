"""RefWorks import at the façade: what it reports, what it skips and its text function.

The records are synthesised from the Zotero translator's ``fieldMap`` (line 141); no
standalone RefWorks fixture ships in this workspace.
"""

from __future__ import annotations

from pathlib import Path

from pyrefman_tagged import RefworksImporter
from pyrefman_tagged.refworks import entries_from_text
from tagged_support import manager_with, write

from pyrefman import ReferenceManager

UNKNOWN_TAG = """\
RT Journal Article
T1 The first record
XY one value

RT Journal Article
T1 The second record
XY another value
"""

NO_TITLE = """\
RT Journal Article
A1 Anonymous,A
ID 111

RT Journal Article
T1 The record that survives
"""


def manager_at(root: Path) -> ReferenceManager:
    """A manager with the RefWorks importer registered."""
    return manager_with(root, RefworksImporter())


def test_an_unknown_tag_is_named_once_per_file_not_once_per_record(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.txt", UNKNOWN_TAG))

    assert len(report.added) == 2, report.warnings
    assert report.warnings == ["export.txt: unmapped REFWORKS tag(s) not imported: XY"]


def test_a_record_without_a_title_is_reported_and_not_imported(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.txt", NO_TITLE))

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
        write(tmp_path / "export.txt", "Refworks Export Tagged Format\n\nRT=Reference Type\n")
    )

    assert report.added == []
    assert any("no REFWORKS records found" in line for line in report.warnings), report.warnings


def test_an_empty_file_is_reported_rather_than_raised(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.txt", ""))

    assert report.added == []
    assert any("empty file" in line for line in report.warnings), report.warnings


def test_entries_from_text_parses_the_same_records_as_load(tmp_path: Path) -> None:
    path = write(tmp_path / "export.txt", UNKNOWN_TAG)

    entries, warnings = entries_from_text(UNKNOWN_TAG)
    loaded, load_warnings = RefworksImporter().load(path)

    assert entries == loaded, "the text function is the same parse as load()"
    assert warnings == ["unmapped REFWORKS tag(s) not imported: XY"]
    assert load_warnings == [f"{path.name}: {warnings[0]}"], (
        "load() adds the file name; the text function does not"
    )
