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
