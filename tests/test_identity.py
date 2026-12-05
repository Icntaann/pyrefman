"""Identity survives renames; keys stay unique across current keys and aliases."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from pyrefman import ReferenceManager
from pyrefman.adapters import RECORD_NAME

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


def test_a_custom_key_function_replaces_the_default(tmp_path: Path) -> None:
    manager = ReferenceManager(
        tmp_path,
        key_fn=lambda reference, taken: f"{reference.authors()[0]}-{reference.year}-x",
    )

    reference = manager.add(WIDGETS, type="article-journal")

    assert reference.citation_key == "Smith-2020-x"


def test_renaming_keeps_the_identity_and_keeps_the_old_key_as_alias(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")

    renamed = manager.rename("smith2020", "smith-widgets-2020")

    assert renamed.id == created.id
    assert renamed.citation_key == "smith-widgets-2020"
    assert "smith2020" in renamed.aliases


def test_lookups_resolve_through_aliases(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.rename("smith2020", "smith-widgets-2020")

    assert manager.find("smith2020"), "the old key should still find the reference"
    assert manager.repository.find_by_key("smith2020") is not None


def test_a_rename_is_persisted_with_its_new_path(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    manager.rename("smith2020", "smith-widgets-2020")

    records = sorted(tmp_path.rglob(RECORD_NAME))
    assert len(records) == 1, "the old record must not survive the rename"
    assert records[0].parent.name == "2020-smith-widgets-2020"

    reopened = ReferenceManager(tmp_path)
    reference = reopened.repository.find_by_key("smith-widgets-2020")
    assert reference is not None
    assert reference.aliases == ["smith2020"]


def test_renaming_onto_a_taken_key_is_refused(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.add(WIDGETS | {"title": "Widgets Revisited"}, type="article-journal", key="smith2021")

    with pytest.raises(ValueError, match="smith2021"):
        manager.rename("smith2020", "smith2021")

    assert manager.repository.find_by_key("smith2020") is not None


def test_a_new_key_cannot_reuse_an_existing_alias(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.rename("smith2020", "smith-widgets-2020")

    second = manager.add(WIDGETS | {"title": "Widgets Revisited"}, type="article-journal", key="smith2020")

    assert second.citation_key != "smith2020"


def test_the_alias_is_stored_in_the_record(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.rename("smith2020", "smith-widgets-2020")

    document = yaml.safe_load(next(tmp_path.rglob(RECORD_NAME)).read_text(encoding="utf-8"))

    assert document["citation-key"] == "smith-widgets-2020"
    assert document["custom"]["refman"]["aliases"] == ["smith2020"]
