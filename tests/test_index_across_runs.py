"""A deleted record is visible on the next run, not silently accepted."""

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


def record_of(root: Path, key: str) -> Path:
    for path in root.rglob(RECORD_NAME):
        if key in path.parent.name:
            return path
    raise AssertionError(f"no record for {key}")


def test_deleting_a_record_between_runs_is_reported_missing(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    path = record_of(tmp_path, "smith2020")

    # Nothing is open: the file simply disappears.
    path.unlink()

    reopened = ReferenceManager(tmp_path)
    report = reopened.reconcile()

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
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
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

    reopened = ReferenceManager(tmp_path)
    report = reopened.reconcile()

    assert [finding.reference_id for finding in report.adopted] == [
        "11111111-1111-4111-8111-111111111111"
    ]


def test_a_consistent_library_still_reports_nothing(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    assert ReferenceManager(tmp_path).reconcile().clean


def test_losing_the_cache_costs_only_a_round_of_reports(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    assert created is not None
    record_of(tmp_path, "smith2020").unlink()

    for cache in tmp_path.glob(".refman*.json"):
        cache.unlink()

    reopened = ReferenceManager(tmp_path)
    report = reopened.reconcile()

    assert report.missing == [], "without the cache there is nothing to compare against"
    assert not reopened.find("widgets"), "the record is still gone"
