"""An import report must count each entry exactly once.

Three entries where the second folds into the first once reported two records as merged:
``_accept`` left ``last_merge`` from the previous entry in place, and the import loop read
it as this entry's outcome.
"""

from __future__ import annotations

from pathlib import Path

from pyrefman import ReferenceManager
from pyrefman.core.importing import ImportedEntry, ImportReport
from pyrefman.plugins import Registry

ENTRIES = [
    ImportedEntry(key="first", type="article", fields={"title": "One", "DOI": "10.1/a"}),
    ImportedEntry(key="again", type="article", fields={"title": "One again", "DOI": "10.1/a"}),
    ImportedEntry(key="second", type="article", fields={"title": "Two", "DOI": "10.1/c"}),
]


class ThreeEntries:
    """An importer that brings one duplicate, for the counting rule."""

    name = "three"
    extensions: tuple[str, ...] = (".txt",)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        return ENTRIES, []


def manager_for(tmp_path: Path) -> ReferenceManager:
    registry = Registry()
    registry.register("importers", ThreeEntries())
    return ReferenceManager(tmp_path / "library", registry=registry)


def test_a_new_entry_after_a_fold_is_not_reported_as_merged(tmp_path: Path) -> None:
    source = tmp_path / "in.txt"
    source.write_text("", encoding="utf-8")
    manager = manager_for(tmp_path)

    report = manager.import_from(source)

    assert len(report.added) == 2, report.warnings
    assert len(report.merged) == 1
    assert len(manager.find("")) == 2


def test_a_lone_entry_is_added(tmp_path: Path) -> None:
    source = tmp_path / "in.txt"
    source.write_text("", encoding="utf-8")
    manager = manager_for(tmp_path)

    report = manager.import_from(source)

    assert report.total == 3, "every entry is accounted for, exactly once"


def test_an_import_report_is_keyword_only() -> None:
    """A new field must not shift an argument a positional caller already passed."""
    assert ImportReport.__dataclass_params__.kw_only
