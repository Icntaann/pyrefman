"""A Wikipedia ISBN resolver for pyrefman.

The source is named Wikipedia, but the article is found through Wikidata: Wikipedia's own
search index matches the words on a page, so an ISBN search returns the pages that *cite*
the book rather than a record of it (ADR-0013). The route is the edition item whose P212
ISBN statement carries the requested value, read with ``wbgetentities``, and the article is
that item's work's enwiki sitelink.

Every failure becomes an error string — an unknown ISBN, an HTTP status, a timeout and a
malformed body are all normal answers to a lookup.
"""

from __future__ import annotations

import json
import re
import urllib.parse
from collections.abc import Callable
from typing import Any

from pyrefman_isbn import canonical_isbn, isbn10_from_13

from pyrefman.core.http import fetch_json

SPARQL = "https://query.wikidata.org/sparql"
API = "https://www.wikidata.org/w/api.php"
USER_AGENT = "pyrefman-wikipedia/0.1 (+https://github.com/Icntaann/pyrefman)"

#: The Wikidata property each value is read from. The thirteen-digit ISBN is the value the
#: lookup was made with; the ten-digit twin lands under ``custom.identifiers``, as CSL has
#: only one ``ISBN`` field. Every row is exercised by the tests, and a changed row is a
#: changed contract.
CLAIMS = {
    "title": "P1476",
    "author": "P50",
    "publisher": "P123",
    "issued": "P577",
    "number-of-pages": "P1104",
    "ISBN": "P212",
    "ISBN-10": "P957",
}

#: The work an edition belongs to. Its sitelink is the article the URL points at, so the
#: claim is read but never mapped onto a field.
WORK = "P629"


class WikipediaResolver:
    """Looks an ISBN up in Wikidata and reports the English Wikipedia article.

    The name is Wikipedia because that is the encyclopaedia whose article a citation
    wants; the route is Wikidata, because Wikipedia's search index cannot answer an ISBN
    (ADR-0013).

    Parameters
    ----------
    fetch : callable, optional
        Takes a URL and returns the parsed JSON body. Injectable so a test can answer
        from a recorded response; defaults to a real request with ``timeout``.
    timeout : float, default: 15.0
        Seconds before a request is given up on. Ignored when ``fetch`` is given.

    Attributes
    ----------
    name : str
        ``"isbn-wikipedia"``, recorded as the provenance source of the fields.
    schemes : tuple of str
        ``("isbn",)`` — the only scheme it answers for.
    priority : int
        ``30``, behind Open Library and Google Books: the route needs three requests and
        is only as complete as Wikidata's ISBN statements, so it is asked last among the
        installed ISBN sources.
    """

    name = "isbn-wikipedia"
    schemes: tuple[str, ...] = ("isbn",)
    priority = 30

    def __init__(self, fetch: Callable[[str], Any] | None = None, timeout: float = 15.0) -> None:
        self._fetch = fetch or (lambda url: _document(url, timeout))

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        """Look one ISBN up and return CSL fields, or a reason why there are none.

        Parameters
        ----------
        identifier : str
            The bare ISBN in any accepted spelling. It is canonicalised through
            :func:`pyrefman_isbn.canonical_isbn` before any request is made.

        Returns
        -------
        fields : dict or None
            CSL fields, the canonical ``ISBN`` and the ten-digit twin under
            ``custom.refman.identifiers`` when the scheme has one. ``None`` on failure.
        error : str or None
            A sentence naming Wikipedia and the ISBN: no item carries the value, an HTTP
            status, a timeout or a body not understood. ``None`` on success.

        Notes
        -----
        Nothing raises. An unknown ISBN is a normal answer to a lookup, and a plugin must
        not take the caller down because a service changed its API.
        """
        isbn13 = canonical_isbn(identifier)
        if isbn13 is None:
            return None, f"invalid ISBN {identifier!r}"

        try:
            return _lookup(self._fetch, isbn13), None
        except LookupError as error:
            return None, str(error)
        except _Answered as answered:
            return None, f"Wikipedia answered {answered.status} for ISBN {isbn13}"
        except _Unusable as unusable:
            return None, f"Wikipedia sent an unusable answer: {unusable}"
        except TimeoutError as error:  # an injected fetch that timed out
            return None, f"Wikipedia sent an unusable answer: {error}"
        except OSError as error:  # an injected fetch raising HTTPError or URLError
            code = getattr(error, "code", None)
            if code is not None:
                return None, f"Wikipedia answered {code} for ISBN {isbn13}"
            return None, f"Wikipedia unreachable: {getattr(error, 'reason', error)}"
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            return None, f"Wikipedia sent an unusable answer: {error}"
        except (KeyError, TypeError, ValueError) as error:
            return None, f"Wikipedia sent an unexpected record: {error}"
        except Exception as error:  # noqa: BLE001 - a plugin must not raise through the caller
            return None, f"Wikipedia lookup failed: {error}"


def _lookup(fetch: Callable[[str], Any], isbn13: str) -> dict[str, Any]:
    """The CSL fields for one canonical ISBN.

    Statement values are stored hyphenated while a canonical ISBN is not, so the SPARQL
    comparison removes the separators instead of rebuilding them. The edition item is
    read first; its work, publisher and author items are read in one further request.
    """
    query = (
        f"SELECT ?item WHERE {{ ?item wdt:{CLAIMS['ISBN']} ?isbn . "
        f'FILTER(REPLACE(?isbn, "-", "") = "{isbn13}") }} LIMIT 2'
    )
    qid = _first_item(fetch(SPARQL + "?" + urllib.parse.urlencode({"query": query})))
    if qid is None:
        raise LookupError(f"Wikipedia has no record for ISBN {isbn13}")

    entities = _entities(fetch, [qid], "labels|claims|sitelinks")
    edition = entities.get(qid)
    if not isinstance(edition, dict):
        raise TypeError("the edition item is missing")

    claims = edition.get("claims")
    title = _monolingual(claims, CLAIMS["title"]) or _label(edition)
    if not title:
        raise LookupError(f"Wikipedia has no title for ISBN {isbn13}")

    author_ids = _item_ids(claims, CLAIMS["author"])
    publisher_ids = _item_ids(claims, CLAIMS["publisher"])
    work_ids = _item_ids(claims, WORK)
    related_ids = list(dict.fromkeys([*work_ids, *publisher_ids, *author_ids]))
    related = _entities(fetch, related_ids, "labels|sitelinks")

    fields: dict[str, Any] = {"type": "book", "title": title}
    _add_isbns(fields, isbn13, _item_isbn10(claims, isbn13) or isbn10_from_13(isbn13))

    authors = [
        {"literal": label} for author_id in author_ids if (label := _label(related.get(author_id)))
    ]
    if authors:
        fields["author"] = authors

    if publisher_ids and (publisher := _label(related.get(publisher_ids[0]))):
        fields["publisher"] = publisher

    issued = _wikidata_date(claims, CLAIMS["issued"])
    if issued is not None:
        fields["issued"] = issued

    pages = _quantity(claims, CLAIMS["number-of-pages"])
    if pages:
        fields["number-of-pages"] = pages

    article = None
    for item_id in work_ids:
        article = _sitelink(related.get(item_id))
        if article:
            break
    if article is None:
        # The work usually carries the article; an edition can be the only item linked.
        article = _sitelink(edition)
    if article:
        fields["URL"] = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(
            article.replace(" ", "_"), safe="(),-_"
        )
    return fields


def _claim_values(claims: Any, property_id: str) -> list[Any]:
    """The main-snak values of one property, in the order the item stores them."""
    if not isinstance(claims, dict):
        return []
    statements = claims.get(property_id)
    if not isinstance(statements, list):
        return []
    values: list[Any] = []
    for statement in statements:
        if not isinstance(statement, dict):
            continue
        snak = statement.get("mainsnak")
        datavalue = snak.get("datavalue") if isinstance(snak, dict) else None
        if isinstance(datavalue, dict) and "value" in datavalue:
            values.append(datavalue["value"])
    return values


def _item_ids(claims: Any, property_id: str) -> list[str]:
    """The ``Q`` ids a property points at, in claim order."""
    return [
        value["id"]
        for value in _claim_values(claims, property_id)
        if isinstance(value, dict) and isinstance(value.get("id"), str)
    ]


def _monolingual(claims: Any, property_id: str) -> str | None:
    """The first text of a monolingual-text claim, such as an edition title."""
    for value in _claim_values(claims, property_id):
        if isinstance(value, dict):
            text = _text(value.get("text"))
            if text:
                return text
    return None


def _wikidata_date(claims: Any, property_id: str) -> dict[str, Any] | None:
    """A time claim as CSL ``issued`` parts, or ``None`` when there is none."""
    for value in _claim_values(claims, property_id):
        if isinstance(value, dict):
            issued = _date_parts(value.get("time"))
            if issued is not None:
                return issued
    return None


def _quantity(claims: Any, property_id: str) -> str | None:
    """A quantity claim as a plain number, such as a page count."""
    for value in _claim_values(claims, property_id):
        amount = value.get("amount") if isinstance(value, dict) else value
        text = _text(amount)
        if text is None:
            continue
        number = text.removeprefix("+").removesuffix(".0")
        if number.isdigit() and int(number) > 0:
            return number
    return None


def _item_isbn10(claims: Any, isbn13: str) -> str | None:
    """The ten-digit ISBN the item's own claim gives, when it is this same book.

    The claim is checked against the requested value instead of being trusted: a
    mistyped ten-digit statement would otherwise name a second, unrelated edition.
    """
    for value in _claim_values(claims, CLAIMS["ISBN-10"]):
        text = _text(value)
        if text is None or canonical_isbn(text) != isbn13:
            continue
        digits = text.replace("-", "").replace(" ", "").upper()
        if len(digits) == 10:
            return digits
    return None


def _label(entity: Any) -> str | None:
    """An entity's English label, when it has one."""
    if not isinstance(entity, dict):
        return None
    labels = entity.get("labels")
    if not isinstance(labels, dict):
        return None
    english = labels.get("en")
    if not isinstance(english, dict):
        return None
    return _text(english.get("value"))


def _sitelink(entity: Any) -> str | None:
    """The title of an entity's English Wikipedia sitelink."""
    if not isinstance(entity, dict):
        return None
    sitelinks = entity.get("sitelinks")
    if not isinstance(sitelinks, dict):
        return None
    enwiki = sitelinks.get("enwiki")
    if not isinstance(enwiki, dict):
        return None
    return _text(enwiki.get("title"))


def _add_isbns(fields: dict[str, Any], isbn13: str, isbn10: str | None) -> None:
    """Put the canonical ISBN in its CSL field and the ten-digit twin beside it."""
    fields["ISBN"] = isbn13
    if isbn10:
        fields["custom"] = {"identifiers": {"ISBN": isbn10}}


_DATE = re.compile(r"(\d{4})(?:-(\d{1,2})(?:-(\d{1,2}))?)?")


def _text(value: Any) -> str | None:
    """A non-blank string, or ``None`` for anything else."""
    return value.strip() if isinstance(value, str) and value.strip() else None


def _date_parts(value: Any) -> dict[str, Any] | None:
    """The year, month and day of a Wikidata time, omitting a zero month or day."""
    text = _text(value)
    if text is None:
        return None
    match = _DATE.search(text)
    if match is None:
        return None

    parts = [int(match.group(1))]
    month = match.group(2)
    if month is None or not 1 <= int(month) <= 12:
        return {"date-parts": [parts]}
    parts.append(int(month))
    day = match.group(3)
    if day is not None and 1 <= int(day) <= 31:
        parts.append(int(day))
    return {"date-parts": [parts]}


class _Answered(Exception):
    """A status a source answered with, kept for the resolver's own sentence."""

    def __init__(self, status: int) -> None:
        super().__init__(f"HTTP {status}")
        self.status = status


class _Unusable(Exception):
    """An answer that arrived but cannot be read; the message is the helper's sentence."""


def _document(url: str, timeout: float) -> Any:
    """One Wikidata answer, read through the shared fetch helper.

    The helper reports a failure as a value, while an injected ``fetch`` raises for one.
    The default fetch is turned back into that shape here so ``resolve`` keeps one wording
    path, and the helper's ``kind`` decides which sentence it produces. A lookup spans
    several requests, and the first refusal ends it.
    """
    answer, document = fetch_json(
        url, accept="application/json", timeout=timeout, user_agent=USER_AGENT
    )
    if answer.kind in ("status", "redirect"):
        raise _Answered(answer.status)
    if answer.kind == "network":
        raise OSError(answer.error or "")
    if answer.error is not None:
        raise _Unusable(answer.error)
    return document


def _entities(fetch: Callable[[str], Any], ids: list[str], props: str) -> dict[str, Any]:
    """The ``entities`` mapping of one Wikidata ``wbgetentities`` answer."""
    if not ids:
        return {}
    query = urllib.parse.urlencode(
        {
            "action": "wbgetentities",
            "ids": "|".join(ids),
            "props": props,
            "languages": "en",
            "sitefilter": "enwiki",
            "format": "json",
        }
    )
    answer = fetch(API + "?" + query)
    if not isinstance(answer, dict):
        raise TypeError("the entity answer is not an object")
    entities = answer.get("entities")
    if not isinstance(entities, dict):
        raise TypeError("the entity answer carries no entities")
    return entities


def _first_item(answer: Any) -> str | None:
    """The entity id of the first SPARQL binding, or ``None`` when there is none."""
    if not isinstance(answer, dict):
        raise TypeError("the search answer is not an object")
    results = answer.get("results")
    if not isinstance(results, dict):
        return None
    bindings = results.get("bindings")
    if not isinstance(bindings, list) or not bindings:
        return None
    binding = bindings[0]
    if not isinstance(binding, dict):
        return None
    item = binding.get("item")
    if not isinstance(item, dict):
        return None
    value = item.get("value")
    if not isinstance(value, str):
        return None
    identifier = value.rsplit("/", 1)[-1]
    return identifier or None
