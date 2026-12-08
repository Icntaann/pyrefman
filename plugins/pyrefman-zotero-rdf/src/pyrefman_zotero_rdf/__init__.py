"""Reading and writing Zotero RDF/XML exports, leaving their attachments where they are.

A Zotero export is one RDF/XML document: every item is a subject typed in Zotero's export
vocabulary, with its citation data in the Bibliontology, Dublin Core, FOAF and PRISM
namespaces. The reader maps the citation slice onto CSL and reports attachments by name
instead of copying a foreign library's files into this one. The writer produces the same
vocabulary, so an export opens in Zotero and imports back here.

The vocabulary-neutral graph parser in :mod:`pyrefman_zotero_rdf.graph` is separate from the
Zotero mapping in :mod:`pyrefman_zotero_rdf.zotero`, so another RDF vocabulary can share the
parser without borrowing Zotero's namespaces.
"""

from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.model import Reference
from pyrefman.core.selection import Signature

from .graph import parse_graph, to_rdf_xml
from .namespaces import PREFIXES
from .zotero import document_from_references, entries_from_graph, uses_zotero_namespace

__all__ = ["ZoteroRdfExporter", "ZoteroRdfImporter", "entries_from_text"]

#: A Zotero export binds its own namespace in the root element, whenever the root's
#: attributes are wrapped. Seeking it from the start of the head keeps detection on the
#: document's declaration rather than on the shape of one exporter's line breaks.
_ZOTERO_DECLARATION = (
    r"(?s)^\s*(?:<\?[^>]*\?>\s*)?<rdf:RDF\b.*"
    r'xmlns:[A-Za-z_][\w.-]*\s*=\s*"http://www\.zotero\.org/namespaces/export#"'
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
        A regex on the document declaration: ``rdf:RDF`` plus Zotero's export namespace,
        so a file shared with BIBFRAME and other RDF importers is claimed by its content.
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
    signatures: tuple[Signature, ...] = (Signature(kind="regex", value=_ZOTERO_DECLARATION),)
    priority = 0

    def sniff(self, head: str) -> bool:
        """Recognise a Zotero export when the declaration's layout escaped the signature.

        Parameters
        ----------
        head : str
            The decoded head of the file, as selection read it.

        Returns
        -------
        bool
            ``True`` when the head names both RDF and the Zotero export vocabulary.
        """
        text = head.lstrip("\ufeff \t\r\n")
        if "http://www.zotero.org/namespaces/export#" not in text:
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
        One per item that carries a title, in document order. ``key`` is empty: Zotero RDF
        writes no citation key, and the manager derives one.
    warnings : list of str
        What was skipped, guessed or left out, without a file name; a document that is
        not Zotero RDF is refused here with a message naming the format.
        :meth:`ZoteroRdfImporter.load` prefixes each line with the file it read.
    """
    try:
        graph = parse_graph(text)
    except ElementTree.ParseError as error:
        return [], [f"not a Zotero RDF document: not well-formed XML ({error})"]
    if graph is None:
        return [], ["not a Zotero RDF document: the root element is not rdf:RDF"]
    if not uses_zotero_namespace(graph):
        return [], [
            (
                "not a Zotero RDF document: no http://www.zotero.org/namespaces/export# "
                "vocabulary found"
            )
        ]
    return entries_from_graph(graph)
