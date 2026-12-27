"""Identity survives renames; keys stay unique across current keys and aliases."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from support import StubImporter, manager_with

from pyrefman import Reference, ReferenceManager
from pyrefman.adapters import RECORD_NAME, DefaultLayout
from pyrefman.core.importing import ImportedEntry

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


def test_a_custom_key_function_sees_the_keys_already_taken(tmp_path: Path) -> None:
    def numbered(reference: Reference, taken: frozenset[str]) -> str:
        return f"widget{len(taken) + 1}"

    manager = ReferenceManager(tmp_path, key_fn=numbered, unique_keys=False)
    first = manager.add(WIDGETS, type="article-journal")
    second = manager.add(WIDGETS | {"title": "Other"}, type="article-journal")

    assert (first.citation_key, second.citation_key) == ("widget1", "widget2")


def test_renaming_keeps_the_identity_and_keeps_the_old_key_as_alias(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")

    renamed = manager.rename("smith2020", "smith-widgets-2020")

    assert renamed.id == created.id
    assert renamed.citation_key == "smith-widgets-2020"
    assert "smith2020" in renamed.aliases


def test_lookups_resolve_through_aliases(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.rename("smith2020", "smith-widgets-2020")

    assert [reference.id for reference in manager.find("smith2020")] == [created.id]


def test_renaming_back_to_an_alias_promotes_it(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.rename("smith2020", "smith-widgets-2020")

    renamed = manager.rename("smith-widgets-2020", "smith2020")

    assert renamed.citation_key == "smith2020"
    assert renamed.aliases == ["smith-widgets-2020"]


def test_a_rename_does_not_move_the_default_record(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    before = sorted(tmp_path.rglob(RECORD_NAME))

    manager.rename("smith2020", "smith-widgets-2020")

    assert sorted(tmp_path.rglob(RECORD_NAME)) == before, (
        "the default path follows identity, author and year"
    )
    reopened = ReferenceManager(tmp_path)
    found = reopened.find("smith-widgets-2020")
    assert [reference.id for reference in found] == [created.id]
    assert found[0].aliases == ["smith2020"]


def test_a_rename_moves_a_record_named_by_key(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")

    manager.rename("smith2020", "smith-widgets-2020")

    records = sorted(tmp_path.rglob(RECORD_NAME))
    assert [path.parent.name for path in records] == ["2020-smith-widgets-2020"]
    reopened = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    assert [reference.id for reference in reopened.find("smith-widgets-2020")] == [created.id]


def test_organize_repairs_a_key_derived_layout(tmp_path: Path) -> None:
    by_identity = ReferenceManager(tmp_path)
    created = by_identity.add(WIDGETS, type="article-journal", key="smith2020")
    by_key = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))

    plan = by_key.organize(dry_run=True)

    assert plan.moved == 1, "the record sits where the old layout put it"
    assert not (tmp_path / "2020-smith2020").exists(), "a dry run moves nothing"
    assert by_key.organize().moved == 1
    assert [reference.id for reference in by_key.find("smith2020")] == [created.id]


def test_renaming_onto_a_taken_key_is_refused(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.add(WIDGETS | {"title": "Widgets Revisited"}, type="article-journal", key="smith2021")

    with pytest.raises(ValueError, match="smith2021"):
        manager.rename("smith2020", "smith2021")

    assert manager.find("smith2020"), "the refused rename must leave the reference alone"


def test_a_key_cannot_escape_the_library(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    with pytest.raises(ValueError, match="invalid citation key"):
        manager.rename("smith2020", "../../escaped")


def test_a_new_key_cannot_reuse_an_existing_alias(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.rename("smith2020", "smith-widgets-2020")

    second = manager.add(
        WIDGETS | {"title": "Widgets Revisited"}, type="article-journal", key="smith2020"
    )

    assert second.citation_key != "smith2020"


def test_the_alias_is_stored_in_the_record(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.rename("smith2020", "smith-widgets-2020")

    document = yaml.safe_load(next(tmp_path.rglob(RECORD_NAME)).read_text(encoding="utf-8"))

    assert document["citation-key"] == "smith-widgets-2020"
    assert document["custom"]["refman"]["aliases"] == ["smith2020"]


def test_the_default_key_transliterates_umlauts(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)

    reference = manager.add(
        {"title": "Ein Aufsatz", "author": [{"family": "Müller", "given": "Anna"}]},
        type="article-journal",
    )

    assert reference.citation_key.startswith("muller")


def test_two_dblp_keys_differing_only_in_case_are_two_works(tmp_path: Path) -> None:
    entries = [
        ImportedEntry(
            key="one",
            type="paper-conference",
            fields={"title": "One"},
            custom={"identifiers": {"dblp": "conf/nips/ABC"}},
        ),
        ImportedEntry(
            key="two",
            type="paper-conference",
            fields={"title": "Two"},
            custom={"identifiers": {"dblp": "conf/nips/abc"}},
        ),
    ]
    manager = manager_with(
        tmp_path, StubImporter(name="stub", extensions=(".txt",), entries=entries)
    )
    source = tmp_path / "in.txt"
    source.write_text("", encoding="utf-8")

    report = manager.import_from(source)

    assert len(report.added) == 2, report.warnings
    assert len(manager.find("")) == 2
