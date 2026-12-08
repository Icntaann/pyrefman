"""BIBFRAME detection: the document declaration decides, never installation order.

BIBFRAME shares ``.rdf`` with Zotero and DC exports and ``.xml`` with every XML importer.
The importer therefore claims a document only when its root is ``rdf:RDF`` and the root
element declares the BIBFRAME namespace. These tests register a competing RDF importer on
both sides of it and read the same two files.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from bibframe_support import write
from pyrefman_bibframe import BibframeImporter

from pyrefman import ReferenceManager
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.selection import Signature
from pyrefman.plugins import Registry

BIBFRAME = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"'
    ' xmlns:bf="http://id.loc.gov/ontologies/bibframe/">\n'
    '  <bf:Work rdf:about="https://example.org/w#Work">\n'
    "    <bf:title><bf:Title><bf:mainTitle>Declared BIBFRAME</bf:mainTitle>"
    "</bf:Title></bf:title>\n"
    "  </bf:Work>\n"
    "</rdf:RDF>\n"
)

ZOTERO = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"'
    ' xmlns:z="http://www.zotero.org/namespaces/export#">\n'
    '  <z:Item rdf:about="#item_1"/>\n'
    "</rdf:RDF>\n"
)

MODS = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<mods xmlns="http://www.loc.gov/mods/v3">\n'
    "  <titleInfo><title>A MODS record</title></titleInfo>\n"
    "</mods>\n"
)

_ZOTERO_SIGNATURE = Signature(
    kind="regex",
    value=(
        r"""(?s)\A\s*(?:<\?[^>]*\?>\s*)?<rdf:RDF\b"""
        r"""(?=[^>]*xmlns:z=["']http://www\.zotero\.org/namespaces/export#["'])"""
    ),
)


class _ZoteroImporter:
    """A stand-in for the Zotero RDF importer that shares ``.rdf`` with this package."""

    name = "zotero"
    extensions = (".rdf",)
    signatures = (_ZOTERO_SIGNATURE,)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read the stand-in document."""
        return [ImportedEntry(key="", type="article", fields={"title": "Zotero record"})], []


class _ModsImporter:
    """A stand-in for an XML importer that claims ``.xml`` by its root element."""

    name = "mods"
    extensions = (".xml",)
    signatures = (Signature(kind="xml-root", value="mods"),)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read the stand-in document."""
        return [ImportedEntry(key="", type="article", fields={"title": "MODS record"})], []


def _manager(root: Path, *importers: object) -> ReferenceManager:
    """A manager over ``root`` with exactly these importers, in this order."""
    registry = Registry()
    for importer in importers:
        registry.register("importers", importer)
    return ReferenceManager(root, registry=registry)


@pytest.mark.parametrize("bibframe_first", [False, True], ids=["zotero-first", "bibframe-first"])
def test_the_declaration_selects_bibframe_for_an_rdf_document(
    tmp_path: Path, bibframe_first: bool
) -> None:
    bibframe = BibframeImporter()
    zotero = _ZoteroImporter()
    order = (bibframe, zotero) if bibframe_first else (zotero, bibframe)
    manager = _manager(tmp_path / "library", *order)

    report = manager.import_from(write(tmp_path / "work.rdf", BIBFRAME))

    assert len(report.added) == 1, report.warnings
    assert [record.fields["title"] for record in manager.find("Declared BIBFRAME")] == [
        "Declared BIBFRAME"
    ]


@pytest.mark.parametrize("bibframe_first", [False, True], ids=["zotero-first", "bibframe-first"])
def test_a_zotero_rdf_document_is_not_claimed_by_bibframe(
    tmp_path: Path, bibframe_first: bool
) -> None:
    bibframe = BibframeImporter()
    zotero = _ZoteroImporter()
    order = (bibframe, zotero) if bibframe_first else (zotero, bibframe)
    manager = _manager(tmp_path / "library", *order)

    report = manager.import_from(write(tmp_path / "zotero.rdf", ZOTERO))

    assert [record.fields["title"] for record in manager.find("Zotero record")] == ["Zotero record"]
    assert not any("BIBFRAME" in line for line in report.warnings), report.warnings


def test_a_bibframe_xml_document_is_selected_against_another_xml_root(tmp_path: Path) -> None:
    manager = _manager(tmp_path / "library", _ModsImporter(), BibframeImporter())

    report = manager.import_from(write(tmp_path / "work.xml", BIBFRAME))

    assert len(report.added) == 1, report.warnings
    assert [record.fields["title"] for record in manager.find("Declared BIBFRAME")] == [
        "Declared BIBFRAME"
    ]


def test_a_mods_xml_document_is_left_to_the_mods_importer(tmp_path: Path) -> None:
    manager = _manager(tmp_path / "library", _ModsImporter(), BibframeImporter())

    report = manager.import_from(write(tmp_path / "mods.xml", MODS))

    assert [record.fields["title"] for record in manager.find("MODS record")] == ["MODS record"]
    assert not any("BIBFRAME" in line for line in report.warnings), report.warnings
