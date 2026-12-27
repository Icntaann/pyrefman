"""Updating an existing reference: field patches, type, provenance and path repair."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import yaml
from support import paper, record_of

from pyrefman import Attachment, Reference, ReferenceManager
from pyrefman.adapters import RECORD_NAME, DefaultLayout, DirectoryRepository
from pyrefman.adapters.sqlite import SqliteRepository
from pyrefman.core.organize import UpdateReport
from pyrefman.plugins import Registry

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}

PROTECTED_NAMES = (
    "id",
    "type",
    "citation-key",
    "custom",
    "aliases",
    "attachments",
    "collections",
    "provenance",
)


def test_update_patches_only_named_fields(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(
        WIDGETS | {"page": "1-10", "note": "old note"},
        type="article-journal",
        key="smith2020",
        origin="bibtex",
    )
    assert created is not None

    report = manager.update("smith2020", {"title": "New title"}, origin="manual")

    assert isinstance(report, UpdateReport)
    assert report.reference.id == created.id
    assert report.reference.citation_key == "smith2020"
    assert report.reference.type == "article-journal"
    assert report.reference.fields["title"] == "New title"
    assert report.reference.fields["author"] == WIDGETS["author"]
    assert report.reference.fields["issued"] == WIDGETS["issued"]
    assert report.reference.fields["page"] == "1-10"
    assert report.reference.fields["note"] == "old note"
    assert report.reference.provenance["title"]["origin"] == "manual"
    assert report.reference.provenance["author"] == created.provenance["author"]
    assert report.reference.provenance["page"] == created.provenance["page"]
    assert report.moves == []
    assert report.renames == []


def test_update_removes_field_and_provenance_on_none(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS | {"page": "1-10"}, type="article-journal", key="smith2020")

    report = manager.update("smith2020", {"page": None})

    assert "page" not in report.reference.fields
    assert "page" not in report.reference.provenance
    assert report.reference.provenance["title"]["origin"] == "manual"
    document = yaml.safe_load(next(tmp_path.rglob(RECORD_NAME)).read_text(encoding="utf-8"))
    assert "page" not in document
    assert "page" not in document["custom"]["refman"]["provenance"]


def test_update_changes_type_without_field_provenance(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None

    report = manager.update("smith2020", type="book")

    assert report.reference.type == "book"
    assert report.reference.fields == created.fields
    assert "type" not in report.reference.provenance


def test_update_records_provenance_only_for_changed_fields(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020", origin="bibtex")

    report = manager.update(
        "smith2020",
        {"title": "On Widgets", "page": "1-10"},
        origin="crossref",
    )

    assert report.reference.provenance["title"]["origin"] == "bibtex"
    assert report.reference.provenance["page"]["origin"] == "crossref"
    changed = report.reference.provenance["page"]
    assert changed["at"]
    parsed = datetime.fromisoformat(changed["at"])
    assert parsed.tzinfo == UTC
    assert abs(datetime.now(UTC) - parsed) < timedelta(seconds=60)


def test_update_uses_current_timestamp_for_changed_field(tmp_path: Path) -> None:
    target = tmp_path / "7f3c1e2a11114c3d" / RECORD_NAME
    target.parent.mkdir(parents=True)
    fixture = Path(__file__).resolve().parent / "fixtures" / "legacy-record.csl.yaml"
    target.write_bytes(fixture.read_bytes())
    manager = ReferenceManager(tmp_path)

    report = manager.update("smith2020", {"title": "Corrected title"}, origin="manual")

    assert report.reference.provenance["title"]["origin"] == "manual"
    assert report.reference.provenance["title"]["at"] != "2026-01-01T00:00:00+00:00"
    parsed = datetime.fromisoformat(report.reference.provenance["title"]["at"])
    assert abs(datetime.now(UTC) - parsed) < timedelta(seconds=60)
    assert report.reference.provenance["DOI"] == {
        "origin": "doi",
        "scheme": "doi",
        "at": "2026-01-01T00:00:00+00:00",
    }


def test_update_equal_value_keeps_provenance_and_writes_nothing(tmp_path: Path) -> None:
    repository = CountingRepository(DefaultLayout(tmp_path))
    manager = ReferenceManager(tmp_path, repository=repository)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020", origin="bibtex")
    assert created is not None
    saves = repository.saves

    report = manager.update("smith2020", {"title": "On Widgets"}, origin="crossref")

    assert report.reference.provenance["title"] == created.provenance["title"]
    assert report.moves == []
    assert report.renames == []
    assert repository.saves == saves


def test_update_with_no_changes_writes_nothing(tmp_path: Path) -> None:
    repository = CountingRepository(DefaultLayout(tmp_path))
    manager = ReferenceManager(tmp_path, repository=repository)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    saves = repository.saves

    for report in (
        manager.update("smith2020"),
        manager.update("smith2020", {}),
        manager.update("smith2020", {"page": None}),
        manager.update("smith2020", type="article-journal"),
    ):
        assert report.reference.id == created.id
        assert report.moves == []
        assert report.renames == []

    assert repository.saves == saves


def test_update_missing_selector_raises_key_error(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    with pytest.raises(KeyError, match="nobody"):
        manager.update("nobody", {"title": "New title"})


@pytest.mark.parametrize("name", PROTECTED_NAMES)
def test_update_refuses_protected_names_without_changing_the_library(
    tmp_path: Path, name: str
) -> None:
    repository = CountingRepository(DefaultLayout(tmp_path))
    manager = ReferenceManager(tmp_path, repository=repository)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    before = next(tmp_path.rglob(RECORD_NAME)).read_bytes()
    saves = repository.saves

    with pytest.raises(ValueError, match=name):
        manager.update("smith2020", {name: "value"})

    stored = manager.find("smith2020")[0]
    assert stored.fields == created.fields
    assert stored.type == created.type
    assert next(tmp_path.rglob(RECORD_NAME)).read_bytes() == before
    assert repository.saves == saves


def test_update_does_not_mutate_or_store_the_callers_mapping(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    patch = {"title": "New title"}

    manager.update("smith2020", patch)
    patch["title"] = "Changed later"

    assert manager.find("smith2020")[0].fields["title"] == "New title"


def test_update_accepts_an_alias_as_selector(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    manager.rename("smith2020", "smith-widgets-2020")

    report = manager.update("smith2020", {"title": "New title"})

    assert report.reference.id == created.id
    assert report.reference.citation_key == "smith-widgets-2020"
    assert report.reference.fields["title"] == "New title"


def test_update_refuses_an_identifier_conflict_without_changing_the_library(
    tmp_path: Path,
) -> None:
    repository = CountingRepository(DefaultLayout(tmp_path))
    manager = ReferenceManager(tmp_path, repository=repository)
    manager.add(WIDGETS | {"DOI": "10.1234/widgets"}, type="article-journal", key="smith2020")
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
    path = record_of(tmp_path, "doe2021")
    before = path.read_bytes()
    saves = repository.saves

    with pytest.raises(ValueError, match="identifier"):
        manager.update("doe2021", {"DOI": "10.1234/WIDGETS"})

    stored = manager.find("doe2021")[0]
    assert stored.fields == second.fields
    assert stored.provenance == second.provenance
    assert path.read_bytes() == before
    assert repository.saves == saves


def test_update_refuses_a_normalised_title_conflict_without_changing_the_library(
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
    path = record_of(tmp_path, "doe2021")
    before = path.read_bytes()
    saves = repository.saves

    with pytest.raises(ValueError, match="title"):
        manager.update("doe2021", {"title": "on widgets."})

    stored = manager.find("doe2021")[0]
    assert stored.fields == second.fields
    assert stored.provenance == second.provenance
    assert path.read_bytes() == before
    assert repository.saves == saves


def test_update_excludes_its_own_identifier_and_title_from_conflicts(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(
        WIDGETS | {"DOI": "10.1234/widgets"}, type="article-journal", key="smith2020"
    )
    assert created is not None

    report = manager.update("smith2020", {"title": "on widgets.", "DOI": "10.1234/WIDGETS"})

    assert report.reference.id == created.id
    assert report.reference.fields["title"] == "on widgets."
    assert report.reference.fields["DOI"] == "10.1234/WIDGETS"


def test_update_refreshes_title_lookup_data(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    manager.update("smith2020", {"title": "New title"})

    earlier_title = manager.add(WIDGETS, type="article-journal")
    duplicate_of_new = manager.add(
        {
            "title": "new title.",
            "author": [{"family": "Jones", "given": "Janet"}],
            "issued": {"date-parts": [[2021]]},
        },
        type="article-journal",
    )

    assert earlier_title is not None and earlier_title.id != created.id
    assert duplicate_of_new is not None and duplicate_of_new.id == created.id
    assert len(manager.find("")) == 2


def test_update_refreshes_identifier_lookup_data(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS | {"DOI": "10.1234/old"}, type="article-journal", key="smith2020")
    assert created is not None
    manager.update("smith2020", {"DOI": "10.1234/new"})

    with_old_identifier = manager.add(
        {
            "title": "Other work",
            "DOI": "10.1234/old",
            "author": [{"family": "Doe", "given": "John"}],
        },
        type="article-journal",
    )
    with_new_identifier = manager.add(
        {
            "title": "Yet another work",
            "DOI": "10.1234/new",
            "author": [{"family": "Roe", "given": "Rita"}],
        },
        type="article-journal",
    )

    assert with_old_identifier is not None and with_old_identifier.id != created.id
    assert with_new_identifier is not None and with_new_identifier.id == created.id
    assert len(manager.find("")) == 2


def test_update_moves_record_and_managed_attachment_in_the_default_layout(
    tmp_path: Path,
) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    attachment = manager.attach("smith2020", paper(tmp_path))
    old_record = record_of(tmp_path, "smith2020")
    old_attachment = tmp_path / attachment.path
    identity = created.id.replace("-", "")[:16]
    new_dir = tmp_path / f"{identity}_Janet_Jones_2021"

    report = manager.update(
        "smith2020",
        {
            "author": [{"family": "Jones", "given": "Janet"}],
            "issued": {"date-parts": [[2021]]},
        },
    )

    assert [(move.old, move.new) for move in report.moves] == [(old_record, new_dir / RECORD_NAME)]
    assert [(move.old, move.new) for move in report.renames] == [
        (old_attachment, new_dir / "widgets.pdf")
    ]
    assert report.reference.attachments[0].path == f"{new_dir.name}/widgets.pdf"
    assert not old_record.parent.exists()
    assert (new_dir / RECORD_NAME).exists()
    assert (new_dir / "widgets.pdf").read_bytes() == b"%PDF widgets"
    assert manager.check().clean


def test_update_moves_record_and_attachments_in_a_custom_layout(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, "{year}-{key}")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.attach("smith2020", paper(tmp_path))
    old_dir = tmp_path / "2020-smith2020"
    new_dir = tmp_path / "2021-smith2020"

    report = manager.update("smith2020", {"issued": {"date-parts": [[2021]]}})

    assert [(move.old, move.new) for move in report.moves] == [
        (old_dir / RECORD_NAME, new_dir / RECORD_NAME)
    ]
    assert [(move.old, move.new) for move in report.renames] == [
        (old_dir / "widgets.pdf", new_dir / "widgets.pdf")
    ]
    assert report.reference.attachments[0].path == "2021-smith2020/widgets.pdf"
    assert not old_dir.exists()
    assert (new_dir / "widgets.pdf").read_bytes() == b"%PDF widgets"
    assert manager.check().clean


def test_update_repairs_attachment_name_when_the_record_directory_stays(
    tmp_path: Path,
) -> None:
    layout = DefaultLayout(tmp_path, "{key}", attachment_pattern="{family}{ext}")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.attach("smith2020", paper(tmp_path))
    old_attachment = tmp_path / "smith2020" / "Smith.pdf"

    report = manager.update("smith2020", {"author": [{"family": "Jones", "given": "Janet"}]})

    assert report.moves == []
    assert [(move.old, move.new) for move in report.renames] == [
        (old_attachment, tmp_path / "smith2020" / "Jones.pdf")
    ]
    assert report.reference.attachments[0].path == "smith2020/Jones.pdf"
    assert not old_attachment.exists()
    assert (tmp_path / "smith2020" / "Jones.pdf").read_bytes() == b"%PDF widgets"
    assert manager.check().clean


def test_update_type_change_moves_record_and_attachments_through_the_layout(
    tmp_path: Path,
) -> None:
    layout = DefaultLayout(tmp_path, "{type}/{key}", attachment_pattern="{key}{ext}")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.attach("smith2020", paper(tmp_path))
    old_dir = tmp_path / "article-journal" / "smith2020"
    new_dir = tmp_path / "book" / "smith2020"

    report = manager.update("smith2020", type="book")

    assert report.reference.type == "book"
    assert "type" not in report.reference.provenance
    assert [(move.old, move.new) for move in report.moves] == [
        (old_dir / RECORD_NAME, new_dir / RECORD_NAME)
    ]
    assert [(move.old, move.new) for move in report.renames] == [
        (old_dir / "smith2020.pdf", new_dir / "smith2020.pdf")
    ]
    assert report.reference.attachments[0].path == "book/smith2020/smith2020.pdf"
    assert manager.check().clean


def test_update_leaves_unmanaged_attachment_where_it_is(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    external = tmp_path / "external.pdf"
    external.write_bytes(b"external")
    reference = manager.find("smith2020")[0]
    unmanaged = Attachment(path=str(external), sha256="0" * 64, added="2026-01-01", managed=False)
    manager.repository.save(replace(reference, attachments=[*reference.attachments, unmanaged]))

    report = manager.update("smith2020", {"author": [{"family": "Jones", "given": "Janet"}]})

    assert external.exists()
    assert report.reference.attachments[-1].path == str(external)
    assert report.renames == []
    assert len(report.moves) == 1
    assert manager.check().clean


def test_update_attachment_normalization_does_not_overwrite_files(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, "{key}", attachment_pattern="{family}{ext}")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    for name, body in (("one.pdf", b"first"), ("two.pdf", b"second")):
        manager.attach("smith2020", paper(tmp_path, name, body))
    stored = manager.find("smith2020")[0]
    old_paths = [tmp_path / attachment.path for attachment in stored.attachments]

    report = manager.update("smith2020", {"author": [{"family": "Jones", "given": "Janet"}]})

    new_paths = [tmp_path / attachment.path for attachment in report.reference.attachments]
    assert sorted(path.read_bytes() for path in new_paths) == [b"first", b"second"]
    assert len(report.renames) == 2
    assert [move.old for move in report.renames] == old_paths
    assert [move.new for move in report.renames] == new_paths
    assert len(set(new_paths)) == 2
    assert not any(old.exists() for old in old_paths)


def test_update_on_pathless_store_returns_empty_moves_and_renames(tmp_path: Path) -> None:
    with SqliteRepository(tmp_path / "library.sqlite") as repository:
        manager = ReferenceManager(tmp_path / "library", repository=repository, registry=Registry())
        manager.add(WIDGETS, type="article-journal", key="smith2020")
        manager.attach("smith2020", paper(tmp_path))

        report = manager.update("smith2020", {"title": "New title"}, type="book")

        assert report.moves == []
        assert report.renames == []
        assert report.reference.title == "New title"
        assert report.reference.type == "book"
        assert [reference.title for reference in manager.find("new title")] == ["New title"]


def test_update_does_not_call_reconcile_check_or_organize(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = CountingRepository(DefaultLayout(tmp_path))
    manager = ReferenceManager(tmp_path, repository=repository)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    def fail(*_: object, **__: object) -> None:
        raise AssertionError("update must not scan or repair the whole library")

    monkeypatch.setattr(manager, "reconcile", fail)
    monkeypatch.setattr(manager, "check", fail)
    monkeypatch.setattr(manager, "organize", fail)

    report = manager.update("smith2020", {"title": "New title"})

    assert report.reference.fields["title"] == "New title"
    assert repository.reconciles == 0
    assert repository.organizes == 0


class CountingRepository(DirectoryRepository):
    """A directory store that counts writes and scans, for the no-write assertions."""

    def __init__(self, layout: DefaultLayout) -> None:
        super().__init__(layout)
        self.saves = 0
        self.reconciles = 0
        self.organizes = 0

    def save(self, reference: Reference) -> None:
        self.saves += 1
        super().save(reference)

    def reconcile(self):  # type: ignore[no-untyped-def]
        self.reconciles += 1
        return super().reconcile()

    def organize(self, reference: Reference) -> tuple[Path, Path] | None:
        self.organizes += 1
        return super().organize(reference)
