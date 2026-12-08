"""ISI field details: author names, the finer date, the page range and the type tags."""

from __future__ import annotations

from pathlib import Path

from tagged_support import manager_at, write

TEST1 = """\
FN ISI Export Format
VR 1.0

PT J
TI Optical properties of MgO doped LiNbO/sub 3/ single
   crystals
AU James Brown
   James Marc Brown
   Brown, JM
   Brown, J
SO Optical Materials
PY 2006
PD 04 2006
VL 28
IS 5
BP 467
EP 472
PS 467-72
UT INSPEC:8863438
ER

EF
"""

CONFERENCE = """\
FN ISI Export Format
VR 1.0
PT K
TY CONV
DT -
TI A conference record
SO Proceedings of the conference
PY 2006
VL 28
IS 5
ER

EF
"""

DOI_IN_KEYWORDS = """\
PT J
TI A record whose DOI sits in its identifier field
ID optics; [10.1063/1.2234275]
PY 2006
ER
"""

DOI_TAG = """\
PT J
TI A record with a DOI tag
DI doi:10.1000/example
PY 2006
ER
"""


def test_a_real_record_maps_its_author_list_date_and_page_range(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "export.isi", TEST1))

    reference = manager.find("Optical properties")[0]
    assert reference.fields["title"] == (
        "Optical properties of MgO doped LiNbO/sub 3/ single crystals"
    ), "the indented continuation unfolds into the title"
    assert reference.fields["author"] == [
        {"family": "Brown", "given": "James"},
        {"family": "Brown", "given": "James Marc"},
        {"family": "Brown", "given": "JM"},
        {"family": "Brown", "given": "J"},
    ], "every AU tag and continuation line is one author"
    assert reference.fields["container-title"] == "Optical Materials"
    assert reference.fields["issued"] == {"date-parts": [[2006, 4]]}
    assert reference.refman_extra["date"] == "04 2006"
    assert reference.fields["volume"] == "28"
    assert reference.fields["issue"] == "5"
    assert reference.fields["page"] == "467-72", "PS is already a range and wins over BP/EP"
    assert reference.type == "article-journal"
    assert ("wos", "INSPEC:8863438") in reference.identifiers()


def test_the_document_type_confirms_a_conference_record(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "export.isi", CONFERENCE))

    reference = manager.find("A conference record")[0]
    assert reference.type == "paper-conference", "PT K is not a journal; TY CONV says what it is"


def test_a_doi_in_the_identifier_field_is_read_when_no_doi_tag_exists(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "export.isi", DOI_IN_KEYWORDS))

    reference = manager.find("DOI sits")[0]
    assert reference.fields["DOI"] == "10.1063/1.2234275"


def test_a_doi_tag_fills_the_csl_doi_and_its_prefix_is_stripped(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "export.isi", DOI_TAG))

    reference = manager.find("with a DOI tag")[0]
    assert reference.fields["DOI"] == "10.1000/example"
