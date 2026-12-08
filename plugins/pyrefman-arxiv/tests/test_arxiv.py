"""An arXiv result becomes CSL, and failures come back as reasons."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import arxiv
from pyrefman_arxiv import ArxivResolver, arxiv_kind, to_csl

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

PUBLISHED = dt.datetime(2021, 1, 1, 18, 0, tzinfo=dt.UTC)


def make_result(**overrides: Any) -> arxiv.Result:
    values = {
        "entry_id": "http://arxiv.org/abs/2101.00001v2",
        "updated": PUBLISHED,
        "published": PUBLISHED,
        "title": "A Study of Widgets",
        "authors": [arxiv.Result.Author("Jane Smith"), arxiv.Result.Author("John Doe")],
        "summary": "Abstract text.",
        "journal_ref": None,
        "doi": None,
        "primary_category": "cs.DL",
        "categories": ["cs.DL"],
    }
    values.update(overrides)
    return arxiv.Result(**values)


def fake_fetch(result: arxiv.Result | None = None, error: Exception | None = None):
    def fetch(identifier: str) -> arxiv.Result:
        if error is not None:
            raise error
        return result if result is not None else make_result()

    return fetch


def test_a_preprint_becomes_csl_fields() -> None:
    fields = to_csl(make_result())

    assert fields["title"] == "A Study of Widgets"
    assert fields["issued"] == {"date-parts": [[2021, 1, 1]]}
    assert fields["URL"] == "http://arxiv.org/abs/2101.00001v2"
    assert fields["type"] == "article", "posted-content is a Crossref type, not a CSL one"


def test_the_identifier_travels_in_the_records_own_slot() -> None:
    fields = to_csl(make_result())

    assert fields["custom"] == {"identifiers": {"arXiv": "2101.00001"}}


def test_a_journal_reference_makes_it_an_article() -> None:
    fields = to_csl(make_result(journal_ref="Phys. Rev. Lett. 126, 061102"))

    assert fields["note"] == "Phys. Rev. Lett. 126, 061102", "free text, not a container title"
    assert "container-title" not in fields
    assert fields["type"] == "article-journal"


def test_a_published_doi_is_kept() -> None:
    assert to_csl(make_result(doi="10.1103/PhysRevLett.126.061102"))["DOI"] == (
        "10.1103/PhysRevLett.126.061102"
    )


def test_hard_wrapped_titles_are_flattened() -> None:
    fields = to_csl(make_result(title="A very long title\n  wrapped over two lines"))

    assert fields["title"] == "A very long title wrapped over two lines"


def test_authors_stay_literal_names() -> None:
    fields = to_csl(make_result(authors=[arxiv.Result.Author("Jane van der Waals")]))

    assert fields["author"] == [{"literal": "Jane van der Waals"}]


def test_an_unknown_identifier_is_a_reason_not_an_exception() -> None:
    fields, error = ArxivResolver(fetch=fake_fetch(error=StopIteration())).resolve("2101.99999")

    assert fields is None
    assert "no entry" in (error or "")


def test_an_http_error_reports_its_status() -> None:
    failure = arxiv.HTTPError("http://export.arxiv.org", 0, 503)

    fields, error = ArxivResolver(fetch=fake_fetch(error=failure)).resolve("2101.00001")

    assert fields is None
    assert "503" in (error or "")


def test_an_unexpected_error_is_a_reason_not_an_exception() -> None:
    fields, error = ArxivResolver(fetch=fake_fetch(error=RuntimeError("boom"))).resolve(
        "2101.00001"
    )

    assert fields is None
    assert "boom" in (error or "")


def test_the_plugin_creates_a_reference_through_the_api(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", arxiv_kind())
    registry.register("resolvers", ArxivResolver(fetch=fake_fetch()))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="arXiv:2101.00001")

    assert reference is not None
    assert reference.title == "A Study of Widgets"
    assert reference.identifiers() == [("arxiv", "2101.00001")]
    assert reference.provenance["title"]["source"] == "arxiv"


def test_two_preprints_from_arxiv_fold_into_one(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", arxiv_kind())
    registry.register("resolvers", ArxivResolver(fetch=fake_fetch()))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    first = manager.add(identifier="arXiv:2101.00001")
    second = manager.add(identifier="arXiv:2101.00001")

    assert first is not None and second is not None
    assert second.id == first.id


def test_a_failed_lookup_creates_nothing(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", arxiv_kind())
    registry.register("resolvers", ArxivResolver(fetch=fake_fetch(error=StopIteration())))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    assert manager.add(identifier="arXiv:2101.99999") is None
