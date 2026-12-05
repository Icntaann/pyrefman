"""The Crossref response becomes CSL; failures come back as reasons, not exceptions."""

from __future__ import annotations

import urllib.error
from pathlib import Path
from typing import Any

from pyrefman_crossref import CrossrefResolver, to_csl

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

MESSAGE = {
    "DOI": "10.1038/nphys1170",
    "type": "journal-article",
    "title": ["Measured measurement"],
    "author": [
        {"given": "Markus", "family": "Aspelmeyer", "sequence": "first", "affiliation": []},
        {"given": "Anton", "family": "Zeilinger", "sequence": "additional"},
    ],
    "issued": {"date-parts": [[2009, 1]]},
    "container-title": ["Nature Physics"],
    "page": "11-12",
    "volume": "5",
    "issue": "1",
    "publisher": "Springer Science and Business Media LLC",
    "ISSN": ["1745-2473", "1745-2481"],
    "URL": "https://doi.org/10.1038/nphys1170",
}


def fake_fetch(message: dict[str, Any] | None = None, error: Exception | None = None):
    def fetch(url: str) -> dict[str, Any]:
        if error is not None:
            raise error
        return message or {}

    return fetch


# --- translation -------------------------------------------------------------


def test_a_journal_article_becomes_csl_fields() -> None:
    fields = to_csl(MESSAGE)

    assert fields["title"] == "Measured measurement"
    assert fields["container-title"] == "Nature Physics"
    assert fields["type"] == "article-journal"
    assert fields["DOI"] == "10.1038/nphys1170"
    assert fields["issued"] == {"date-parts": [[2009, 1]]}
    assert fields["page"] == "11-12"
    assert fields["ISSN"] == "1745-2473"


def test_authors_become_csl_names_without_crossref_bookkeeping() -> None:
    fields = to_csl(MESSAGE)

    assert fields["author"] == [
        {"family": "Aspelmeyer", "given": "Markus"},
        {"family": "Zeilinger", "given": "Anton"},
    ]


def test_a_chapter_keeps_its_own_type() -> None:
    fields = to_csl({"type": "book-chapter", "title": ["A Chapter"]})

    assert fields["type"] == "chapter"


def test_an_unknown_type_falls_back_to_article() -> None:
    fields = to_csl({"type": "something-new"})

    assert fields["type"] == "article"


# --- failure -----------------------------------------------------------------


def test_an_unknown_doi_is_a_reason_not_an_exception() -> None:
    resolver = CrossrefResolver(fetch=fake_fetch(error=LookupError("Crossref does not know it")))

    fields, error = resolver.resolve("10.9999/missing")

    assert fields is None
    assert "does not know" in error


def test_an_unreachable_api_is_a_reason_not_an_exception() -> None:
    resolver = CrossrefResolver(fetch=fake_fetch(error=urllib.error.URLError("offline")))

    fields, error = resolver.resolve("10.1038/nphys1170")

    assert fields is None
    assert "unreachable" in error


def test_a_resolved_doi_reports_no_error() -> None:
    fields, error = CrossrefResolver(fetch=fake_fetch(MESSAGE)).resolve("10.1038/nphys1170")

    assert error is None
    assert fields is not None and fields["title"] == "Measured measurement"


# --- through the library -----------------------------------------------------


def test_the_plugin_creates_a_reference_through_the_api(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("resolvers", CrossrefResolver(fetch=fake_fetch(MESSAGE)))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="10.1038/nphys1170", type="article-journal")

    assert reference is not None
    assert reference.title == "Measured measurement"
    assert reference.type == "article-journal"
    assert reference.provenance["title"]["source"] == "crossref"


def test_a_failed_lookup_creates_nothing(tmp_path: Path) -> None:
    registry = Registry()
    registry.register(
        "resolvers", CrossrefResolver(fetch=fake_fetch(error=LookupError("unknown DOI")))
    )
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    assert manager.add(identifier="10.9999/missing") is None
    assert manager.find("") == []


def test_the_entry_point_announces_the_resolver() -> None:
    from importlib.metadata import entry_points

    names = [entry.name for entry in entry_points(group="pyrefman.resolvers")]

    assert "crossref" in names


def test_the_resolver_answers_for_dois_only() -> None:
    assert CrossrefResolver().schemes == ("doi",)
