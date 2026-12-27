"""check() reports conformance; organize() repairs it. Neither guesses."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
import yaml
from support import CountingRepository, record_of

from pyrefman import ReferenceManager
from pyrefman.adapters import RECORD_NAME, DefaultLayout
from pyrefman.core.conformance import SearchStatus
from pyrefman.plugins import Registry

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


def paper(tmp_path: Path, name: str = "widgets.pdf") -> Path:
    path = tmp_path / name
    path.write_bytes(b"%PDF widgets")
    return path


def test_a_library_named_by_identity_is_always_conformant(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.attach("smith2020", paper(tmp_path))

    report = manager.check()

    assert report.total == 0, "nothing depends on a field that can change"


def test_a_search_status_is_built_by_keyword_only() -> None:
    with pytest.raises(TypeError):
        SearchStatus("scan", True)

    assert SearchStatus(mode="scan", current=True).mode == "scan"


def test_check_says_the_scan_answers_every_query(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, registry=Registry())
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    report = manager.check()

    assert report.search is not None
    assert (report.search.mode, report.search.current, report.search.problem) == (
        "scan",
        True,
        None,
    )


def test_a_changed_attachment_pattern_is_reported(tmp_path: Path) -> None:
    first = ReferenceManager(
        tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="{key}{ext}")
    )
    first.add(WIDGETS, type="article-journal", key="smith2020")
    first.attach("smith2020", paper(tmp_path))

    second = ReferenceManager(
        tmp_path,
        layout=DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="{year}-{key}{ext}"),
    )
    report = second.check()

    assert [(item.reason, item.actual.name) for item in report.misplaced] == [
        ("attachment-name", "smith2020.pdf")
    ]
    assert report.misplaced[0].expected.name == "2020-smith2020.pdf"


def test_organize_repairs_the_name(tmp_path: Path) -> None:
    first = ReferenceManager(
        tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="{key}{ext}")
    )
    first.add(WIDGETS, type="article-journal", key="smith2020")
    first.attach("smith2020", paper(tmp_path))

    second = ReferenceManager(
        tmp_path,
        layout=DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="{year}-{key}{ext}"),
    )
    report = second.organize()

    assert [(move.old.name, move.new.name) for move in report.renames] == [
        ("smith2020.pdf", "2020-smith2020.pdf")
    ]
    assert second.check().clean
    assert (tmp_path / "2020-smith2020" / "2020-smith2020.pdf").exists()


def test_organize_repairs_a_pattern_with_id_after_metadata_changes(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, attachment_pattern="{given}_{family}_{year}{ext}")
    manager = ReferenceManager(tmp_path, layout=layout)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.attach("smith2020", paper(tmp_path))
    changes = {
        "author": [{"family": "Jones", "given": "Janet"}],
        "issued": {"date-parts": [[2021]]},
    }
    record = next(tmp_path.rglob(RECORD_NAME))
    document = yaml.safe_load(record.read_text(encoding="utf-8"))
    document.update(changes)
    record.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")

    manager.reconcile()
    plan = manager.organize(dry_run=True)
    report = manager.organize()

    assert created is not None
    updated = replace(created, fields={**created.fields, **changes})
    old_dir = layout.directory_for(created)
    new_dir = layout.directory_for(updated)
    old_attachment = layout.attachment_for(created, tmp_path / "widgets.pdf")
    new_attachment = layout.attachment_for(updated, tmp_path / "widgets.pdf")
    assert [(move.old, move.new) for move in report.moves] == [
        (old_dir / RECORD_NAME, new_dir / RECORD_NAME)
    ]
    assert [(move.old, move.new) for move in report.renames] == [(old_attachment, new_attachment)]
    assert [(move.old, move.new) for move in plan.moves] == [
        (move.old, move.new) for move in report.moves
    ]
    assert [(move.old, move.new) for move in plan.renames] == [
        (move.old, move.new) for move in report.renames
    ]
    assert not old_dir.exists()
    assert new_attachment.read_bytes() == b"%PDF widgets"
    assert manager.check().clean


def test_organize_repairs_an_old_spaced_attachment_name(tmp_path: Path) -> None:
    first = ReferenceManager(
        tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}", rename_attachments=False)
    )
    first.add(WIDGETS, type="article-journal", key="smith2020")
    first.attach("smith2020", paper(tmp_path, "my paper.pdf"))

    second = ReferenceManager(
        tmp_path,
        layout=DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="{original}{ext}"),
    )
    report = second.check()
    assert [(item.reason, item.actual.name, item.expected.name) for item in report.misplaced] == [
        ("attachment-name", "my paper.pdf", "my_paper.pdf")
    ]

    second.organize()

    assert second.check().clean
    assert (tmp_path / "2020-smith2020" / "my_paper.pdf").exists()


def test_a_changed_callable_layout_pattern_is_reported_and_repaired(tmp_path: Path) -> None:
    first = ReferenceManager(
        tmp_path, layout=DefaultLayout(tmp_path, pattern=lambda **_: "old/smith2020")
    )
    first.add(WIDGETS, type="article-journal", key="smith2020")
    first.attach("smith2020", paper(tmp_path))

    second = ReferenceManager(
        tmp_path, layout=DefaultLayout(tmp_path, pattern=lambda **_: "new/smith2020")
    )
    report = second.check()

    old_record = tmp_path / "old" / "smith2020" / RECORD_NAME
    new_record = tmp_path / "new" / "smith2020" / RECORD_NAME
    old_attachment = old_record.with_name("widgets.pdf")
    new_attachment = new_record.with_name("widgets.pdf")
    assert [(item.reason, item.actual, item.expected) for item in report.misplaced] == [
        ("record", old_record, new_record),
        ("attachment-name", old_attachment, new_attachment),
    ]

    repaired = second.organize()

    assert [(move.old, move.new) for move in repaired.moves] == [(old_record, new_record)]
    assert [(move.old, move.new) for move in repaired.renames] == [(old_attachment, new_attachment)]
    assert (new_record.exists(), new_attachment.exists()) == (True, True)
    assert (old_record.exists(), old_attachment.exists()) == (False, False)
    assert second.check().clean


def test_a_changed_callable_attachment_pattern_is_reported_and_repaired(
    tmp_path: Path,
) -> None:
    first = ReferenceManager(
        tmp_path,
        layout=DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern=lambda **_: "old.pdf"),
    )
    first.add(WIDGETS, type="article-journal", key="smith2020")
    first.attach("smith2020", paper(tmp_path))

    second = ReferenceManager(
        tmp_path,
        layout=DefaultLayout(
            tmp_path,
            "{year}-{key}",
            attachment_pattern=lambda key, **_: f"{key}-new.pdf",
        ),
    )
    report = second.check()

    assert [(item.reason, item.actual.name, item.expected.name) for item in report.misplaced] == [
        ("attachment-name", "old.pdf", "smith2020-new.pdf")
    ]

    repaired = second.organize()

    assert [(move.old.name, move.new.name) for move in repaired.renames] == [
        ("old.pdf", "smith2020-new.pdf")
    ]
    assert (tmp_path / "2020-smith2020" / "smith2020-new.pdf").exists()
    assert not (tmp_path / "2020-smith2020" / "old.pdf").exists()
    assert second.check().clean


def test_a_record_moved_by_hand_is_reported_and_put_back(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    record = next(tmp_path.rglob("refman.csl.yaml"))
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    record.rename(elsewhere / record.name)

    reopened = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    report = reopened.check()

    assert any(item.reason == "record" for item in report.misplaced)
    reopened.organize()
    assert reopened.check().clean


def test_targeted_organize_moves_only_the_selected_record(tmp_path: Path) -> None:
    first = ReferenceManager(tmp_path)
    first.add(WIDGETS, type="article-journal", key="smith2020")
    first.add(
        {"title": "Widgets at Scale", "author": [{"family": "Doe", "given": "John"}]},
        type="article-journal",
        key="doe2021",
    )
    smith_old = record_of(tmp_path, "smith2020")
    doe_old = record_of(tmp_path, "doe2021")
    reorganised = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, pattern="{key}"))

    report = reorganised.organize(key="smith2020")

    smith_new = tmp_path / "smith2020" / RECORD_NAME
    doe_new = tmp_path / "doe2021" / RECORD_NAME
    assert [(move.old, move.new) for move in report.moves] == [(smith_old, smith_new)]
    assert smith_new.is_file()
    assert not smith_old.exists()
    assert doe_old.is_file()
    assert not doe_new.exists()


def test_targeted_organize_accepts_an_alias(tmp_path: Path) -> None:
    first = ReferenceManager(tmp_path)
    first.add(WIDGETS, type="article-journal", key="smith2020")
    first.rename("smith2020", "smith2021")
    old = record_of(tmp_path, "smith2021")
    reorganised = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, pattern="{key}"))

    report = reorganised.organize(key="smith2020")

    assert [(move.old, move.new) for move in report.moves] == [
        (old, tmp_path / "smith2021" / RECORD_NAME)
    ]


def test_targeted_organize_missing_key_raises_key_error(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, pattern="{key}"))
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    with pytest.raises(KeyError):
        manager.organize(key="nope")


def test_targeted_dry_run_reports_only_the_selected_record_and_moves_nothing(
    tmp_path: Path,
) -> None:
    first = ReferenceManager(tmp_path)
    first.add(WIDGETS, type="article-journal", key="smith2020")
    first.add(
        {"title": "Widgets at Scale", "author": [{"family": "Doe", "given": "John"}]},
        type="article-journal",
        key="doe2021",
    )
    smith_old = record_of(tmp_path, "smith2020")
    doe_old = record_of(tmp_path, "doe2021")
    reorganised = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, pattern="{key}"))

    plan = reorganised.organize(dry_run=True, key="smith2020")

    assert [(move.old, move.new) for move in plan.moves] == [
        (smith_old, tmp_path / "smith2020" / RECORD_NAME)
    ]
    assert smith_old.is_file()
    assert not (tmp_path / "smith2020" / RECORD_NAME).exists()
    assert doe_old.is_file()
    assert not (tmp_path / "doe2021" / RECORD_NAME).exists()


def test_targeted_organize_on_a_conforming_record_returns_an_empty_report(
    tmp_path: Path,
) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, pattern="{key}"))
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    report = manager.organize(key="smith2020")

    assert report.moved == 0
    assert report.moves == []
    assert report.renames == []


def test_targeted_organize_is_idempotent(tmp_path: Path) -> None:
    first = ReferenceManager(tmp_path)
    first.add(WIDGETS, type="article-journal", key="smith2020")
    reorganised = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, pattern="{key}"))

    repaired = reorganised.organize(key="smith2020")
    again = reorganised.organize(key="smith2020")

    assert repaired.moved == 1
    assert again.moved == 0
    assert again.moves == []
    assert again.renames == []


def test_targeted_organize_does_not_scan_every_record(tmp_path: Path) -> None:
    first = ReferenceManager(tmp_path)
    first.add(WIDGETS, type="article-journal", key="smith2020")
    layout = DefaultLayout(tmp_path, pattern="{key}")
    repository = CountingRepository(layout)
    manager = ReferenceManager(tmp_path, layout=layout, repository=repository)
    scans = repository.scans

    report = manager.organize(key="smith2020")

    assert report.moved == 1
    assert repository.scans == scans


def test_targeted_organize_moves_the_selected_records_managed_attachment_only(
    tmp_path: Path,
) -> None:
    first = ReferenceManager(tmp_path)
    first.add(WIDGETS, type="article-journal", key="smith2020")
    first.add(
        {"title": "Widgets at Scale", "author": [{"family": "Doe", "given": "John"}]},
        type="article-journal",
        key="doe2021",
    )
    first.attach("smith2020", paper(tmp_path, "smith.pdf"))
    first.attach("doe2021", paper(tmp_path, "doe.pdf"))
    smith_old = record_of(tmp_path, "smith2020")
    doe_old = record_of(tmp_path, "doe2021")
    smith_old_attachment = smith_old.parent / "smith.pdf"
    doe_old_attachment = doe_old.parent / "doe.pdf"
    reorganised = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, pattern="{key}"))

    report = reorganised.organize(key="smith2020")

    smith_new = tmp_path / "smith2020" / RECORD_NAME
    smith_new_attachment = tmp_path / "smith2020" / "smith.pdf"
    assert [(move.old, move.new) for move in report.moves] == [(smith_old, smith_new)]
    assert [(move.old, move.new) for move in report.renames] == [
        (smith_old_attachment, smith_new_attachment)
    ]
    assert smith_new_attachment.read_bytes() == b"%PDF widgets"
    assert doe_old.is_file()
    assert doe_old_attachment.is_file()
    assert not (tmp_path / "doe2021" / RECORD_NAME).exists()


def test_targeted_organize_renames_only_the_selected_records_attachment(
    tmp_path: Path,
) -> None:
    first = ReferenceManager(
        tmp_path,
        layout=DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="{key}{ext}"),
    )
    first.add(WIDGETS, type="article-journal", key="smith2020")
    first.add(
        {"title": "Widgets at Scale", "author": [{"family": "Doe", "given": "John"}]},
        type="article-journal",
        key="doe2021",
    )
    first.attach("smith2020", paper(tmp_path, "smith.pdf"))
    first.attach("doe2021", paper(tmp_path, "doe.pdf"))
    second = ReferenceManager(
        tmp_path,
        layout=DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="{year}-{key}{ext}"),
    )

    report = second.organize(key="smith2020")

    assert report.moves == []
    assert [(move.old.name, move.new.name) for move in report.renames] == [
        ("smith2020.pdf", "2020-smith2020.pdf")
    ]
    assert (tmp_path / "2020-smith2020" / "2020-smith2020.pdf").is_file()
    assert not (tmp_path / "2020-smith2020" / "smith2020.pdf").exists()
    assert (tmp_path / "doe2021" / "doe2021.pdf").is_file()


def test_a_foreign_file_inside_a_record_directory_is_reported_not_removed(
    tmp_path: Path,
) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    record = next(tmp_path.rglob("refman.csl.yaml"))
    stray = record.parent / "notes.txt"
    stray.write_text("mine", encoding="utf-8")

    report = manager.check()
    manager.organize()

    assert [path.name for path in report.unknown] == ["notes.txt"]
    assert stray.exists(), "the library does not delete what it did not write"
