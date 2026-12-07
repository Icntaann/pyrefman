"""ISI detection at the façade: chosen by content among several text importers."""

from __future__ import annotations

import re
from pathlib import Path

from pyrefman_tagged import IsiImporter

from pyrefman import ReferenceManager
from pyrefman.core.selection import Signature
from pyrefman.plugins import Registry

BODY = """\
FN ISI Export Format
VR 1.0
PT J
TI A record claimed by its banner
SO A Journal
PY 2006
ER
EF
"""

BANNERLESS = """\
PT J
TI A record claimed by its record header
SO A Journal
PY 2006
ER
"""


class OtherTextImporter:
    """A second ``.txt`` importer whose prefix is shorter than ISI's banner."""

    name = "other-text"
    extensions = (".txt",)
    signatures = (Signature(kind="prefix", value="FN"),)

    def load(self, path: Path) -> tuple[list[object], list[str]]:
        """Fail loudly: this importer must not be chosen for an ISI file."""
        raise AssertionError(f"{path.name} should have been read by the ISI importer")


class GenericPtImporter:
    """A third ``.txt`` importer that claims every ``PT`` record line."""

    name = "generic-pt"
    extensions = (".txt",)
    signatures = (Signature(kind="regex", value=r"(?m)^PT"),)

    def load(self, path: Path) -> tuple[list[object], list[str]]:
        """Fail loudly: this importer must not be chosen for an ISI file."""
        raise AssertionError(f"{path.name} should have been read by the ISI importer")


class RefWorksShapeImporter:
    """A fourth ``.txt`` importer that claims a different tagged dialect."""

    name = "refworks-shape"
    extensions = (".txt",)
    signatures = (Signature(kind="prefix", value="RT "),)

    def load(self, path: Path) -> tuple[list[object], list[str]]:
        """Fail loudly: this importer must not be chosen for an ISI file."""
        raise AssertionError(f"{path.name} should have been read by the ISI importer")


def test_an_isi_file_is_claimed_by_its_banner_among_several_text_importers(
    tmp_path: Path,
) -> None:
    registry = Registry()
    registry.register("importers", OtherTextImporter())
    registry.register("importers", GenericPtImporter())
    registry.register("importers", RefWorksShapeImporter())
    registry.register("importers", IsiImporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    path = tmp_path / "savedrecs.txt"
    path.write_text(BODY, encoding="utf-8")

    report = manager.import_from(path)

    assert len(report.added) == 1, report.warnings
    assert [reference.title for reference in manager.find("claimed by its banner")] == [
        "A record claimed by its banner"
    ]


def test_a_bannerless_isi_file_is_claimed_by_its_record_header(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("importers", OtherTextImporter())
    registry.register("importers", IsiImporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    path = tmp_path / "savedrecs.txt"
    path.write_text(BANNERLESS, encoding="utf-8")

    report = manager.import_from(path)

    assert len(report.added) == 1, report.warnings
    assert [reference.title for reference in manager.find("record header")] == [
        "A record claimed by its record header"
    ]


def test_the_signatures_claim_isi_and_not_medlines_pt_spelling() -> None:
    importer = IsiImporter()

    assert importer.name == "isi"
    assert importer.extensions == (".txt", ".isi")
    signatures = {signature.kind: signature.value for signature in importer.signatures}
    assert signatures["prefix"] == "FN ISI Export Format"
    assert re.search(signatures["regex"], "PT J\nTI A title\n") is not None
    assert re.search(signatures["regex"], "PT K\n") is not None
    assert re.search(signatures["regex"], "PT  - Journal Article\n") is None, (
        "MEDLINE writes PT  - and must not match"
    )
    assert re.search(signatures["regex"], "XPT J\n") is None, (
        "the signature still anchors at the line start"
    )
