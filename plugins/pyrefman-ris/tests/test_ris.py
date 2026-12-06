"""RIS from a library catalogue imports into CSL-shaped records."""

from __future__ import annotations

from pathlib import Path

from pyrefman_ris import RisImporter

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

#: The first record of ``RisImporterTestScopus.ris``, a real Scopus export that ships with
#: JabRef's test resources. Kept as a snippet: a fixture file is not committed to this tree.
SCOPUS = """TY  - JOUR
TI  - A transversely isotropic composite with a statistical distribution of spheroidal inclusions: A geometrical approach to overall properties
T2  - Journal of the Mechanics and Physics of Solids
VL  - 52
IS  - 10
SP  - 2309
EP  - 2327
PY  - 2004
DO  - 10.1016/j.jmps.2004.03.010
AU  - Federico, S.
AU  - Grillo, A.
AU  - Herzog, W.
AD  - Dipto. di Ingegneria Industriale, Universita degli Studi di Catania, Catania, Italy
KW  - Composite
KW  - Inclusions
KW  - Statistical distribution
KW  - Transverse isotropy
N1  - Cited By :44
N1  - Export Date: 1 April 2016
UR  - http://www.scopus.com/inward/record.url?eid=2-s2.0-4544289390&partnerID=40
ER  - 
"""


def manager_at(root: Path) -> ReferenceManager:
    registry = Registry()
    registry.register("importers", RisImporter())
    return ReferenceManager(root, registry=registry)


def write_ris(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "inbox.ris"
    path.write_text(text, encoding="utf-8")
    return path


def test_a_catalogue_export_imports_every_field(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write_ris(tmp_path, SCOPUS))

    assert len(report.added) == 1, report.warnings
    reference = manager.find("transversely")[0]
    assert reference.type == "article-journal"
    assert reference.title.startswith("A transversely isotropic composite")
    assert reference.fields["container-title"] == "Journal of the Mechanics and Physics of Solids"
    assert reference.fields["volume"] == "52"
    assert reference.fields["issue"] == "10"
    assert reference.fields["page"] == "2309-2327"
    assert reference.year == "2004"
    assert reference.fields["DOI"] == "10.1016/j.jmps.2004.03.010"
    assert reference.authors() == ["Federico", "Grillo", "Herzog"]
    assert reference.fields["keyword"] == (
        "Composite, Inclusions, Statistical distribution, Transverse isotropy"
    )
    assert reference.fields["note"] == "Cited By :44\nExport Date: 1 April 2016"
    assert reference.fields["URL"].startswith("http://www.scopus.com/inward/record.url?")


def test_a_hand_written_record_keeps_every_mapped_tag(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    text = (
        "TY  - BOOK\n"
        "TI  - Widgets in Practice\n"
        "AU  - Smith, Jane\n"
        "A2  - Editor, Ed\n"
        "PB  - Widget Press\n"
        "CY  - Berlin\n"
        "PY  - 2020///\n"
        "SP  - 10\n"
        "EP  - 19\n"
        "DO  - 10.1234/book\n"
        "UR  - https://example.com/book\n"
        "AB  - A study of widgets.\n"
        "KW  - Widgets\n"
        "KW  - Practice\n"
        "N1  - Imported by hand\n"
        "ER  - \n"
    )

    manager.import_from(write_ris(tmp_path, text))

    reference = manager.find("Practice")[0]
    assert reference.type == "book"
    assert reference.title == "Widgets in Practice"
    assert reference.fields["author"] == [{"family": "Smith", "given": "Jane"}]
    assert reference.fields["editor"] == [{"family": "Editor", "given": "Ed"}]
    assert reference.fields["publisher"] == "Widget Press"
    assert reference.fields["publisher-place"] == "Berlin"
    assert reference.year == "2020"
    assert reference.fields["page"] == "10-19"
    assert reference.fields["DOI"] == "10.1234/book"
    assert reference.fields["URL"] == "https://example.com/book"
    assert reference.fields["abstract"] == "A study of widgets."
    assert reference.fields["keyword"] == "Widgets, Practice"
    assert reference.fields["note"] == "Imported by hand"


def test_record_types_map_onto_their_csl_counterparts(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    records = [
        ("JOUR", "article-journal"),
        ("BOOK", "book"),
        ("CHAP", "chapter"),
        ("CONF", "paper-conference"),
        ("CPAPER", "paper-conference"),
        ("THES", "thesis"),
        ("RPRT", "report"),
        ("GEN", "article"),
    ]
    text = "".join(
        f"TY  - {ris_type}\nTI  - Title of {ris_type}\nER  - \n" for ris_type, _ in records
    )

    manager.import_from(write_ris(tmp_path, text))

    types = {reference.title: reference.type for reference in manager.find("")}
    assert types == {f"Title of {ris_type}": csl for ris_type, csl in records}


def test_an_unknown_type_becomes_article_and_is_named_in_the_report(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write_ris(tmp_path, "TY  - WIDGET\nTI  - Odd One\nER  - \n"))

    assert manager.find("Odd One")[0].type == "article"
    assert [warning for warning in report.warnings if "WIDGET" in warning] == [
        "inbox.ris: block 1: unknown RIS type 'WIDGET'; imported as article"
    ]


def test_an_unknown_tag_is_reported_without_losing_the_record(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(
        write_ris(tmp_path, "TY  - JOUR\nTI  - Tagged\nXX  - mystery\nER  - \n")
    )

    assert [reference.title for reference in manager.find("Tagged")] == ["Tagged"]
    assert [warning for warning in report.warnings if "XX" in warning] == [
        "inbox.ris: block 1: unknown RIS tag(s): XX"
    ]


def test_a_date_with_only_a_year_keeps_its_year(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write_ris(tmp_path, "TY  - JOUR\nTI  - Year Only\nPY  - 2020///\nER  - \n"))

    assert manager.find("Year Only")[0].fields["issued"] == {"date-parts": [[2020]]}


def test_a_full_date_keeps_its_month_and_day(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write_ris(tmp_path, "TY  - JOUR\nTI  - Dated\nPY  - 2020/05/01/\nER  - \n"))

    assert manager.find("Dated")[0].fields["issued"] == {"date-parts": [[2020, 5, 1]]}


def test_a_block_without_a_type_costs_only_itself(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    text = (
        "JF  - Orphan Journal\nTI  - No type here\nER  - \n\n"
        "TY  - JOUR\nTI  - A real record\nER  - \n"
    )

    report = manager.import_from(write_ris(tmp_path, text))

    assert [reference.title for reference in manager.find("")] == ["A real record"]
    assert any("block 1" in warning and "TY" in warning for warning in report.warnings), (
        report.warnings
    )


def test_a_utf16_file_imports_with_its_text_intact(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    path = tmp_path / "utf16.ris"
    path.write_bytes("TY  - JOUR\nTI  - \u00dcber Widgets\nER  - \n".encode("utf-16"))

    manager.import_from(path)

    assert [reference.title for reference in manager.find("Widgets")] == ["\u00dcber Widgets"]


def test_a_windows_1252_file_imports_with_its_text_intact(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    path = tmp_path / "cp1252.ris"
    path.write_bytes("TY  - JOUR\nTI  - Societ\u00e0 dei Widgets\nER  - \n".encode("cp1252"))

    manager.import_from(path)

    assert [reference.title for reference in manager.find("Widgets")] == [
        "Societ\u00e0 dei Widgets"
    ]


class _OtherRis:
    """A second claimant for the suffix, so detection has to read the file."""

    name = "ris-other"
    extensions = (".ris",)
    signatures: tuple[object, ...] = ()

    def load(self, path: Path) -> tuple[list[object], list[str]]:
        raise AssertionError("the wrong importer read the file")


def test_a_catalogue_file_is_recognised_by_its_ty_lines(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("importers", _OtherRis())
    registry.register("importers", RisImporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    report = manager.import_from(write_ris(tmp_path, SCOPUS))

    assert len(report.added) == 1, report.warnings
