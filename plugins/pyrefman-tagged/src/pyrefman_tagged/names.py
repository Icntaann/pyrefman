"""Turning the names a tagged export writes into CSL name objects."""

from __future__ import annotations

import re
from collections.abc import Sequence

_SPACES = re.compile(r"\s+")
_SEPARATORS = re.compile(r"\s*;\s*")


def csl_name(value: str) -> dict[str, str] | None:
    """Read one author name as a CSL name object.

    Parameters
    ----------
    value : str
        A name as the export writes it: ``Brown, J.M.`` or ``James Marc Brown``.

    Returns
    -------
    dict of str to str or None
        ``family`` and, when the name carries one, ``given``. A comma splits the two
        explicitly; without one the last token is the family name. An empty value yields
        ``None``.
    """
    text = _SPACES.sub(" ", value).strip()
    if not text:
        return None
    if "," in text:
        family, given = text.split(",", 1)
        name = {"family": family.strip()}
        if given.strip():
            name["given"] = given.strip()
        return name
    tokens = text.split()
    if len(tokens) == 1:
        return {"family": tokens[0]}
    return {"family": tokens[-1], "given": " ".join(tokens[:-1])}


def authors_of(
    parts: Sequence[str], separator: re.Pattern[str] = _SEPARATORS
) -> list[dict[str, str]]:
    """Read every author a record carries, one name per tag line or continuation.

    Parameters
    ----------
    parts : sequence of str
        The raw lines of the author tags. Each line is one name, and one line may list
        several names separated by the dialect's ``separator``.
    separator : re.Pattern of str
        Splits one value into several names; semicolons unless a dialect says otherwise.

    Returns
    -------
    list of dict of str to str
        CSL name objects in file order; empty names are left out.
    """
    names: list[dict[str, str]] = []
    for part in parts:
        for chunk in separator.split(part):
            name = csl_name(chunk)
            if name is not None:
                names.append(name)
    return names
