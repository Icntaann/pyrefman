"""Deciding whether two sets of fields describe the same work."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

#: Identifiers CSL spells in upper case; the first one present identifies a work.
IDENTIFIERS = ("DOI", "ISBN", "ISSN")

_PUNCTUATION = re.compile(r"[^\w\s]", re.UNICODE)
_WHITESPACE = re.compile(r"\s+")


def identifier_of(fields: dict[str, Any]) -> tuple[str, str] | None:
    """The first identifier in the fields, as ``(name, value)``."""
    for name in IDENTIFIERS:
        value = fields.get(name)
        if isinstance(value, str) and value.strip():
            return name, value.strip().lower()
    return None


def normalise_title(title: str) -> str:
    """Fold a title to what makes two spellings comparable.

    Lowercased, transliterated, punctuation dropped, whitespace collapsed — so that
    ``On Widgets`` and ``on widgets.`` are the same work.
    """
    folded = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    folded = _PUNCTUATION.sub(" ", folded.lower())
    return _WHITESPACE.sub(" ", folded).strip()
