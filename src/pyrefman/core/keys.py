"""The rule that turns a Reference into a citation key."""

from __future__ import annotations

import unicodedata
from collections.abc import Callable, Iterable

from .model import Reference

KeyFn = Callable[[Reference, frozenset[str]], str]


def family_name(reference: Reference) -> str:
    """The first author's family name, transliterated and stripped.

    Parameters
    ----------
    reference : Reference
        The work to name.

    Returns
    -------
    str
        Lowercase ASCII letters and digits only. A record without authors counts as
        ``anon``, so a key can still be derived from it.
    """
    family = (reference.authors()[0] if reference.authors() else "anon").lower()
    ascii_family = unicodedata.normalize("NFKD", family).encode("ascii", "ignore").decode()
    return "".join(character for character in ascii_family if character.isalnum())


def default_key(reference: Reference, taken: frozenset[str]) -> str:
    """Derive the key a record gets when the caller names none.

    Family name plus year, lowercased and stripped to ASCII letters and digits.
    Transliterates first, so ``Müller`` becomes ``muller`` rather than ``müller``: a
    citation key ends up in filenames and shell commands.

    Parameters
    ----------
    reference : Reference
        The work to name.
    taken : frozenset of str
        Keys already in use. Accepted because every key function has the same shape;
        uniqueness is applied afterwards by :func:`ensure_unique`.

    Returns
    -------
    str
        The wanted key, which may still collide.
    """
    return f"{family_name(reference)}{reference.year}"


def ensure_unique(key: str, taken: Iterable[str]) -> tuple[str, str | None]:
    """Make a key unique by appending a suffix.

    Two references sharing a key would share a record path, and the second write would
    silently destroy the first.

    Parameters
    ----------
    key : str
        The wanted key.
    taken : iterable of str
        Keys and aliases currently in use.

    Returns
    -------
    key : str
        The usable key: ``key`` itself, else the first free ``key`` + letter, else
        ``key-N``.
    collision : str or None
        The original key when it had to change, so the caller can report the rename;
        ``None`` when nothing was taken.
    """
    available = set(taken)
    if key not in available:
        return key, None

    original = key
    for suffix in "abcdefghijklmnopqrstuvwxyz":
        candidate = f"{key}{suffix}"
        if candidate not in available:
            return candidate, original

    counter = 2
    while f"{key}-{counter}" in available:
        counter += 1
    return f"{key}-{counter}", original
