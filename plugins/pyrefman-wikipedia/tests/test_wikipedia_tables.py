"""The Wikidata claims, exercised row by row.

Each row of ``CLAIMS`` is a mapping the plugin owns: a property id read from the item and
the field it lands on. A row the lookup stops consulting fails here; a row that changed
fails in the frozen contract. The record is synthetic and shaped like the recorded ones,
because no real item carries every claim at once.
"""

from __future__ import annotations

import urllib.parse
from typing import Any

import pytest
from pyrefman_wikipedia import CLAIMS, WORK, WikipediaResolver
from wikipedia_support import fixed_fetch, load

ISBN13 = "9780262033848"
ISBN10 = "0262033844"

AUTHOR = "Q9000001"
PUBLISHER = "Q9000002"
WORK_ITEM = "Q9000003"

#: One value per claim row, in the shape Wikidata stores it.
VALUES = {
    "P1476": {"text": "Some Book", "language": "en"},
    "P50": {"entity-type": "item", "id": AUTHOR},
    "P123": {"entity-type": "item", "id": PUBLISHER},
    "P577": {"time": "+2009-00-00T00:00:00Z"},
    "P1104": {"amount": "+1292", "unit": "1"},
    "P957": "0-262-03384-4",
}

RELATED = {
    "entities": {
        AUTHOR: {"labels": {"en": {"value": "An Author"}}},
        PUBLISHER: {"labels": {"en": {"value": "A Publisher"}}},
        WORK_ITEM: {"sitelinks": {"enwiki": {"title": "Some Book"}}},
    }
}


def statement(value: Any) -> list[dict[str, Any]]:
    """One Wikidata statement carrying ``value``."""
    return [{"mainsnak": {"datavalue": {"value": value}}}]


def edition(drop: str | None = None, sitelink: str | None = None) -> dict[str, Any]:
    """A ``wbgetentities`` answer for one synthetic edition item."""
    claims = {
        property_id: statement(value)
        for property_id, value in VALUES.items()
        if property_id != drop
    }
    claims[WORK] = statement({"entity-type": "item", "id": WORK_ITEM})
    entity: dict[str, Any] = {"id": "Q110418801", "labels": {}, "claims": claims}
    if sitelink:
        entity["sitelinks"] = {"enwiki": {"title": sitelink}}
    return {"entities": {"Q110418801": entity}}


def resolve(
    drop: str | None = None, related: Any = None, sitelink: str | None = None
) -> tuple[dict[str, Any] | None, str | None]:
    """Resolve the recorded ISBN against a synthetic item."""
    resolver = WikipediaResolver(
        fetch=fixed_fetch(
            {
                "query.wikidata.org": load("wd-search-9780262033848.json"),
                WORK_ITEM: RELATED if related is None else related,
                "Q110418801": edition(drop, sitelink),
            }
        )
    )
    return resolver.resolve(ISBN13)


def test_a_synthetic_item_maps_every_claim() -> None:
    fields, error = resolve()

    assert error is None
    assert fields is not None
    assert fields["title"] == "Some Book"
    assert fields["author"] == [{"literal": "An Author"}]
    assert fields["publisher"] == "A Publisher"
    assert fields["issued"] == {"date-parts": [[2009]]}
    assert fields["number-of-pages"] == "1292"
    assert fields["ISBN"] == ISBN13
    assert fields["custom"] == {"identifiers": {"ISBN": ISBN10}}
    assert fields["URL"] == "https://en.wikipedia.org/wiki/Some_Book"
    assert fields["type"] == "book"


@pytest.mark.parametrize("field", ["author", "publisher", "issued", "number-of-pages"])
def test_a_dropped_claim_leaves_its_field_out(field: str) -> None:
    fields, error = resolve(drop=CLAIMS[field])

    assert error is None
    assert fields is not None
    assert field not in fields


def test_a_ten_digit_claim_naming_another_book_is_ignored() -> None:
    # 0-262-03385-2 passes the ISBN-10 check digit but is a different edition, so the
    # twin derived from the requested ISBN wins instead of the item's statement.
    answer = edition()
    answer["entities"]["Q110418801"]["claims"][CLAIMS["ISBN-10"]] = statement("0-262-03385-2")

    resolver = WikipediaResolver(
        fetch=fixed_fetch(
            {
                "query.wikidata.org": load("wd-search-9780262033848.json"),
                WORK_ITEM: RELATED,
                "Q110418801": answer,
            }
        )
    )
    fields, error = resolver.resolve(ISBN13)

    assert error is None
    assert fields is not None
    assert fields["custom"] == {"identifiers": {"ISBN": ISBN10}}


def test_a_work_without_a_sitelink_falls_back_to_the_editions_own_article() -> None:
    related = {
        "entities": {
            AUTHOR: {"labels": {"en": {"value": "An Author"}}},
            PUBLISHER: {"labels": {"en": {"value": "A Publisher"}}},
            WORK_ITEM: {"labels": {"en": {"value": "Some Book"}}},
        }
    }

    fields, error = resolve(related=related, sitelink="Some Book (book)")

    assert error is None
    assert fields is not None
    assert fields["URL"] == "https://en.wikipedia.org/wiki/Some_Book_(book)"


def test_the_statement_search_asks_for_the_isbn_claim() -> None:
    seen: list[str] = []

    def fetch(url: str) -> Any:
        seen.append(url)
        return load("wd-search-9780262033848.json")

    WikipediaResolver(fetch=fetch).resolve(ISBN13)

    assert "wdt:" + CLAIMS["ISBN"] in urllib.parse.unquote(seen[0])
