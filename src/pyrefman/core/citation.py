"""Rendering a reference as an in-text citation."""

from __future__ import annotations

from .model import Reference

#: Styles the core can render without a CSL processor.
STYLES = ("author-year", "numeric")


def author_year(reference: Reference) -> str:
    """``Smith (2020)``, ``Smith & Doe (2020)``, ``Smith et al. (2020)``.

    The shape follows the usual convention: one name, two names joined, three or more
    collapsed, since the reader needs a handle, not a list.

    Parameters
    ----------
    reference : Reference
        The work to cite.

    Returns
    -------
    str
        Name and year. Without authors the title stands in, and without a year ``n.d.``;
        a citation is never left blank.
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
    """``[3]``, the reference's place in the library's key order.

    Parameters
    ----------
    position : int
        One-based place in the key order, as :meth:`ReferenceManager.cite` counts it.

    Returns
    -------
    str
        The marker, in brackets.
    """
    return f"[{position}]"


def render(reference: Reference, style: str, position: int) -> str:
    """Cite a reference in one of the styles the core knows.

    Parameters
    ----------
    reference : Reference
        The work to cite.
    style : str
        One of :data:`STYLES`.
    position : int
        One-based place in the key order. Only the numeric style reads it.

    Returns
    -------
    str
        The in-text marker.

    Raises
    ------
    ValueError
        If the style is not one of :data:`STYLES`. Named in the message, because a
        typo should say what is allowed.
    """
    if style == "author-year":
        return author_year(reference)
    if style == "numeric":
        return numeric(position)
    raise ValueError(f"unknown citation style {style!r}: try one of {', '.join(STYLES)}")
