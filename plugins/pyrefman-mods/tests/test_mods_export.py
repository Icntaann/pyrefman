"""MODS export: one collection document the package's own importer reads back."""

from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree

from mods_support import manager_at
from pyrefman_mods import ModsExporter


def _local(tag: object) -> str:
    """An element name without its namespace, so the assertion does not pin a prefix."""
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _records(path: Path) -> list[ElementTree.Element]:
    """The ``mods`` elements in an exported document."""
    root = ElementTree.parse(path).getroot()
    assert _local(root.tag) == "modsCollection", "the export is one collection document"
    return [child for child in root if _local(child.tag) == "mods"]


def test_the_exporter_answers_to_mods_and_writes_xml() -> None:
    exporter = ModsExporter()

    assert exporter.name == "mods"
    assert exporter.extensions == (".xml",)


def test_every_reference_becomes_one_mods_element_in_a_single_collection(
    tmp_path: Path,
) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "First Work"}, type="book", key="first")
    library.add({"title": "Second Work"}, type="article-journal", key="second")

    written = library.export_to(tmp_path / "out.xml", fmt="mods")

    assert written == tmp_path / "out.xml"
    assert len(_records(written)) == 2, "one mods element per reference"
