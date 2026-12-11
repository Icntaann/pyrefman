"""The organizing collaborator's own contract.

The subject is ``use_cases.organizing.Organizing`` driven through the context it is given,
not the façade: ``ReferenceManager.check`` and ``organize`` are covered by the façade
suites, and a test through them could not say which question answered which finding.
"""

from __future__ import annotations

from pathlib import Path

from support import WIDGETS, context_at

from pyrefman.adapters import DefaultLayout
from pyrefman.core.conformance import SearchStatus
from pyrefman.core.keys import default_key
from pyrefman.plugins import Registry
from pyrefman.ports import SearchStatusProvider
from pyrefman.use_cases.context import LibraryContext
from pyrefman.use_cases.organizing import Organizing
from pyrefman.use_cases.records import Records


def drifted(tmp_path: Path) -> tuple[LibraryContext, Path, Path]:
    """A record stored under one layout, read back under another that names it by key."""
    root = tmp_path / "library"
    first = context_at(root)
    reference = Records(first).add(WIDGETS, key="smith2020")
    assert reference is not None
    stored_at = first.repository.path_of(reference)
    assert stored_at is not None

    second = context_at(root, layout=DefaultLayout(root, pattern="{key}"))
    relocated = second.repository.find_by_key("smith2020")
    assert relocated is not None
    return second, stored_at, second.layout.record_for(relocated)


def test_a_record_off_its_layout_is_reported_as_misplaced(tmp_path: Path) -> None:
    context, stored_at, expected = drifted(tmp_path)
    reference = context.repository.find_by_key("smith2020")
    assert reference is not None

    report = Organizing(context).check()

    assert [(finding.reference_id, finding.reason) for finding in report.misplaced] == [
        (reference.id, "record")
    ]
    assert (report.misplaced[0].actual, report.misplaced[0].expected) == (stored_at, expected)


def test_organizing_moves_the_record_onto_the_layout_in_force(tmp_path: Path) -> None:
    context, stored_at, expected = drifted(tmp_path)

    report = Organizing(context).organize()

    assert [(move.old, move.new) for move in report.moves] == [(stored_at, expected)]
    assert (expected.exists(), stored_at.exists()) == (True, False)


def test_a_dry_run_reports_the_move_and_leaves_the_record_where_it_is(tmp_path: Path) -> None:
    context, stored_at, expected = drifted(tmp_path)

    report = Organizing(context).organize(dry_run=True)

    assert [(move.old, move.new) for move in report.moves] == [(stored_at, expected)]
    assert (stored_at.exists(), expected.exists()) == (True, False)


def test_a_file_the_library_never_wrote_is_reported_as_unknown(tmp_path: Path) -> None:
    root = tmp_path / "library"
    context = context_at(root)
    reference = Records(context).add(WIDGETS, key="smith2020")
    assert reference is not None
    record = context.repository.path_of(reference)
    assert record is not None
    stray = record.parent / "notes.txt"
    stray.write_text("my own notes", encoding="utf-8")

    report = Organizing(context).check()

    assert report.unknown == [stray]


class BareRepository:
    """A repository that answers neither of the check's optional questions."""


class StatusRepository:
    """A repository that can say what answers a query, and knows no paths."""

    def search_status(self) -> SearchStatus:
        return SearchStatus(mode="text", current=False, problem="the index is behind")


def test_a_repository_that_cannot_answer_reports_no_search_status(tmp_path: Path) -> None:
    context = LibraryContext(
        layout=DefaultLayout(tmp_path / "library"),
        key_fn=default_key,
        unique_keys=True,
        registry=Registry(),
        importers=None,
        repository=BareRepository(),
    )

    report = Organizing(context).check()

    assert report.search is None
    assert report.total == 0


def test_without_search_status_capability_reports_none(tmp_path: Path) -> None:
    assert not isinstance(BareRepository(), SearchStatusProvider)
    assert isinstance(StatusRepository(), SearchStatusProvider)
    assert isinstance(context_at(tmp_path / "library").repository, SearchStatusProvider)


def test_a_repository_that_declares_the_capability_is_asked(tmp_path: Path) -> None:
    context = LibraryContext(
        layout=DefaultLayout(tmp_path / "library"),
        key_fn=default_key,
        unique_keys=True,
        registry=Registry(),
        importers=None,
        repository=StatusRepository(),
    )

    report = Organizing(context).check()

    assert report.search == SearchStatus(mode="text", current=False, problem="the index is behind")
    assert report.total == 0
