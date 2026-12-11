"""check() reports conformance; organize() repairs it. Neither guesses."""

from __future__ import annotations

from pathlib import Path

import pytest

from pyrefman import ReferenceManager
from pyrefman.adapters import DefaultLayout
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
    second.organize()

    assert second.check().clean
    assert (tmp_path / "2020-smith2020" / "2020-smith2020.pdf").exists()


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
