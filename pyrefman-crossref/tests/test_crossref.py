"""The Crossref response becomes CSL; failures come back as reasons, not exceptions."""

from __future__ import annotations

import json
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
        return message if message is not None else MESSAGE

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


def test_a_corporate_author_survives_as_a_literal_name() -> None:
    fields = to_csl({"title": ["A Report"], "author": [{"name": "World Health Organization"}]})

    assert fields["author"] == [{"literal": "World Health Organization"}]


def test_a_chapter_keeps_its_own_type() -> None:
    assert to_csl({"type": "book-chapter", "title": ["A Chapter"]})["type"] == "chapter"


def test_an_unknown_type_falls_back_to_article() -> None:
    assert to_csl({"type": "something-new", "title": ["X"]})["type"] == "article"


def test_an_online_only_date_is_used_when_nothing_else_is_there() -> None:
    fields = to_csl({"title": ["X"], "published-online": {"date-parts": [[2021, 5]]}})

    assert fields["issued"] == {"date-parts": [[2021, 5]]}


def test_an_abstract_is_not_copied_into_csl() -> None:
    fields = to_csl({"title": ["X"], "abstract": "<jats:p>raw xml</jats:p>"})

    assert "abstract" not in fields, "abstracts belong to an enricher, not the resolver"


# --- failure -----------------------------------------------------------------


def test_an_unknown_doi_is_a_reason_not_an_exception() -> None:
    resolver = CrossrefResolver(fetch=fake_fetch(error=LookupError("Crossref does not know it")))

    fields, error = resolver.resolve("10.9999/missing")

    assert fields is None
    assert "does not know" in (error or "")


def test_an_unreachable_api_is_a_reason_not_an_exception() -> None:
    resolver = CrossrefResolver(fetch=fake_fetch(error=urllib.error.URLError("offline")))

    _, error = resolver.resolve("10.1038/nphys1170")

    assert "unreachable" in (error or "")


def test_a_rate_limit_is_reported_with_its_status() -> None:
    failure = urllib.error.HTTPError("url", 429, "Too Many Requests", {}, None)  # type: ignore[arg-type]
    resolver = CrossrefResolver(fetch=fake_fetch(error=failure))

    _, error = resolver.resolve("10.1038/nphys1170")

    assert "429" in (error or "")


def test_a_read_timeout_is_a_reason_not_an_exception() -> None:
    resolver = CrossrefResolver(fetch=fake_fetch(error=TimeoutError("timed out")))

    _, error = resolver.resolve("10.1038/nphys1170")

    assert "unusable answer" in (error or "")


def test_a_malformed_body_is_a_reason_not_an_exception() -> None:
    resolver = CrossrefResolver(fetch=fake_fetch(error=json.JSONDecodeError("x", "", 0)))

    _, error = resolver.resolve("10.1038/nphys1170")

    assert "unusable answer" in (error or "")


def test_a_record_without_a_title_is_not_a_success() -> None:
    resolver = CrossrefResolver(fetch=fake_fetch({"DOI": "10.1038/nphys1170"}))

    fields, error = resolver.resolve("10.1038/nphys1170")

    assert fields is None
    assert "no title" in (error or "")


def test_the_requested_identifier_is_always_in_the_result() -> None:
    resolver = CrossrefResolver(fetch=fake_fetch({"title": ["X"], "type": "journal-article"}))

    fields, _ = resolver.resolve("10.1038/nphys1170")

    assert fields is not None
    assert fields["DOI"] == "10.1038/nphys1170", "without it, duplicate detection falls to titles"


# --- through the library -----------------------------------------------------


def test_the_plugin_creates_a_reference_through_the_api(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("resolvers", CrossrefResolver(fetch=fake_fetch()))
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
    assert manager.find("missing") == []


def test_the_entry_point_yields_a_working_resolver() -> None:
    from importlib.metadata import entry_points

    found = {entry.name: entry for entry in entry_points(group="pyrefman.resolvers")}
    resolver = found["crossref"].load()()

    assert resolver.schemes == ("doi",)
    assert resolver.name == "crossref"


def test_the_resolver_answers_for_dois_only() -> None:
    assert CrossrefResolver().schemes == ("doi",)
