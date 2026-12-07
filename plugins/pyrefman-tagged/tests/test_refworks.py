"""RefWorks Tagged import: one record maps every citation field, and records split.

No standalone RefWorks fixture ships in this workspace. The records below are synthesised
from the Zotero translator ``sources/zotero-translators/RefWorks Tagged.js``: ``fieldMap``
at line 141 and ``exportTypeMap``/``importTypeMap`` at line 54. They follow the translator's
own inline export sample (``RT Journal Article``, ``JF``, ``FD``, one ``K1`` per keyword)
rather than a hand-invented tag spelling.
"""

from __future__ import annotations

from pathlib import Path

from pyrefman_tagged import RefworksImporter
from tagged_support import manager_with, write

from pyrefman import ReferenceManager

ARTICLE = """\
RT Journal Article
SR Electronic(1)
A1 Brennan,Timothy
A1 Gilbert,Paul
T1 The Empire's New Clothes
T2 Critical Inquiry
JF Critical Inquiry
JO Crit. Inq.
YR 2003
FD 01/01
VO 29
IS 2
SP 337
OP 367
DO 10.1086/374030
UL https://example.org/empire
AB A study of citation practice.
K1 bibliometrics
K1 citation
SN 0093-1896
LA English

RT Book, Whole
A1 Smith,Jane
T1 A Book of Records
T2 A Series
YR 2020
PB Example Press
PP Berlin
SP 10
OP 20
"""

EDITED = """\
RT Journal Article
A1 Author, Alice
A2 Editor, Eve
T1 An edited article
YR 2021
"""


def manager_at(root: Path) -> ReferenceManager:
    """A manager with the RefWorks importer registered."""
    return manager_with(root, RefworksImporter())


def test_a_journal_record_maps_its_citation_fields(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "export.txt", ARTICLE))

    reference = manager.find("Empire's New Clothes")[0]
    assert reference.type == "article-journal"
    assert reference.fields["author"] == [
        {"family": "Brennan", "given": "Timothy"},
        {"family": "Gilbert", "given": "Paul"},
    ], "each A1 line is one primary author"
    assert reference.fields["title"] == "The Empire's New Clothes"
    assert reference.fields["container-title"] == "Critical Inquiry"
    assert reference.fields["container-title-short"] == "Crit. Inq."
    assert reference.fields["issued"] == {"date-parts": [[2003, 1]]}
    assert reference.refman_extra["date"] == "01/01"
    assert reference.fields["volume"] == "29"
    assert reference.fields["issue"] == "2"
    assert reference.fields["page"] == "337-367", "SP and OP form the range"
    assert reference.fields["DOI"] == "10.1086/374030"
    assert reference.fields["URL"] == "https://example.org/empire"
    assert reference.fields["abstract"] == "A study of citation practice."
    assert reference.fields["keyword"] == "bibliometrics, citation"
    assert reference.fields["ISSN"] == "0093-1896"
    assert reference.fields["language"] == "English"


def test_a_blank_line_separates_two_records(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.txt", ARTICLE))

    assert len(report.added) == 2, report.warnings
    assert [reference.title for reference in manager.find("")] == [
        "The Empire's New Clothes",
        "A Book of Records",
    ]
    book = manager.find("A Book of Records")[0]
    assert book.type == "book"
    assert book.fields["publisher"] == "Example Press"
    assert book.fields["publisher-place"] == "Berlin"


def test_the_secondary_author_tag_maps_to_the_editor(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "export.txt", EDITED))

    reference = manager.find("An edited article")[0]
    assert reference.fields["author"] == [{"family": "Author", "given": "Alice"}]
    assert reference.fields["editor"] == [{"family": "Editor", "given": "Eve"}]
