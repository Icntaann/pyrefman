"""The one fold every text goes through before anything compares it.

Case, accent and typographic variant disappear; the script does not. Folding happens before
any index sees the text, so no index folds on its own, and the version of the rule travels
with every stored form of it (ADR-0021).
"""

from __future__ import annotations

import re
import unicodedata

#: Version of the fold rule in :func:`fold`. Changing the rule costs a rebuild of every
#: stored search text and of everything built from it, so the version travels with them
#: (ADR-0021).
FOLD_VERSION = 1


#: The combining marks that carry a Latin letter's accent. NFKD keeps them apart from the
#: letter, so removing these alone folds ``é`` to ``e`` while a Japanese voicing mark —
#: which sits outside this block — survives and ``か`` stays apart from ``が``.
_LATIN_COMBINING = range(0x0300, 0x0370)


_WHITESPACE = re.compile(r"\s+")


def fold(text: str) -> str:
    """Reduce text to the form two spellings compare equal in.

    NFKD splits a letter from its accent, the Latin combining marks are dropped,
    ``casefold`` removes case (so ``ß`` becomes ``ss``), NFC recomposes what is left,
    whitespace collapses to one space and the ends are stripped. The script is kept: only
    the Latin diacritics go, so a Japanese ``か`` and ``が`` stay distinct (ADR-0021).

    Parameters
    ----------
    text : str
        Any text, as stored or as typed in a query.

    Returns
    -------
    str
        The folded form. Nothing else in the library folds.
    """
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(char for char in decomposed if ord(char) not in _LATIN_COMBINING)
    folded = unicodedata.normalize("NFC", without_accents.casefold())
    return _WHITESPACE.sub(" ", folded).strip()
