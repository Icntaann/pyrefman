"""Reading and writing EndNote exports.

An EndNote XML export is one file per library: ``<xml><records>`` with one ``<record>`` per
reference. The importer is registered under ``endnote`` and claims ``.xml``; its signature
declares the ``xml`` root, and the reader itself insists on a ``<records>`` child so a
foreign ``<xml>`` document is reported instead of read as an empty EndNote library. The
exporter answers the same name and writes that shape back.

The XML reader lives in :mod:`pyrefman_endnote.xml` and the writer in
:mod:`pyrefman_endnote.export`. :meth:`EndnoteImporter.load` dispatches on the file's
content, so a second text form of the format can sit beside it without touching the XML
path.
"""

from __future__ import annotations

from pathlib import Path

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.selection import Signature

from .export import EndnoteExporter
from .xml import read_xml

__all__ = ["EndnoteExporter", "EndnoteImporter"]


class EndnoteImporter:
    """Reads an EndNote XML export and hands the core CSL-shaped entries.

    Attributes
    ----------
    name : str
        ``"endnote"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".xml",)``.
    signatures : tuple of Signature
        The ``xml`` root element, so a ``.xml`` file is claimed by its content rather than
        by registration order.
    priority : int
        ``0``. The root decides between the XML exporters; a tie within one root is not
        expected.
    """

    name = "endnote"
    extensions: tuple[str, ...] = (".xml",)
    signatures: tuple[Signature, ...] = (Signature(kind="xml-root", value="xml"),)
    priority = 0

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one file, choosing the text form by its content.

        Parameters
        ----------
        path : pathlib.Path
            The file to read, decoded by :func:`pyrefman.core.encoding.read_text`, so
            UTF-16, Windows-1252 and a byte-order mark read like any other export.

        Returns
        -------
        entries : list of ImportedEntry
            One per record that carries a title, in file order.
        warnings : list of str
            What was skipped, guessed or left out, prefixed with the file name.
        """
        try:
            text = read_text(path)
        except OSError as error:
            return [], [f"{path.name}: unreadable file ({error})"]
        if not text.strip():
            return [], [f"{path.name}: empty file"]
        if text.lstrip().startswith("<"):
            return read_xml(text, path.name)
        return [], [f"{path.name}: not EndNote XML; no reader for this text form yet"]
