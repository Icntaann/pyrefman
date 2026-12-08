"""An ISBN identifier kind and resolver for pyrefman.

The package owns the ISBN scheme and the three sources that can answer it. Open Library
is registered by the entry point; Google Books and Wikipedia are chosen by constructing
:class:`IsbnResolver` with another ``source``.
"""

from __future__ import annotations

from .kind import canonical_isbn, isbn10_from_13, isbn_kind
from .sources import IsbnResolver

__all__ = ["IsbnResolver", "canonical_isbn", "isbn10_from_13", "isbn_kind"]
