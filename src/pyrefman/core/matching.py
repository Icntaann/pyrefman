"""Deciding whether two sets of fields describe the same work."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

#: Identifiers CSL spells as their own field, in the order the spec names them.
IDENTIFIERS = ("DOI", "ISBN", "arXiv")

_PUNCTUATION = re.compile(r"[^\w\s]", re.UNICODE)
_WHITESPACE = re.compile(r"\s+")


def identifiers_of(fields: dict[str, Any]) -> list[tuple[str, str]]:
    """Every identifier present, normalised, not just the first.

    A work with a DOI and an ISBN is still the same work when only one of them matches.

    Parameters
    ----------
    fields : dict
        CSL fields to inspect. Values that are not non-blank strings are ignored, so a
        half-read record cannot produce a match.

    Returns
    -------
    list of tuple of (str, str)
        Scheme and lowercased value, in :data:`IDENTIFIERS` order.
    """
    found = []
    for name in IDENTIFIERS:
        value = fields.get(name)
        if isinstance(value, str) and value.strip():
            found.append((name, value.strip().lower()))
    return found


def normalise_title(title: str) -> str:
    """Fold a title to what makes two spellings comparable.

    Lowercased, transliterated, punctuation dropped and whitespace collapsed, so that
    ``On Widgets`` and ``on widgets.`` are the same work.

    Parameters
    ----------
    title : str
        The title as stored, in any spelling.

    Returns
    -------
    str
        The folded form, safe to compare with ``==``.
    """
    folded = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    folded = _PUNCTUATION.sub(" ", folded.lower())
    return _WHITESPACE.sub(" ", folded).strip()
