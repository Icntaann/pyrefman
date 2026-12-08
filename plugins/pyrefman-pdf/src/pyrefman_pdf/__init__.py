"""A PDF importer for pyrefman: what a PDF says about itself, nothing guessed.

XMP first, the DocInfo dictionary second, then — only when neither carried an identifier —
the visible text of the first pages. A title is never guessed from that text, and no network
call is made: an identifier found here is resolved by the manager, which the caller can
switch off.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from pyrefman.core.importing import ImportedEntry
from pyrefman.core.resolution import find_identifiers

if TYPE_CHECKING:
    from pyrefman.plugins import Registry

SPACES = re.compile(r"\s+")

XMP = "pdf-xmp"
DOCINFO = "pdf-docinfo"
TEXT = "pdf-text"

#: How many pages the text scan may read. Page 1 first; later pages only when it is empty.
TEXT_PAGES = 3

#: Where an adopted scheme lands in the record: a CSL field, or a slot of our own.
#: A scheme not in this table is recognised but has no agreed slot (ADR-0009).
SCHEME_SLOTS = {
    "arxiv": "custom.identifiers.arxiv",
    "doi": "DOI",
    "isbn": "ISBN",
}

#: The schemes a metadata or text hit may land in the record.
ADOPTED_SCHEMES = frozenset(SCHEME_SLOTS)

#: A line that names a reference list. Body text never matches: the whole normalised line
#: has to be one of these.
REFERENCES_HEADINGS = frozenset(
    {
        # English
        "references",
        "reference",
        "references cited",
        "literature cited",
        "works cited",
        "bibliography",
        "bibliographies",
        "further reading",
        "notes and references",
        "references and notes",
        # German
        "literaturverzeichnis",
        "literatur",
        "literaturangaben",
        "literaturliste",
        "quellen",
        "quellenverzeichnis",
        "verwendete literatur",
        # Romance and Dutch
        "bibliographie",
        "références",
        "referencias",
        "bibliografía",
        "bibliografia",
        "riferimenti",
        "referenties",
        "literatuurlijst",
        "referências",
    }
)

#: A numbered section prints ``7 References`` or ``IV. References``.
SECTION_NUMBER = re.compile(r"^[\divxlc]+[.)]?\s+")

#: A heading may end with a colon or a period, or carry trailing spaces.
TRAILING_MARKS = re.compile(r"[:.\s]+$")


class PdfImporter:
    """Reads what a PDF says about itself.

    XMP first, the DocInfo dictionary second, merged field by field, with each value
    remembering which of the two it came from. Only when neither carried an identifier
    are the first pages read for one; a title, author or year is never taken from that
    text. An identifier found here is left for the manager to resolve — which the caller
    can switch off.

    Parameters
    ----------
    registry : Registry, optional
        Where identifier kinds come from. The manager hands its own registry to the
        importer before reading, so the text scan recognises exactly what the installation
        can resolve. ``None`` discovers the installed kinds when the scan runs.

    Attributes
    ----------
    name : str
        ``"pdf"``, the fallback provenance source.
    extensions : tuple of str
        ``(".pdf",)``.
    registry : Registry or None
        The identifier kinds the metadata and text scan consult.
    enrich_by_default : bool
        Whether a record made from a PDF should have its identifier looked up. A PDF record
        is thin, so the answer is yes; the manager decides whether the network is used.
    """

    name = "pdf"
    extensions: tuple[str, ...] = (".pdf",)
    #: A PDF usually carries an identifier, and the record it produces is thin; enrich it.
    enrich_by_default = True

    def __init__(self, registry: Registry | None = None) -> None:
        self.registry = registry

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one PDF's metadata, then its text when the metadata names no identifier.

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
            Why nothing came out, when nothing did. Warnings about a record that *was*
            produced — a conflict in the text, a page that could not be read — ride on
            the entry's ``warnings`` instead, so the report lists each once.

        Notes
        -----
        Nothing raises. The blanket ``except`` is deliberate: pypdf raises for oversized
        or recursive structures, and a hostile file must not take the import down.
        """
        try:
            reader = PdfReader(str(path))
            xmp_fields, xmp_custom, _, _ = _from_xmp(reader, self.registry)
            info_fields, info_custom, _, _ = _from_docinfo(reader, self.registry)
            # XMP wins per field; DocInfo fills what it left empty. Each value keeps the
            # source it came from, because the two are not equally trustworthy.
            fields = dict(info_fields)
            sources = {name: DOCINFO for name in info_fields}
            for name, value in xmp_fields.items():
                fields[name] = value
                sources[name] = XMP
            source = XMP if sources.get("title") == XMP else DOCINFO
            custom = _merge_custom(info_custom, xmp_custom)
            warnings: list[str] = []
        except (PdfReadError, OSError, ValueError, RecursionError) as error:
            return [], [f"{path.name}: unreadable PDF ({error})"]
        except Exception as error:  # noqa: BLE001 - a hostile PDF must not escape
            # pypdf raises LimitReachedError and friends for oversized or recursive
            # structures; a library reader reports that, it does not propagate it.
            return [], [f"{path.name}: unreadable PDF ({type(error).__name__}: {error})"]

        if not fields.get("title"):
            return [], [f"{path.name}: no title in XMP or the document information dictionary"]

        if not any(name in fields for name in ("DOI", "ISBN")):
            text_fields, text_custom, text_sources, text_warnings = _from_text(
                reader, path.name, self.registry
            )
            fields.update(text_fields)
            sources.update(text_sources)
            custom = _merge_custom(text_custom, custom)
            warnings.extend(text_warnings)

        return [
            ImportedEntry(
                key="",
                type="article",
                fields=fields,
                source=source,
                field_sources=sources,
                custom=custom,
                warnings=tuple(warnings),
            )
        ], []


def _from_xmp(
    reader: PdfReader, registry: Registry | None
) -> tuple[dict[str, Any], dict[str, Any], str, list[str]]:
    fields: dict[str, Any] = {}
    custom: dict[str, Any] = {}
    xmp = getattr(reader, "xmp_metadata", None)
    if xmp is None:
        return fields, custom, XMP, []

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

    identifier_fields, identifier_custom = _from_metadata(xmp.dc_identifier or [], registry)
    fields.update(identifier_fields)
    custom.update(identifier_custom)
    return fields, custom, XMP, []


def _from_docinfo(
    reader: PdfReader, registry: Registry | None
) -> tuple[dict[str, Any], dict[str, Any], str, list[str]]:
    fields: dict[str, Any] = {}
    custom: dict[str, Any] = {}
    info = reader.metadata
    if info is None:
        return fields, custom, DOCINFO, []

    title = _clean(info.get("/Title", ""))
    if title:
        fields["title"] = title

    author = _clean(info.get("/Author", ""))
    if author:
        fields["author"] = [{"literal": part.strip()} for part in author.split(";") if part.strip()]

    # /CreationDate is when the file was written — a re-export would claim this year.

    values = [str(info.get("/Subject", "")), str(info.get("/Keywords", ""))]
    identifier_fields, identifier_custom = _from_metadata(values, registry)
    fields.update(identifier_fields)
    custom.update(identifier_custom)
    return fields, custom, DOCINFO, []


def _from_metadata(
    values: str | list[Any], registry: Registry | None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The identifiers a metadata field spells, one value per adopted scheme."""
    fields: dict[str, Any] = {}
    custom: dict[str, Any] = {}
    seen: set[str] = set()
    texts = [values] if isinstance(values, str) else values
    for value in texts:
        for identifier in find_identifiers(str(value), registry=registry):
            if identifier.scheme not in SCHEME_SLOTS or identifier.scheme in seen:
                continue
            seen.add(identifier.scheme)
            _store(identifier.scheme, identifier.value, fields, custom)
    return fields, custom


def _store(scheme: str, value: str, fields: dict[str, Any], custom: dict[str, Any]) -> None:
    """Put one adopted value in the CSL field or our own slot the table names."""
    slot = SCHEME_SLOTS[scheme]
    if slot.startswith("custom."):
        custom.setdefault("identifiers", {})[slot.rpartition(".")[2]] = value
    else:
        fields[slot] = value


def _merge_custom(low: dict[str, Any], high: dict[str, Any]) -> dict[str, Any]:
    """Our own slots, with ``high`` winning per key and the identifiers block merged."""
    merged: dict[str, Any] = dict(low)
    for name, value in high.items():
        if isinstance(value, dict) and isinstance(merged.get(name), dict):
            merged[name] = {**merged[name], **value}
        else:
            merged[name] = value
    return merged


def _from_text(
    reader: PdfReader, name: str, registry: Registry | None
) -> tuple[dict[str, Any], dict[str, Any], dict[str, str], list[str]]:
    """Read identifiers from the visible text of the first pages.

    Page 1 is read first; pages 2 and 3 only when it yields nothing, because a DOI on the
    title page names this work while one further down is likely a citation. A references
    heading cuts a page at that line and ends the scan: everything under it belongs to a
    cited work. Identical hits are one hit; two different values of one scheme mean the
    file does not say which work it is, so that scheme is left out and every candidate is
    reported.

    Parameters
    ----------
    reader : pypdf.PdfReader
        The open document. Its pages are extracted, never modified.
    name : str
        File name for the warning lines.
    registry : Registry or None
        Where the identifier kinds come from; ``None`` uses the installed ones.

    Returns
    -------
    fields : dict
        CSL fields the text supplied: ``DOI`` or ``ISBN``.
    custom : dict
        Our own slots, with an arXiv id under ``identifiers.arxiv``.
    sources : dict
        The provenance source for each field in ``fields``.
    warnings : list of str
        Conflicts, unreadable pages and the absence of any identifier.
    """
    fields: dict[str, Any] = {}
    custom: dict[str, Any] = {}
    sources: dict[str, str] = {}
    warnings: list[str] = []
    collected: dict[str, list[str]] = {}

    pages = min(TEXT_PAGES, len(reader.pages))
    for index in range(pages):
        try:
            text = reader.pages[index].extract_text() or ""
        except Exception as error:  # noqa: BLE001 - one bad page must not cost the file
            warnings.append(
                f"{name}: page {index + 1} has no readable text ({type(error).__name__}: {error})"
            )
            text = ""
        text, heading = _cut_at_references(text)
        for identifier in find_identifiers(text, registry=registry):
            if identifier.scheme in ADOPTED_SCHEMES:
                collected.setdefault(identifier.scheme, []).append(identifier.value)
        if heading:
            break
        if index == 0 and collected:
            break

    for scheme, values in collected.items():
        distinct = list(dict.fromkeys(values))
        if len(distinct) > 1:
            warnings.append(
                f"{name}: {len(distinct)} different {scheme} values in the text, "
                f"none adopted: {', '.join(distinct)}"
            )
            continue
        _store(scheme, distinct[0], fields, custom)
        if not SCHEME_SLOTS[scheme].startswith("custom."):
            sources[SCHEME_SLOTS[scheme]] = TEXT

    if not collected:
        warnings.append(f"{name}: no identifier in the text")
    return fields, custom, sources, warnings


def _cut_at_references(text: str) -> tuple[str, bool]:
    """The part of a page before its references heading, and whether it had one."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if _is_references_heading(line):
            return "\n".join(lines[:index]), True
    return text, False


def _is_references_heading(line: str) -> bool:
    """Whether one line is a reference-list heading and nothing else."""
    folded = SPACES.sub(" ", line.strip().casefold())
    folded = SECTION_NUMBER.sub("", folded)
    folded = TRAILING_MARKS.sub("", folded)
    return folded in REFERENCES_HEADINGS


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
