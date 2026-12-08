"""An arXiv resolver for pyrefman.

Same contract as the Crossref plugin: a name, the schemes it answers for, and a
``resolve()`` that returns ``(fields, error)``. The arXiv identifier has no CSL field, so
it travels in the record's own ``custom.refman.identifiers`` slot.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

import arxiv

from .kind import arxiv_kind

__all__ = ["ArxivResolver", "arxiv_kind", "to_csl"]

#: arXiv titles arrive with hard-wrapped lines and stray runs of spaces.
_SPACES = re.compile(r"\s+")

#: arXiv versions a paper: 2101.00001v2 is the same work as 2101.00001.
_VERSION = re.compile(r"v\d+$", re.IGNORECASE)

#: A preprint without a journal reference is an ``article``; with one it is published.
#: ``posted-content`` is Crossref's type, not a CSL one — a record carrying it would fail
#: the schema ADR-0002 promises.
JOURNAL_REF_MEANS = "article-journal"
DEFAULT_TYPE = "article"


class ArxivResolver:
    """Looks an identifier up in the arXiv API.

    Parameters
    ----------
    fetch : callable, optional
        Takes an identifier and returns one :class:`arxiv.Result`. Injectable so a test
        can answer without the network; defaults to a real query.
    page_size : int, default: 1
        How many results the default query asks for. Ignored when ``fetch`` is given.

    Attributes
    ----------
    name : str
        ``"arxiv"``, recorded as the provenance source of the fields.
    schemes : tuple of str
        ``("arxiv",)`` — the only scheme it answers for.
    """

    name = "arxiv"
    schemes: tuple[str, ...] = ("arxiv",)

    def __init__(
        self,
        fetch: Callable[[str], arxiv.Result] | None = None,
        page_size: int = 1,
    ) -> None:
        self._fetch = fetch or (lambda identifier: _fetch(identifier, page_size))

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        """Look an arXiv id up and return CSL fields, or a reason why there are none.

        Parameters
        ----------
        identifier : str
            The bare id, such as ``2101.00001`` or ``hep-th/9901001``, with or without
            a version suffix.

        Returns
        -------
        fields : dict or None
            CSL fields plus ``custom.refman.identifiers.arxiv``, because CSL has no
            field for an arXiv id. ``None`` when arXiv does not know the id.
        error : str or None
            A sentence the caller can show the user: no such entry, an HTTP status, or
            a record in a shape not understood. ``None`` on success.

        Notes
        -----
        Nothing raises. The blanket ``except`` is deliberate: a plugin must not take the
        caller down because a library changed its API.
        """
        try:
            result = self._fetch(identifier)
        except StopIteration:
            return None, f"arXiv has no entry for {identifier!r}"
        except arxiv.HTTPError as error:
            return None, f"arXiv answered with status {error.status}"
        except arxiv.ArxivError as error:
            return None, f"arXiv could not be read: {error}"
        except Exception as error:  # noqa: BLE001 - a plugin must not raise through the caller
            return None, f"arXiv lookup failed: {error}"

        try:
            return to_csl(result), None
        except (AttributeError, TypeError, ValueError) as error:
            return None, f"arXiv sent an unexpected record: {error}"


def to_csl(result: arxiv.Result) -> dict[str, Any]:
    """One arXiv result as CSL fields plus the identifier CSL cannot hold.

    Parameters
    ----------
    result : arxiv.Result
        One entry as the API returned it. Attributes are read defensively, because the
        library is pinned but not ours.

    Returns
    -------
    dict
        CSL fields. A title with hard-wrapped lines is unfolded; authors become
        ``literal`` names, since arXiv gives no family/given split; ``journal_ref``
        becomes ``note`` because free text is not a container title; the arXiv id goes
        to ``custom.refman.identifiers``.
    """
    title = _SPACES.sub(" ", getattr(result, "title", "") or "").strip()
    fields: dict[str, Any] = {"title": title} if title else {}

    authors = [
        {"literal": _SPACES.sub(" ", author.name).strip()}
        for author in (getattr(result, "authors", None) or [])
        if getattr(author, "name", "").strip()
    ]
    if authors:
        fields["author"] = authors

    published = getattr(result, "published", None)
    if published is not None:
        fields["issued"] = {"date-parts": [[published.year, published.month, published.day]]}

    journal = (getattr(result, "journal_ref", None) or "").strip()
    if journal:
        # Free text carrying volume and pages ("Phys. Rev. Lett. 126, 061102"): it names
        # the venue but is not a container title, so it goes where free text belongs.
        fields["note"] = _SPACES.sub(" ", journal)
    doi = (getattr(result, "doi", None) or "").strip()
    if doi:
        fields["DOI"] = doi
    entry_id = (getattr(result, "entry_id", None) or "").strip()
    if entry_id:
        fields["URL"] = entry_id

    fields["type"] = JOURNAL_REF_MEANS if journal else DEFAULT_TYPE
    fields["custom"] = {"identifiers": {"arXiv": _short_id(result)}}
    return fields


def _short_id(result: arxiv.Result) -> str:
    """The bare identifier, without the version and without the URL around it."""
    try:
        short = str(result.get_short_id())
    except (AttributeError, TypeError):
        entry = str(getattr(result, "entry_id", "")).rstrip("/")
        short = entry.rsplit("/abs/", 1)[-1]
    return _VERSION.sub("", short)


def _fetch(identifier: str, page_size: int) -> arxiv.Result:
    search = arxiv.Search(id_list=[identifier], max_results=page_size)
    return next(arxiv.Client().results(search))
