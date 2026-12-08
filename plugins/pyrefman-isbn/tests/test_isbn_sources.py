"""Each source maps its own recorded answer, and a miss names the source and the ISBN."""

from __future__ import annotations

import urllib.error
from pathlib import Path
from typing import Any

import pytest
from isbn_support import fixed_fetch, load
from pyrefman_isbn import IsbnResolver, isbn_kind

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

ISBN13 = "9780262033848"
ISBN10 = "0262033844"


def open_library(record: str = "ol-9780262033848.json") -> IsbnResolver:
    return IsbnResolver(source="open-library", fetch=fixed_fetch({"openlibrary.org": load(record)}))


def google_books(record: Any = None) -> IsbnResolver:
    answer = load("gb-9781493905249.json") if record is None else record
    return IsbnResolver(source="google-books", fetch=fixed_fetch({"googleapis.com": answer}))


def wikipedia() -> IsbnResolver:
    return IsbnResolver(
        source="wikipedia",
        fetch=fixed_fetch(
            {
                "query.wikidata.org": load("wd-search-9780262033848.json"),
                "Q1141518": load("wd-related.json"),
                "Q110418801": load("wd-entity-Q110418801.json"),
            }
        ),
    )


def test_open_library_maps_title_authors_publisher_date_and_pages() -> None:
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
    assert fields["issued"] == {"date-parts": [[2009]]}
    assert fields["number-of-pages"] == "1292"
    assert fields["URL"] == ("http://openlibrary.org/books/OL23170657M/Introduction_to_Algorithms")
    assert fields["type"] == "book"


def test_open_library_keeps_both_isbn_spellings() -> None:
    fields, error = open_library().resolve(ISBN13)

    assert error is None
    assert fields is not None
    assert fields["ISBN"] == ISBN13
    assert fields["custom"] == {"identifiers": {"ISBN": ISBN10}}


def test_open_library_converts_a_ten_digit_request_instead_of_trusting_the_record() -> None:
    # The recorded record for The Pragmatic Programmer carries an isbn_13 that fails
    # the checksum; the resolver derives the twin from the requested value instead.
    fields, error = open_library("ol-020161622X.json").resolve("020161622X")

    assert error is None
    assert fields is not None
    assert fields["ISBN"] == "9780201616224"
    assert fields["custom"] == {"identifiers": {"ISBN": "020161622X"}}


def test_open_library_has_no_record_for_an_unknown_isbn() -> None:
    resolver = IsbnResolver(source="open-library", fetch=lambda url: {})

    fields, error = resolver.resolve("9780262099998")

    assert fields is None
    assert error == "Open Library has no record for ISBN 9780262099998"


def test_open_library_reports_a_front_end_refusal_as_the_sources_answer() -> None:
    def refuse(url: str) -> Any:
        raise urllib.error.HTTPError(url, 400, "Bad Request", {}, None)

    fields, error = IsbnResolver(source="open-library", fetch=refuse).resolve(ISBN13)

    assert fields is None
    assert "Open Library" in (error or "")
    assert "400" in (error or "")
    assert ISBN13 in (error or "")


def test_google_books_maps_a_recorded_volume() -> None:
    fields, error = google_books().resolve("9781493905249")

    assert error is None
    assert fields is not None
    assert fields["title"] == ("Ecoregions: The Ecosystem Geography of the Oceans and Continents")
    assert fields["author"] == [{"literal": "Robert G. Bailey"}]
    assert fields["publisher"] == "Springer Science & Business Media"
    assert fields["issued"] == {"date-parts": [[2014, 4, 3]]}
    assert fields["number-of-pages"] == "180"
    assert fields["ISBN"] == "9781493905249"
    assert fields["custom"] == {"identifiers": {"ISBN": "1493905244"}}
    assert fields["type"] == "book"


def test_google_books_has_no_record_when_there_are_no_items() -> None:
    resolver = google_books({"kind": "books#volumes", "totalItems": 0})

    fields, error = resolver.resolve("9780262099998")

    assert fields is None
    assert error == "Google Books has no record for ISBN 9780262099998"


def test_google_books_reports_a_quota_refusal_as_the_sources_answer() -> None:
    def quota(url: str) -> Any:
        raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)

    fields, error = IsbnResolver(source="google-books", fetch=quota).resolve(ISBN13)

    assert fields is None
    assert "Google Books" in (error or "")
    assert "429" in (error or "")
    assert ISBN13 in (error or "")


def test_wikipedia_finds_the_article_and_the_claims_through_wikidata() -> None:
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


def test_wikipedia_has_no_record_when_the_claim_search_finds_nothing() -> None:
    resolver = IsbnResolver(
        source="wikipedia",
        fetch=fixed_fetch(
            {
                "query.wikidata.org": {
                    "head": {"vars": ["item"]},
                    "results": {"bindings": []},
                }
            }
        ),
    )

    fields, error = resolver.resolve("9780262099998")

    assert fields is None
    assert error == "Wikipedia has no record for ISBN 9780262099998"


@pytest.mark.parametrize(
    ("source", "name"),
    [
        ("open-library", "isbn-openl"),
        ("google-books", "isbn-google"),
        ("wikipedia", "isbn-wikipedia"),
    ],
)
def test_the_source_chooses_the_provenance_name(source: str, name: str) -> None:
    assert IsbnResolver(source=source).name == name


def test_open_library_is_the_default_source() -> None:
    assert IsbnResolver().name == "isbn-openl"


def test_an_unknown_source_is_refused() -> None:
    with pytest.raises(ValueError, match="open-library"):
        IsbnResolver(source="worldcat")


def test_a_value_that_is_not_an_isbn_is_a_reason_not_an_exception() -> None:
    fields, error = IsbnResolver().resolve("978026203384X")

    assert fields is None
    assert "invalid ISBN" in (error or "")


def test_provenance_names_the_source_that_answered(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", isbn_kind())
    registry.register("resolvers", wikipedia())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier=f"isbn:{ISBN13}")

    assert reference is not None
    assert reference.provenance["title"]["source"] == "isbn-wikipedia"
    assert reference.identifiers() == [("isbn", ISBN13), ("isbn", ISBN10)]
