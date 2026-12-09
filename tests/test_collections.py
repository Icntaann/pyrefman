"""Collections on the record: a place in this library, not a fact about the work.

The subject is the ``collections`` field of :class:`Reference`, driven through
:class:`ReferenceManager` and read back after a rewrite. Nothing here touches the directory
tree: filing a record must not move a file.
"""

from __future__ import annotations

from pathlib import Path

from pyrefman import ReferenceManager

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


def library(tmp_path: Path) -> ReferenceManager:
    return ReferenceManager(tmp_path / "library")


def test_a_reference_filed_in_two_paths_reads_back_with_both(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        WIDGETS,
        type="article-journal",
        key="smith2020",
        collections=["Konferenzen/2024", "Leseliste"],
    )

    reopened = library(tmp_path).find("widgets")[0]

    assert reopened.collections == ["Konferenzen/2024", "Leseliste"]


def test_merging_two_records_unites_their_collections(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        WIDGETS,
        type="article-journal",
        key="smith2020",
        collections=["Konferenzen/2024", "Leseliste"],
    )
    manager.add(
        {"title": "On Widgets, revisited"},
        type="article-journal",
        key="smith2020b",
        collections=["Leseliste", "Projekte"],
    )

    manager.merge("smith2020", "smith2020b")

    merged = manager.find("widgets")[0]
    assert merged.collections == ["Konferenzen/2024", "Leseliste", "Projekte"]


def test_searching_a_collection_returns_the_named_tree_but_not_a_longer_name(
    tmp_path: Path,
) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Parent"}, key="parent", collections=["Konferenzen"])
    manager.add({"title": "Child"}, key="child", collections=["Konferenzen/2024"])
    manager.add({"title": "Namesake"}, key="namesake", collections=["Konferenzen2"])

    found = manager.find(collection="Konferenzen")

    assert [reference.citation_key for reference in found] == ["parent", "child"]


def test_the_path_of_a_record_filed_beneath_stays_as_it_is(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Child"}, key="child", collections=["Konferenzen/2024"])

    found = manager.find(collection="Konferenzen")

    assert [reference.collections for reference in found] == [["Konferenzen/2024"]]
