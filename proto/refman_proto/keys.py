"""PROTOTYPE — key function (Q7, Q10).

Users decide how a citation key comes about; the core enforces uniqueness as a safety net,
switchable off.
"""

from __future__ import annotations

from typing import Callable, Iterable

from .model import Reference

KeyFn = Callable[[Reference, frozenset[str]], str]


def default_key(ref: Reference, taken: frozenset[str]) -> str:
    """family name + year, lowercased, stripped of special characters."""
    family = (ref.authors()[0] if ref.authors() else "anon").lower()
    family = "".join(ch for ch in family if ch.isalnum())
    year = ref.year if ref.year != "n.d." else ""
    return f"{family}{year}"


def ensure_unique(key: str, taken: Iterable[str]) -> tuple[str, str | None]:
    """Append a suffix on collision. Returns (key, collided_with)."""
    taken = set(taken)
    if key not in taken:
        return key, None
    original = key
    for suffix in "abcdefghijklmnopqrstuvwxyz":
        candidate = key + suffix
        if candidate not in taken:
            return candidate, original
    counter = 2
    while f"{key}-{counter}" in taken:
        counter += 1
    return f"{key}-{counter}", original
