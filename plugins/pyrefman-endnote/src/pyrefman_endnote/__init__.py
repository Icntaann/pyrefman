"""Reading and writing EndNote exports, XML and tagged text.

An EndNote XML export is one file per library: ``<xml><records>`` with one ``<record>`` per
reference. The importer is registered under ``endnote``, claims ``.xml`` and ``.enw``, and
declares the ``xml`` root beside a line-start ``%0``: a contested file is decided by its
content, not by registration order. The XML reader insists on a ``<records>`` child, so a
foreign ``<xml>`` document is reported instead of read as an empty EndNote library. The
exporter answers the same name and writes the XML shape back.

The XML reader lives in :mod:`pyrefman_endnote.xml`, the tagged reader in
:mod:`pyrefman_endnote.tagged` and the writer in :mod:`pyrefman_endnote.export`.
:meth:`EndnoteImporter.load` dispatches on the file's content, so the two forms stay
independent; :func:`entries_from_text` makes the same choice for text already in memory.
"""

from __future__ import annotations

from pathlib import Path

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.selection import Signature

from .export import EndnoteExporter
from .tagged import read_tagged
from .xml import read_xml

__all__ = ["EndnoteExporter", "EndnoteImporter", "entries_from_text"]


class EndnoteImporter:
    """Reads an EndNote export, XML or tagged text, and hands the core CSL-shaped entries.

    Attributes
    ----------
    name : str
        ``"endnote"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".xml", ".enw")``.
    signatures : tuple of Signature
        The ``xml`` root element and a line-start ``%0``, so a contested ``.xml`` or
        ``.enw`` file is claimed by its content rather than by registration order.
    priority : int
        ``0``. Each signature is specific to one form; a tie within one form is not
        expected.
    """

    name = "endnote"
    extensions: tuple[str, ...] = (".xml", ".enw")
    signatures: tuple[Signature, ...] = (
        Signature(kind="xml-root", value="xml"),
        Signature(kind="regex", value=r"(?m)^%0(?:[ \t]|$)"),
    )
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
            One per record, in file order. A record without a title is skipped in either
            form and named in the warnings.
        warnings : list of str
            What was skipped, guessed or left out, prefixed with the file name.
        """
        try:
            text = read_text(path)
        except OSError as error:
            return [], [f"{path.name}: unreadable file ({error})"]
        if not text.strip():
            return [], [f"{path.name}: empty file"]
        entries, warnings = entries_from_text(text)
        # A report line has to say which file it came from; in a directory import the
        # text function alone cannot know.
        return entries, [f"{path.name}: {warning}" for warning in warnings]


def entries_from_text(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """Parse EndNote XML or tagged text that is already decoded.

    The form is chosen by the content, as :meth:`EndnoteImporter.load` chooses it from a
    file: a document whose first non-space character is ``<`` is XML, everything else is
    tagged text. A caller that received a response body can reuse the format work without
    writing a temporary file.

    Parameters
    ----------
    text : str
        The whole document, already decoded.

    Returns
    -------
    entries : list of ImportedEntry
        One per record that carries a title, in document order. The citation key is
        empty unless the document names one, and the manager derives the rest.
    warnings : list of str
        What was skipped, guessed or left out, keyed by record position. Empty when every
        record was understood. :meth:`EndnoteImporter.load` prefixes each with the file
        name.
    """
    if text.lstrip().startswith("<"):
        return read_xml(text)
    return read_tagged(text)
