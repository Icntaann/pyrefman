"""Rendering a reference as an in-text citation."""

from __future__ import annotations

from .model import Reference

#: Styles the core can render without a CSL processor.
STYLES = ("author-year", "numeric")


def author_year(reference: Reference) -> str:
    """``Smith (2020)``, ``Smith & Doe (2020)``, ``Smith et al. (2020)``.

    The shape follows the usual convention: one name, two names joined, three or more
    collapsed — the reader needs a handle, not a list.
    """
    families = reference.authors()
    if not families:
        family = reference.title or "Anon"
    elif len(families) == 1:
        family = families[0]
    elif len(families) == 2:
        family = f"{families[0]} & {families[1]}"
    else:
        family = f"{families[0]} et al."
    return f"{family} ({reference.year or 'n.d.'})"


def numeric(position: int) -> str:
    """``[3]`` — the reference's place in the library's key order."""
    return f"[{position}]"


def render(reference: Reference, style: str, position: int) -> str:
    if style == "author-year":
        return author_year(reference)
    if style == "numeric":
        return numeric(position)
    raise ValueError(f"unknown citation style {style!r}: try one of {', '.join(STYLES)}")
