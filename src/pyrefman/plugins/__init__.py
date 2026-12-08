"""Plugins: importers, exporters, resolvers, kinds, layouts and repositories by contract."""

from __future__ import annotations

from .registry import GROUPS, Registry


def default_registry(discover: bool = True) -> Registry:
    """The registry a plain ``ReferenceManager`` starts with.

    Parameters
    ----------
    discover : bool, default: True
        Whether to scan the installed distributions. ``False`` yields a registry a
        caller fills by hand, which is what a test wants.

    Returns
    -------
    Registry
        Filled from the entry points of whatever is installed. The core ships no
        importer or exporter itself: BibTeX, Crossref, arXiv and PDF are separate
        distributions, so a bare install simply has none of them.
    """
    registry = Registry()
    if discover:
        registry.discover()
    return registry


__all__ = ["GROUPS", "Registry", "default_registry"]
