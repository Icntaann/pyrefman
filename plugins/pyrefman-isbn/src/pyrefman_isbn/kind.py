"""What an ISBN looks like, and the one spelling the rest of the library sees."""

from __future__ import annotations

import re

from pyrefman.core.resolution import IdentifierKind

from .numbers import _canonical_isbn

#: An ISBN with an optional ``ISBN:`` label and optional hyphens or spaces. The
#: thirteen-digit branch accepts only a 978/979 prefix; the ten-digit branch keeps a
#: possible ``X`` check character, which the validator reads.
_ISBN = re.compile(
    r"(?<!\d)(?:isbn[\s:]*)?"
    r"(?:97[89](?:[\s-]?\d){10}|(?:[\dXx][\s-]?){9}[\dXx])"
    r"(?!\d)",
    re.IGNORECASE,
)


def isbn_kind() -> IdentifierKind:
    """The ISBN kind the ``pyrefman.identifiers`` entry point registers.

    Returns
    -------
    IdentifierKind
        Scheme ``"isbn"``, the patterns that find an ISBN and a validator that returns
        the canonical thirteen-digit form or refuses the candidate.
    """
    return IdentifierKind(scheme="isbn", patterns=(_ISBN,), validate=_canonical_isbn)
