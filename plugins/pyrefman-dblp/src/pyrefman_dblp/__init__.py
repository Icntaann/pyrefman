"""The DBLP identifier kind and resolver for pyrefman."""

from __future__ import annotations

import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable
from typing import Any

from pyrefman.core.resolution import IdentifierKind

#: A dblp key is a stream, a venue and a suffix. It is case-sensitive, so never fold it.
_KEY = r"[A-Za-z][A-Za-z0-9_-]*(?:/[^/\s]+){2,}"

#: The wrappers dblp itself emits: the scheme prefix and the record URL. A bare key is
#: not a spelling a caller can hand in: any three-segment slash string would be claimed.
_WRAPPED = re.compile(
    rf"(?:dblp:|(?:https?://)?(?:www\.)?dblp\.org/rec/)(?P<key>{_KEY})(?:\.html|\.xml)?",
    re.IGNORECASE,
)

_SUFFIXES = (".html", ".xml")

#: Where dblp answers one record, addressed by the key itself.
RECORD = "https://dblp.org/rec/{key}.xml"

USER_AGENT = "pyrefman-dblp/0.1.0a1 (+https://github.com/Icntaann/pyrefman)"

#: The publication element dblp writes, in the citation vocabulary CSL uses.
TYPE_MAP = {
    "article": "article-journal",
    "book": "book",
    "data": "dataset",
    "incollection": "chapter",
    "inproceedings": "paper-conference",
    "mastersthesis": "thesis",
    "phdthesis": "thesis",
    "proceedings": "book",
    "series": "book",
}

#: What to call a publication element this package has not met yet.
DEFAULT_TYPE = "article"

#: An ``<ee>`` that is really a DOI, wrapped as the publisher registered it.
_DOI_URLS = ("https://doi.org/", "http://dx.doi.org/")


def validate(candidate: str) -> str | None:
    """Return the bare dblp key a spelling names, or ``None`` when it names none.

    Parameters
    ----------
    candidate : str
        A ``dblp:`` value or a ``dblp.org/rec/...`` URL with or without ``.html`` or
        ``.xml``. Surrounding whitespace is ignored.

    Returns
    -------
    str or None
        The key with every wrapper removed and its case preserved, or ``None`` when the
        candidate is not a dblp key.
    """
    text = candidate.strip()
    match = _WRAPPED.fullmatch(text)
    if match is None:
        return None
    key = match.group("key")
    for suffix in _SUFFIXES:
        if key.lower().endswith(suffix):
            key = key[: -len(suffix)]
            break
    return key


class DblpKind(IdentifierKind):
    """The identifier kind for a dblp record key.

    Attributes
    ----------
    scheme : str
        ``"dblp"``, the only scheme this package owns.
    patterns : tuple of re.Pattern
        The ``dblp:`` prefix and the ``dblp.org/rec/`` URL, each with an optional
        ``www.`` and an optional ``.html`` or ``.xml`` suffix.
    validate : callable
        ``validate``, which returns the bare key or refuses the candidate.

    Notes
    -----
    The scheme is ``"dblp"`` and the canonical value is the bare key, such as
    ``conf/nips/VaswaniSPUJGKP17``. A bare key is not a spelling the kind accepts —
    every three-segment slash string would be claimed — so a caller adds the prefix
    or the record URL. The key is never lower-cased: dblp generates it with mixed case
    and two spellings of one key must not become two works.
    """

    def __init__(self) -> None:
        super().__init__(scheme="dblp", patterns=(_WRAPPED,), validate=validate)


def to_csl(document: str | bytes) -> dict[str, Any]:
    """One dblp record as CSL fields plus the identifier CSL cannot hold.

    Parameters
    ----------
    document : str or bytes
        The ``<dblp>`` document dblp answers for one key. It is parsed as XML, so a
        malformed body raises the parser's error rather than returning half a record.

    Returns
    -------
    dict
        CSL fields. The title loses dblp's trailing period; each author is a
        ``literal`` name unless the record gives ``given`` and ``family`` children;
        the book or journal title becomes ``container-title``; the year becomes
        ``issued``; the publication element's name becomes the CSL type. A DOI is
        mined from an ``<ee>``, and ``URL`` is the record's own address because dblp's
        ``<url>`` is a relative database path. The bare key goes under
        ``custom.refman.identifiers``.

    Raises
    ------
    xml.etree.ElementTree.ParseError
        When the document is not XML.
    ValueError
        When the root is not ``<dblp>``, it holds no publication element, or the
        element carries no key.
    """
    root = ET.fromstring(document)
    if _local(root.tag) != "dblp":
        raise ValueError(f"root element is {_local(root.tag)!r}, not 'dblp'")
    entries = list(root)
    if not entries:
        raise ValueError("the document holds no publication element")
    entry = entries[0]
    record_type = _local(entry.tag)
    key = (entry.get("key") or "").strip()
    if not key:
        raise ValueError("the record carries no key")

    fields: dict[str, Any] = {}
    title = _text_of(entry, "title")
    if title:
        fields["title"] = _without_period(title)

    authors = _names(entry)
    if authors:
        fields["author"] = authors

    container = _text_of(entry, "booktitle") or _text_of(entry, "journal")
    if container:
        fields["container-title"] = container

    year = _text_of(entry, "year")
    if year.isdigit():
        fields["issued"] = {"date-parts": [[int(year)]]}

    for source, name in (("volume", "volume"), ("number", "issue"), ("pages", "page")):
        value = _text_of(entry, source)
        if value:
            fields[name] = value

    doi = _doi(entry)
    if doi:
        fields["DOI"] = doi
    fields["URL"] = f"https://dblp.org/rec/{key}"

    fields["type"] = TYPE_MAP.get(record_type, DEFAULT_TYPE)
    fields["custom"] = {"identifiers": {"dblp": key}}
    return fields


def _local(tag: str) -> str:
    """The element name without an XML namespace, if one was written anyway."""
    return tag.rpartition("}")[2]


def _children(parent: ET.Element, name: str) -> list[ET.Element]:
    """Every direct child with this element name, namespace or not."""
    return [child for child in parent if _local(child.tag) == name]


def _text(element: ET.Element) -> str:
    """The element's text with every run of whitespace folded to one space."""
    return " ".join("".join(element.itertext()).split())


def _text_of(parent: ET.Element, name: str) -> str:
    """The text of the first child with this element name, or an empty string."""
    for child in _children(parent, name):
        return _text(child)
    return ""


def _without_period(title: str) -> str:
    """dblp ends every title with a period; CSL does not want it."""
    return title.removesuffix(".")


def _names(entry: ET.Element) -> list[dict[str, str]]:
    """The record's authors, split only when the record marks the split itself."""
    names: list[dict[str, str]] = []
    for author in _children(entry, "author"):
        given = _text_of(author, "given")
        family = _text_of(author, "family")
        if given and family:
            names.append({"family": family, "given": given})
            continue
        literal = _text(author)
        if literal:
            names.append({"literal": literal})
    return names


def _doi(entry: ET.Element) -> str:
    """The DOI the record carries in an ``<ee>``, if any."""
    for ee in _children(entry, "ee"):
        value = _text(ee)
        lowered = value.lower()
        for prefix in _DOI_URLS:
            if lowered.startswith(prefix):
                return value[len(prefix) :].strip()
    return ""


class DblpResolver:
    """Looks a dblp key up in dblp's record endpoint.

    Parameters
    ----------
    fetch : callable, optional
        Takes a bare key and returns the ``<dblp>`` document as text or bytes.
        Injectable so a test answers from a recorded document without the network;
        defaults to a real request with ``timeout``.
    timeout : float, default: 15.0
        Seconds before a request is given up on. Ignored when ``fetch`` is given.

    Attributes
    ----------
    name : str
        ``"dblp"``, recorded as the provenance source of the fields.
    schemes : tuple of str
        ``("dblp",)`` — the only scheme it answers for.
    """

    name = "dblp"
    schemes: tuple[str, ...] = ("dblp",)

    def __init__(
        self, fetch: Callable[[str], str | bytes] | None = None, timeout: float = 15.0
    ) -> None:
        self._fetch = fetch or (lambda key: _get_record(key, timeout))

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        """Look a dblp key up and return CSL fields, or a reason why there are none.

        Parameters
        ----------
        identifier : str
            The bare key, such as ``conf/nips/VaswaniSPUJGKP17``. A caller that came
            through :class:`DblpKind` never passes a prefix or a URL.

        Returns
        -------
        fields : dict or None
            CSL fields when dblp knows the key. ``None`` otherwise.
        error : str or None
            A sentence the caller can show the user: a key dblp does not know, an
            HTTP status, a timeout or a document in a shape not understood. ``None``
            on success.

        Notes
        -----
        Nothing raises. A missing record is one possible answer to a lookup, so it is
        reported like any other.
        """
        try:
            document = self._fetch(identifier)
        except LookupError as error:
            return None, str(error)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None, f"DBLP has no entry for {identifier!r}"
            return None, f"dblp answered {error.code} for {identifier}"
        except urllib.error.URLError as error:
            return None, f"dblp unreachable: {error.reason}"
        except TimeoutError as error:
            return None, f"dblp timed out: {error}"
        except Exception as error:  # noqa: BLE001 - a plugin must not raise through the caller
            return None, f"dblp lookup failed: {error}"

        try:
            fields = to_csl(document)
        except (ET.ParseError, TypeError, ValueError) as error:
            return None, f"dblp sent an unexpected record: {error}"

        if not fields.get("title"):
            return None, f"dblp has no title for {identifier}"
        return fields, None


def _get_record(key: str, timeout: float) -> bytes:
    """The ``<dblp>`` document for one key, as dblp serves it."""
    url = RECORD.format(key=urllib.parse.quote(key, safe="/"))
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/xml"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body: bytes = response.read()
            return body
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise LookupError(f"DBLP has no entry for {key!r}") from error
        raise
