"""Importing Refer / BibIX percent-tagged text.

Older bibliographic tools wrote a Refer export as ``%X value`` lines: ``%0`` names the item
type, a blank line separates one record from the next, and every other tag fills one field.
The importer is registered under ``refer`` and claims ``.txt``. It declares a ``%0`` type
line as a prefix beside a line-start percent tag, so a Refer file is chosen by its content
even where another tagged importer also claims the suffix.

The parser in :mod:`pyrefman_tagged.parser` is shared with the other dialects;
:mod:`pyrefman_tagged.dialect` holds the tag table that makes it Refer.
"""

from __future__ import annotations

from pathlib import Path

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.selection import Signature

from .dialect import REFER
from .parser import read_tagged

__all__ = ["ReferImporter", "entries_from_text"]


class ReferImporter:
    """Reads a Refer / BibIX export and hands the core CSL-shaped entries.

    Attributes
    ----------
    name : str
        ``"refer"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".txt",)``. A Refer export is a plain text file.
    signatures : tuple of Signature
        The ``%0`` type line as a literal prefix beside a line-start percent tag, so a file
        shared with EndNote's tagged reader or another text importer is claimed by its
        content.
    priority : int
        ``0``. The prefix covers a file that opens with its type; the regex covers a file
        that opens with any other tag.
    """

    name = "refer"
    extensions: tuple[str, ...] = (".txt",)
    signatures: tuple[Signature, ...] = (
        Signature(kind="prefix", value="%0 "),
        Signature(kind="regex", value=r"(?m)^%[A-Z] "),
    )
    priority = 0

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one Refer export.

        Parameters
        ----------
        path : pathlib.Path
            The file to read, decoded by :func:`pyrefman.core.encoding.read_text`, so a
            UTF-16, Windows-1252 or byte-order-marked export reads like any other.

        Returns
        -------
        entries : list of ImportedEntry
            One per record that carries a title, in file order. ``key`` is empty: Refer
            writes no citation key, and the manager derives one.
        warnings : list of str
            What was skipped or left out, prefixed with the file name. A record without a
            title is named and not imported; tags outside the dialect table are named once
            for the file.
        """
        try:
            text = read_text(path)
        except OSError as error:
            return [], [f"{path.name}: unreadable file ({error})"]
        if not text.strip():
            return [], [f"{path.name}: empty file"]
        entries, warnings = entries_from_text(text)
        return entries, [f"{path.name}: {warning}" for warning in warnings]


def entries_from_text(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """Parse a Refer export that is already decoded.

    A caller that received a document over HTTP or already holds it in memory can reuse the
    format work without writing a temporary file.

    Parameters
    ----------
    text : str
        The whole document, already decoded.

    Returns
    -------
    entries : list of ImportedEntry
        One per record that carries a title, in document order.
    warnings : list of str
        What was skipped or left out, without a file name.
        :meth:`ReferImporter.load` prefixes each line with the name of the file it read.
    """
    return read_tagged(text, REFER)
