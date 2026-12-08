"""A Google Books resolver for pyrefman.

The plugin speaks the ``Resolver`` contract without importing it: a name, the schemes it
answers for, a ``priority`` among the resolvers that claim ``isbn``, and a ``resolve()``
that returns ``(fields, error)``. Every failure becomes an error string — an empty answer,
an HTTP status, a timeout, a malformed body — because an unknown book is a normal answer to
a lookup, not an exception.

It resolves ISBNs but does not say what an ISBN looks like: the ``isbn`` identifier kind
and the checksum arithmetic belong to ``pyrefman-isbn``, which this package depends on
(ADR-0014). Other ISBN sources are packages of their own; among those installed, the lowest
``priority`` is asked first and a miss passes to the next.
"""

from __future__ import annotations

import json
import re
import urllib.parse
from collections.abc import Callable
from typing import Any

from pyrefman_isbn import canonical_isbn, isbn10_from_13

from pyrefman.core.http import fetch_json

API = "https://www.googleapis.com/books/v1/volumes?q=isbn:{isbn}"
USER_AGENT = "pyrefman-googlebooks/0.1 (+https://github.com/Icntaann/pyrefman)"

#: The name an error shows. Provenance uses ``isbn-google``; a person reads this one.
DISPLAY = "Google Books"


class GoogleBooksResolver:
    """Looks an ISBN up in the Google Books API.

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
        ``"isbn-google"``, recorded as the provenance source of the fields.
    schemes : tuple of str
        ``("isbn",)`` — the only scheme it answers for.
    priority : int
        ``20``. Lower wins among the resolvers that claim ``isbn``, so a source declaring
        a lower number is asked first and this one answers when that one has nothing. A
        failed lookup returns no fields, and the resolve loop tries the next candidate.
    """

    name = "isbn-google"
    schemes: tuple[str, ...] = ("isbn",)
    priority = 20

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
            its ten-digit twin in a ``custom`` block, which the record keeps under
            ``custom.refman.identifiers``. ``None`` on failure.
        error : str or None
            A sentence naming Google Books and the ISBN: no record, an HTTP status, a
            timeout or a body not understood. ``None`` on success.

        Notes
        -----
        Nothing raises. Nothing is cached, and a request carries no API key, which the
        service may answer with ``429``; that is reported like any other failure.
        """
        isbn13 = canonical_isbn(identifier)
        if isbn13 is None:
            return None, f"invalid ISBN {identifier!r}"

        try:
            answer = self._fetch(API.format(isbn=urllib.parse.quote(isbn13, safe="")))
        except _Answered as answered:
            return None, f"{DISPLAY} answered {answered.status} for ISBN {isbn13}"
        except _Unusable as unusable:
            return None, f"{DISPLAY} sent an unusable answer: {unusable}"
        except TimeoutError as error:  # an injected fetch that timed out
            return None, f"{DISPLAY} sent an unusable answer: {error}"
        except OSError as error:  # an injected fetch raising HTTPError or URLError
            code = getattr(error, "code", None)
            if code is not None:
                return None, f"{DISPLAY} answered {code} for ISBN {isbn13}"
            return None, f"{DISPLAY} unreachable: {getattr(error, 'reason', error)}"
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            return None, f"{DISPLAY} sent an unusable answer: {error}"
        except Exception as error:  # noqa: BLE001 - a plugin must not raise through the caller
            return None, f"{DISPLAY} lookup failed: {error}"

        try:
            return _to_csl(answer, isbn13, isbn10_from_13(isbn13)), None
        except LookupError as error:
            return None, str(error)
        except (KeyError, IndexError, TypeError, ValueError) as error:
            return None, f"{DISPLAY} sent an unexpected record: {error}"


def _to_csl(answer: Any, isbn13: str, isbn10: str | None) -> dict[str, Any]:
    """The first volume of a ``books#volumes`` answer as CSL fields.

    Parameters
    ----------
    answer : Any
        The parsed JSON body of one ``volumes?q=isbn:`` request.
    isbn13 : str
        The canonical ISBN that was asked for. The volume's own
        ``industryIdentifiers`` are not trusted: a catalogue's ten/thirteen pairing can
        be wrong, and the caller's value is the one the record is filed under.
    isbn10 : str or None
        The ten-digit twin of ``isbn13``, when the scheme has one.

    Returns
    -------
    dict
        CSL fields, always with a title and the ``book`` type.

    Raises
    ------
    LookupError
        When there is no volume, or the volume has no title, for ``isbn13``.
    TypeError
        When the answer or the volume is not in the shape this mapping expects.
    """
    if not isinstance(answer, dict):
        raise TypeError("the answer is not an object")

    items = answer.get("items")
    if answer.get("totalItems") == 0 or not isinstance(items, list) or not items:
        raise LookupError(f"{DISPLAY} has no record for ISBN {isbn13}")

    volume = items[0]
    info = volume.get("volumeInfo") if isinstance(volume, dict) else None
    if not isinstance(info, dict):
        raise TypeError("the volume carries no volumeInfo")

    title = _text(info.get("title"))
    subtitle = _text(info.get("subtitle"))
    if subtitle:
        title = f"{title}: {subtitle}" if title else subtitle
    if not title:
        raise LookupError(f"{DISPLAY} has no title for ISBN {isbn13}")

    fields: dict[str, Any] = {"type": "book", "title": title, "ISBN": isbn13}
    if isbn10:
        fields["custom"] = {"identifiers": {"ISBN": isbn10}}

    authors = _literal_names(info.get("authors"))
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

    url = _text(info.get("canonicalVolumeLink")) or _text(info.get("infoLink"))
    if url:
        fields["URL"] = url
    return fields


def _literal_names(people: Any) -> list[dict[str, str]]:
    """Google Books' author strings as CSL literal names, which need no split."""
    if not isinstance(people, list):
        return []
    return [{"literal": name} for person in people if (name := _text(person))]


def _text(value: Any) -> str | None:
    """A non-blank string, or ``None`` for anything else."""
    return value.strip() if isinstance(value, str) and value.strip() else None


_DATE = re.compile(r"(\d{4})(?:-(\d{1,2})(?:-(\d{1,2}))?)?")


def _date_parts(value: Any) -> dict[str, Any] | None:
    """The year, month and day of a free-text date, omitting a zero month or day."""
    text = _text(value)
    match = _DATE.search(text) if text is not None else None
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
    """One Google Books answer, read through the shared fetch helper.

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
