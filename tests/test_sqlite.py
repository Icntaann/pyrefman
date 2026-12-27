"""The same behaviour, whichever storage sits behind the port."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from pyrefman import ReferenceManager
from pyrefman.adapters import DefaultLayout
from pyrefman.adapters.sqlite import SqliteRepository
from pyrefman.plugins import Registry

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
    "DOI": "10.1234/widgets",
}


def directory_manager(tmp_path: Path) -> ReferenceManager:
    return ReferenceManager(tmp_path / "library", registry=Registry())


def sqlite_manager(tmp_path: Path) -> ReferenceManager:
    repository = SqliteRepository(tmp_path / "library.sqlite")
    return ReferenceManager(tmp_path / "library", repository=repository, registry=Registry())


@pytest.fixture(params=[directory_manager, sqlite_manager], ids=["files", "sqlite"])
def manager(request: pytest.FixtureRequest, tmp_path: Path) -> ReferenceManager:
    return request.param(tmp_path)


def test_adding_a_reference_returns_it(manager: ReferenceManager) -> None:
    reference = manager.add(WIDGETS, type="article-journal", key="smith2020")

    assert reference is not None
    assert reference.citation_key == "smith2020"
    assert reference.title == "On Widgets"


def test_a_reference_can_be_found_again(manager: ReferenceManager) -> None:
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    assert [reference.citation_key for reference in manager.find("widgets")] == ["smith2020"]


def test_a_duplicate_folds_into_the_existing_reference(manager: ReferenceManager) -> None:
    first = manager.add(WIDGETS, type="article-journal", key="smith2020")
    second = manager.add(
        {"DOI": "10.1234/widgets", "page": "1-10"},
        type="article-journal",
        key="from-doi",
        origin="doi",
    )

    assert first is not None and second is not None
    assert second.id == first.id
    assert second.fields["page"] == "1-10"


def test_keys_stay_unique(manager: ReferenceManager) -> None:
    first = manager.add(WIDGETS, type="article-journal")
    # No shared identifier and a different title: this must not fold.
    second = manager.add(
        {"title": "Widgets Revisited", "author": [{"family": "Smith", "given": "Jane"}]},
        type="article-journal",
    )

    assert first is not None and second is not None
    assert first.citation_key != second.citation_key


def test_renaming_keeps_the_identity(manager: ReferenceManager) -> None:
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    renamed = manager.rename("smith2020", "smith-widgets-2020")

    assert created is not None
    assert renamed.id == created.id
    assert "smith2020" in renamed.aliases


def test_citations_render_the_same_way(manager: ReferenceManager) -> None:
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    assert manager.cite("smith2020") == "Smith (2020)"
    assert manager.cite("smith2020", style="numeric") == "[1]"


def test_reconcile_reports_nothing_for_a_consistent_library(manager: ReferenceManager) -> None:
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    assert manager.reconcile().clean


# --- what only SQLite can do -------------------------------------------------


def test_a_reference_survives_a_new_repository_instance(tmp_path: Path) -> None:
    path = tmp_path / "library.sqlite"
    with SqliteRepository(path) as first:
        ReferenceManager(tmp_path / "library", repository=first, registry=Registry()).add(
            WIDGETS, type="article-journal", key="smith2020"
        )

    with SqliteRepository(path) as second:
        reopened = ReferenceManager(tmp_path / "library", repository=second, registry=Registry())

        assert [reference.citation_key for reference in reopened.find("widgets")] == ["smith2020"]


def test_aliases_get_their_own_table_so_lookups_do_not_read_every_row(tmp_path: Path) -> None:
    path = tmp_path / "library.sqlite"
    with SqliteRepository(path) as repository:
        manager = ReferenceManager(tmp_path / "library", repository=repository, registry=Registry())
        manager.add(WIDGETS, type="article-journal", key="smith2020")
        manager.rename("smith2020", "smith-widgets-2020")

    connection = sqlite3.connect(str(path))
    rows = connection.execute(
        "SELECT key, is_alias FROM bib_reference_keys ORDER BY key"
    ).fetchall()
    connection.close()

    assert rows == [("smith-widgets-2020", 0), ("smith2020", 1)]


def test_the_document_keeps_attachments_and_provenance(tmp_path: Path) -> None:
    path = tmp_path / "library.sqlite"
    with SqliteRepository(path) as repository:
        manager = ReferenceManager(tmp_path / "library", repository=repository, registry=Registry())
        manager.add(WIDGETS, type="article-journal", key="smith2020")
        paper = tmp_path / "widgets.pdf"
        paper.write_bytes(b"%PDF")
        manager.attach("smith2020", paper, origin="download")

    connection = sqlite3.connect(str(path))
    (document,) = connection.execute("SELECT document FROM bib_references").fetchone()
    connection.close()

    custom = json.loads(document)["custom"]["refman"]
    assert custom["attachments"][0]["origin"] == "download"
    assert custom["provenance"]["title"]["origin"] == "manual"


def test_an_unreadable_row_is_reported_instead_of_crashing(tmp_path: Path) -> None:
    path = tmp_path / "library.sqlite"
    with SqliteRepository(path) as repository:
        manager = ReferenceManager(tmp_path / "library", repository=repository, registry=Registry())
        manager.add(WIDGETS, type="article-journal", key="smith2020")

    connection = sqlite3.connect(str(path))
    connection.execute("UPDATE bib_references SET document = ?", ("{not json",))
    connection.commit()
    connection.close()

    with SqliteRepository(path) as repository:
        manager = ReferenceManager(tmp_path / "library", repository=repository, registry=Registry())

        assert manager.find("widgets") == [], "a broken row is skipped, not fatal"
        assert len(manager.reconcile().orphaned) == 1


def test_a_sqlite_library_has_nothing_to_organise(tmp_path: Path) -> None:
    manager = sqlite_manager(tmp_path)

    with pytest.raises(NotImplementedError):
        manager.organize()


def test_targeted_organize_on_a_sqlite_library_checks_capability_before_the_key(
    tmp_path: Path,
) -> None:
    manager = sqlite_manager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    for key in ("smith2020", "missing"):
        with pytest.raises(NotImplementedError):
            manager.organize(key=key)


def test_the_sqlite_repository_ignores_the_layout(tmp_path: Path) -> None:
    manager = ReferenceManager(
        tmp_path / "library",
        layout=DefaultLayout(tmp_path / "library", pattern="{key}"),
        repository=SqliteRepository(tmp_path / "library.sqlite"),
        registry=Registry(),
    )
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    assert not list((tmp_path / "library").rglob("*.csl.yaml"))
