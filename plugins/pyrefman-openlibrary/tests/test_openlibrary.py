"""A recorded Open Library answer becomes CSL; a miss names the source and the ISBN."""

from __future__ import annotations

import json
import urllib.error
from pathlib import Path
from typing import Any

from openlibrary_support import load, recorded
from pyrefman_isbn import isbn_kind
from pyrefman_openlibrary import OpenLibraryResolver

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

ISBN13 = "9780262033848"
ISBN10 = "0262033844"


def open_library(record: str = "ol-9780262033848.json") -> OpenLibraryResolver:
    return OpenLibraryResolver(fetch=recorded(record))


def test_a_recorded_answer_becomes_csl_fields() -> None:
    fields, error = open_library().resolve(ISBN13)

    assert error is None
    assert fields is not None
    assert fields["title"] == "Introduction to Algorithms"
    assert fields["author"] == [
        {"literal": "Thomas H. Cormen"},
        {"literal": "Charles E. Leiserson"},
        {"literal": "Ronald L. Rivest"},
        {"literal": "Clifford Stein"},
    ]
    assert fields["publisher"] == "The MIT Press"
    assert fields["publisher-place"] == "Cambridge, MA, USA"
    assert fields["issued"] == {"date-parts": [[2009]]}
    assert fields["number-of-pages"] == "1292"
    assert fields["ISBN"] == ISBN13


def test_an_unknown_isbn_is_an_error_naming_open_library_and_the_isbn() -> None:
    resolver = OpenLibraryResolver(fetch=lambda url: {})

    fields, error = resolver.resolve("9780262099998")

    assert fields is None
    assert error == "Open Library has no record for ISBN 9780262099998"


def test_both_isbn_spellings_are_kept() -> None:
    fields, _ = open_library().resolve(ISBN13)

    assert fields is not None
    assert fields["ISBN"] == ISBN13
    assert fields["custom"] == {"identifiers": {"ISBN": ISBN10}}


def test_a_ten_digit_request_is_converted_instead_of_trusting_the_record() -> None:
    # The recorded record for The Pragmatic Programmer carries an isbn_13 that fails the
    # checksum; the resolver derives the twin from the requested value instead.
    fields, error = open_library("ol-020161622X.json").resolve("020161622X")

    assert error is None
    assert fields is not None
    assert fields["title"] == "The Pragmatic Programmer"
    assert fields["ISBN"] == "9780201616224"
    assert fields["custom"] == {"identifiers": {"ISBN": "020161622X"}}


def test_the_resolver_asks_the_documented_url_for_the_canonical_isbn() -> None:
    seen: list[str] = []

    def fetch(url: str) -> Any:
        seen.append(url)
        return load("ol-9780262033848.json")

    OpenLibraryResolver(fetch=fetch).resolve(ISBN10)

    assert seen == [
        "https://openlibrary.org/api/books?bibkeys=ISBN:9780262033848&format=json&jscmd=data"
    ]


def test_a_value_that_is_not_an_isbn_is_a_reason_not_an_exception() -> None:
    fields, error = OpenLibraryResolver().resolve("978026203384X")

    assert fields is None
    assert "invalid ISBN" in (error or "")


def test_a_front_end_refusal_is_reported_with_its_status() -> None:
    def refuse(url: str) -> Any:
        raise urllib.error.HTTPError(url, 400, "Bad Request", {}, None)

    fields, error = OpenLibraryResolver(fetch=refuse).resolve(ISBN13)

    assert fields is None
    assert "Open Library" in (error or "")
    assert "400" in (error or "")
    assert ISBN13 in (error or "")


def test_a_timeout_is_a_reason_not_an_exception() -> None:
    resolver = OpenLibraryResolver(fetch=recorded(error=TimeoutError("timed out")))

    fields, error = resolver.resolve(ISBN13)

    assert fields is None
    assert "unusable answer" in (error or "")


def test_a_malformed_body_is_a_reason_not_an_exception() -> None:
    resolver = OpenLibraryResolver(fetch=recorded(error=json.JSONDecodeError("x", "", 0)))

    fields, error = resolver.resolve(ISBN13)

    assert fields is None
    assert "unusable answer" in (error or "")


def test_a_body_that_is_not_an_object_is_an_unexpected_record() -> None:
    fields, error = OpenLibraryResolver(fetch=lambda url: []).resolve(ISBN13)

    assert fields is None
    assert "unexpected record" in (error or "")


def test_a_record_without_a_title_names_the_isbn() -> None:
    answer = {f"ISBN:{ISBN13}": {"title": "   "}}

    fields, error = OpenLibraryResolver(fetch=lambda url: answer).resolve(ISBN13)

    assert fields is None
    assert error == f"Open Library has no title for ISBN {ISBN13}"


# --- the class contract ------------------------------------------------------


def test_the_resolver_states_its_provenance_scheme_and_priority() -> None:
    assert OpenLibraryResolver.name == "isbn-openl", "provenance says which resolver answered"
    assert OpenLibraryResolver.schemes == ("isbn",)
    assert OpenLibraryResolver.priority == 10, "the first of the ISBN sources"


def test_the_entry_point_yields_a_working_resolver() -> None:
    from importlib.metadata import entry_points

    found = {entry.name: entry for entry in entry_points(group="pyrefman.resolvers")}
    resolver = found["openlibrary"].load()()

    assert resolver.schemes == ("isbn",)
    assert resolver.name == "isbn-openl"


def test_the_package_depends_on_the_kind_owner_and_registers_no_kind() -> None:
    from importlib.metadata import entry_points, metadata

    requires = metadata("pyrefman-openlibrary").get_all("Requires-Dist") or []
    assert any(
        requirement.split(";")[0].split(">")[0].split("=")[0].strip() == "pyrefman-isbn"
        for requirement in requires
    ), "the ISBN kind and its arithmetic belong to pyrefman-isbn (ADR-0014)"
    assert "openlibrary" not in {entry.name for entry in entry_points(group="pyrefman.identifiers")}


# --- through the library -----------------------------------------------------


def test_provenance_names_the_resolver_that_answered(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", isbn_kind())
    registry.register("resolvers", open_library())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier=f"isbn:{ISBN13}")

    assert reference is not None
    assert reference.title == "Introduction to Algorithms"
    assert reference.provenance["title"]["origin"] == "isbn-openl"
    assert reference.identifiers() == [("isbn", ISBN13), ("isbn", ISBN10)]


def test_a_failed_lookup_creates_nothing(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", isbn_kind())
    registry.register("resolvers", OpenLibraryResolver(fetch=lambda url: {}))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    assert manager.add(identifier="isbn:9780262099998") is None
    assert manager.find("Introduction to Algorithms") == []
