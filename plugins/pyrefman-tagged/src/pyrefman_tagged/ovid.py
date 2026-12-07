"""Importing Ovid's tagged export: a record header, field names, indented values.

Ovid writes a ``<n>`` record header, then one field name per line and its value indented
below it. The fields the ticket maps — accession number, author, title, source, year,
volume, issue, pages and DOI — are the ones Zotero's ``OVID Tagged`` translator and JabRef's
``OvidImporter`` read; where the two disagree, the real files in the workspace decide.

The shared parser in :mod:`pyrefman_tagged.parser` reads the tag/value shape; this module
adds the two things Ovid does not share with ISI: the ``<n>`` header becomes a ``Record``
tag, and the ``Source`` line is split into journal, volume, issue, pages and year because
most Ovid records carry no separate fields for them.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.selection import Signature

from .dialect import Dialect
from .parser import read_tagged

#: A field-name line: capitalised words, no value, an optional indented value below.
_FIELD_LINE = re.compile(r"^([A-Z][A-Za-z]*(?:[ /&-][A-Za-z]+)*)(?:[ \t]+(.*))?$")

#: A record header, ``<1337>`` on its own line.
_RECORD_HEADER = re.compile(r"^[ \t]*<(\d+)>[ \t]*$", re.MULTILINE)

#: ``Publication Type`` values onto CSL item types.
_TYPE_NAMES = {
    "book": "book",
    "book chapter": "chapter",
    "chapter": "chapter",
    "conference paper": "paper-conference",
    "conference proceedings": "paper-conference",
    "dissertation": "thesis",
    "journal": "article-journal",
    "journal article": "article-journal",
    "newspaper article": "article-newspaper",
    "report": "report",
    "technical report": "report",
    "thesis": "thesis",
    "web page": "webpage",
}

#: ``Journal.   28(2):103-106, April 2015.`` and its no-issue twin.
_ARTICLE_SOURCE = re.compile(
    r"^(?P<journal>[A-Za-z0-9][A-Za-z0-9 &,:'\-]*?)\.\s+"
    r"(?P<volume>\d+)(?:\((?P<issue>[\w\-]+)\))?:(?P<page>\d+(?:-\d+)?)"
    r"\s*,\s*(?:[A-Za-z]+\s+)?(?P<year>\d{4})"
)

#: ``Very Long Title. Vol 28(2) April 2015, 103-106.``
_VOLUME_SOURCE = re.compile(
    r"^(?P<journal>.+?)\.\s+Vol\s+(?P<volume>\d+)"
    r"(?:\((?P<issue>[\w\-]+)\))?\s+[A-Za-z]+\s+(?P<year>\d{4}),\s*"
    r"(?P<page>\d+(?:-\d+)?)"
)

#: ``Editor(2015). Very Long Title. (pp. 103-106) ...``
_CHAPTER_SOURCE = re.compile(r"\((?P<year>\d{4})\)\..*?\(pp\.\s*(?P<page>\d+(?:-\d+)?)\)")

#: ``(2014). Title 58 pp. Place: Publisher.``
_BOOK_SOURCE = re.compile(r"^\((?P<year>\d{4})\)\.")

#: Ovid's bracketed type suffix on a title: ``...[Review]``.
_TITLE_SUFFIX = re.compile(r"\s*\[[^\]]+\]\s*$")

#: A trailing affiliation marker on an author name: ``Jakob 1`` or ``Jane 1, 2``.
_AFFILIATION = re.compile(r"\s+\d+(?:\s*,\s*\d+)*$")

#: A bracketed role marker: ``Max [Ed]``.
_ROLE_MARKER = re.compile(r"\s*\[[^\]]*\]\s*$")

#: Whitespace runs, collapsed after a value is cleaned.
_SPACES = re.compile(r"\s+")

OVID = Dialect(
    name="ovid",
    tag_line=_FIELD_LINE,
    fields={
        "Title": "title",
        "Chapter Title": "title",
        "Source": "container-title",
        "Abstract": "abstract",
        "Language": "language",
        "ISSN": "ISSN",
        "Publisher": "publisher",
        "Place": "publisher-place",
        "URL": "URL",
        "Volume": "volume",
        "Issue": "issue",
        "Pages": "page",
    },
    title_tag="Title",
    record_start="Record",
    blank_line_ends=False,
    type_tags=("Publication Type",),
    type_names=_TYPE_NAMES,
    default_type="article-journal",
    author_tags=("Author",),
    keyword_tags=("Author Keywords",),
    date_tags=("Year", "Publication Year"),
    doi_tags=("DOI Number", "DOI"),
    identifiers={"Accession Number": "ovid"},
    structural_tags=frozenset(
        {
            "Record",
            "Score",
            "Institution",
            "Status",
            "Document Type",
            "Journal Subset",
            "NLM Journal Code",
            "Link to the Ovid Full Text or citation",
            "References",
            "Author e-mail",
            "Publication Type",
        }
    ),
)


class OvidImporter:
    """Reads an Ovid tagged export and hands the core CSL-shaped entries.

    Attributes
    ----------
    name : str
        ``"ovid"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".txt",)``. Ovid exports as plain text.
    signatures : tuple of Signature
        A ``<n>`` record header followed by a ``Title`` field line, so a file shared with
        the other text importers is claimed by its content.
    priority : int
        ``0``. The header is specific to Ovid.
    """

    name = "ovid"
    extensions: tuple[str, ...] = (".txt",)
    signatures: tuple[Signature, ...] = (
        Signature(
            kind="regex",
            value=r"(?m)^<\d+>[ \t]*$[\s\S]*?^Title[ \t]*$",
        ),
    )
    priority = 0

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one Ovid export.

        Parameters
        ----------
        path : pathlib.Path
            The file to read, decoded by :func:`pyrefman.core.encoding.read_text`, so a
            UTF-16, Windows-1252 or byte-order-marked export reads like any other.

        Returns
        -------
        entries : list of ImportedEntry
            One per record that carries a title, in file order.
        warnings : list of str
            What was skipped or left out, prefixed with the file name.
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
    """Parse an Ovid export that is already decoded.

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
        :meth:`OvidImporter.load` prefixes each line with the file it read.
    """
    entries, warnings = read_tagged(_with_record_tags(text), OVID)
    for entry in entries:
        _read_source(entry)
        _clean_title(entry)
        _clean_names(entry)
        _clean_identifiers(entry)
    return entries, warnings


def _with_record_tags(text: str) -> str:
    """Turn every ``<n>`` header into a ``Record`` tag the shared parser can split on."""
    return _RECORD_HEADER.sub(r"Record\n  \1", text)


def _read_source(entry: ImportedEntry) -> None:
    """Split the ``Source`` line into journal, volume, issue, pages and year."""
    source = entry.fields.get("container-title")
    if not isinstance(source, str) or not source:
        return
    for pattern in (_ARTICLE_SOURCE, _VOLUME_SOURCE):
        match = pattern.search(source)
        if match is None:
            continue
        data = match.groupdict()
        entry.fields["container-title"] = data["journal"].strip()
        _set_if_missing(entry.fields, "volume", data.get("volume"))
        _set_if_missing(entry.fields, "issue", data.get("issue"))
        _set_if_missing(entry.fields, "page", data.get("page"))
        _set_year(entry.fields, data.get("year"))
        return
    chapter = _CHAPTER_SOURCE.search(source)
    if chapter is not None:
        _set_if_missing(entry.fields, "page", chapter.group("page"))
        _set_year(entry.fields, chapter.group("year"))
        return
    book = _BOOK_SOURCE.search(source)
    if book is not None:
        _set_year(entry.fields, book.group("year"))


def _set_if_missing(fields: dict[str, Any], name: str, value: str | None) -> None:
    """Store a value under ``name`` only when the record has no explicit one."""
    if value and not fields.get(name):
        fields[name] = value


def _set_year(fields: dict[str, Any], value: str | None) -> None:
    """Store an issued year parsed from a source line when no date tag supplied one."""
    if value and not fields.get("issued"):
        fields["issued"] = {"date-parts": [[int(value)]]}


def _clean_title(entry: ImportedEntry) -> None:
    """Drop Ovid's bracketed type suffix and the full stop before it from the title."""
    title = entry.fields.get("title")
    if isinstance(title, str) and title:
        entry.fields["title"] = _TITLE_SUFFIX.sub("", title).rstrip(" .")


def _clean_names(entry: ImportedEntry) -> None:
    """Drop affiliation and role markers from every author name."""
    authors = entry.fields.get("author")
    if not isinstance(authors, list):
        return
    for name in authors:
        for part in ("family", "given"):
            value = name.get(part)
            if not isinstance(value, str):
                continue
            value = _SPACES.sub(" ", _AFFILIATION.sub("", _ROLE_MARKER.sub("", value))).strip()
            if value:
                name[part] = value
            else:
                name.pop(part, None)
        if "family" not in name and "given" in name:
            name["family"] = name.pop("given")


def _clean_identifiers(entry: ImportedEntry) -> None:
    """Drop the trailing full stop Ovid puts after an accession number."""
    identifiers = entry.custom.get("identifiers")
    if isinstance(identifiers, dict):
        for scheme, value in identifiers.items():
            if isinstance(value, str):
                identifiers[scheme] = value.rstrip(".")
