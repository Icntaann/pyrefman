"""Plugins: importers, resolvers, renderers and layouts the core knows by contract."""

from __future__ import annotations

from .bibtex import BibTeXExporter, BibTeXImporter
from .registry import GROUPS, Registry


def default_registry(discover: bool = True) -> Registry:
    """The registry a plain ``ReferenceManager`` starts with.

    The built-in BibTeX support is *registered*, not imported by the core: pulling it
    out into its own distribution later means deleting these two lines, nothing else.
    """
    registry = Registry()
    registry.register_importer(BibTeXImporter())
    if discover:
        registry.discover()
    return registry


__all__ = ["GROUPS", "BibTeXExporter", "BibTeXImporter", "Registry", "default_registry"]
