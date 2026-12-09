"""Reading a live Zotero library, and reading and writing the RDF vocabularies it exports.

A Zotero data directory is a Source: :class:`ZoteroSource` reads every item of every
non-feed library straight out of ``zotero.sqlite``, read-only, and hands the core records
that carry an item's CSL type and title. What the database cannot represent is reported
rather than dropped.

A Zotero export is one RDF/XML document: every item is a subject typed in Zotero's export
vocabulary, with its citation data in the Bibliontology, Dublin Core, FOAF and PRISM
namespaces. The same reader accepts Zotero's plainer exports — unqualified Dublin Core and
Bibliontology RDF — and chooses the vocabulary from what the document declares. Attachments
are reported by name instead of copying a foreign library's files into this one. The writer
produces Zotero's own vocabulary, so an export opens in Zotero and imports back here.

The vocabulary-neutral graph parser in :mod:`pyrefman_zotero.graph` is separate from the
vocabulary mapping in :mod:`pyrefman_zotero.vocabularies`, so a reader can be added or
changed without touching RDF/XML parsing.
"""

from __future__ import annotations

import re
from pathlib import Path
from xml.etree import ElementTree

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.model import Reference
from pyrefman.core.selection import Signature

from . import bibliontology, dublin_core, zotero
from .graph import parse_graph, to_rdf_xml
from .namespaces import BIBO, DC, PREFIXES, ZOTERO
from .source import ZoteroSource
from .vocabularies import entries_from_graph
from .zotero import document_from_references

__all__ = ["ZoteroRdfExporter", "ZoteroRdfImporter", "ZoteroSource", "entries_from_text"]

#: The vocabularies this reader maps, as a document declares them in the root element.
_VOCABULARIES = (ZOTERO, BIBO, DC)

#: A BIBFRAME declaration. BIBFRAME is a different graph model and its documents often
#: bind Dublin Core too, so the Zotero reader must not claim one by a shared namespace.
_BIBFRAME_MARKERS = (
    "id.loc.gov/ontologies/bibframe",
    "bibframe.org/vocab",
)

#: An RDF document that binds one of the vocabularies above and does not declare
#: BIBFRAME. Seeking the declaration from the start of the head keeps detection on the
#: document's own words rather than on the shape of one exporter's line breaks.
_VOCABULARY_DECLARATION = (
    r"(?s)^\s*(?:<\?[^>]*\?>\s*)?<rdf:RDF\b"
    r"(?!.*(?:" + "|".join(map(re.escape, _BIBFRAME_MARKERS)) + r"))"
    r"(?=.*(?:" + "|".join(map(re.escape, _VOCABULARIES)) + r"))"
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
        vocabulary, unqualified Dublin Core or BIBO, and no BIBFRAME declaration, so a
        file shared with BIBFRAME and other RDF importers is claimed by its content.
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
        if any(marker in text for marker in _BIBFRAME_MARKERS):
            return False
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


class ZoteroRdfExporter:
    """Writes references as one Zotero RDF/XML document.

    Every reference becomes one item subject typed in Zotero's own export vocabulary:
    ``z:itemType`` names the Zotero type, the Bibliontology class is the item's RDF type,
    and the citation data sits in Dublin Core, ``dcterms`` and FOAF as Zotero writes it.
    The document is what a colleague can open in Zotero, and what this package's importer
    reads back into the same record.

    Attributes
    ----------
    name : str
        ``"zotero-rdf"``, the format name ``export_to`` asks for.
    extensions : tuple of str
        ``(".rdf", ".xml")``. Zotero writes RDF/XML under either suffix.
    """

    name = "zotero-rdf"
    extensions: tuple[str, ...] = (".rdf", ".xml")

    def write(self, references: list[Reference], path: Path) -> Path:
        """Write references to one RDF/XML file.

        Parameters
        ----------
        references : list of Reference
            The records to write, in the order the library listed them.
        path : pathlib.Path
            The file to write. Overwritten if it exists.

        Returns
        -------
        pathlib.Path
            The file that was written, so a caller can chain or assert on it.
        """
        graph = document_from_references(references)
        destination = Path(path)
        destination.write_text(to_rdf_xml(graph, PREFIXES), encoding="utf-8")
        return destination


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
