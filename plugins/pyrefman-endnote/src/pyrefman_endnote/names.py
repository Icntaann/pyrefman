"""Turning an EndNote ``Family, Given`` name into a CSL name object.

Both EndNote forms carry a name the same way: authors in the XML export as the text of an
``<author>`` element, in the tagged export after ``%A``. One parser keeps the two readers
from drifting apart.
"""

from __future__ import annotations


def csl_name(value: str) -> dict[str, str]:
    """One EndNote ``Family, Given`` name as a CSL name object.

    Parameters
    ----------
    value : str
        The name as the export wrote it. A comma separates family from given name; a
        value without one is kept as a literal, because a corporate author has no parts.

    Returns
    -------
    dict
        ``family`` and, when present, ``given``, or ``literal``. Empty when the value is
        empty, so a caller can drop it.
    """
    family, comma, given = value.partition(",")
    if not comma:
        return {"literal": value} if value else {}
    name = {"family": family.strip()}
    if given.strip():
        name["given"] = given.strip()
    return name if name["family"] else {}
