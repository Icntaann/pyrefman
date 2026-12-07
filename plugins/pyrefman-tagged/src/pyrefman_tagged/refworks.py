"""Importing RefWorks Tagged text, the second dialect of the shared parser.

A RefWorks export is a run of ``XX value`` lines. ``RT`` opens a record, a blank line closes
it, and every reader tag is two upper-case characters. The tag table follows the Zotero
translator ``RefWorks Tagged.js``: ``fieldMap`` at line 141 and the ``RT`` type maps at
line 54. The importer is registered under ``refworks`` and claims ``.txt``; its line-anchored
``RT`` signature decides a file that ISI also claims, so installation order never matters.
"""

from __future__ import annotations

import re
from pathlib import Path

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.selection import Signature

from .dialect import Dialect
from .parser import read_tagged

__all__ = ["REFWORKS", "RefworksImporter", "entries_from_text"]

#: A RefWorks tag line: two upper-case characters, one space, then the value. A tag may
#: stand alone, and a line that does not start with a tag is not part of a record.
_REFWORKS_TAG_LINE = re.compile(r"^([A-Z][A-Z0-9])(?:[ \t](.*))?$")

#: RefWorks ``RT`` values onto CSL item types, read from ``exportTypeMap`` and
#: ``importTypeMap``. The lower-cased keys are what the parser matches after folding case
#: and whitespace.
_REFWORKS_TYPES = {
    "abstract": "article-journal",
    "artwork": "graphic",
    "bills": "bill",
    "book, edited": "book",
    "book, section": "chapter",
    "book, whole": "book",
    "case": "legal_case",
    "computer program": "software",
    "conference proceedings": "paper-conference",
    "court decisions": "legal_case",
    "dissertation": "thesis",
    "dvd": "motion_picture",
    "grant": "report",
    "hearing": "hearing",
    "journal article": "article-journal",
    "journal, electronic": "article-journal",
    "laws": "legislation",
    "magazine article": "article-magazine",
    "manuscript": "manuscript",
    "map": "map",
    "monograph": "book",
    "motion picture": "motion_picture",
    "music score": "musical_score",
    "newspaper article": "article-newspaper",
    "online discussion forum": "post",
    "patent": "patent",
    "personal communication": "personal_communication",
    "report": "report",
    "resolutions": "bill",
    "sound recording": "song",
    "statutes": "legislation",
    "thesis": "thesis",
    "thesis, unpublished": "thesis",
    "unpublished material": "manuscript",
    "video": "motion_picture",
    "web page": "webpage",
    "generic": "article",
}

#: RefWorks Tagged. ``T2`` is the periodical for a journal article and the book title for a
#: book section; ``JF`` is the periodical full name in real exports and is the fallback.
#: ``A2`` is the secondary author, which is the editor in CSL.
REFWORKS = Dialect(
    name="refworks",
    tag_line=_REFWORKS_TAG_LINE,
    fields={
        "T1": "title",
        "JF": "container-title",
        "T2": "container-title",
        "JO": "container-title-short",
        "ST": "title-short",
        "VO": "volume",
        "IS": "issue",
        "PB": "publisher",
        "PP": "publisher-place",
        "ED": "edition",
        "SN": "ISSN",
        "LA": "language",
        "AB": "abstract",
        "NO": "note",
        "UL": "URL",
    },
    title_tag="T1",
    record_start="RT",
    record_end=None,
    blank_line_ends=True,
    type_tags=("RT",),
    type_names=_REFWORKS_TYPES,
    default_type="article",
    report_unknown_types=True,
    author_tags=("A1",),
    editor_tags=("A2",),
    keyword_tags=("K1",),
    date_tags=("YR", "FD"),
    start_page_tags=("SP",),
    end_page_tags=("OP",),
    doi_tags=("DO",),
    identifiers={"ID": "refworks"},
    structural_tags=frozenset(
        {
            "SR",
            "A3",
            "A4",
            "A5",
            "A6",
            "T3",
            "AV",
            "AD",
            "AN",
            "CL",
            "SF",
            "OT",
            "LK",
            "CN",
            "DB",
            "DS",
            "IP",
            "RD",
            "SL",
            "LL",
            "CR",
            "WT",
            "WV",
            "WP",
            "OL",
            "PMID",
            "PMCID",
            *(f"U{number}" for number in range(1, 16)),
        }
    ),
)


class RefworksImporter:
    """Reads a RefWorks Tagged export and hands the core CSL-shaped entries.

    Attributes
    ----------
    name : str
        ``"refworks"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".txt",)``. RefWorks exports are plain text files.
    signatures : tuple of Signature
        A line-anchored ``RT`` tag. ISI's ``^PT`` and RefWorks' ``^RT`` are disjoint, so a
        contested ``.txt`` file is claimed by its content rather than by installation order.
    priority : int
        ``0``. The signature alone is specific enough; no tie-break is needed against ISI.
    """

    name = "refworks"
    extensions: tuple[str, ...] = (".txt",)
    signatures: tuple[Signature, ...] = (Signature(kind="regex", value=r"(?m)^RT[ \t]"),)
    priority = 0

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one RefWorks Tagged export.

        Parameters
        ----------
        path : pathlib.Path
            The file to read, decoded by :func:`pyrefman.core.encoding.read_text`, so a
            UTF-16, Windows-1252 or byte-order-marked export reads like any other.

        Returns
        -------
        entries : list of ImportedEntry
            One per record that carries a title, in file order. ``key`` is empty: RefWorks
            writes no citation key, and the manager derives one.
        warnings : list of str
            What was skipped or left out, prefixed with the file name. A record without a
            title is named and not imported; an unknown ``RT`` type is reported and
            imported as ``article``; tags outside the dialect table are named once for the
            file.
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
    """Parse a RefWorks Tagged export that is already decoded.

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
        :meth:`RefworksImporter.load` prefixes each line with the name of the file it read.
    """
    return read_tagged(text, REFWORKS)
