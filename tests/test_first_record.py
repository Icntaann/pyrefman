"""A reference created through the API is written to disk and found again."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from pyrefman import Reference, ReferenceManager
from pyrefman.adapters import RECORD_NAME

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


def records(root: Path) -> list[Path]:
    return sorted(root.rglob(RECORD_NAME))


def test_add_returns_a_reference_with_identity_type_and_key(tmp_path: Path) -> None:
    reference = ReferenceManager(tmp_path).add(WIDGETS, type="article-journal", key="smith2020")

    assert isinstance(reference, Reference)
    assert reference.id
    assert reference.type == "article-journal"
    assert reference.citation_key == "smith2020"


def test_add_writes_the_record_at_the_layout_path(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    reference = manager.add(WIDGETS, type="article-journal", key="smith2020")

    written = records(tmp_path)
    assert len(written) == 1
    assert written[0].name == RECORD_NAME
    expected = f"{reference.id.replace('-', '')[:16]}_Jane_Smith_2020"
    assert written[0].parent.name == expected, (
        "the default layout names the directory by identity, author and year"
    )

    document = yaml.safe_load(written[0].read_text(encoding="utf-8"))
    assert document["id"] == reference.id
    assert document["type"] == "article-journal"
    assert document["citation-key"] == "smith2020"
    assert document["title"] == "On Widgets"


def test_the_default_path_uses_the_first_authors_names(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    reference = manager.add(
        {
            "title": "On Widgets",
            "author": [
                {"family": "van der Berg", "given": "Mary Jane"},
                {"family": "Jones", "given": "Alex"},
            ],
            "issued": {"date-parts": [[2020]]},
        },
        type="article-journal",
        key="berg2020",
    )

    [written] = records(tmp_path)
    expected = f"{reference.id.replace('-', '')[:16]}_Mary_Jane_van_der_Berg_2020"
    assert written.parent.name == expected


def test_the_default_path_keeps_unicode_family_names_readable(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    reference = manager.add(
        {
            "title": "On Widgets",
            "author": [{"family": "Müller", "given": "Anna"}],
            "issued": {"date-parts": [[2020]]},
        },
        type="article-journal",
        key="muller2020",
    )

    [written] = records(tmp_path)
    expected = f"{reference.id.replace('-', '')[:16]}_Anna_Müller_2020"
    assert written.parent.name == expected


def test_the_root_expands_a_leading_tilde(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.chdir(tmp_path)

    manager = ReferenceManager("~/Library")
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    assert records(home / "Library")
    assert not (tmp_path / "~").exists()


def test_a_fresh_manager_finds_the_reference_again(tmp_path: Path) -> None:
    created = ReferenceManager(tmp_path).add(WIDGETS, type="article-journal", key="smith2020")

    reopened = ReferenceManager(tmp_path).find("widgets")

    assert [reference.id for reference in reopened] == [created.id]


def test_find_matches_title_author_and_key(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    assert manager.find("widgets"), "title should match"
    assert manager.find("smith"), "author should match"
    assert manager.find("smith2020"), "citation key should match"
    assert not manager.find("nothing-like-this")


def test_add_derives_a_key_when_none_is_given(tmp_path: Path) -> None:
    reference = ReferenceManager(tmp_path).add(WIDGETS, type="article-journal")

    assert reference.citation_key == "smith2020"


def test_two_works_by_the_same_author_and_year_both_survive(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    first = manager.add(WIDGETS, type="article-journal")
    second = manager.add(WIDGETS | {"title": "Widgets Revisited"}, type="article-journal")

    assert first.citation_key == "smith2020"
    assert second.citation_key == "smith2020a"
    assert manager.last_collision == ("smith2020", "smith2020a")
    assert len(records(tmp_path)) == 2
    assert {reference.id for reference in ReferenceManager(tmp_path).find("widgets")} == {
        first.id,
        second.id,
    }


def test_uniqueness_can_be_switched_off(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, unique_keys=False)

    first = manager.add(WIDGETS, type="article-journal")
    second = manager.add(WIDGETS | {"title": "Widgets Revisited"}, type="article-journal")

    assert first.citation_key == second.citation_key == "smith2020"
    assert manager.last_collision is None


def test_a_corrupt_record_does_not_hide_the_rest_of_the_library(tmp_path: Path) -> None:
    ReferenceManager(tmp_path).add(WIDGETS, type="article-journal", key="smith2020")
    broken = tmp_path / "broken" / RECORD_NAME
    broken.parent.mkdir(parents=True)
    broken.write_text("id: [unclosed\n", encoding="utf-8")

    reopened = ReferenceManager(tmp_path)

    assert [reference.citation_key for reference in reopened.find("widgets")] == ["smith2020"]


def test_fields_cannot_forge_identity_type_or_key(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    reference = manager.add(
        WIDGETS | {"id": "forged", "type": "book", "citation-key": "forged"},
        type="article-journal",
        key="smith2020",
    )

    document = yaml.safe_load(records(tmp_path)[0].read_text(encoding="utf-8"))
    assert document["id"] == reference.id != "forged"
    assert document["type"] == "article-journal"
    assert document["citation-key"] == "smith2020"
