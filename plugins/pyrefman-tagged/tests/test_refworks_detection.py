"""Two text importers in one registry: the signature, not the order, picks the reader.

Both dialects claim ``.txt``. With ISI and RefWorks installed together, an ISI file must
reach ``IsiImporter`` and a RefWorks file ``RefworksImporter`` regardless of which was
registered first. The RefWorks record is synthesised from the translator's ``fieldMap``
(line 141); no standalone fixture ships in this workspace.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from pyrefman_tagged import IsiImporter, RefworksImporter
from tagged_support import manager_with, write

ISI_BODY = """\
FN ISI Export Format
VR 1.0
PT J
TI An ISI record
SO An ISI Journal
PY 2006
ER
EF
"""

REFWORKS_BODY = """\
RT Journal Article
A1 Author, Alice
T1 A RefWorks record
T2 A RefWorks Journal
YR 2020
"""

ENCODED = """\
RT Journal Article
A1 Müller,Jörg
T1 Über die Größe der Dinge
T2 Zeitschrift für Physik
YR 2006
"""


def test_the_signature_is_a_line_started_refworks_type_tag() -> None:
    importer = RefworksImporter()

    assert importer.name == "refworks"
    assert importer.extensions == (".txt",)
    assert importer.priority == 0
    signatures = {signature.kind: signature.value for signature in importer.signatures}
    assert signatures["regex"] == r"(?m)^RT[ \t]"
    assert re.search(signatures["regex"], "RT Journal Article\n") is not None
    assert re.search(signatures["regex"], "RT Book, Whole\n") is not None
    assert re.search(signatures["regex"], "XRT Journal Article\n") is None
    assert re.search(signatures["regex"], "RT=Reference Type\n") is None


@pytest.mark.parametrize("order", [("isi", "refworks"), ("refworks", "isi")])
def test_each_text_file_reaches_its_own_importer(tmp_path: Path, order: tuple[str, str]) -> None:
    importers = {"isi": IsiImporter(), "refworks": RefworksImporter()}
    manager = manager_with(tmp_path / "library", *(importers[name] for name in order))

    isi_report = manager.import_from(write(tmp_path / "wos.txt", ISI_BODY))
    refworks_report = manager.import_from(write(tmp_path / "refworks.txt", REFWORKS_BODY))

    assert len(isi_report.added) == 1, isi_report.warnings
    assert len(refworks_report.added) == 1, refworks_report.warnings
    assert sorted(reference.title for reference in manager.find("")) == [
        "A RefWorks record",
        "An ISI record",
    ]


def test_a_utf16_refworks_export_imports(tmp_path: Path) -> None:
    manager = manager_with(tmp_path / "library", RefworksImporter())
    path = tmp_path / "export.txt"
    path.write_bytes(ENCODED.encode("utf-16"))

    manager.import_from(path)

    reference = manager.find("Größe")[0]
    assert reference.fields["title"] == "Über die Größe der Dinge"
    assert reference.fields["author"] == [{"family": "Müller", "given": "Jörg"}]


def test_a_windows_1252_refworks_export_imports(tmp_path: Path) -> None:
    manager = manager_with(tmp_path / "library", RefworksImporter())
    path = tmp_path / "export.txt"
    path.write_bytes(ENCODED.encode("cp1252"))

    manager.import_from(path)

    reference = manager.find("Größe")[0]
    assert reference.fields["title"] == "Über die Größe der Dinge"
    assert reference.fields["container-title"] == "Zeitschrift für Physik"
