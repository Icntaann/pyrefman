"""The ISBN identifier kind for pyrefman.

The package owns the ISBN scheme and nothing else: the patterns that find an ISBN and the
validator that returns its canonical thirteen-digit form. The services that can answer an
ISBN are separate distributions — ``pyrefman-openlibrary``, ``pyrefman-googlebooks`` and
``pyrefman-wikipedia`` — which depend on this package and chain by resolver ``priority``
(ADR-0014).
"""

from __future__ import annotations

from .kind import isbn_kind
from .numbers import canonical_isbn, isbn10_from_13

__all__ = ["canonical_isbn", "isbn10_from_13", "isbn_kind"]
