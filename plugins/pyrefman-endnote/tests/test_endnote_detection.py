"""EndNote XML import at the façade: detection among importers that share ``.xml``."""

from __future__ import annotations

from pathlib import Path

from pyrefman_endnote import EndnoteImporter

from pyrefman import ReferenceManager
from pyrefman.core.selection import Signature
from pyrefman.plugins import Registry

BODY = """\
<?xml version="1.0" encoding="UTF-8"?>
<xml>
    <records>
        <record>
            <ref-type name="Journal Article">17</ref-type>
            <titles><title>A record claimed by its root</title></titles>
        </record>
    </records>
</xml>
"""


class OtherXmlImporter:
    """A second ``.xml`` importer that claims a different root."""

    name = "other-xml"
    extensions = (".xml",)
    signatures = (Signature(kind="xml-root", value="records"),)

    def load(self, path: Path) -> tuple[list[object], list[str]]:
        """Fail loudly: this importer must not be chosen for an EndNote file."""
        raise AssertionError(f"{path.name} should have been read by the EndNote importer")


def test_an_endnote_file_is_claimed_by_its_xml_root(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("importers", OtherXmlImporter())
    registry.register("importers", EndnoteImporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    path = tmp_path / "in.xml"
    path.write_text(BODY, encoding="utf-8")

    report = manager.import_from(path)

    assert len(report.added) == 1, report.warnings
    assert [reference.fields["title"] for reference in manager.find("claimed by its root")] == [
        "A record claimed by its root"
    ]


class OtherTaggedImporter:
    """A second ``.enw`` importer that claims another tagged dialect."""

    name = "other-tagged"
    extensions = (".enw",)
    signatures = (Signature(kind="prefix", value="TY  - "),)

    def load(self, path: Path) -> tuple[list[object], list[str]]:
        """Fail loudly: this importer must not be chosen for an EndNote file."""
        raise AssertionError(f"{path.name} should have been read by the EndNote importer")


def test_a_tagged_file_is_claimed_by_its_record_type_line(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("importers", OtherTaggedImporter())
    registry.register("importers", EndnoteImporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    path = tmp_path / "in.enw"
    path.write_text("%0 Book\n%T A record claimed by %0\n", encoding="utf-8")

    report = manager.import_from(path)

    assert len(report.added) == 1, report.warnings
    assert [reference.fields["title"] for reference in manager.find("claimed by %0")] == [
        "A record claimed by %0"
    ]


def test_a_tagged_file_with_a_bare_record_type_line_is_claimed(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("importers", OtherTaggedImporter())
    registry.register("importers", EndnoteImporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    path = tmp_path / "in.enw"
    path.write_text("%0\n%T A record claimed by a bare %0\n", encoding="utf-8")

    report = manager.import_from(path)

    assert len(report.added) == 1, report.warnings
    assert [reference.fields["title"] for reference in manager.find("bare %0")] == [
        "A record claimed by a bare %0"
    ]
