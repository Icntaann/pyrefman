"""Detection: the document's declaration chooses the importer, not the install order."""

from __future__ import annotations

from pathlib import Path

import pytest
from pyrefman_zotero_rdf import ZoteroRdfImporter
from zotero_rdf_support import write

from pyrefman import ReferenceManager
from pyrefman.core.importing import ImportedEntry
from pyrefman.plugins import Registry

ZOTERO = """\
<?xml version="1.0" encoding="UTF-8"?>
<rdf:RDF
 xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
 xmlns:z="http://www.zotero.org/namespaces/export#"
 xmlns:dc="http://purl.org/dc/elements/1.1/"
 xmlns:bib="http://purl.org/net/biblio#">
  <bib:Article rdf:about="#item_1">
    <z:itemType>journalArticle</z:itemType>
    <dc:title>Claimed by its declaration</dc:title>
  </bib:Article>
</rdf:RDF>
"""

BIBFRAME = """\
<?xml version="1.0" encoding="UTF-8"?>
<rdf:RDF
 xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
 xmlns:bf="http://bibframe.org/vocab/"
 xmlns:dc="http://purl.org/dc/elements/1.1/">
  <rdf:Description rdf:about="#book_1">
    <dc:title>A BIBFRAME book</dc:title>
  </rdf:Description>
</rdf:RDF>
"""


class _BibframeImporter:
    """A stand-in for the BIBFRAME reader that claims the same suffixes."""

    name = "bibframe"
    extensions: tuple[str, ...] = (".rdf", ".xml")
    priority = 0

    def sniff(self, head: str) -> bool:
        """Recognise a BIBFRAME document by its own namespace."""
        return "http://bibframe.org" in head

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Return one entry, so the test can tell which importer was chosen."""
        return [ImportedEntry(key="", type="book", fields={"title": "A BIBFRAME book"})], []


def _manager(tmp_path: Path, *importers: object) -> ReferenceManager:
    """A manager whose registry holds exactly the importers given, in that order."""
    registry = Registry()
    for importer in importers:
        registry.register("importers", importer)
    return ReferenceManager(tmp_path / "library", registry=registry)


@pytest.mark.parametrize("zotero_first", [True, False])
def test_the_zotero_namespace_wins_whatever_the_registration_order(
    tmp_path: Path, zotero_first: bool
) -> None:
    zotero = ZoteroRdfImporter()
    other = _BibframeImporter()
    manager = _manager(tmp_path, *((zotero, other) if zotero_first else (other, zotero)))

    manager.import_from(write(tmp_path / "zotero.rdf", ZOTERO))

    record = manager.find("declaration")[0]
    assert record.fields["title"] == "Claimed by its declaration"
    assert record.type == "article-journal"
    assert record.provenance["title"]["source"] == "zotero-rdf"


def test_a_bibframe_document_is_left_to_the_bibframe_reader(tmp_path: Path) -> None:
    manager = _manager(tmp_path, ZoteroRdfImporter(), _BibframeImporter())

    manager.import_from(write(tmp_path / "book.rdf", BIBFRAME))

    record = manager.find("BIBFRAME book")[0]
    assert record.fields["title"] == "A BIBFRAME book"
    assert record.provenance["title"]["source"] == "bibframe"


def test_an_xml_export_is_chosen_among_the_installed_xml_importers(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "zotero.xml", ZOTERO))

    assert len(report.added) == 1, report.warnings
    record = manager.find("declaration")[0]
    assert record.fields["title"] == "Claimed by its declaration"
    assert record.provenance["title"]["source"] == "zotero-rdf"


def test_the_zotero_namespace_is_recognised_under_any_prefix(tmp_path: Path) -> None:
    manager = _manager(tmp_path, ZoteroRdfImporter(), _BibframeImporter())
    body = ZOTERO.replace('xmlns:z="', 'xmlns:zo="').replace("<z:", "<zo:").replace("</z:", "</zo:")

    manager.import_from(write(tmp_path / "prefixed.rdf", body))

    record = manager.find("declaration")[0]
    assert record.fields["title"] == "Claimed by its declaration"
    assert record.provenance["title"]["source"] == "zotero-rdf"
