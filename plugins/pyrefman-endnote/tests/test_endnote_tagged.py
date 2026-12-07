"""EndNote tagged text at the façade: what a real ``.enw`` export puts in the library.

The book sample is JabRef's ``Endnote.book.example.enw``; the tag torture and the
one-line pattern files are its siblings. Every expected value is the one the export
carries, so the tests do not restate the importer's own rules.
"""

from __future__ import annotations

from pathlib import Path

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
