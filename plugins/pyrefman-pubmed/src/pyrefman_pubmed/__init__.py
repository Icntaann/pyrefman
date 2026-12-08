"""The PMID kind and a PubMed resolver for pyrefman."""

from __future__ import annotations

import re
import urllib.parse
import xml.etree.ElementTree as ET
from collections.abc import Callable
from typing import Any

from pyrefman_medline import entries_from_text

from pyrefman.core.http import fetch

__all__ = ["PubmedKind", "PubmedResolver"]

#: A PMID is one to eight digits, never zero. PubMed answers ``id=0`` with HTTP 400.
_PMID = r"[1-9][0-9]{0,7}"

#: NCBI's efetch endpoint; one id, PubMed XML.
EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"

#: Names the package and says where its source lives, as NCBI's usage note asks.
USER_AGENT = "pyrefman-pubmed/0.1.0a1 (+https://github.com/Icntaann/pyrefman)"

#: What an injected fetch returns: the HTTP status and the body, already decoded.
FetchResult = tuple[int, str]

#: The spellings that claim a PMID: the prefix and the two URL shapes PubMed uses.
#: A trailing digit boundary keeps a nine-digit value from being claimed as its first
#: eight; a shorter value inside a longer number is never a PMID.
PATTERNS = (
    re.compile(rf"pmid:\s*({_PMID})(?![0-9])", re.IGNORECASE),
    re.compile(rf"(?:https?://)?pubmed\.ncbi\.nlm\.nih\.gov/({_PMID})(?![0-9])/?", re.IGNORECASE),
    re.compile(
        rf"(?:https?://)?(?:www\.)?ncbi\.nlm\.nih\.gov/pubmed/({_PMID})(?![0-9])/?",
        re.IGNORECASE,
    ),
)


class PubmedKind:
    """The form of a PubMed identifier, so the core can recognise one.

    A PMID is claimed only when it is written with the ``pmid:`` prefix or as a PubMed
    URL. Bare digits are not an identifier: any run of digits could be a page, a year or
    a postal code, and the PDF importer's text scan would send all of them to the
    resolver.

    Attributes
    ----------
    scheme : str
        ``"pmid"``, the scheme this kind owns and a resolver answers for.
    patterns : tuple of re.Pattern
        The prefixed id and the two URL spellings, each capturing the digits.
    """

    scheme = "pmid"
    patterns = PATTERNS

    def validate(self, candidate: str) -> str | None:
        """Return the canonical PMID for one candidate, or ``None`` to refuse it.

        Parameters
        ----------
        candidate : str
            The whole match a pattern found, including its prefix or URL.

        Returns
        -------
        str or None
            The digits alone, the form the resolver receives. ``None`` when the
            candidate is not one of the spellings, such as a bare number or a
            non-numeric value.
        """
        text = candidate.strip()
        for pattern in self.patterns:
            match = pattern.fullmatch(text)
            if match is not None:
                return match.group(1)
        return None


class PubmedResolver:
    """Looks a PMID up in PubMed's own metadata service.

    The fields come from :func:`pyrefman_medline.entries_from_text`, so a resolved
    record carries exactly what an import of the same response body carries. Nothing
    raises: an unknown PMID, a refusal, a rate limit, a network failure and a malformed
    body are all answers to a lookup, reported as a sentence.

    Parameters
    ----------
    fetch : callable, optional
        Takes a URL and returns ``(status, body)`` with the body already decoded.
        Injectable so a test can answer with a recorded response instead of the live
        endpoint; defaults to a request with ``timeout``.
    timeout : float, default: 15.0
        Seconds before a request is given up on. Ignored when ``fetch`` is given.

    Attributes
    ----------
    name : str
        ``"pubmed"``, recorded as the provenance source of the fields.
    schemes : tuple of str
        ``("pmid",)``, the only scheme it answers for.
    """

    name = "pubmed"
    schemes: tuple[str, ...] = ("pmid",)

    def __init__(
        self,
        fetch: Callable[[str], FetchResult] | None = None,
        timeout: float = 15.0,
    ) -> None:
        self._fetch = fetch or (lambda url: _get(url, timeout))

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        """Look a PMID up and return CSL fields, or a reason why there are none.

        Parameters
        ----------
        identifier : str
            The bare PMID, one to eight digits.

        Returns
        -------
        fields : dict or None
            CSL fields, plus ``type`` and ``custom.refman.identifiers.pmid``. ``None``
            when PubMed has no record or the lookup failed.
        error : str or None
            A sentence the caller can show the user. ``None`` on success.

        Notes
        -----
        An unknown PMID is HTTP 200 with an empty ``PubmedArticleSet``, so "no such
        record" is read from the body; a 400 carries an ``eFetchResult`` with the
        service's own sentence, and a 429 is a rate limit.
        """
        url = f"{EFETCH}?db=pubmed&id={urllib.parse.quote(identifier, safe='')}&retmode=xml"
        try:
            status, body = self._fetch(url)
        except OSError as error:
            return None, f"PubMed unreachable for PMID {identifier}: {error}"

        if status == 429:
            return None, f"PubMed rate limit reached for PMID {identifier}; try again shortly"

        root, parse_error = _parse(body)
        if root is not None and _local(root.tag) == "eFetchResult":
            sentence = _error_sentence(root) or "the service refused the id"
            return None, f"PubMed answered {status} for PMID {identifier}: {sentence}"
        if status != 200:
            return None, f"PubMed answered {status} for PMID {identifier}"
        if parse_error is not None:
            return None, f"PubMed sent an unusable answer for PMID {identifier}: {parse_error}"

        entries, _ = entries_from_text(body)
        if not entries:
            return None, f"PubMed has no record for PMID {identifier}"

        entry = entries[0]
        fields: dict[str, Any] = dict(entry.fields)
        fields["type"] = entry.type
        if entry.custom:
            fields["custom"] = entry.custom
        return fields, None


def _get(url: str, timeout: float) -> FetchResult:
    """Fetch one URL; a status and its body are the answer, not an exception.

    A rate limit and a refused id are answered with a status, so the body is kept for every
    status. PubMed answers UTF-8; a byte it cannot place is replaced rather than ending the
    lookup. The content type is not judged, as it was not before the shared helper.
    """
    answer = fetch(
        url,
        accept="application/xml",
        timeout=timeout,
        media_types=(),
        user_agent=USER_AGENT,
    )
    if answer.kind == "timeout":
        raise TimeoutError(answer.error or "")
    if answer.kind == "network":
        raise OSError(answer.error or "")
    return answer.status, answer.body.decode("utf-8", "replace")


def _parse(body: str) -> tuple[ET.Element | None, str | None]:
    """The document element, or the reason the body is not XML."""
    try:
        return ET.fromstring(body), None
    except ET.ParseError as error:
        return None, str(error)


def _error_sentence(root: ET.Element) -> str:
    """The text of the first ``ERROR`` element in an ``eFetchResult``."""
    for element in root.iter():
        if _local(element.tag) == "ERROR":
            return _text(element)
    return ""


def _local(tag: object) -> str:
    """An element's name without its namespace."""
    return str(tag).rsplit("}", 1)[-1]


def _text(element: ET.Element) -> str:
    """An element's text with child markup flattened and whitespace collapsed."""
    return " ".join(part.strip() for part in element.itertext() if part.strip())
