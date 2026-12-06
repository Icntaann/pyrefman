"""The index remembers across runs without becoming a second truth."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from pyrefman import ReferenceManager
from pyrefman.adapters import INDEX_NAME, RECORD_NAME

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


def record_of(root: Path, key: str) -> Path:
    """Find a record by the key inside it — directories are named by identity now."""
    for path in root.rglob(RECORD_NAME):
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        if document.get("citation-key") == key:
            return path
    raise AssertionError(f"no record for {key}")


def test_deleting_a_record_between_runs_is_reported_missing(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    path = record_of(tmp_path, "smith2020")

    path.unlink()  # nothing is open: the file simply disappears

    report = ReferenceManager(tmp_path).reconcile()

    assert [finding.reference_id for finding in report.missing] == [created.id]
    assert report.missing[0].path == path


def test_editing_a_record_between_runs_is_reported_changed(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    path = record_of(tmp_path, "smith2020")

    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    document["title"] = "On Widgets (edited elsewhere)"
    path.write_text(yaml.safe_dump(document), encoding="utf-8")

    reopened = ReferenceManager(tmp_path)
    report = reopened.reconcile()

    assert len(report.changed) == 1
    assert reopened.find("widgets")[0].title == "On Widgets (edited elsewhere)"


def test_a_record_added_elsewhere_is_adopted(tmp_path: Path) -> None:
    ReferenceManager(tmp_path).add(WIDGETS, type="article-journal", key="smith2020")
    elsewhere = tmp_path / "doe2021" / RECORD_NAME
    elsewhere.parent.mkdir()
    elsewhere.write_text(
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

    report = ReferenceManager(tmp_path).reconcile()

    assert [finding.reference_id for finding in report.adopted] == [
        "11111111-1111-4111-8111-111111111111"
    ]


def test_a_consistent_library_reports_nothing(tmp_path: Path) -> None:
    ReferenceManager(tmp_path).add(WIDGETS, type="article-journal", key="smith2020")

    assert ReferenceManager(tmp_path).reconcile().total == 0


def test_a_merged_away_reference_is_not_reported_missing_forever(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.add(
        {"title": "Widgets, extended", "DOI": "10.1234/widgets"},
        type="article-journal",
        key="smith-extended",
    )

    manager.merge("smith2020", "smith-extended")

    assert ReferenceManager(tmp_path).reconcile().total == 0


def test_a_library_can_be_moved_without_reporting_itself_lost(tmp_path: Path) -> None:
    original = tmp_path / "original"
    ReferenceManager(original).add(WIDGETS, type="article-journal", key="smith2020")
    moved = tmp_path / "moved"
    original.rename(moved)

    report = ReferenceManager(moved).reconcile()

    assert report.missing == [], "the cache holds paths relative to the library"


def test_a_corrupt_cache_costs_a_round_of_reports_not_a_crash(tmp_path: Path) -> None:
    ReferenceManager(tmp_path).add(WIDGETS, type="article-journal", key="smith2020")
    for cache in tmp_path.glob(".refman*"):
        cache.unlink()
    (tmp_path / INDEX_NAME).write_text('{"not": "an entry", "either": 7}', encoding="utf-8")

    report = ReferenceManager(tmp_path).reconcile()

    assert report.total == 1, "the record reads as adopted once, then the cache is rebuilt"


def test_losing_the_cache_costs_only_a_round_of_reports(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    for cache in tmp_path.glob(".refman*"):
        cache.unlink()

    first = ReferenceManager(tmp_path).reconcile()
    second = ReferenceManager(tmp_path).reconcile()

    assert first.total == 1, "one adoption report, because the cache knew nothing"
    assert second.total == 0, "and the rebuilt cache settles"


def test_the_cache_lives_with_the_library_and_stores_relative_paths(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.reconcile()  # folds the journal into the index file

    stored = json.loads((tmp_path / INDEX_NAME).read_text(encoding="utf-8"))

    (entry,) = stored.values()
    assert entry["path"].endswith("/refman.csl.yaml")
    assert not entry["path"].startswith("/"), "relative to the library root"
