"""Importing tagged plain-text exports, one dialect per format over a shared parser.

A Web of Science, INSPEC or MEDLINE-branded ISI export is a run of ``XX value`` lines: a
``PT`` record header, continuation lines indented by three spaces, and an ``ER`` end tag.
The importer is registered under ``isi`` and claims ``.txt`` and ``.isi``. It declares the
``FN ISI Export Format`` banner as a literal prefix beside a line-start ``PT``, so a
contested text file is chosen by its content rather than by installation order.

A RefWorks export opens each record with ``RT``; a Refer / BibIX export is a run of
``%X value`` lines with ``%0`` naming the type and a blank line between records; an Ovid
export writes a ``<n>`` record header, one field name per line and an indented value. They
are registered under ``refworks``, ``refer`` and ``ovid``, and all claim ``.txt``.

The parser in :mod:`pyrefman_tagged.parser` is the same for every dialect in this package;
:mod:`pyrefman_tagged.dialect` holds the tag tables, and :mod:`pyrefman_tagged.ovid` adds
Ovid's record header and its ``Source`` line.
"""

from __future__ import annotations

from pathlib import Path

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.selection import Signature

from .dialect import ISI
from .ovid import OvidImporter
from .parser import read_tagged
from .refer import ReferImporter
from .refworks import RefworksImporter

__all__ = ["IsiImporter", "OvidImporter", "ReferImporter", "RefworksImporter", "entries_from_text"]


class IsiImporter:
    """Reads an ISI tagged export and hands the core CSL-shaped entries.

    Attributes
    ----------
    name : str
        ``"isi"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".txt", ".isi")``. A Web of Science export is commonly a plain text file.
    signatures : tuple of Signature
        The ``FN ISI Export Format`` banner as a prefix and a line-start ``PT`` tag, so a
        file shared with other text importers is claimed by its content.
    priority : int
        ``0``. The banner is specific; the record header distinguishes ISI from MEDLINE's
        ``PT  -`` spelling.
    """

    name = "isi"
    extensions: tuple[str, ...] = (".txt", ".isi")
    signatures: tuple[Signature, ...] = (
        Signature(kind="prefix", value="FN ISI Export Format"),
        Signature(kind="regex", value=r"(?m)^PT[ \t][A-Za-z0-9]"),
    )
    priority = 0

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one ISI export.

        Parameters
        ----------
        path : pathlib.Path
            The file to read, decoded by :func:`pyrefman.core.encoding.read_text`, so a
            UTF-16, Windows-1252 or byte-order-marked export reads like any other.

        Returns
        -------
        entries : list of ImportedEntry
            One per record that carries a title, in file order. ``key`` is empty: ISI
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
    """Parse an ISI export that is already decoded.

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
        :meth:`IsiImporter.load` prefixes each line with the name of the file it read.
    """
    return read_tagged(text, ISI)
