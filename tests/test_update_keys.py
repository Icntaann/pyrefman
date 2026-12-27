"""Key changes through update(): explicit keys, refreshed keys and collisions."""

from __future__ import annotations

from pathlib import Path

import pytest
from support import CountingRepository, paper, record_of

from pyrefman import Reference, ReferenceManager
from pyrefman.adapters import RECORD_NAME, DefaultLayout
from pyrefman.adapters.sqlite import SqliteRepository
from pyrefman.plugins import Registry

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


def test_update_with_an_explicit_new_key_keeps_the_old_key_as_an_alias(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None

    report = manager.update("smith2020", new_key="smith-widgets-2020")

    assert report.reference.id == created.id
    assert report.reference.citation_key == "smith-widgets-2020"
    assert report.reference.aliases == ["smith2020"]
    assert [reference.id for reference in manager.find("smith2020")] == [created.id]
    assert [reference.id for reference in manager.find("smith-widgets-2020")] == [created.id]


def test_update_changes_fields_type_and_key_in_one_save(tmp_path: Path) -> None:
    repository = CountingRepository(DefaultLayout(tmp_path))
    manager = ReferenceManager(tmp_path, repository=repository)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    saves = repository.saves

    report = manager.update(
        "smith2020",
        {"title": "On Widgets, revised"},
        type="book",
        new_key="smith-widgets-2020",
    )

    assert report.reference.id == created.id
    assert report.reference.citation_key == "smith-widgets-2020"
    assert report.reference.aliases == ["smith2020"]
    assert report.reference.fields["title"] == "On Widgets, revised"
    assert report.reference.type == "book"
    assert repository.saves == saves + 1


def test_update_refuses_an_explicit_key_taken_by_another_reference(tmp_path: Path) -> None:
    repository = CountingRepository(DefaultLayout(tmp_path))
    manager = ReferenceManager(tmp_path, repository=repository)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    manager.add(
        WIDGETS | {"title": "Widgets Revisited"},
        type="article-journal",
        key="smith2021",
    )
    before = record_of(tmp_path, "smith2020").read_bytes()
    saves = repository.saves

    with pytest.raises(ValueError, match="smith2021"):
        manager.update("smith2020", new_key="smith2021")

    stored = manager.find("smith2020")[0]
    assert stored.id == created.id
    assert stored.citation_key == "smith2020"
    assert stored.aliases == []
    assert record_of(tmp_path, "smith2020").read_bytes() == before
    assert repository.saves == saves
    assert manager.last_collision is None


def test_update_refuses_an_explicit_key_held_as_an_alias_by_another_reference(
    tmp_path: Path,
) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.add(
        WIDGETS | {"title": "Widgets Revisited"},
        type="article-journal",
        key="doe2021",
    )
    manager.rename("doe2021", "doe2022")

    with pytest.raises(ValueError, match="doe2021"):
        manager.update("smith2020", new_key="doe2021")

    assert manager.find("smith2020")[0].citation_key == "smith2020"


def test_update_promotes_an_alias_as_an_explicit_new_key(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    manager.rename("smith2020", "smith-widgets-2020")

    report = manager.update("smith-widgets-2020", new_key="smith2020")

    assert report.reference.id == created.id
    assert report.reference.citation_key == "smith2020"
    assert report.reference.aliases == ["smith-widgets-2020"]


@pytest.mark.parametrize("new_key", ["", "../escaped", "bad key"])
def test_update_refuses_an_invalid_explicit_key(tmp_path: Path, new_key: str) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    with pytest.raises(ValueError, match="invalid citation key"):
        manager.update("smith2020", new_key=new_key)

    assert manager.find("smith2020")[0].citation_key == "smith2020"


def test_update_with_the_current_key_and_no_changes_writes_nothing(tmp_path: Path) -> None:
    repository = CountingRepository(DefaultLayout(tmp_path))
    manager = ReferenceManager(tmp_path, repository=repository)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    saves = repository.saves

    report = manager.update("smith2020", new_key="smith2020")

    assert report.reference.id == created.id
    assert report.reference.citation_key == "smith2020"
    assert report.reference.aliases == []
    assert report.moves == []
    assert report.renames == []
    assert repository.saves == saves


def test_update_refuses_new_key_and_refresh_key_together(tmp_path: Path) -> None:
    repository = CountingRepository(DefaultLayout(tmp_path))
    manager = ReferenceManager(tmp_path, repository=repository)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    saves = repository.saves

    with pytest.raises(ValueError, match="new_key and refresh_key"):
        manager.update("smith2020", new_key="smith-widgets-2020", refresh_key=True)

    assert manager.find("smith2020")[0].id == created.id
    assert repository.saves == saves
    assert manager.last_collision is None


def test_update_with_new_key_and_duplicate_title_leaves_the_library_unchanged(
    tmp_path: Path,
) -> None:
    repository = CountingRepository(DefaultLayout(tmp_path))
    manager = ReferenceManager(tmp_path, repository=repository)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    second = manager.add(
        {
            "title": "Other work",
            "author": [{"family": "Doe", "given": "John"}],
            "issued": {"date-parts": [[2021]]},
        },
        type="article-journal",
        key="doe2021",
    )
    assert second is not None
    before = record_of(tmp_path, "doe2021").read_bytes()
    saves = repository.saves

    with pytest.raises(ValueError, match="title"):
        manager.update("doe2021", {"title": "On Widgets"}, new_key="doe2022")

    stored = manager.find("doe2021")[0]
    assert stored.id == second.id
    assert stored.citation_key == "doe2021"
    assert stored.aliases == []
    assert record_of(tmp_path, "doe2021").read_bytes() == before
    assert repository.saves == saves


def test_update_new_key_moves_record_and_managed_attachment_in_a_key_layout(
    tmp_path: Path,
) -> None:
    layout = DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="{key}{ext}")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.attach("smith2020", paper(tmp_path))
    old_dir = tmp_path / "2020-smith2020"
    new_dir = tmp_path / "2020-smith-widgets-2020"

    report = manager.update("smith2020", new_key="smith-widgets-2020")

    assert [(move.old, move.new) for move in report.moves] == [
        (old_dir / RECORD_NAME, new_dir / RECORD_NAME)
    ]
    assert [(move.old, move.new) for move in report.renames] == [
        (old_dir / "smith2020.pdf", new_dir / "smith-widgets-2020.pdf")
    ]
    assert report.reference.attachments[0].path == "2020-smith-widgets-2020/smith-widgets-2020.pdf"
    assert not old_dir.exists()
    assert (new_dir / "smith-widgets-2020.pdf").read_bytes() == b"%PDF widgets"
    assert manager.check().clean


def test_update_new_key_renames_managed_attachment_when_directory_stays(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, attachment_pattern="{key}{ext}")
    manager = ReferenceManager(tmp_path, layout=layout)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    manager.attach("smith2020", paper(tmp_path))
    directory = manager.layout.directory_for(created)

    report = manager.update("smith2020", new_key="smith-widgets-2020")

    assert report.moves == []
    assert [(move.old, move.new) for move in report.renames] == [
        (directory / "smith2020.pdf", directory / "smith-widgets-2020.pdf")
    ]
    assert report.reference.attachments[0].path == f"{directory.name}/smith-widgets-2020.pdf"
    assert manager.check().clean


def test_update_refresh_key_reads_the_updated_type(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, key_pattern="{family}-{type}")
    manager.add(WIDGETS, type="article-journal", key="manual-key")

    report = manager.update("manual-key", type="book", refresh_key=True)

    assert report.reference.citation_key == "smith-book"
    assert report.reference.type == "book"
    assert report.reference.aliases == ["manual-key"]


def test_update_refresh_key_passes_taken_without_its_own_keys(tmp_path: Path) -> None:
    observed: set[str] = set()

    def pattern(reference: Reference, taken: frozenset[str]) -> str:
        observed.update(taken)
        return "fresh"

    manager = ReferenceManager(tmp_path, key_pattern=pattern)
    created = manager.add(WIDGETS, type="article-journal", key="alpha")
    assert created is not None
    manager.rename("alpha", "beta")
    manager.add(
        WIDGETS | {"title": "Widgets Revisited"},
        type="article-journal",
        key="other",
    )

    report = manager.update("beta", refresh_key=True)

    assert observed == {"other"}
    assert report.reference.id == created.id
    assert report.reference.citation_key == "fresh"
    assert report.reference.aliases == ["alpha", "beta"]


def test_update_new_key_attachment_collision_reports_actual_paths(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, attachment_pattern="{key}{ext}")
    manager = ReferenceManager(tmp_path, layout=layout)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    manager.attach("smith2020", paper(tmp_path, "one.pdf", b"first"))
    manager.attach("smith2020", paper(tmp_path, "two.pdf", b"second"))
    stored = manager.find("smith2020")[0]
    old_paths = [tmp_path / attachment.path for attachment in stored.attachments]

    report = manager.update("smith2020", new_key="smith-widgets-2020")

    new_paths = [tmp_path / attachment.path for attachment in report.reference.attachments]
    assert [move.old for move in report.renames] == old_paths
    assert [move.new for move in report.renames] == new_paths
    assert sorted(path.read_bytes() for path in new_paths) == [b"first", b"second"]
    assert len(set(new_paths)) == 2
    assert not any(path.exists() for path in old_paths)


def test_update_refresh_key_derives_from_the_updated_reference(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="manual-key")
    assert created is not None

    report = manager.update(
        "manual-key",
        {
            "author": [{"family": "Jones", "given": "Janet"}],
            "issued": {"date-parts": [[2021]]},
        },
        refresh_key=True,
    )

    assert report.reference.id == created.id
    assert report.reference.citation_key == "jones2021"
    assert report.reference.aliases == ["manual-key"]
    assert [reference.id for reference in manager.find("jones2021")] == [created.id]
    assert [reference.id for reference in manager.find("manual-key")] == [created.id]


def test_update_refresh_key_uses_a_callable_pattern_on_the_updated_reference(
    tmp_path: Path,
) -> None:
    def pattern(reference: Reference, taken: frozenset[str]) -> str:
        return f"{reference.authors()[0].lower()}-{reference.year}"

    manager = ReferenceManager(tmp_path, key_pattern=pattern)
    created = manager.add(WIDGETS, type="article-journal", key="manual-key")
    assert created is not None

    report = manager.update(
        "manual-key",
        {"issued": {"date-parts": [[2021]]}},
        refresh_key=True,
    )

    assert report.reference.id == created.id
    assert report.reference.citation_key == "smith-2021"
    assert report.reference.aliases == ["manual-key"]


def test_update_refresh_key_promotes_its_own_alias_without_self_collision(
    tmp_path: Path,
) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    manager.rename("smith2020", "smith-widgets-2020")

    report = manager.update("smith-widgets-2020", refresh_key=True)

    assert report.reference.id == created.id
    assert report.reference.citation_key == "smith2020"
    assert report.reference.aliases == ["smith-widgets-2020"]
    assert manager.last_collision is None


def test_update_refresh_key_does_not_collide_with_its_own_current_key(tmp_path: Path) -> None:
    repository = CountingRepository(DefaultLayout(tmp_path))
    manager = ReferenceManager(tmp_path, repository=repository)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    saves = repository.saves

    report = manager.update("smith2020", refresh_key=True)

    assert report.reference.id == created.id
    assert report.reference.citation_key == "smith2020"
    assert report.reference.aliases == []
    assert manager.last_collision is None
    assert repository.saves == saves


def test_update_refresh_key_keeps_its_own_key_when_a_suffix_matches_it(tmp_path: Path) -> None:
    repository = CountingRepository(DefaultLayout(tmp_path))
    manager = ReferenceManager(tmp_path, repository=repository)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    second = manager.add(
        WIDGETS | {"title": "Widgets Revisited"},
        type="article-journal",
        key="smith2020a",
    )
    assert second is not None
    saves = repository.saves

    report = manager.update("smith2020a", refresh_key=True)

    assert report.reference.id == second.id
    assert report.reference.citation_key == "smith2020a"
    assert report.reference.aliases == []
    assert report.moves == []
    assert report.renames == []
    assert manager.last_collision is None
    assert repository.saves == saves


def test_update_failed_conflict_leaves_last_collision_none(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    second = manager.add(
        WIDGETS | {"title": "Widgets Revisited"},
        type="article-journal",
        key="other",
    )
    assert second is not None

    with pytest.raises(ValueError, match="title"):
        manager.update("other", {"title": "On Widgets"}, refresh_key=True)

    assert manager.last_collision is None
    stored = manager.find("other")[0]
    assert stored.citation_key == "other"
    assert stored.aliases == []
    assert stored.title == "Widgets Revisited"


def test_update_refresh_key_suffixes_a_collision_and_records_it(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    first = manager.add(WIDGETS, type="article-journal", key="smith2020")
    second = manager.add(
        WIDGETS | {"title": "Widgets Revisited"},
        type="article-journal",
        key="other",
    )
    assert first is not None and second is not None

    report = manager.update("other", refresh_key=True)

    assert report.reference.id == second.id
    assert report.reference.citation_key == "smith2020a"
    assert report.reference.aliases == ["other"]
    assert manager.last_collision == ("smith2020", "smith2020a")
    assert [reference.id for reference in manager.find("smith2020a")] == [second.id]
    assert [reference.id for reference in manager.find("other")] == [second.id]


def test_update_resets_last_collision_even_without_a_refresh(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    first = manager.add(WIDGETS, type="article-journal", key="smith2020")
    second = manager.add(
        WIDGETS | {"title": "Widgets Revisited"},
        type="article-journal",
        key="other",
    )
    assert first is not None and second is not None
    manager.update("other", refresh_key=True)
    assert manager.last_collision == ("smith2020", "smith2020a")

    manager.update("smith2020", {"title": "A new title"})

    assert manager.last_collision is None


def test_update_resets_last_collision_before_a_missing_selector(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    first = manager.add(WIDGETS, type="article-journal", key="smith2020")
    second = manager.add(
        WIDGETS | {"title": "Widgets Revisited"},
        type="article-journal",
        key="other",
    )
    assert first is not None and second is not None
    manager.update("other", refresh_key=True)
    assert manager.last_collision == ("smith2020", "smith2020a")

    with pytest.raises(KeyError, match="nobody"):
        manager.update("nobody", refresh_key=True)

    assert manager.last_collision is None


def test_update_refresh_key_keeps_a_colliding_key_when_uniqueness_is_off(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, unique_keys=False)
    first = manager.add(WIDGETS, type="article-journal", key="smith2020")
    second = manager.add(
        WIDGETS | {"title": "Widgets Revisited"},
        type="article-journal",
        key="other",
    )
    assert first is not None and second is not None

    report = manager.update("other", refresh_key=True)

    assert report.reference.id == second.id
    assert report.reference.citation_key == "smith2020"
    assert report.reference.aliases == ["other"]
    assert manager.last_collision is None


def test_update_refresh_key_still_validates_when_uniqueness_is_off(tmp_path: Path) -> None:
    repository = CountingRepository(DefaultLayout(tmp_path))
    manager = ReferenceManager(
        tmp_path,
        repository=repository,
        key_pattern=lambda reference, taken: "bad key",
        unique_keys=False,
    )
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    saves = repository.saves

    with pytest.raises(ValueError, match="invalid citation key"):
        manager.update("smith2020", refresh_key=True)

    assert manager.find("smith2020")[0].citation_key == "smith2020"
    assert repository.saves == saves


def test_update_refresh_key_moves_record_and_renames_attachment_from_updated_fields(
    tmp_path: Path,
) -> None:
    layout = DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="{family}-{key}{ext}")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="manual-key")
    manager.attach("manual-key", paper(tmp_path))
    old_dir = tmp_path / "2020-manual-key"
    new_dir = tmp_path / "2021-jones2021"

    report = manager.update(
        "manual-key",
        {
            "author": [{"family": "Jones", "given": "Janet"}],
            "issued": {"date-parts": [[2021]]},
        },
        refresh_key=True,
    )

    assert report.reference.citation_key == "jones2021"
    assert [(move.old, move.new) for move in report.moves] == [
        (old_dir / RECORD_NAME, new_dir / RECORD_NAME)
    ]
    assert [(move.old, move.new) for move in report.renames] == [
        (old_dir / "Smith-manual-key.pdf", new_dir / "Jones-jones2021.pdf")
    ]
    assert report.reference.attachments[0].path == "2021-jones2021/Jones-jones2021.pdf"
    assert manager.check().clean


@pytest.mark.parametrize("change", ["explicit", "refresh"])
def test_update_key_change_on_pathless_store_returns_empty_moves_and_renames(
    tmp_path: Path, change: str
) -> None:
    with SqliteRepository(tmp_path / "library.sqlite") as repository:
        manager = ReferenceManager(tmp_path / "library", repository=repository, registry=Registry())
        created = manager.add(WIDGETS, type="article-journal", key="manual-key")
        assert created is not None

        if change == "explicit":
            expected_key = "smith-widgets-2020"
            report = manager.update("manual-key", new_key=expected_key)
        else:
            expected_key = "smith2020"
            report = manager.update("manual-key", refresh_key=True)

        assert report.moves == []
        assert report.renames == []
        assert report.reference.citation_key == expected_key
        assert report.reference.aliases == ["manual-key"]
        assert [reference.id for reference in manager.find(expected_key)] == [created.id]
        assert [reference.id for reference in manager.find("manual-key")] == [created.id]
