"""What an arXiv identifier looks like, as the package that owns the scheme defines it."""

from __future__ import annotations

import re

from pyrefman.core.resolution import IdentifierKind

#: The identifier itself: a new-style ``2101.00001`` or the pre-2007 ``hep-th/9901001``.
_ID = r"(?:\d{4}\.\d{4,5}|[a-z][a-z-]*(?:\.[a-z]{2})?/\d{7})"

#: What arXiv appends when a paper is replaced: the same work, not a second one.
_VERSION = r"(?:v\d+)?"

#: A match must not begin or end in the middle of another identifier: a DOI starting
#: ``10.1234/2101.00001`` does not carry an arXiv id in its suffix.
_START = r"(?<![0-9a-z/])"
_END = r"(?![0-9a-z])"

#: The spellings a caller may hand in, as the patterns that find each one in text.
PREFIXED = re.compile(rf"{_START}arxiv:{_ID}{_VERSION}{_END}", re.IGNORECASE)
ABS_URL = re.compile(
    rf"{_START}https?://(?:www\.|export\.)?arxiv\.org/abs/{_ID}{_VERSION}{_END}",
    re.IGNORECASE,
)
PDF_URL = re.compile(
    rf"{_START}https?://(?:www\.|export\.)?arxiv\.org/pdf/{_ID}{_VERSION}(?:\.pdf)?{_END}",
    re.IGNORECASE,
)
BARE = re.compile(rf"{_START}{_ID}{_VERSION}{_END}", re.IGNORECASE)

#: Any accepted spelling, with the identifier captured and the version left out of it.
_CANONICAL = re.compile(
    rf"(?:arxiv:|https?://(?:www\.|export\.)?arxiv\.org/(?:abs|pdf)/)?"
    rf"(?P<id>{_ID}){_VERSION}(?:\.pdf)?",
    re.IGNORECASE,
)


def arxiv_kind() -> IdentifierKind:
    """The arXiv kind, built fresh for the registry's entry-point loader.

    Returns
    -------
    IdentifierKind
        The scheme ``"arxiv"``, the patterns that find the prefix, the abs and pdf URLs
        and the bare identifier, and a validator that returns the identifier without its
        version suffix.
    """
    return IdentifierKind(
        scheme="arxiv",
        patterns=(PREFIXED, ABS_URL, PDF_URL, BARE),
        validate=_canonical,
    )


def _canonical(candidate: str) -> str | None:
    """The canonical form of one candidate, or ``None`` when it is not an arXiv id."""
    match = _CANONICAL.fullmatch(candidate.strip())
    return match.group("id") if match is not None else None
