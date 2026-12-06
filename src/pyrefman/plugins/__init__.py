"""Plugins: importers, resolvers, renderers and layouts the core knows by contract."""

from __future__ import annotations

from .bibtex import BibTeXExporter, BibTeXImporter
from .registry import GROUPS, Registry


def default_registry(discover: bool = True) -> Registry:
    """The registry a plain ``ReferenceManager`` starts with.

    A normal install discovers the built-in BibTeX support through its entry point.
    Only when nothing is installed — a source checkout without ``pip install`` — does
    it fall back to constructing the importer here.

    Parameters
    ----------
    discover : bool, default: True
        Whether to scan the installed distributions. ``False`` yields a registry a
        caller fills by hand, which is what a test wants.

    Returns
    -------
    Registry
        With the built-in importers guaranteed present, however discovery went.
    """
    registry = Registry()
    if discover:
        registry.discover()
    if "bibtex" not in registry.importers:
        registry.register("importers", BibTeXImporter())
    return registry


__all__ = ["GROUPS", "BibTeXExporter", "BibTeXImporter", "Registry", "default_registry"]
