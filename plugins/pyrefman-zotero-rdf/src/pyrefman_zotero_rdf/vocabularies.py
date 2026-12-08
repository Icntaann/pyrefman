"""One reader for the RDF vocabularies Zotero can write.

A document declares its vocabulary in the root element: Zotero's own export namespace,
BIBO for a Bibliontology export, or the unqualified Dublin Core elements. The reader
chooses by that declaration, then maps each subject with the vocabulary that owns it, so
a document that mixes them imports what it can and reports the rest.
"""

from __future__ import annotations

from pyrefman.core.importing import ImportedEntry

from . import bibliontology, dublin_core, zotero
from .graph import Graph


def entries_from_graph(graph: Graph) -> tuple[list[ImportedEntry], list[str]]:
    """Map every record a declared RDF vocabulary describes onto an entry.

    Parameters
    ----------
    graph : Graph
        A document whose vocabulary one of the readers recognises.

    Returns
    -------
    entries : list of ImportedEntry
        One per record, in document order.
    warnings : list of str
        What was skipped, what was left unmapped and every attachment the document
        names, without a file name.
    """
    entries: list[ImportedEntry] = []
    warnings: list[str] = []
    position = 0
    for resource in graph.all():
        if zotero.is_item(resource):
            position += 1
            entry, notes = zotero.entry_from_resource(resource, graph, position)
        elif bibliontology.is_record(resource):
            entry, notes = bibliontology.entry_for(resource, graph)
        elif dublin_core.is_record(resource):
            entry, notes = dublin_core.entry_for(resource, graph)
        else:
            continue
        if entry is not None:
            entries.append(entry)
        warnings.extend(notes)
    warnings.extend(zotero.attachment_warnings(graph))
    return entries, warnings
