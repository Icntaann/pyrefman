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
