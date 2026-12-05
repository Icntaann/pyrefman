"""Reading and writing BibTeX, mapped onto CSL."""

from __future__ import annotations

import re
from typing import Any

#: BibTeX entry types mapped to CSL types. Unknown types fall back to ``article``.
BIBTEX_TO_CSL = {
    "article": "article-journal",
    "book": "book",
    "booklet": "pamphlet",
    "inbook": "chapter",
    "incollection": "chapter",
    "inproceedings": "paper-conference",
    "conference": "paper-conference",
    "manual": "report",
    "mastersthesis": "thesis",
    "phdthesis": "thesis",
    "misc": "article",
    "online": "webpage",
    "patent": "patent",
    "periodical": "periodical",
    "proceedings": "book",
    "software": "software",
    "techreport": "report",
    "unpublished": "manuscript",
}

#: Where a BibTeX field lands. Anything absent here is dropped: CSL has no slot for it,
#: and inventing one would put foreign data in the record.
FIELD_MAP = {
    "title": "title",
    "subtitle": "title",
    "journal": "container-title",
    "journaltitle": "container-title",
    "booktitle": "container-title",
    "publisher": "publisher",
    "address": "publisher-place",
    "doi": "DOI",
    "isbn": "ISBN",
    "issn": "ISSN",
    "volume": "volume",
    "number": "issue",
    "pages": "page",
    "url": "URL",
    "abstract": "abstract",
    "keywords": "keyword",
    "language": "language",
    "note": "note",
}

_PEOPLE = re.compile(r"\s+and\s+", re.IGNORECASE)


def csl_type(entry_type: str) -> tuple[str, str | None]:
    """The CSL type for a BibTeX entry type, plus a warning when it had to fall back."""
    key = entry_type.lower()
    if key in BIBTEX_TO_CSL:
        return BIBTEX_TO_CSL[key], None
    return "article", f"unknown BibTeX type @{entry_type} treated as article"


def people(raw: str) -> list[dict[str, str]]:
    """``Smith, Jane and Doe, John`` as CSL name objects."""
    names = []
    for chunk in _PEOPLE.split(raw.strip()):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "," in chunk:
            family, given = chunk.split(",", 1)
            names.append({"family": family.strip(), "given": given.strip()})
        else:
            names.append({"literal": chunk})
    return names


def to_csl(fields: dict[str, str], entry_type: str) -> tuple[str, dict[str, Any], list[str]]:
    """Convert one entry's fields to ``(csl_type, csl_fields, warnings)``."""
    csl, warning = csl_type(entry_type)
    warnings = [warning] if warning else []

    converted: dict[str, Any] = {}
    for name, value in fields.items():
        target = FIELD_MAP.get(name.lower())
        if target is not None:
            converted[target] = value

    for role in ("author", "editor", "translator"):
        if role in fields:
            converted[role] = people(fields[role])

    year = fields.get("year")
    if year:
        converted["issued"] = {"date-parts": [[_int_or_raw(year)]]}

    return csl, converted, warnings


def _int_or_raw(year: str) -> int | str:
    try:
        return int(year.strip())
    except ValueError:
        return year.strip()
