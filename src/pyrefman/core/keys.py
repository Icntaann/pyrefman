"""The rule that turns a Reference into a citation key."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable

from .model import Reference, validate_key
from .patterns import Pattern, _reference_fields, render

#: Characters a derived citation key may keep after normalization.
_KEY_CHARACTERS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789._:-")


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


def _key_fields(reference: Reference) -> dict[str, str]:
    """The shared raw fields a key pattern reads, without the citation key itself."""
    fields = _reference_fields(reference)
    fields.pop("key")
    return fields


def _normalise_key(rendered: str) -> str:
    """Transliterate a rendered key to lowercase ASCII and validate it."""
    ascii_text = unicodedata.normalize("NFKD", rendered).encode("ascii", "ignore").decode("ascii")
    filtered = "".join(
        character for character in ascii_text.lower() if character in _KEY_CHARACTERS
    )
    return validate_key(filtered or "anon")


def _derive_key(pattern: Pattern, reference: Reference, taken: frozenset[str]) -> str:
    """Derive a citation key from a key Pattern.

    A format string renders the shared raw fields except ``key``, then normalizes
    the result to lowercase ASCII key characters, falling back to ``anon`` when
    it is empty. A callable receives the reference and the keys already taken,
    returns the finished key, and is validated without further normalization.
    """
    if callable(pattern):
        return validate_key(pattern(reference, taken))
    return _normalise_key(render(pattern, **_key_fields(reference)))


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
