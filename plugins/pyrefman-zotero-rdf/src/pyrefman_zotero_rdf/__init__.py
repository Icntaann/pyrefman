"""Reading the RDF vocabularies Zotero can export, leaving attachments where they are.

A Zotero export is one RDF/XML document: every item is a subject typed in Zotero's export
vocabulary, with its citation data in the Bibliontology, Dublin Core, FOAF and PRISM
namespaces. The same reader accepts Zotero's plainer exports — unqualified Dublin Core and
Bibliontology RDF — and chooses the vocabulary from what the document declares. The reader
maps the citation slice onto CSL and reports attachments by name instead of copying a
foreign library's files into this one.

The vocabulary-neutral graph parser in :mod:`pyrefman_zotero_rdf.graph` is separate from the
vocabulary mapping in :mod:`pyrefman_zotero_rdf.vocabularies`, so a reader can be added or
changed without touching RDF/XML parsing.
"""

from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.selection import Signature

from . import bibliontology, dublin_core, zotero
from .graph import parse_graph
from .vocabularies import entries_from_graph

__all__ = ["ZoteroRdfImporter", "entries_from_text"]

#: The vocabularies this reader maps, as a document declares them in the root element.
_VOCABULARIES = (
    "http://www.zotero.org/namespaces/export#",
    "http://purl.org/ontology/bibo/",
    "http://purl.org/dc/elements/1.1/",
)

#: An RDF document that binds any of the vocabularies above in its root element. Seeking
#: the declaration from the start of the head keeps detection on the document's own words
#: rather than on the shape of one exporter's line breaks.
_VOCABULARY_DECLARATION = (
    r"(?s)^\s*(?:<\?[^>]*\?>\s*)?<rdf:RDF\b.*"
    r"(?:http://www\.zotero\.org/namespaces/export#|http://purl\.org/ontology/bibo/|"
    r"http://purl\.org/dc/elements/1\.1/)"
)


class ZoteroRdfImporter:
    """Reads a Zotero RDF/XML export and hands the core CSL-shaped entries.

    Attributes
    ----------
    name : str
        ``"zotero-rdf"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".rdf", ".xml")``. Zotero writes RDF/XML under either suffix.
    signatures : tuple of Signature
        A regex on the document declaration: ``rdf:RDF`` plus one of Zotero's export
        vocabulary, unqualified Dublin Core or BIBO, so a file shared with BIBFRAME and
        other RDF importers is claimed by its content.
    priority : int
        ``0``. The namespace declaration is specific, so no tie-breaker is needed.

    Notes
    -----
    An attachment is a subject of the document, not a record. Its title and path are named
    in the import report and no file is copied: a foreign library's files must not become
    managed attachments here.
    """

    name = "zotero-rdf"
    extensions: tuple[str, ...] = (".rdf", ".xml")
    signatures: tuple[Signature, ...] = (Signature(kind="regex", value=_VOCABULARY_DECLARATION),)
    priority = 0

    def sniff(self, head: str) -> bool:
        """Recognise a declared RDF vocabulary when the signature's layout missed.

        Parameters
        ----------
        head : str
            The decoded head of the file, as selection read it.

        Returns
        -------
        bool
            ``True`` when the head names both RDF and one of the vocabularies this
            reader maps.
        """
        text = head.lstrip("\ufeff \t\r\n")
        if not any(vocabulary in text for vocabulary in _VOCABULARIES):
            return False
        return "<rdf:RDF" in text or "http://www.w3.org/1999/02/22-rdf-syntax-ns#" in text

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one Zotero RDF/XML file.

        Parameters
        ----------
        path : pathlib.Path
            The file to read. It is decoded by
            :func:`pyrefman.core.encoding.read_text`, so a UTF-16 or Windows-1252 export
            imports like any other.

        Returns
        -------
        entries : list of ImportedEntry
            One per item that carries a title, in document order.
        warnings : list of str
            What was skipped, guessed or left out, with the file name. Every attachment is
            named here and none of its files is copied.
        """
        try:
            text = read_text(path)
        except OSError as error:
            return [], [f"{path.name}: unreadable file ({error})"]
        entries, warnings = entries_from_text(text)
        return entries, [f"{path.name}: {warning}" for warning in warnings]


def entries_from_text(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """Parse Zotero RDF/XML that is already text.

    Parameters
    ----------
    text : str
        The whole document, already decoded.

    Returns
    -------
    entries : list of ImportedEntry
        One per item that carries a title, in document order. ``key`` is empty: the RDF
        vocabularies write no citation key, and the manager derives one.
    warnings : list of str
        What was skipped, guessed or left out, without a file name; a document that
        declares none of the vocabularies this reader maps is refused here with a message
        naming the format.
        :meth:`ZoteroRdfImporter.load` prefixes each line with the file it read.
    """
    try:
        graph = parse_graph(text)
    except ElementTree.ParseError as error:
        return [], [f"not a Zotero RDF document: not well-formed XML ({error})"]
    if graph is None:
        return [], ["not a Zotero RDF document: the root element is not rdf:RDF"]
    if not (
        zotero.uses_zotero_namespace(graph)
        or bibliontology.uses_bibliontology(graph)
        or dublin_core.uses_dublin_core(graph)
    ):
        return [], [
            ("not a Zotero RDF document: no Zotero, Dublin Core or Bibliontology vocabulary found")
        ]
    return entries_from_graph(graph)
