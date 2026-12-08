"""The three services an ISBN can be asked of, and what each answer looks like.

Every source is one function from a parsed HTTP answer to CSL fields. The resolver only
carries the constructor choice, the shared ISBN arithmetic and the error vocabulary, so
the mapping for a source can be read without the transport around it.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any

from .numbers import _canonical_isbn, _isbn10_from_13

#: A contact address in the User-Agent is what Open Library asks for; nothing is cached
#: because the caller decides how often a value is worth asking for (ADR-0011).
USER_AGENT = "pyrefman-isbn/0.1 (+https://github.com/Icntaann/pyrefman)"

OPEN_LIBRARY = "https://openlibrary.org/api/books?bibkeys=ISBN:{isbn}&format=json&jscmd=data"
GOOGLE_BOOKS = "https://www.googleapis.com/books/v1/volumes?q=isbn:{isbn}"
WIKIDATA_SPARQL = "https://query.wikidata.org/sparql"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"

#: Constructor value to (provenance name, the name an error shows).
SOURCES = {
    "open-library": ("isbn-openl", "Open Library"),
    "google-books": ("isbn-google", "Google Books"),
    "wikipedia": ("isbn-wikipedia", "Wikipedia"),
}


class IsbnResolver:
    """Looks an ISBN up in one of three sources.

    Parameters
    ----------
    source : str, default: "open-library"
        ``"open-library"``, ``"google-books"`` or ``"wikipedia"``. The choice is made
        here, in code, because ADR-0011 forbids a configuration file and a fallback
        chain: a miss is reported, not passed to the next service.
    fetch : callable, optional
        Takes a URL and returns the parsed JSON body. Injectable so a test can answer
        from a recorded response; defaults to a real request with ``timeout``.
    timeout : float, default: 15.0
        Seconds before a request is given up on. Ignored when ``fetch`` is given.

    Attributes
    ----------
    name : str
        ``isbn-openl``, ``isbn-google`` or ``isbn-wikipedia``: provenance records the
        source that answered, not a generic ``isbn``.
    schemes : tuple of str
        ``("isbn",)`` — the only scheme it answers for.

    Raises
    ------
    ValueError
        If ``source`` is not one of the three services.
    """

    schemes: tuple[str, ...] = ("isbn",)

    def __init__(
        self,
        source: str = "open-library",
        fetch: Callable[[str], Any] | None = None,
        timeout: float = 15.0,
    ) -> None:
        if source not in SOURCES:
            raise ValueError(f"unknown ISBN source {source!r}: try one of {', '.join(SOURCES)}")
        self.source = source
        self._provenance, self._display = SOURCES[source]
        self._lookup: Callable[[Callable[[str], Any], str, str | None], dict[str, Any]] = {
            "open-library": _from_open_library,
            "google-books": _from_google_books,
            "wikipedia": _from_wikipedia,
        }[source]
        self._fetch = fetch or (lambda url: _get_json(url, timeout))

    @property
    def name(self) -> str:
        """The provenance name of the source this resolver was constructed with.

        Returns
        -------
        str
            ``isbn-openl``, ``isbn-google`` or ``isbn-wikipedia``.
        """
        return self._provenance

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        """Look one ISBN up and return CSL fields, or a reason why there are none.

        Parameters
        ----------
        identifier : str
            The bare ISBN in any accepted spelling. The kind normally hands over the
            canonical thirteen digits; a direct caller may pass ten.

        Returns
        -------
        fields : dict or None
            CSL fields, the canonical ``ISBN`` and — when the ten-digit scheme has one —
            its ten-digit twin under ``custom.refman.identifiers``. ``None`` on failure.
        error : str or None
            A sentence naming the source and the ISBN: no record, an HTTP status, a
            timeout or a shape not understood. ``None`` on success.

        Notes
        -----
        Nothing raises. An unknown ISBN is a normal answer to a lookup, and a plugin
        must not take the caller down because a service changed its API.
        """
        isbn13 = _canonical_isbn(identifier)
        if isbn13 is None:
            return None, f"invalid ISBN {identifier!r}"

        isbn10 = _isbn10_from_13(isbn13)
        try:
            return self._lookup(self._fetch, isbn13, isbn10), None
        except LookupError as error:
            return None, str(error)
        except urllib.error.HTTPError as error:
            return None, f"{self._display} answered {error.code} for ISBN {isbn13}"
        except urllib.error.URLError as error:
            return None, f"{self._display} unreachable: {error.reason}"
        except (TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as error:
            return None, f"{self._display} sent an unusable answer: {error}"
        except (KeyError, TypeError, ValueError) as error:
            return None, f"{self._display} sent an unexpected record: {error}"
        except Exception as error:  # noqa: BLE001 - a plugin must not raise through the caller
            return None, f"{self._display} lookup failed: {error}"


def _get_json(url: str, timeout: float) -> Any:
    """The parsed JSON body of one request."""
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _from_open_library(
    fetch: Callable[[str], Any], isbn13: str, isbn10: str | None
) -> dict[str, Any]:
    """Open Library's ``jscmd=data`` record as CSL fields."""
    answer = fetch(OPEN_LIBRARY.format(isbn=urllib.parse.quote(isbn13, safe="")))
    if not isinstance(answer, dict):
        raise TypeError("the answer is not an object")
    if not answer:
        # Open Library answers {} for an unknown book and for a malformed ISBN alike;
        # the kind has already rejected the malformed case before this call.
        raise LookupError(f"Open Library has no record for ISBN {isbn13}")

    record = answer.get(f"ISBN:{isbn13}")
    if record is None:
        record = next(iter(answer.values()))
    if not isinstance(record, dict):
        raise TypeError("the record is not an object")

    title = _text(record.get("title"))
    if not title:
        raise LookupError(f"Open Library has no title for ISBN {isbn13}")

    fields: dict[str, Any] = {"type": "book", "title": title}
    _add_isbns(fields, isbn13, isbn10)

    authors = _literal_names(record.get("authors"))
    if authors:
        fields["author"] = authors

    publisher = _first_named(record.get("publishers"))
    if publisher:
        fields["publisher"] = publisher
    place = _first_named(record.get("publish_places"))
    if place:
        fields["publisher-place"] = place

    issued = _date_parts(record.get("publish_date"))
    if issued is not None:
        fields["issued"] = issued

    pages = record.get("number_of_pages")
    if isinstance(pages, int) and not isinstance(pages, bool) and pages > 0:
        fields["number-of-pages"] = str(pages)

    url = _text(record.get("url"))
    if url:
        fields["URL"] = url
    return fields


def _from_google_books(
    fetch: Callable[[str], Any], isbn13: str, isbn10: str | None
) -> dict[str, Any]:
    """Google Books' ``volumeInfo`` as CSL fields."""
    answer = fetch(GOOGLE_BOOKS.format(isbn=urllib.parse.quote(isbn13, safe="")))
    if not isinstance(answer, dict):
        raise TypeError("the answer is not an object")

    items = answer.get("items")
    if answer.get("totalItems") == 0 or not isinstance(items, list) or not items:
        raise LookupError(f"Google Books has no record for ISBN {isbn13}")

    volume = items[0]
    info = volume.get("volumeInfo") if isinstance(volume, dict) else None
    if not isinstance(info, dict):
        raise TypeError("the volume carries no volumeInfo")

    title = _text(info.get("title"))
    subtitle = _text(info.get("subtitle"))
    if subtitle:
        title = f"{title}: {subtitle}" if title else subtitle
    if not title:
        raise LookupError(f"Google Books has no title for ISBN {isbn13}")

    fields: dict[str, Any] = {"type": "book", "title": title}
    _add_isbns(fields, isbn13, isbn10)

    authors = _literal_names_from_strings(info.get("authors"))
    if authors:
        fields["author"] = authors

    publisher = _text(info.get("publisher"))
    if publisher:
        fields["publisher"] = publisher

    issued = _date_parts(info.get("publishedDate"))
    if issued is not None:
        fields["issued"] = issued

    pages = info.get("pageCount")
    if isinstance(pages, int) and not isinstance(pages, bool) and pages > 0:
        fields["number-of-pages"] = str(pages)

    url = _text(info.get("infoLink")) or _text(info.get("canonicalVolumeLink"))
    if url:
        fields["URL"] = url
    return fields


def _from_wikipedia(fetch: Callable[[str], Any], isbn13: str, isbn10: str | None) -> dict[str, Any]:
    """The Wikidata edition the ISBN names, with its English Wikipedia article.

    Wikipedia's own search returns pages that cite a book, not the book. The one
    Wikimedia route that resolves an ISBN is Wikidata's statement search, so the
    article is reached through the edition item and its work item's enwiki sitelink.
    Statement values are stored hyphenated, which a canonical ISBN is not; the SPARQL
    comparison ignores the separators instead of trying to reinvent them.
    """
    query = (
        "SELECT ?item WHERE { ?item wdt:P212 ?isbn . "
        f'FILTER(REPLACE(?isbn, "-", "") = "{isbn13}") }} LIMIT 2'
    )
    search = fetch(WIKIDATA_SPARQL + "?" + urllib.parse.urlencode({"query": query}))
    qid = _first_item(search)
    if qid is None:
        raise LookupError(f"Wikipedia has no record for ISBN {isbn13}")

    entities = _entities(fetch, [qid], "labels|claims|sitelinks")
    edition = entities.get(qid)
    if not isinstance(edition, dict):
        raise TypeError("the edition item is missing")

    claims = edition.get("claims")
    title = _monolingual(claims, "P1476") or _label(edition)
    if not title:
        raise LookupError(f"Wikipedia has no title for ISBN {isbn13}")

    author_ids = _item_ids(claims, "P50")
    publisher_ids = _item_ids(claims, "P123")
    work_ids = _item_ids(claims, "P629")
    related_ids = list(dict.fromkeys([*work_ids, *publisher_ids, *author_ids, qid]))
    related = _entities(fetch, related_ids, "labels|sitelinks")

    fields: dict[str, Any] = {"type": "book", "title": title}
    _add_isbns(fields, isbn13, isbn10)

    authors = [
        {"literal": label} for author_id in author_ids if (label := _label(related.get(author_id)))
    ]
    if authors:
        fields["author"] = authors

    if publisher_ids and (publisher := _label(related.get(publisher_ids[0]))):
        fields["publisher"] = publisher

    issued = _wikidata_date(claims)
    if issued is not None:
        fields["issued"] = issued

    article = None
    for item_id in [*work_ids, qid]:
        article = _sitelink(related.get(item_id))
        if article:
            break
    if article:
        fields["URL"] = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(
            article.replace(" ", "_"), safe="(),-_"
        )
    return fields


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
    answer = fetch(WIKIDATA_API + "?" + query)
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


def _wikidata_date(claims: Any) -> dict[str, Any] | None:
    """A Wikidata time claim as CSL ``issued`` parts."""
    for value in _claim_values(claims, "P577"):
        if isinstance(value, dict):
            issued = _date_parts(value.get("time"))
            if issued is not None:
                return issued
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


def _literal_names(people: Any) -> list[dict[str, str]]:
    """Open Library people as CSL literal names, which need no family/given guess."""
    if not isinstance(people, list):
        return []
    names: list[dict[str, str]] = []
    for person in people:
        if not isinstance(person, dict):
            continue
        name = _text(person.get("name"))
        if name:
            names.append({"literal": name})
    return names


def _literal_names_from_strings(people: Any) -> list[dict[str, str]]:
    """Google Books' author strings as CSL literal names."""
    if not isinstance(people, list):
        return []
    return [{"literal": name} for person in people if (name := _text(person))]


def _first_named(entries: Any) -> str | None:
    """The first ``name`` of a list of objects, as Open Library writes publishers."""
    if not isinstance(entries, list):
        return None
    for entry in entries:
        if isinstance(entry, dict) and (name := _text(entry.get("name"))):
            return name
    return None


def _text(value: Any) -> str | None:
    """A non-blank string, or ``None`` for anything else."""
    return value.strip() if isinstance(value, str) and value.strip() else None


_DATE = re.compile(r"(\d{4})(?:-(\d{1,2})(?:-(\d{1,2}))?)?")


def _date_parts(value: Any) -> dict[str, Any] | None:
    """The year, month and day of a free-text date, omitting a zero month or day."""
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
