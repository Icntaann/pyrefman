"""Google Books' recorded answer becomes CSL fields; a miss names the source and the ISBN."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path
from typing import Any, Self

import pytest
from pyrefman_googlebooks import GoogleBooksResolver
from pyrefman_isbn import isbn_kind

from pyrefman import ReferenceManager
from pyrefman.core.http import USER_AGENT
from pyrefman.plugins import Registry

FIXTURES = Path(__file__).resolve().parent / "fixtures"

#: The ISBN the recorded answer belongs to.
ISBN13 = "9781493905249"


def load(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def resolver_for(answer: Any = None) -> GoogleBooksResolver:
    recorded = load("gb-9781493905249.json") if answer is None else answer
    return GoogleBooksResolver(fetch=lambda url: recorded)


def test_a_recorded_volume_becomes_csl_fields() -> None:
    fields, error = resolver_for().resolve(ISBN13)

    assert error is None
    assert fields is not None
    assert fields["title"] == "Ecoregions: The Ecosystem Geography of the Oceans and Continents"


def test_the_volume_keeps_both_isbn_spellings_and_its_canonical_url() -> None:
    fields, error = resolver_for().resolve(ISBN13)

    assert error is None
    assert fields is not None
    assert fields["ISBN"] == ISBN13
    assert fields["custom"] == {"identifiers": {"ISBN": "1493905244"}}
    assert fields["URL"] == "https://play.google.com/store/books/details?id=fnG8BAAAQBAJ"


def test_the_volume_carries_author_publisher_date_and_pages() -> None:
    fields, error = resolver_for().resolve(ISBN13)

    assert error is None
    assert fields is not None
    assert fields["author"] == [{"literal": "Robert G. Bailey"}]
    assert fields["publisher"] == "Springer Science & Business Media"
    assert fields["issued"] == {"date-parts": [[2014, 4, 3]]}
    assert fields["number-of-pages"] == "180"
    assert fields["type"] == "book"


def test_an_unknown_isbn_is_an_error_string_naming_the_source_and_the_isbn() -> None:
    resolver = resolver_for({"kind": "books#volumes", "totalItems": 0})

    fields, error = resolver.resolve("9780262099998")

    assert fields is None
    assert error == "Google Books has no record for ISBN 9780262099998"


def test_a_ten_digit_request_asks_for_and_reports_the_thirteen_digit_isbn() -> None:
    asked: list[str] = []
    recorded = load("gb-9781493905249.json")

    def fetch(url: str) -> Any:
        asked.append(url)
        return recorded

    fields, error = GoogleBooksResolver(fetch=fetch).resolve("1493905244")

    assert error is None
    assert fields is not None
    assert asked == ["https://www.googleapis.com/books/v1/volumes?q=isbn:9781493905249"]
    assert fields["ISBN"] == ISBN13
    assert fields["custom"] == {"identifiers": {"ISBN": "1493905244"}}


def test_the_resolver_states_its_provenance_and_its_place_in_the_chain() -> None:
    resolver = GoogleBooksResolver(fetch=lambda url: {})

    assert resolver.name == "isbn-google"
    assert resolver.schemes == ("isbn",)
    assert resolver.priority == 20


# --- failure ---------------------------------------------------------------


def resolver_raising(error: Exception) -> GoogleBooksResolver:
    def fetch(url: str) -> Any:
        raise error

    return GoogleBooksResolver(fetch=fetch)


def test_a_rate_limit_is_reported_with_its_status() -> None:
    quota = urllib.error.HTTPError("url", 429, "Too Many Requests", {}, None)  # type: ignore[arg-type]

    fields, error = resolver_raising(quota).resolve(ISBN13)

    assert fields is None
    assert error == f"Google Books answered 429 for ISBN {ISBN13}"


def test_an_unreachable_service_is_a_reason_not_an_exception() -> None:
    _, error = resolver_raising(urllib.error.URLError("offline")).resolve(ISBN13)

    assert error == "Google Books unreachable: offline"


def test_a_read_timeout_is_a_reason_not_an_exception() -> None:
    _, error = resolver_raising(TimeoutError("timed out")).resolve(ISBN13)

    assert error == "Google Books sent an unusable answer: timed out"


def test_a_malformed_body_is_a_reason_not_an_exception() -> None:
    broken = json.JSONDecodeError("Expecting value", "", 0)

    _, error = resolver_raising(broken).resolve(ISBN13)

    assert error is not None
    assert error.startswith("Google Books sent an unusable answer: ")


def test_an_answer_that_is_not_an_object_is_an_unexpected_record() -> None:
    fields, error = resolver_for([]).resolve(ISBN13)

    assert fields is None
    assert error == "Google Books sent an unexpected record: the answer is not an object"


def test_a_volume_without_a_title_is_not_a_success() -> None:
    fields, error = resolver_for({"totalItems": 1, "items": [{"volumeInfo": {}}]}).resolve(ISBN13)

    assert fields is None
    assert error == f"Google Books has no title for ISBN {ISBN13}"


def test_a_value_that_is_not_an_isbn_never_reaches_the_service() -> None:
    def fetch(url: str) -> Any:
        raise AssertionError("no request belongs to an ISBN that fails its checksum")

    fields, error = GoogleBooksResolver(fetch=fetch).resolve("9780262099990")

    assert fields is None
    assert error == "invalid ISBN '9780262099990'"


def test_the_default_fetch_names_this_package_in_the_user_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, str | None] = {}

    class Body:
        headers = Message()
        headers["Content-Type"] = "application/json; charset=utf-8"
        status = 200
        reason = "OK"

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> bool:
            return False

        def read(self) -> bytes:
            return (FIXTURES / "gb-9781493905249.json").read_bytes()

    def answer(request: urllib.request.Request, timeout: float) -> Body:
        captured["accept"] = request.get_header("Accept")
        captured["user-agent"] = request.get_header("User-agent")
        return Body()

    monkeypatch.setattr(urllib.request, "urlopen", answer)

    fields, error = GoogleBooksResolver().resolve(ISBN13)

    assert error is None
    assert fields is not None
    assert fields["title"].startswith("Ecoregions")
    assert captured["accept"] == "application/json"
    assert captured["user-agent"] == USER_AGENT, "every resolver carries the shared one"


# --- through the library ----------------------------------------------------


def test_the_plugin_creates_a_reference_with_its_own_provenance(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", isbn_kind())
    registry.register("resolvers", resolver_for())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier=ISBN13, type="book")

    assert reference is not None
    assert reference.title == ("Ecoregions: The Ecosystem Geography of the Oceans and Continents")
    assert reference.provenance["title"]["source"] == "isbn-google"
    assert manager.last_resolution is not None
    assert manager.last_resolution.error is None


def test_a_lookup_that_finds_nothing_creates_nothing_and_says_why(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", isbn_kind())
    registry.register("resolvers", resolver_for({"totalItems": 0}))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="9780262099998", type="book")

    assert reference is None
    assert manager.last_resolution is not None
    assert manager.last_resolution.error == "Google Books has no record for ISBN 9780262099998"
