"""Ovid import at the façade: real Ovid exports put every record in the library.

The records are lifted from JabRef's ``OvidImporterTest3.txt`` and ``OvidImporterTest5.txt``
fixtures, with the values those files carry. Expected values are the ones JabRef's
``OvidImporterTest.java`` asserts, except where Ovid writes something JabRef drops.
"""

from __future__ import annotations

from pathlib import Path

from pyrefman_tagged import OvidImporter
from tagged_support import manager_with, write

from pyrefman import ReferenceManager

EXPORT = """\
<1337>
Score
  *****
Accession Number
  00042637-900000000-99667.
Author
  Holstiege, Jakob 1;  Mathes, Tim 2;  Pieper, Dawid 2
Institution
  (1)Institute of Research in Rehabilitational Medicine at Ulm University
Title
  Effects of computer-aided clinical decision support systems in improving antibiotic prescribing by primary care providers: a systematic review.[Review]
Source
  Journal of the American Medical Informatics Association.
Abstract
  Lorem ipsum abstract
Author Keywords
  computer-aided clinical decision support;  CDSS;  medical decision-making
ISSN
  1067-5027
DOI Number
  10.1136/amiajnl-2014-002886

<1338>
Score
  *****
Accession Number
  00006236-201504000-00002.
Author
  Bunkers, Sandra Schmidt RN; PhD; FAAN 1
Title
  Listening: Important to the Stuff of a Life.[Miscellaneous]
Source
  Nursing Science Quarterly.   28(2):103-106, April 2015.
Abstract
  Lorem ipsum abstract
DOI Number
  10.1177/0894318415571606
"""


def library(tmp_path: Path) -> ReferenceManager:
    """A manager that imported the two-record export once."""
    manager = manager_with(tmp_path / "library", OvidImporter())
    manager.import_from(write(tmp_path / "export.txt", EXPORT))
    return manager


def test_a_real_export_imports_every_record(tmp_path: Path) -> None:
    manager = manager_with(tmp_path / "library", OvidImporter())

    report = manager.import_from(write(tmp_path / "export.txt", EXPORT))

    assert len(report.added) == 2, report.warnings
    assert [reference.title for reference in manager.find("")] == [
        "Listening: Important to the Stuff of a Life",
        (
            "Effects of computer-aided clinical decision support systems in improving "
            "antibiotic prescribing by primary care providers: a systematic review"
        ),
    ], "the bracketed Ovid type suffix is not part of the title"


def test_a_record_maps_its_citation_fields(tmp_path: Path) -> None:
    reference = library(tmp_path).find("clinical decision support")[0]

    assert reference.type == "article-journal"
    assert reference.fields["author"] == [
        {"family": "Holstiege", "given": "Jakob"},
        {"family": "Mathes", "given": "Tim"},
        {"family": "Pieper", "given": "Dawid"},
    ], "a trailing affiliation marker is not part of the name"
    assert reference.fields["container-title"] == (
        "Journal of the American Medical Informatics Association"
    )
    assert reference.fields["DOI"] == "10.1136/amiajnl-2014-002886"
    assert reference.fields["keyword"] == (
        "computer-aided clinical decision support, CDSS, medical decision-making"
    )
    assert ("ovid", "00042637-900000000-99667") in reference.identifiers()


def test_the_source_line_supplies_volume_issue_pages_and_year(tmp_path: Path) -> None:
    reference = library(tmp_path).find("Stuff of a Life")[0]

    assert reference.fields["container-title"] == "Nursing Science Quarterly"
    assert reference.fields["volume"] == "28"
    assert reference.fields["issue"] == "2"
    assert reference.fields["page"] == "103-106"
    assert reference.fields["issued"] == {"date-parts": [[2015]]}
    assert reference.fields["DOI"] == "10.1177/0894318415571606"


def test_a_chapter_title_carries_the_title_when_title_is_absent(tmp_path: Path) -> None:
    manager = manager_with(tmp_path / "library", OvidImporter())
    body = (
        "<1>\nChapter Title\n  Einleitung\n"
        "Source\n  Editor(2015). A Book. (pp. 1-10) 100 pp. Place: Publisher\n"
    )

    report = manager.import_from(write(tmp_path / "export.txt", body))

    assert len(report.added) == 1, report.warnings
    reference = manager.find("Einleitung")[0]
    assert reference.fields["page"] == "1-10"
    assert reference.fields["issued"] == {"date-parts": [[2015]]}
    assert "container-title" not in reference.fields, "a book source is not a journal"


def test_two_spaces_separate_two_authors(tmp_path: Path) -> None:
    manager = manager_with(tmp_path / "library", OvidImporter())
    body = "<1>\nAuthor\n  Mustermann  Musterfrau\nTitle\n  Musterbuch\n"

    manager.import_from(write(tmp_path / "export.txt", body))

    assert manager.find("Musterbuch")[0].fields["author"] == [
        {"family": "Mustermann"},
        {"family": "Musterfrau"},
    ]
