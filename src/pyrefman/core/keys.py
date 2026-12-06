"""The rule that turns a Reference into a citation key."""

from __future__ import annotations

import unicodedata
from collections.abc import Callable, Iterable

from .model import Reference

KeyFn = Callable[[Reference, frozenset[str]], str]


def family_name(reference: Reference) -> str:
    """The first author's family name, transliterated and stripped."""
    family = (reference.authors()[0] if reference.authors() else "anon").lower()
    ascii_family = unicodedata.normalize("NFKD", family).encode("ascii", "ignore").decode()
    return "".join(character for character in ascii_family if character.isalnum())


def default_key(reference: Reference, taken: frozenset[str]) -> str:
    """Family name plus year, lowercased and stripped to ASCII letters and digits.

    Transliterates first, so ``Müller`` becomes ``muller`` rather than ``müller``:
    a citation key ends up in filenames and shell commands.
    """
    return f"{family_name(reference)}{reference.year}"


def ensure_unique(key: str, taken: Iterable[str]) -> tuple[str, str | None]:
    """Make a key unique by appending a suffix.

    Returns the usable key and, when it had to change, the key it collided with.
    Two references sharing a key would share a record path, and the second write
    would silently destroy the first.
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
