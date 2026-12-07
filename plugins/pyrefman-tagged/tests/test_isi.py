"""ISI import: a real Web of Science export puts every record in the library."""

from __future__ import annotations

from pathlib import Path

from tagged_support import manager_at, write

WOS = """\
FN ISI Export Format
VR 1.0
PT J
AU Gamernyk, RV
   Gnatenko, YP
TI Optical and photoelectric spectroscopy of photorefractive Sn2P2S6
   crystals
SO JOURNAL OF PHYSICS-CONDENSED MATTER
DT Article
PY 2006
VL 18
IS 23
BP 5323
EP 5331
UT ISI:000238592600006
ER

PT J
AU Guarino, A
TI Optical waveguides in Sn2P2S6 by low fluence MeV He+ ion implantation
SO OPTICS EXPRESS
DT Article
PY 2006
VL 14
IS 6
BP 2344
EP 2358
UT ISI:000236202800037
ER

EF
"""


def test_a_real_wos_export_imports_every_record(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.txt", WOS))

    assert len(report.added) == 2, report.warnings
    assert [reference.title for reference in manager.find("")] == [
        "Optical and photoelectric spectroscopy of photorefractive Sn2P2S6 crystals",
        "Optical waveguides in Sn2P2S6 by low fluence MeV He+ ion implantation",
    ]


def test_a_wos_record_maps_its_citation_fields(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "export.txt", WOS))

    reference = manager.find("photoelectric spectroscopy")[0]
    assert reference.type == "article-journal"
    assert reference.fields["author"] == [
        {"family": "Gamernyk", "given": "RV"},
        {"family": "Gnatenko", "given": "YP"},
    ], "one author per tag line and continuation"
    assert reference.fields["container-title"] == "JOURNAL OF PHYSICS-CONDENSED MATTER"
    assert reference.fields["issued"] == {"date-parts": [[2006]]}
    assert reference.fields["volume"] == "18"
    assert reference.fields["issue"] == "23"
    assert reference.fields["page"] == "5323-5331", "BP and EP form the range"
    assert ("wos", "isi:000238592600006") in reference.identifiers()
