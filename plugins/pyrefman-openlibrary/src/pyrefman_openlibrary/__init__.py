"""An Open Library resolver for pyrefman.

The plugin answers the ``isbn`` scheme from ``openlibrary.org``'s ``jscmd=data`` view and
speaks the ``Resolver`` contract without importing it: a name, the scheme it answers for
and a ``resolve()`` returning ``(fields, error)``. Every failure becomes an error string,
never an exception (ADR-0014).
"""

from __future__ import annotations

import json
import re
import urllib.parse
from collections.abc import Callable
from typing import Any

from pyrefman_isbn import canonical_isbn, isbn10_from_13

from pyrefman.core.http import fetch_json

API = "https://openlibrary.org/api/books?bibkeys=ISBN:{isbn}&format=json&jscmd=data"
USER_AGENT = "pyrefman-openlibrary/0.1 (+https://github.com/Icntaann/pyrefman)"


class OpenLibraryResolver:
    """Looks an ISBN up in Open Library's ``jscmd=data`` view.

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
        ``"isbn-openl"``, recorded as the provenance origin of the fields: several
        resolvers answer ``isbn``, so the record says which one did.
    schemes : tuple of str
        ``("isbn",)`` — the only scheme it answers for.
    priority : int
        ``10``. Every ISBN source states a number, and the lowest is asked first; a miss
        passes to the next, so installing two sources chains them (ADR-0014).
    """

    name = "isbn-openl"
    schemes: tuple[str, ...] = ("isbn",)
    priority = 10

    def __init__(self, fetch: Callable[[str], Any] | None = None, timeout: float = 15.0) -> None:
        self._fetch = fetch or (lambda url: _document(url, timeout))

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
            its ten-digit twin under ``custom.identifiers``. ``None`` on failure.
        error : str or None
            A sentence naming Open Library and the ISBN: no record, an HTTP status, a
            timeout or a body not understood. ``None`` on success.

        Notes
        -----
        Nothing raises. An unknown ISBN is a normal answer to a lookup, and a plugin
        must not take the caller down because a service changed its API.
        """
        isbn13 = canonical_isbn(identifier)
        if isbn13 is None:
            return None, f"invalid ISBN {identifier!r}"

        try:
            fields = _from_open_library(self._fetch, isbn13, isbn10_from_13(isbn13))
        except LookupError as error:
            return None, str(error)
        except _Answered as answered:
            return None, f"Open Library answered {answered.status} for ISBN {isbn13}"
        except _Unusable as unusable:
            return None, f"Open Library sent an unusable answer: {unusable}"
        except TimeoutError as error:  # an injected fetch that timed out
            return None, f"Open Library sent an unusable answer: {error}"
        except OSError as error:  # an injected fetch raising HTTPError or URLError
            code = getattr(error, "code", None)
            if code is not None:
                return None, f"Open Library answered {code} for ISBN {isbn13}"
            return None, f"Open Library unreachable: {getattr(error, 'reason', error)}"
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            return None, f"Open Library sent an unusable answer: {error}"
        except (KeyError, TypeError, ValueError) as error:
            return None, f"Open Library sent an unexpected record: {error}"
        except Exception as error:  # noqa: BLE001 - a plugin must not raise through the caller
            return None, f"Open Library lookup failed: {error}"
        return fields, None


class _Answered(Exception):
    """A status a source answered with, kept for the resolver's own sentence."""

    def __init__(self, status: int) -> None:
        super().__init__(f"HTTP {status}")
        self.status = status


class _Unusable(Exception):
    """An answer that arrived but cannot be read; the message is the helper's sentence."""


def _document(url: str, timeout: float) -> Any:
    """One Open Library answer, read through the shared fetch helper.

    The helper reports a failure as a value, while an injected ``fetch`` raises for one.
    The default fetch is turned back into that shape here so ``resolve`` keeps one wording
    path, and the helper's ``kind`` decides which sentence it produces.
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


def _from_open_library(
    fetch: Callable[[str], Any], isbn13: str, isbn10: str | None
) -> dict[str, Any]:
    """Open Library's ``jscmd=data`` record as CSL fields."""
    answer = fetch(API.format(isbn=urllib.parse.quote(isbn13, safe="")))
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
