"""A Crossref resolver for pyrefman.

The plugin speaks the ``Resolver`` contract without importing it: a name, the schemes it
answers for, and a ``resolve()`` that returns ``(fields, error)``.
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

#: Fields Crossref already spells the way CSL does. List-valued ones take their first entry.
PLAIN_FIELDS = ("DOI", "volume", "issue", "page", "publisher", "abstract", "URL")
LIST_FIELDS = ("title", "container-title", "short-container-title")


class CrossrefResolver:
    """Looks a DOI up in the Crossref REST API."""

    name = "crossref"
    schemes: tuple[str, ...] = ("doi",)

    def __init__(self, fetch: Callable[[str], dict[str, Any]] | None = None, timeout: float = 15.0):
        self._fetch = fetch or (lambda url: _get_json(url, timeout))

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        """Return CSL fields for a DOI, or a reason why there are none.

        A DOI Crossref does not know is a normal answer, not an exception: the caller
        decides what to do with an unresolvable identifier.
        """
        try:
            message = self._fetch(API + urllib.parse.quote(identifier, safe="/"))
        except LookupError as error:
            return None, str(error)
        except urllib.error.URLError as error:
            return None, f"crossref unreachable: {error.reason}"

        return to_csl(message), None


def to_csl(message: dict[str, Any]) -> dict[str, Any]:
    """Crossref's ``message`` object as CSL fields."""
    fields: dict[str, Any] = {}

    for name in LIST_FIELDS:
        value = message.get(name)
        if isinstance(value, list) and value:
            fields[name] = str(value[0])
    for name in PLAIN_FIELDS:
        value = message.get(name)
        if isinstance(value, str) and value.strip():
            fields[name] = value.strip()

    issn = message.get("ISSN")
    if isinstance(issn, list) and issn:
        fields["ISSN"] = str(issn[0])

    authors = message.get("author")
    if isinstance(authors, list):
        names = [
            {"family": person["family"], "given": person.get("given", "")}
            for person in authors
            if isinstance(person, dict) and "family" in person
        ]
        if names:
            fields["author"] = names

    issued = message.get("issued") or message.get("published-print")
    date_parts = (issued or {}).get("date-parts")
    if isinstance(date_parts, list) and date_parts and date_parts[0]:
        fields["issued"] = {"date-parts": [date_parts[0]]}

    csl_type = TYPE_MAP.get(str(message.get("type", "")))
    fields["type"] = csl_type or "article"
    return fields


def _get_json(url: str, timeout: float) -> dict[str, Any]:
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
