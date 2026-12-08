"""A DOI resolves through doi.org, whichever agency registered it."""

from __future__ import annotations

import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path
from typing import Any, Self

import pytest
from pyrefman_doi import DoiResolver, doi_kind, to_csl

from pyrefman import ReferenceManager
from pyrefman.core.resolution import Identifier, find_identifiers
from pyrefman.plugins import Registry

#: doi.org's answer for 10.1038/nphys1170, trimmed to the CSL-JSON view.
CROSSREF = {
    "publisher": "Springer Science and Business Media LLC",
    "issue": "1",
    "published-print": {"date-parts": [[2009, 1]]},
    "DOI": "10.1038/nphys1170",
    "type": "journal-article",
    "page": "11-12",
    "source": "Crossref",
    "title": "Measured measurement",
    "volume": "5",
    "author": [
        {
            "given": "Markus",
            "family": "Aspelmeyer",
            "sequence": "first",
            "affiliation": [],
            "role": [{"vocabulary": "crossref", "role": "author"}],
        }
    ],
    "container-title": "Nature Physics",
    "language": "en",
    "subtitle": [],
    "issued": {"date-parts": [[2009, 1]]},
    "URL": "http://dx.doi.org/10.1038/nphys1170",
    "ISSN": ["1745-2473", "1745-2481"],
    "container-title-short": "Nature Phys",
    "published": {"date-parts": [[2009, 1]]},
}

#: doi.org's answer for 10.5281/zenodo.24969117, the DataCite crosscite view.
DATACITE = {
    "type": "article-journal",
    "id": "https://doi.org/10.5281/zenodo.24969117",
    "author": [{"family": "Montgomery", "given": "Daland"}],
    "issued": {"date-parts": [[2026, 12, 8]]},
    "container-title": "Zenodo",
    "DOI": "10.5281/ZENODO.24969117",
    "publisher": "Zenodo",
    "title": "More fun with gemini and now even Chat GPT!",
    "URL": "https://zenodo.org/doi/10.5281/zenodo.24969117",
    "copyright": "Creative Commons Attribution Non Commercial No Derivatives 4.0 International",
}

ZENODO_DOI = "10.5281/zenodo.24969117"


def fake_fetch(document: Any = None, error: Exception | None = None):
    def fetch(url: str) -> Any:
        if error is not None:
            raise error
        return DATACITE if document is None else document

    return fetch


def kind_registry() -> Registry:
    registry = Registry()
    registry.register("identifiers", doi_kind())
    return registry


# --- the kind ----------------------------------------------------------------


def test_parse_finds_the_doi_kind_the_package_registers() -> None:
    parsed = Identifier.parse("10.1038/nphys1170")

    assert parsed == Identifier(scheme="doi", value="10.1038/nphys1170")


@pytest.mark.parametrize(
    "text",
    [
        "10.1038/nphys1170",
        "doi:10.1038/nphys1170",
        "DOI:10.1038/nphys1170",
        "https://doi.org/10.1038/nphys1170",
        "http://dx.doi.org/10.1038/nphys1170",
    ],
)
def test_the_kind_accepts_every_spelling_the_core_accepted(text: str) -> None:
    parsed = Identifier.parse(text, registry=kind_registry())

    assert parsed == Identifier(scheme="doi", value="10.1038/nphys1170")


@pytest.mark.parametrize("text", ["doi:not-a-doi", "10.123/x", "https://dx.doi.org/10.1038/x"])
def test_the_kind_refuses_what_is_not_a_doi_in_a_known_spelling(text: str) -> None:
    assert Identifier.parse(text, registry=kind_registry()) is None


@pytest.mark.parametrize("punctuation", [".", ",", ";", ")", '"'])
def test_find_identifiers_strips_sentence_punctuation(punctuation: str) -> None:
    found = find_identifiers(f"See doi:10.1038/nphys1170{punctuation}", registry=kind_registry())

    assert found == [Identifier(scheme="doi", value="10.1038/nphys1170")]


def test_find_identifiers_finds_a_doi_in_prose() -> None:
    found = find_identifiers("See doi:10.1038/nphys1170 for details", registry=kind_registry())

    assert found == [Identifier(scheme="doi", value="10.1038/nphys1170")]


# --- translation -------------------------------------------------------------


def test_a_datacite_record_becomes_csl_fields() -> None:
    fields = to_csl(DATACITE, ZENODO_DOI)

    assert fields == {
        "title": "More fun with gemini and now even Chat GPT!",
        "container-title": "Zenodo",
        "publisher": "Zenodo",
        "DOI": ZENODO_DOI,
        "URL": "https://zenodo.org/doi/10.5281/zenodo.24969117",
        "author": [{"family": "Montgomery", "given": "Daland"}],
        "issued": {"date-parts": [[2026, 12, 8]]},
        "type": "article-journal",
    }


def test_a_crossref_transform_record_has_its_type_mapped() -> None:
    fields = to_csl(CROSSREF, "10.1038/nphys1170")

    assert fields["type"] == "article-journal"
    assert fields["title"] == "Measured measurement"
    assert fields["container-title"] == "Nature Physics"
    assert fields["volume"] == "5"
    assert fields["issue"] == "1"
    assert fields["page"] == "11-12"
    assert fields["ISSN"] == "1745-2473"
    assert fields["container-title-short"] == "Nature Phys"
    assert fields["language"] == "en"


def test_crossref_author_bookkeeping_is_not_forwarded() -> None:
    fields = to_csl(CROSSREF, "10.1038/nphys1170")

    assert fields["author"] == [{"family": "Aspelmeyer", "given": "Markus"}]


def test_the_library_owned_id_is_not_forwarded() -> None:
    fields = to_csl(DATACITE, ZENODO_DOI)

    assert "id" not in fields
    assert "copyright" not in fields, "not a CSL-JSON field"


def test_the_callers_doi_spelling_wins_over_the_agencys_echo() -> None:
    fields = to_csl(DATACITE, ZENODO_DOI)

    assert fields["DOI"] == ZENODO_DOI, "DataCite echoes it upper-cased"


def test_the_first_date_present_is_the_one_used() -> None:
    fields = to_csl(
        {
            "title": "X",
            "issued": {"date-parts": [[2026, 12, 8]]},
            "published-print": {"date-parts": [[1999]]},
        }
    )

    assert fields["issued"] == {"date-parts": [[2026, 12, 8]]}


def test_a_record_without_a_title_carries_no_title() -> None:
    assert "title" not in to_csl({"type": "article-journal"})


# --- the resolver ------------------------------------------------------------


def test_a_datacite_doi_resolves_into_csl_fields() -> None:
    resolver = DoiResolver(fetch=fake_fetch())

    fields, error = resolver.resolve(ZENODO_DOI)

    assert error is None
    assert fields is not None
    assert fields["title"] == "More fun with gemini and now even Chat GPT!"
    assert fields["DOI"] == ZENODO_DOI


def test_the_plugin_declares_its_identity_and_its_priority() -> None:
    resolver = DoiResolver()

    assert resolver.name == "doi"
    assert resolver.schemes == ("doi",)
    assert resolver.priority == 10, "the generic resolver is Crossref's fallback"


def test_an_unknown_doi_is_a_reason_naming_the_identifier() -> None:
    failure = urllib.error.HTTPError("url", 404, "Not Found", {}, None)  # type: ignore[arg-type]
    resolver = DoiResolver(fetch=fake_fetch(error=failure))

    fields, error = resolver.resolve("10.99999/doesnotexist")

    assert fields is None
    assert error == "doi.org answered 404 for 10.99999/doesnotexist"


def test_a_malformed_doi_is_reported_with_its_400() -> None:
    failure = urllib.error.HTTPError("url", 400, "Bad Request", {}, None)  # type: ignore[arg-type]
    resolver = DoiResolver(fetch=fake_fetch(error=failure))

    _, error = resolver.resolve("not a doi")

    assert error == "doi.org answered 400 for not a doi"


def test_an_unreachable_host_is_a_reason_not_an_exception() -> None:
    resolver = DoiResolver(fetch=fake_fetch(error=urllib.error.URLError("offline")))

    _, error = resolver.resolve("10.1038/nphys1170")

    assert "doi.org unreachable" in (error or "")


def test_a_timeout_is_a_reason_not_an_exception() -> None:
    resolver = DoiResolver(fetch=fake_fetch(error=TimeoutError("timed out")))

    _, error = resolver.resolve("10.1038/nphys1170")

    assert "doi.org sent an unusable answer" in (error or "")


def test_a_body_that_is_not_an_object_is_not_success() -> None:
    resolver = DoiResolver(fetch=fake_fetch(["not", "a", "record"]))

    fields, error = resolver.resolve("10.1038/nphys1170")

    assert fields is None
    assert error == "doi.org sent an unusable answer: not an object"


def test_a_body_without_a_title_is_not_success() -> None:
    resolver = DoiResolver(fetch=fake_fetch({"type": "article-journal"}))

    fields, error = resolver.resolve("10.1038/nphys1170")

    assert fields is None
    assert error == "doi.org has no title for 10.1038/nphys1170"


def test_a_200_that_is_a_web_page_is_not_success() -> None:
    resolver = DoiResolver(fetch=fake_fetch("<html><title>DOI Not Found</title></html>"))

    fields, error = resolver.resolve("10.1038/nphys1170")

    assert fields is None
    assert error == "doi.org sent an unusable answer: not an object"


def test_the_default_fetch_asks_for_csl_json_and_refuses_a_html_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, str | None] = {}

    class Page:
        headers = Message()
        headers["Content-Type"] = "text/html; charset=utf-8"
        status = 200
        reason = "OK"

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> bool:
            return False

        def read(self) -> bytes:
            return b"<html></html>"

    def answer(request: urllib.request.Request, timeout: float) -> Page:
        captured["accept"] = request.get_header("Accept")
        captured["user-agent"] = request.get_header("User-agent")
        return Page()

    monkeypatch.setattr(urllib.request, "urlopen", answer)

    _, error = DoiResolver().resolve("10.1038/nphys1170")

    assert captured["accept"] == "application/vnd.citationstyles.csl+json"
    assert (captured["user-agent"] or "").startswith("pyrefman-doi/")
    assert "https://github.com/Icntaann/pyrefman" in (captured["user-agent"] or "")
    assert error == "doi.org sent an unusable answer: doi.org answered text/html, not CSL JSON"


# --- through the library -----------------------------------------------------


def test_a_datacite_doi_becomes_a_reference_without_crossref(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", doi_kind())
    registry.register("resolvers", DoiResolver(fetch=fake_fetch()))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier=ZENODO_DOI)

    assert reference is not None
    assert reference.title == "More fun with gemini and now even Chat GPT!"
    assert reference.type == "article-journal"
    assert reference.fields["DOI"] == ZENODO_DOI
    assert reference.provenance["title"]["source"] == "doi"
    assert manager.last_resolution is not None
    assert manager.last_resolution.notes == (), "the DataCite id must not reach the model"


def test_a_doi_that_resolves_nowhere_creates_nothing(tmp_path: Path) -> None:
    failure = urllib.error.HTTPError("url", 404, "Not Found", {}, None)  # type: ignore[arg-type]
    registry = Registry()
    registry.register("identifiers", doi_kind())
    registry.register("resolvers", DoiResolver(fetch=fake_fetch(error=failure)))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    assert manager.add(identifier="10.99999/doesnotexist") is None
    assert manager.find("doesnotexist") == []
    assert manager.last_resolution is not None
    assert manager.last_resolution.error == "doi.org answered 404 for 10.99999/doesnotexist"


def test_the_entry_point_yields_a_working_resolver_and_kind() -> None:
    from importlib.metadata import entry_points

    resolvers = {entry.name: entry for entry in entry_points(group="pyrefman.resolvers")}
    kinds = {entry.name: entry for entry in entry_points(group="pyrefman.identifiers")}

    resolver = resolvers["doi"].load()()
    kind = kinds["doi"].load()()

    assert resolver.name == "doi"
    assert resolver.schemes == ("doi",)
    assert kind.scheme == "doi"
