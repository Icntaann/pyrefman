"""What an ISBN looks like, and the one spelling the rest of the library sees."""

from __future__ import annotations

import re

from pyrefman.core.resolution import IdentifierKind

#: An ISBN with an optional ``ISBN:`` label and optional hyphens or spaces. The
#: thirteen-digit branch accepts only a 978/979 prefix; the ten-digit branch keeps a
#: possible ``X`` check character, which the validator reads.
_ISBN = re.compile(
    r"(?<!\d)(?:isbn[\s:]*)?"
    r"(?:97[89](?:[\s-]?\d){10}|(?:[\dXx][\s-]?){9}[\dXx])"
    r"(?!\d)",
    re.IGNORECASE,
)

#: The label a caller may put in front of the value, with whatever spacing follows it.
_LABEL = re.compile(r"^isbn[\s:]*", re.IGNORECASE)

#: Separators an ISBN may be written with; none of them changes the value.
_SEPARATORS = re.compile(r"[\s-]")


def isbn_kind() -> IdentifierKind:
    """The ISBN kind the ``pyrefman.identifiers`` entry point registers.

    Returns
    -------
    IdentifierKind
        Scheme ``"isbn"``, the patterns that find an ISBN and a validator that returns
        the canonical thirteen-digit form or refuses the candidate.
    """
    return IdentifierKind(scheme="isbn", patterns=(_ISBN,), validate=_canonical_isbn)


def _canonical_isbn(candidate: str) -> str | None:
    """Return the thirteen-digit form of an ISBN, or ``None`` when it is not one.

    Parameters
    ----------
    candidate : str
        A value a pattern matched: bare, hyphenated, spaced, or carrying an
        ``ISBN:`` label. Surrounding whitespace is ignored.

    Returns
    -------
    str or None
        Thirteen digits with the ``978``/``979`` prefix. A valid ten-digit value is
        converted locally, because a catalogue's own ten/ thirteen pairing can be
        wrong. ``None`` when the length, prefix or check digit says it is not an ISBN.
    """
    value = _LABEL.sub("", candidate.strip())
    value = _SEPARATORS.sub("", value).upper()

    if len(value) == 10:
        return _isbn13_from_10(value)
    if len(value) == 13:
        return value if value[:3] in {"978", "979"} and _valid_13(value) else None
    return None


def _valid_13(value: str) -> bool:
    """Whether a thirteen-digit string passes the ISBN-13 check digit."""
    if not value.isdigit():
        return False
    total = sum(int(digit) * (1 if index % 2 == 0 else 3) for index, digit in enumerate(value))
    return total % 10 == 0


def _isbn13_from_10(value: str) -> str | None:
    """Convert a ten-digit ISBN to its thirteen-digit form, or refuse it."""
    if not (value[:9].isdigit() and (value[9].isdigit() or value[9] == "X")):
        return None

    total = sum(
        (10 - index) * (10 if character == "X" else int(character))
        for index, character in enumerate(value)
    )
    if total % 11 != 0:
        return None

    payload = "978" + value[:9]
    check = (10 - sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(payload)) % 10) % 10
    return payload + str(check)


def _isbn10_from_13(value: str) -> str | None:
    """The ten-digit twin of a thirteen-digit ISBN, when the scheme has one.

    Parameters
    ----------
    value : str
        A canonical thirteen-digit ISBN.

    Returns
    -------
    str or None
        The ten-digit form for a ``978`` ISBN, with ``X`` as the check character when
        the arithmetic calls for it. ``None`` for a ``979`` ISBN, because the ten-digit
        scheme is defined only for the ``978`` prefix.
    """
    if len(value) != 13 or not value.isdigit() or value[:3] != "978":
        return None

    payload = value[3:12]
    remainder = sum((10 - index) * int(digit) for index, digit in enumerate(payload)) % 11
    check = (11 - remainder) % 11
    return payload + ("X" if check == 10 else str(check))
