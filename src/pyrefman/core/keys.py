"""The rule that turns a Reference into a citation key."""

from __future__ import annotations

from collections.abc import Callable

from .model import Reference

KeyFn = Callable[[Reference, frozenset[str]], str]


def default_key(reference: Reference, taken: frozenset[str]) -> str:
    """Family name plus year, lowercased and stripped of anything not alphanumeric."""
    family = (reference.authors()[0] if reference.authors() else "anon").lower()
    family = "".join(character for character in family if character.isalnum())
    return f"{family}{reference.year}"
