"""The ISBN arithmetic the kind and the resolver packages share.

The check digit is needed in two places at once: the kind that accepts a value and a
resolver that converts between the ten- and thirteen-digit spellings. It lives here so a
source package does not have to reach into this one's private names.
"""

from __future__ import annotations

import re

#: The label a caller may put in front of the value, with whatever spacing follows it.
_LABEL = re.compile(r"^isbn[\s:]*", re.IGNORECASE)

#: Separators an ISBN may be written with; none of them changes the value.
_SEPARATORS = re.compile(r"[\s-]")


def canonical_isbn(candidate: str) -> str | None:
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
        converted locally, because a catalogue's own pairing of the ten- and
        thirteen-digit forms can be wrong. ``None`` when the length, prefix or check digit
        says it is not an ISBN.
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


def isbn10_from_13(value: str) -> str | None:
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
