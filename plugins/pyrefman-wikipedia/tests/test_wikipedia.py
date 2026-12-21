"""A recorded Wikidata answer becomes CSL fields, and a miss names Wikipedia and the ISBN."""

from __future__ import annotations

import urllib.error
from pathlib import Path
from typing import Any

from pyrefman_isbn import isbn_kind
from pyrefman_wikipedia import USER_AGENT, WikipediaResolver
from wikipedia_support import fixed_fetch, load

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

ISBN13 = "9780262033848"
ISBN10 = "0262033844"


def wikipedia(edition: Any = None, related: Any = None, search: Any = None) -> WikipediaResolver:
    return WikipediaResolver(
        fetch=fixed_fetch(
            {
                "query.wikidata.org": search or load("wd-search-9780262033848.json"),
                "Q1141518": related or load("wd-related.json"),
                "Q110418801": edition or load("wd-entity-Q110418801.json"),
            }
        ),
    )


def test_the_recorded_item_becomes_csl_fields() -> None:
    fields, error = wikipedia().resolve(ISBN13)

    assert error is None
    assert fields is not None
    assert fields["title"] == "Introduction to Algorithms"
    assert fields["author"] == [
        {"literal": "Thomas H. Cormen"},
        {"literal": "Charles E. Leiserson"},
        {"literal": "Ron Rivest"},
        {"literal": "Clifford Stein"},
    ]
    assert fields["publisher"] == "The MIT Press"
    assert fields["issued"] == {"date-parts": [[2009]]}
    assert fields["ISBN"] == ISBN13
    assert fields["custom"] == {"identifiers": {"ISBN": ISBN10}}
    assert fields["URL"] == "https://en.wikipedia.org/wiki/Introduction_to_Algorithms"
    assert fields["type"] == "book"


def test_an_isbn_no_item_carries_is_an_error_naming_wikipedia_and_the_isbn() -> None:
    resolver = WikipediaResolver(
        fetch=fixed_fetch(
            {"query.wikidata.org": {"head": {"vars": ["item"]}, "results": {"bindings": []}}}
        ),
    )

    fields, error = resolver.resolve("9780262099998")

    assert fields is None
    assert error == "Wikipedia has no record for ISBN 9780262099998"


def test_a_ten_digit_request_reaches_the_same_book() -> None:
    fields, error = wikipedia().resolve(ISBN10)

    assert error is None
    assert fields is not None
    assert fields["ISBN"] == ISBN13


def test_a_value_that_is_not_an_isbn_is_a_reason_not_an_exception() -> None:
    fields, error = WikipediaResolver().resolve("978026203384X")

    assert fields is None
    assert error == "invalid ISBN '978026203384X'"


def test_an_item_without_a_title_is_an_error_naming_the_isbn() -> None:
    answer = load("wd-entity-Q110418801.json")
    answer["entities"]["Q110418801"]["claims"].pop("P1476")
    answer["entities"]["Q110418801"]["labels"] = {}

    fields, error = wikipedia(edition=answer).resolve(ISBN13)

    assert fields is None
    assert error == f"Wikipedia has no title for ISBN {ISBN13}"


def test_an_http_status_is_an_error_naming_wikipedia_the_status_and_the_isbn() -> None:
    def refuse(url: str) -> Any:
        raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)

    fields, error = WikipediaResolver(fetch=refuse).resolve(ISBN13)

    assert fields is None
    assert error == f"Wikipedia answered 429 for ISBN {ISBN13}"


def test_a_timeout_is_an_error_naming_wikipedia_and_the_isbn() -> None:
    def slow(url: str) -> Any:
        raise TimeoutError("timed out")

    fields, error = WikipediaResolver(fetch=slow).resolve(ISBN13)

    assert fields is None
    assert error == "Wikipedia sent an unusable answer: timed out"


def test_a_body_that_is_not_an_object_is_an_error_not_an_exception() -> None:
    resolver = WikipediaResolver(fetch=lambda url: ["not", "an", "object"])

    fields, error = resolver.resolve(ISBN13)

    assert fields is None
    assert error == "Wikipedia sent an unexpected record: the search answer is not an object"


def test_provenance_names_the_resolver_that_answered(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", isbn_kind())
    registry.register("resolvers", wikipedia())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier=f"isbn:{ISBN13}")

    assert reference is not None
    assert reference.provenance["title"]["origin"] == "isbn-wikipedia"
    assert reference.identifiers() == [("isbn", ISBN13), ("isbn", ISBN10)]


def test_the_resolver_states_its_contract() -> None:
    resolver = WikipediaResolver()

    assert resolver.name == "isbn-wikipedia"
    assert resolver.schemes == ("isbn",)
    assert resolver.priority == 30


def test_the_user_agent_names_the_package_and_a_contact() -> None:
    assert USER_AGENT.startswith("pyrefman-wikipedia/")
    assert "+https://" in USER_AGENT
