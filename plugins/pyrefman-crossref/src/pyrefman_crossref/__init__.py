"""A Crossref resolver for pyrefman.

The plugin speaks the ``Resolver`` contract without importing it: a name, the schemes it
answers for, and a ``resolve()`` that returns ``(fields, error)``. Every failure becomes an
error string — a timeout, a malformed body and a DOI Crossref does not know are all normal
answers to a lookup, not exceptions.

It resolves DOIs but does not say what a DOI looks like: the ``doi`` identifier kind belongs
to ``pyrefman-doi``, which this package depends on (ADR-0012). That package also carries the
resolver for every registration agency, so a DOI Crossref does not know still resolves; this
one declares the better priority and answers first when both are installed.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any

API = "https://api.crossref.org/works/"
USER_AGENT = "pyrefman-crossref/0.1 (+https://github.com/Icntaann/pyrefman)"

#: Crossref names its types after its own model; CSL names them after the citation model.
TYPE_MAP = {
    "journal-article": "article-journal",
    "book-chapter": "chapter",
    "book-section": "chapter",
    "proceedings-article": "paper-conference",
    "book": "book",
    "monograph": "book",
    "edited-book": "book",
    "reference-book": "book",
    "report": "report",
    "dissertation": "thesis",
    "posted-content": "article",
    "dataset": "dataset",
    "peer-review": "article",
    "standard": "standard",
    "component": "article",
}

#: Fields Crossref already spells the way CSL does.
PLAIN_FIELDS = ("DOI", "volume", "issue", "page", "publisher", "URL")

#: Fields Crossref sends as a list whose first entry CSL wants as a string.
LIST_FIELDS = ("title", "container-title", "short-container-title", "ISSN")

#: Where a work's date may live, best first.
DATE_FIELDS = ("issued", "published-print", "published-online", "published", "created")


class CrossrefResolver:
    """Looks a DOI up in the Crossref REST API.

    Parameters
    ----------
    fetch : callable, optional
        Takes a URL and returns the parsed JSON body. Injectable so a test can answer
        without the network; defaults to a real request with ``timeout``.
    timeout : float, default: 15.0
        Seconds before a request is given up on. Ignored when ``fetch`` is given.

    Attributes
    ----------
    name : str
        ``"crossref"``, recorded as the provenance source of the fields.
    schemes : tuple of str
        ``("doi",)`` — the only scheme it answers for.
    priority : int
        ``5``. Lower wins, so Crossref is asked before the generic DOI resolver's ``10``:
        its API carries fields the CSL-JSON view leaves out, such as the abstract and the
        container. A DOI Crossref does not know falls through to that resolver, because the
        resolve loop tries the next candidate after a failure.
    """

    name = "crossref"
    schemes: tuple[str, ...] = ("doi",)
    priority = 5

    def __init__(self, fetch: Callable[[str], dict[str, Any]] | None = None, timeout: float = 15.0):
        self._fetch = fetch or (lambda url: _get_json(url, timeout))

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        """Look a DOI up and return CSL fields, or a reason why there are none.

        Parameters
        ----------
        identifier : str
            The bare DOI, without the ``doi:`` prefix or a resolver URL.

        Returns
        -------
        fields : dict or None
            CSL fields when Crossref knows the work. ``None`` otherwise.
        error : str or None
            A sentence the caller can show the user: an unknown DOI, an HTTP status, a
            timeout or a malformed body. ``None`` on success.

        Notes
        -----
        Nothing raises. A network failure is one possible answer to a lookup, so it is
        reported like any other.
        """
        try:
            message = self._fetch(API + urllib.parse.quote(identifier, safe="/"))
        except LookupError as error:
            return None, str(error)
        except urllib.error.HTTPError as error:
            return None, f"crossref answered {error.code} for {identifier}"
        except urllib.error.URLError as error:
            return None, f"crossref unreachable: {error.reason}"
        except (TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as error:
            return None, f"crossref sent an unusable answer: {error}"

        if not isinstance(message, dict):
            return None, "crossref sent an unusable answer: not an object"

        try:
            fields = to_csl(message)
        except (TypeError, ValueError, KeyError) as error:  # a shape we do not understand
            return None, f"crossref sent an unexpected record: {error}"

        if not fields.get("title"):
            return None, f"crossref has no title for {identifier}"

        # The caller may have sent a bare DOI that Crossref echoes under another case.
        fields["DOI"] = str(message.get("DOI") or identifier)
        return fields, None


def to_csl(message: dict[str, Any]) -> dict[str, Any]:
    """Crossref's ``message`` object as CSL fields.

    Parameters
    ----------
    message : dict
        The ``message`` member of a ``/works/<doi>`` answer.

    Returns
    -------
    dict
        CSL fields. A field Crossref does not send, or sends in a shape not expected
        here, is left out rather than guessed: the caller can still see the DOI.
    """
    fields: dict[str, Any] = {}

    for name in LIST_FIELDS:
        value = message.get(name)
        if isinstance(value, list) and value:
            fields[name] = str(value[0])
    for name in PLAIN_FIELDS:
        value = message.get(name)
        if isinstance(value, str) and value.strip():
            fields[name] = value.strip()

    authors = _names(message.get("author")) or _names(message.get("editor"))
    if authors:
        fields["author"] = authors

    for name in DATE_FIELDS:
        date_parts = (message.get(name) or {}).get("date-parts")
        if isinstance(date_parts, list) and date_parts and date_parts[0]:
            fields["issued"] = {"date-parts": [date_parts[0]]}
            break

    csl_type = TYPE_MAP.get(str(message.get("type", "")))
    fields["type"] = csl_type or "article"
    return fields


def _names(people: Any) -> list[dict[str, str]]:
    """Crossref people as CSL names, keeping organisations as literal names."""
    if not isinstance(people, list):
        return []
    names = []
    for person in people:
        if not isinstance(person, dict):
            continue
        if "family" in person:
            names.append({"family": str(person["family"]), "given": str(person.get("given", ""))})
        elif "name" in person:
            # A corporate author: CSL has no family/given split for it.
            names.append({"literal": str(person["name"])})
    return names


def _get_json(url: str, timeout: float) -> dict[str, Any]:
    """The ``message`` object of a Crossref response."""
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            document: dict[str, Any] = json.loads(response.read().decode("utf-8"))
            message: dict[str, Any] = document["message"]
            return message
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise LookupError(f"Crossref does not know the DOI in {url}") from error
        raise
