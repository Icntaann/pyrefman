"""A DOI resolver for pyrefman, speaking doi.org content negotiation.

``doi.org`` answers a request for ``application/vnd.citationstyles.csl+json`` with the
CSL-JSON view of whichever registration agency holds the DOI, so one client covers
Crossref and DataCite alike. The package also owns the ``doi`` identifier kind: the
spellings the core accepted before ADR-0012 (a ``doi:`` prefix, a ``doi.org`` URL, the
bare value) are the spellings this kind accepts.
"""

from __future__ import annotations

import re
import urllib.parse
from collections.abc import Callable
from typing import Any

from pyrefman.core.http import fetch_json
from pyrefman.core.resolution import IdentifierKind

#: Where doi.org content negotiation starts. The 302 target is the agency's transform.
API = "https://doi.org/"

#: The one media type doi.org returns CSL-JSON for. A wrong Accept silently gets HTML.
CSL_MEDIA_TYPE = "application/vnd.citationstyles.csl+json"

USER_AGENT = "pyrefman-doi/0.1.0a1 (+https://github.com/Icntaann/pyrefman)"

#: The spellings the core accepted before this kind existed, and nothing wider.
_BARE_DOI = re.compile(r"10\.\d{4,9}/\S+")
DOI_PATTERN = re.compile(
    r"(?:doi:|https://doi\.org/|http://dx\.doi\.org/)?" + _BARE_DOI.pattern,
    re.IGNORECASE,
)


def canonical_doi(candidate: str) -> str | None:
    """Return the bare DOI a candidate names, or ``None``.

    Parameters
    ----------
    candidate : str
        A whole spelling: ``doi:10.1234/x``, ``https://doi.org/10.1234/x``,
        ``http://dx.doi.org/10.1234/x`` or ``10.1234/x``.

    Returns
    -------
    str or None
        The value with its prefix or URL removed and sentence punctuation stripped,
        spelled as the caller wrote it. ``None`` when what remains is not a DOI.
    """
    value = candidate.strip()
    for prefix in ("https://doi.org/", "http://dx.doi.org/"):
        if value[: len(prefix)].lower() == prefix:
            value = value[len(prefix) :].strip()
            break
    else:
        if value[:4].lower() == "doi:":
            value = value[4:].strip()
    value = value.rstrip(".,;:!?)]}'\"")
    return value if _BARE_DOI.fullmatch(value) else None


def doi_kind() -> IdentifierKind:
    """The ``doi`` kind, owned by this package (ADR-0012).

    Returns
    -------
    IdentifierKind
        Scheme ``"doi"``, the pattern that matches a whole spelling in
        ``Identifier.parse`` and a DOI inside prose in ``find_identifiers``, and
        ``canonical_doi``, which returns the bare value or refuses the candidate.
    """
    return IdentifierKind(scheme="doi", patterns=(DOI_PATTERN,), validate=canonical_doi)


#: Crossref's CSL transform leaves ``type`` in Crossref's vocabulary; DataCite already
#: sends CSL. A Crossref name never collides with a CSL one, so both can be mapped.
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

#: CSL item types the CSL-JSON view may already carry. Left untouched.
CSL_TYPES = frozenset(
    {
        "article",
        "article-journal",
        "article-magazine",
        "article-newspaper",
        "bill",
        "book",
        "broadcast",
        "chapter",
        "classic",
        "collection",
        "dataset",
        "document",
        "entry",
        "entry-dictionary",
        "entry-encyclopedia",
        "event",
        "figure",
        "graphic",
        "hearing",
        "interview",
        "legal_case",
        "legislation",
        "manuscript",
        "map",
        "motion_picture",
        "musical_score",
        "pamphlet",
        "paper-conference",
        "patent",
        "performance",
        "periodical",
        "personal_communication",
        "post",
        "post-weblog",
        "regulation",
        "report",
        "review",
        "review-book",
        "software",
        "song",
        "speech",
        "standard",
        "thesis",
        "treaty",
        "webpage",
    }
)

#: Fields both agencies send as strings; taken only when they carry something.
TEXT_FIELDS = (
    "title",
    "container-title",
    "container-title-short",
    "publisher",
    "volume",
    "issue",
    "page",
    "language",
    "URL",
)

#: CSL wants these as one string; an agency may still send a list.
LIST_FIELDS = ("ISSN", "ISBN")

#: People, best first: Crossref sends both authors and editors on some records.
NAME_FIELDS = ("author", "editor", "translator")

#: A CSL name's own keys. Crossref's ``sequence``, ``affiliation`` and ``role`` are not.
NAME_KEYS = (
    "family",
    "given",
    "literal",
    "suffix",
    "particle",
    "non-dropping-particle",
    "dropping-particle",
)

#: Where a work's date may live, best first.
DATE_FIELDS = ("issued", "published-print", "published-online", "published")


class DoiResolver:
    """Looks a DOI up through doi.org content negotiation.

    Parameters
    ----------
    fetch : callable, optional
        Takes a URL and returns the parsed JSON object. Injectable so a test can
        answer without the network; defaults to a real request with ``timeout``.
    timeout : float, default: 15.0
        Seconds before a request is given up on. Ignored when ``fetch`` is given.

    Attributes
    ----------
    name : str
        ``"doi"``, recorded as the provenance origin. The service is doi.org, not the
        registration agency behind it (ADR-0010).
    schemes : tuple of str
        ``("doi",)`` — the only scheme it answers for.
    priority : int
        ``10``. A more specific resolver that returns richer fields claims a lower
        number and answers first; this one is the fallback for every agency.
    """

    name = "doi"
    schemes: tuple[str, ...] = ("doi",)
    priority = 10

    def __init__(
        self, fetch: Callable[[str], dict[str, Any]] | None = None, timeout: float = 15.0
    ) -> None:
        self._fetch: Callable[[str], dict[str, Any]] = fetch or (
            lambda url: _document(url, timeout)
        )

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        """Look a DOI up and return CSL fields, or a reason why there are none.

        Parameters
        ----------
        identifier : str
            The bare DOI, without the ``doi:`` prefix or a resolver URL.

        Returns
        -------
        fields : dict or None
            CSL fields when doi.org knows the work. ``None`` otherwise.
        error : str or None
            A sentence the caller can show the user: an unregistered DOI, a
            malformed one, a timeout or a body that is not CSL JSON. ``None`` on
            success.

        Notes
        -----
        Nothing raises. Status is checked before the body is parsed, because 400 and
        404 answers are HTML; a 200 is not success either, because a wrong ``Accept``
        silently returns a publisher's web page.
        """
        try:
            document = self._fetch(API + urllib.parse.quote(identifier, safe="/"))
        except LookupError as error:
            return None, str(error)
        except _Answered as answered:
            return None, f"doi.org answered {answered.status} for {identifier}"
        except _Unusable as unusable:
            return None, f"doi.org sent an unusable answer: {unusable}"
        except TimeoutError as error:  # an injected fetch that timed out
            return None, f"doi.org sent an unusable answer: {error}"
        except OSError as error:  # an injected fetch raising HTTPError or URLError
            code = getattr(error, "code", None)
            if code is not None:
                return None, f"doi.org answered {code} for {identifier}"
            return None, f"doi.org unreachable: {getattr(error, 'reason', error)}"
        except (TypeError, ValueError) as error:
            return None, f"doi.org sent an unusable answer: {error}"

        if not isinstance(document, dict):
            return None, "doi.org sent an unusable answer: not an object"

        fields = to_csl(document, identifier)
        if not fields.get("title"):
            return None, f"doi.org has no title for {identifier}"
        return fields, None


def to_csl(document: dict[str, Any], identifier: str | None = None) -> dict[str, Any]:
    """The CSL-JSON view as fields the model accepts.

    Parameters
    ----------
    document : dict
        The JSON object doi.org returned. Both agencies send CSL-JSON already.
    identifier : str, optional
        The DOI as the caller wrote it. Used in preference to the body's ``DOI``,
        which DataCite echoes upper-cased; a hand-typed lowercase DOI would stop
        matching its own lookup.

    Returns
    -------
    dict
        CSL fields. Keys the model owns (``id``) and keys CSL has no field for
        (``copyright``) are left out rather than handed over to be raised about. An
        unknown type falls back to ``article``.
    """
    fields: dict[str, Any] = {}

    for name in TEXT_FIELDS:
        text = _text(document.get(name))
        if text:
            fields[name] = text
    for name in LIST_FIELDS:
        text = _text(document.get(name))
        if text:
            fields[name] = text

    for name in NAME_FIELDS:
        names = _names(document.get(name))
        if names:
            fields[name] = names
            break

    for name in DATE_FIELDS:
        issued = _date(document.get(name))
        if issued:
            fields["issued"] = issued
            break

    raw_type = document.get("type")
    if isinstance(raw_type, str) and raw_type in CSL_TYPES:
        fields["type"] = raw_type
    elif isinstance(raw_type, str):
        fields["type"] = TYPE_MAP.get(raw_type, "article")
    else:
        fields["type"] = "article"

    doi = identifier or _text(document.get("DOI"))
    if doi:
        fields["DOI"] = doi
    return fields


def _text(value: Any) -> str | None:
    """A string field, taking the first entry when an agency sent a list."""
    if isinstance(value, str):
        text = value.strip()
        return text or None
    if isinstance(value, list) and value and isinstance(value[0], str):
        text = value[0].strip()
        return text or None
    return None


def _names(value: Any) -> list[dict[str, str]]:
    """CSL names, without the agency's bookkeeping keys."""
    if not isinstance(value, list):
        return []
    names: list[dict[str, str]] = []
    for person in value:
        if not isinstance(person, dict):
            continue
        name = {
            key: str(person[key]).strip()
            for key in NAME_KEYS
            if isinstance(person.get(key), str) and person[key].strip()
        }
        if not name and isinstance(person.get("name"), str) and person["name"].strip():
            name = {"literal": person["name"].strip()}
        if name:
            names.append(name)
    return names


def _date(value: Any) -> dict[str, list[list[int]]] | None:
    """A CSL date, keeping exactly the date-parts the agency sent."""
    if not isinstance(value, dict):
        return None
    parts = value.get("date-parts")
    if not isinstance(parts, list) or not parts:
        return None
    first = parts[0]
    if not isinstance(first, list) or not first:
        return None
    if not all(isinstance(part, int) for part in first):
        return None
    return {"date-parts": [first]}


class _Answered(Exception):
    """A status a source answered with, kept for the resolver's own sentence."""

    def __init__(self, status: int) -> None:
        super().__init__(f"HTTP {status}")
        self.status = status


class _Unusable(Exception):
    """An answer that arrived but cannot be read; the message is the helper's sentence."""


def _document(url: str, timeout: float) -> dict[str, Any]:
    """One doi.org answer, read through the shared fetch helper.

    The helper reports a failure as a value, while an injected ``fetch`` raises for one.
    The default fetch is turned back into that shape here so ``resolve`` keeps one wording
    path, and the helper's ``kind`` decides which sentence it produces.
    """
    answer, document = fetch_json(
        url,
        accept=CSL_MEDIA_TYPE,
        timeout=timeout,
        media_types=(CSL_MEDIA_TYPE,),
        user_agent=USER_AGENT,
    )
    if answer.kind in ("status", "redirect"):
        raise _Answered(answer.status)
    if answer.kind == "media-type":
        raise _Unusable(f"doi.org answered {answer.media_type}, not CSL JSON")
    if answer.kind == "network":
        raise OSError(answer.error or "")
    if answer.error is not None:
        raise _Unusable(answer.error)
    return document
