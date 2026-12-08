"""Rendering one reference as a citation."""

from __future__ import annotations

from ..core.citation import render as render_citation
from .context import LibraryContext


class Citing:
    """Rendering a stored reference as a citation in a named style.

    The number a numeric style needs is the reference's position in the library, so the
    store is read on every call rather than at construction.

    Parameters
    ----------
    context : LibraryContext
        The live state the manager shares with its use cases.
    """

    def __init__(self, context: LibraryContext) -> None:
        self._context = context

    def cite(self, key: str, style: str = "author-year") -> str:
        """Render one reference as a citation.

        Parameters
        ----------
        key : str
            Key or alias of the reference.
        style : str, optional
            ``"author-year"`` (default) or ``"numeric"``.

        Returns
        -------
        str
            The rendered citation.

        Raises
        ------
        KeyError
            If no reference carries ``key``.
        """
        reference = self._context.repository.find_by_key(key)
        if reference is None:
            raise KeyError(key)

        ordered = sorted(self._context.repository.all(), key=lambda item: item.citation_key)
        position = ordered.index(reference) + 1
        return render_citation(reference, style, position)
