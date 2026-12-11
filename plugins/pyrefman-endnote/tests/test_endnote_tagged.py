"""EndNote tagged text at the façade: what a real ``.enw`` export puts in the library.

The book sample is JabRef's ``Endnote.book.example.enw``; the tag torture and the
one-line pattern files are its siblings. Every expected value is the one the export
carries, so the tests do not restate the importer's own rules.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from endnote_support import manager_at, write

BOOK = """\
%0 Book
%A Preißel, René
%A Stachmann, Bjørn
%C Heidelberg
%D 2016
%I dpunkt.verlag
%K Versionsverwaltung
%L 6H 1249(3)
%P XX, 327 
%T Git : dezentrale Versionsverwaltung im Team : Grundlagen und Workflows
%U http://d-nb.info/107601965X
%7 3., aktualisierte und erweiterte Auflage
%@ 978-3-86490-311-3
%[ 20151028
%= 20151125
%1 UB Vaihingen (geschlossen: 24.12.15 - 3.1.16)"""

TORTURE = """\
%0
%A testA0
%A testA1
%E testE0
%E testE1
%T testT
%0 Journal
%0 Book Section
%0 Book
%0 Edited Book
%0 Conference
%0 Report
%0 Review
%0 Thesis
%0 Test0
%T testT0
%7 test7
%C testC
%D testD
%8 test8
%J testJ
%J testJ1
%B testB2
%0 Journal
%T testTJournal
%B testB0
%0 Book
%T testTBook
%B testB1
%I testI0
%0 Thesis
%T testTLast
%I testI1
%P testP
%V testV
%N testN
%U testU
%R testRw
%R doi:testR
%O Artn \\\\s testO0
%O testO1
%K testK
%X testX
%9 Ph.D.
%9 Masters
%F testF"""


def test_a_real_tagged_export_imports_its_record(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.enw", BOOK))

    assert len(report.added) == 1, report.warnings
    reference = manager.find("dezentrale Versionsverwaltung")[0]
    assert reference.type == "book"
    assert reference.fields["author"] == [
        {"family": "Preißel", "given": "René"},
        {"family": "Stachmann", "given": "Bjørn"},
    ]
    assert reference.fields["title"] == (
        "Git : dezentrale Versionsverwaltung im Team : Grundlagen und Workflows"
    )
    assert reference.fields["publisher"] == "dpunkt.verlag"
    assert reference.fields["publisher-place"] == "Heidelberg"
    assert reference.fields["issued"] == {"date-parts": [[2016]]}
    assert reference.fields["page"] == "XX, 327"
    assert reference.fields["keyword"] == "Versionsverwaltung"
    assert reference.fields["URL"] == "http://d-nb.info/107601965X"


def test_tag_torture_splits_at_every_record_type_and_keeps_the_last_record(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.enw", TORTURE))

    assert len(report.added) == 5, report.warnings
    assert sum("no fields; skipped" in line for line in report.warnings) == 8, report.warnings
    records = manager.find("")
    assert [reference.type for reference in records] == [
        "article",
        "article-journal",
        "book",
        "thesis",
        "article",
    ]
    assert any("Test0" in line for line in report.warnings), report.warnings

    unknown_type = records[0]
    assert unknown_type.fields["container-title"] == "testJ"
    assert unknown_type.fields["publisher-place"] == "testC"
    assert "issued" not in unknown_type.fields
    assert unknown_type.refman_extra["date"] == "testD"

    last = records[3]
    assert last.fields["publisher"] == "testI1"
    assert last.fields["volume"] == "testV"
    assert last.fields["issue"] == "testN"
    assert last.fields["page"] == "testP"
    assert last.fields["DOI"] == "testR"
    assert last.fields["URL"] == "testU"
    assert last.fields["keyword"] == "testK"
    assert last.fields["abstract"] == "testX"


@pytest.mark.parametrize(
    ("record_type", "csl_type"),
    [
        ("Journal Article", "article-journal"),
        ("Book", "book"),
        ("Book Section", "chapter"),
        ("Edited Book", "book"),
        ("Conference", "paper-conference"),
        ("Report", "report"),
        ("Review", "article-journal"),
        ("Thesis", "thesis"),
    ],
)
def test_every_record_type_the_exports_use_maps_to_its_csl_type(
    tmp_path: Path, record_type: str, csl_type: str
) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "in.enw", f"%0 {record_type}\n%T A record of this type\n"))

    assert [reference.type for reference in manager.find("record of this type")] == [csl_type]


@pytest.mark.parametrize("body", ["%A testA", "%E testE"])
def test_a_record_without_a_record_type_is_reported_not_created(tmp_path: Path, body: str) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.enw", body))

    assert report.added == []
    assert report.skipped == [str(tmp_path / "in.enw")]
    assert any("no %0" in line for line in report.warnings), report.warnings


def test_a_continuation_line_stays_with_the_tag_above_it(tmp_path: Path) -> None:
    body = "%0 Book\n%A First, A.\n%K a keyword\n%A Second, B.\n    continued\n%T A title\n"
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "in.enw", body))

    reference = manager.find("A title")[0]
    assert reference.fields["author"] == [
        {"family": "First", "given": "A."},
        {"family": "Second", "given": "B. continued"},
    ]
    assert reference.fields["keyword"] == "a keyword"


def test_a_record_without_a_title_is_reported_not_created(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.enw", "%0 Book\n%A Anonymous, A.\n"))

    assert report.added == []
    assert report.skipped == [str(tmp_path / "in.enw")]
    assert any("no title" in line for line in report.warnings), report.warnings


def test_a_file_that_only_names_a_record_type_yields_no_record(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.enw", "%0"))

    assert report.added == []
    assert report.skipped == [str(tmp_path / "in.enw")]
    assert any("no fields" in line for line in report.warnings), report.warnings


def test_a_utf16_tagged_export_imports(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    path = tmp_path / "in.enw"
    path.write_bytes(BOOK.encode("utf-16"))

    manager.import_from(path)

    assert manager.find("dezentrale Versionsverwaltung")[0].fields["publisher"] == "dpunkt.verlag"


def test_a_windows_1252_tagged_export_imports(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    path = tmp_path / "in.enw"
    path.write_bytes(BOOK.encode("cp1252"))

    manager.import_from(path)

    reference = manager.find("dezentrale Versionsverwaltung")[0]
    assert reference.fields["author"][0] == {"family": "Preißel", "given": "René"}
