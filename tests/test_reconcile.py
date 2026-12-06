"""Records and index drift apart; reconcile says where, and deletes nothing."""

from __future__ import annotations

from pathlib import Path

import yaml

from pyrefman import ReferenceManager
from pyrefman.adapters import RECORD_NAME

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}

DOE = {
    "title": "Widgets at Scale",
    "author": [{"family": "Doe", "given": "John"}],
    "issued": {"date-parts": [[2021]]},
}


def record_of(root: Path, key: str) -> Path:
    """Find a record by the key inside it — directories are named by identity now."""
    for path in root.rglob(RECORD_NAME):
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        if document.get("citation-key") == key:
            return path
    raise AssertionError(f"no record for {key}")


def test_a_deleted_record_is_reported_missing_and_kept_in_the_library(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    record_of(tmp_path, "smith2020").unlink()

    report = manager.reconcile()

    assert [finding.reference_id for finding in report.missing] == [created.id]
    assert not report.clean
    assert manager.find("widgets"), "the reference must not disappear with its file"


def test_a_file_without_metadata_is_reported_orphaned(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    stray = tmp_path / "loose" / RECORD_NAME
    stray.parent.mkdir()
    stray.write_text("title: something\n", encoding="utf-8")

    report = manager.reconcile()

    assert [finding.path for finding in report.orphaned] == [stray]
    assert stray.exists(), "an orphan is reported, never removed"


def test_a_record_changed_outside_the_tool_is_reported_and_reloaded(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    record = record_of(tmp_path, "smith2020")
    document = yaml.safe_load(record.read_text(encoding="utf-8"))
    document["title"] = "On Widgets (revised outside)"
    record.write_text(yaml.safe_dump(document), encoding="utf-8")

    report = manager.reconcile()

    assert len(report.changed) == 1
    assert manager.find("widgets")[0].fields["title"] == "On Widgets (revised outside)"


def test_a_record_the_index_does_not_know_is_adopted(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    dropped = tmp_path / "doe2021" / RECORD_NAME
    dropped.parent.mkdir()
    dropped.write_text(
        yaml.safe_dump(
            {
                "id": "11111111-1111-4111-8111-111111111111",
                "type": "article-journal",
                "citation-key": "doe2021",
                "title": "Widgets at Scale",
            }
        ),
        encoding="utf-8",
    )

    report = manager.reconcile()

    assert [finding.reference_id for finding in report.adopted] == [
        "11111111-1111-4111-8111-111111111111"
    ]
    assert not report.changed
    assert [reference.citation_key for reference in manager.find("scale")] == ["doe2021"]


def test_an_unreadable_file_is_orphaned_instead_of_raising(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    broken = tmp_path / "broken" / RECORD_NAME
    broken.parent.mkdir()
    broken.write_bytes(b"\xff\xfe not utf-8")

    report = manager.reconcile()

    assert [finding.path for finding in report.orphaned] == [broken]


def test_an_identity_edited_outside_the_tool_leaves_no_ghost(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    record = record_of(tmp_path, "smith2020")
    document = yaml.safe_load(record.read_text(encoding="utf-8"))
    document["id"] = "22222222-2222-4222-8222-222222222222"
    record.write_text(yaml.safe_dump(document), encoding="utf-8")

    manager.reconcile()

    assert [reference.id for reference in manager.find("widgets")] == [
        "22222222-2222-4222-8222-222222222222"
    ], "the stale identity must be gone"


def test_a_clean_library_reports_nothing_and_does_not_raise(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    report = manager.reconcile()

    assert report.total == 0
    assert report.clean


def test_an_empty_library_reconciles_to_an_empty_report(tmp_path: Path) -> None:
    assert ReferenceManager(tmp_path).reconcile().clean


def test_rebuilding_the_index_restores_the_same_references(tmp_path: Path) -> None:
    first = ReferenceManager(tmp_path)
    created = first.add(WIDGETS, type="article-journal", key="smith2020")

    rebuilt = ReferenceManager(tmp_path)

    assert [reference.id for reference in rebuilt.find("widgets")] == [created.id]
    assert rebuilt.reconcile().clean
