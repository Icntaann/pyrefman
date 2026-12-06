"""A PDF importer for pyrefman: what a PDF says about itself, nothing guessed.

XMP first, the DocInfo dictionary second. No text extraction: a title guessed from the first
page is a title nobody can tell from a real one, and it lands in a record. No network either
— an identifier found here is resolved by the manager, which the caller can switch off.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from pyrefman.core.importing import ImportedEntry

SPACES = re.compile(r"\s+")

#: How a DOI may be spelled in a metadata field.
DOI = re.compile(r"(10\.\d{4,9}/[^\s\"<>]+)", re.IGNORECASE)

XMP = "pdf-xmp"
DOCINFO = "pdf-docinfo"


class PdfImporter:
    """Reads the metadata a PDF carries about itself.

    XMP first, the DocInfo dictionary second, merged field by field, with each value
    remembering which of the two it came from. Nothing is guessed from the text, and
    an identifier found here is left for the manager to resolve — which the caller can
    switch off.

    Attributes
    ----------
    name : str
        ``"pdf"``, the fallback provenance source.
    extensions : tuple of str
        ``(".pdf",)``.
    enrich_by_default : bool
        Whether a record made from a PDF should have its DOI looked up. A PDF record is
        thin, so the answer is yes; the manager decides whether the network is used.
    """

    name = "pdf"
    extensions: tuple[str, ...] = (".pdf",)
    #: A PDF usually carries a DOI, and the record it produces is thin; enrich it.
    enrich_by_default = True

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one PDF's embedded metadata.

        Parameters
        ----------
        path : pathlib.Path
            The file to read. Opened read-only; never modified.

        Returns
        -------
        entries : list of ImportedEntry
            One entry, or none when the file is unreadable or names no title — a record
            without a title is not worth creating.
        warnings : list of str
            Why nothing came out, when nothing did. Empty on success.

        Notes
        -----
        Nothing raises. The blanket ``except`` is deliberate: pypdf raises for oversized
        or recursive structures, and a hostile file must not take the import down.
        """
        try:
            reader = PdfReader(str(path))
            xmp_fields, _, _ = _from_xmp(reader)
            info_fields, _, _ = _from_docinfo(reader)
            # XMP wins per field; DocInfo fills what it left empty. Each value keeps the
            # source it came from, because the two are not equally trustworthy.
            fields = dict(info_fields)
            sources = {name: DOCINFO for name in info_fields}
            for name, value in xmp_fields.items():
                fields[name] = value
                sources[name] = XMP
            source = XMP if sources.get("title") == XMP else DOCINFO
            warnings: list[str] = []
        except (PdfReadError, OSError, ValueError, RecursionError) as error:
            return [], [f"{path.name}: unreadable PDF ({error})"]
        except Exception as error:  # noqa: BLE001 - a hostile PDF must not escape
            # pypdf raises LimitReachedError and friends for oversized or recursive
            # structures; a library reader reports that, it does not propagate it.
            return [], [f"{path.name}: unreadable PDF ({type(error).__name__}: {error})"]

        if not fields.get("title"):
            return [], [f"{path.name}: no title in XMP or the document information dictionary"]

        return [
            ImportedEntry(
                key="",
                type="article",
                fields=fields,
                source=source,
                field_sources=sources,
                warnings=tuple(warnings),
            )
        ], warnings


def _from_xmp(reader: PdfReader) -> tuple[dict[str, Any], str, list[str]]:
    fields: dict[str, Any] = {}
    xmp = getattr(reader, "xmp_metadata", None)
    if xmp is None:
        return fields, XMP, []

    title = _first(xmp.dc_title)
    if title:
        fields["title"] = title

    creators = xmp.dc_creator or []
    names = [{"literal": _clean(name)} for name in creators if _clean(name)]
    if names:
        fields["author"] = names

    issued = _date(_first(xmp.dc_date))
    if issued:
        fields["issued"] = {"date-parts": [issued]}

    doi = _doi_from(xmp.dc_identifier or [])
    if doi:
        fields["DOI"] = doi
    return fields, XMP, []


def _from_docinfo(reader: PdfReader) -> tuple[dict[str, Any], str, list[str]]:
    fields: dict[str, Any] = {}
    info = reader.metadata
    if info is None:
        return fields, DOCINFO, []

    title = _clean(info.get("/Title", ""))
    if title:
        fields["title"] = title

    author = _clean(info.get("/Author", ""))
    if author:
        fields["author"] = [{"literal": part.strip()} for part in author.split(";") if part.strip()]

    # /CreationDate is when the file was written — a re-export would claim this year.

    doi = _doi_from([str(info.get("/Subject", "")), str(info.get("/Keywords", ""))])
    if doi:
        fields["DOI"] = doi
    return fields, DOCINFO, []


def _first(value: Any) -> str:
    """XMP hands back ``{'x-default': …}`` where a plain string is wanted."""
    if isinstance(value, dict):
        return _clean(value.get("x-default") or next(iter(value.values()), ""))
    if isinstance(value, list):
        return _clean(value[0]) if value else ""
    return _clean(value)


def _clean(value: Any) -> str:
    return SPACES.sub(" ", str(value or "")).strip()


def _date(value: Any) -> list[int] | None:
    """``D:20200501120000+02'00'`` and ``2020-05-01`` both mean a date."""
    text = str(value or "")
    match = re.search(r"(19|20)\d{2}(?:-?\d{2}(?:-?\d{2})?)?", text.replace("/", ""))
    if not match:
        return None
    digits = re.sub(r"[^0-9]", "", match.group(0))
    parts = [int(digits[0:4])]
    if len(digits) >= 6:
        parts.append(int(digits[4:6]))
    if len(digits) >= 8:
        parts.append(int(digits[6:8]))
    return parts


def _doi_from(values: str | list[str]) -> str:
    for value in [values] if isinstance(values, str) else values:
        match = DOI.search(str(value))
        if match:
            return match.group(1).rstrip(".,;")
    return ""
