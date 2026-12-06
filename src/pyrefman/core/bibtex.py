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

#: The way back. Written out rather than inverted: the forward map is not one-to-one,
#: and an inversion would export a book as ``@proceedings``.
CSL_TO_BIBTEX = {
    "article-journal": "article",
    "article": "article",
    "book": "book",
    "chapter": "inbook",
    "paper-conference": "inproceedings",
    "thesis": "phdthesis",
    "report": "techreport",
    "webpage": "online",
    "manuscript": "unpublished",
    "software": "software",
    "pamphlet": "booklet",
    "periodical": "periodical",
    "patent": "patent",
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
    "edition": "edition",
    "series": "collection-title",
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
    """The CSL type for a BibTeX entry type, plus a warning when it had to fall back.

    Parameters
    ----------
    entry_type : str
        The type as written after the ``@``, in any case.

    Returns
    -------
    type : str
        A CSL item type. ``"article"`` when the BibTeX type is not in
        :data:`BIBTEX_TO_CSL`, because refusing the entry would cost the whole work.
    warning : str or None
        What was guessed, for the import report. ``None`` when the type was known.
    """
    key = entry_type.lower()
    if key in BIBTEX_TO_CSL:
        return BIBTEX_TO_CSL[key], None
    return "article", f"unknown BibTeX type @{entry_type} treated as article"


def people(raw: str) -> list[dict[str, str]]:
    """``Smith, Jane and Doe, John`` as CSL name objects.

    A value wrapped in braces is one corporate name: BibTeX itself would read
    ``{Barnes and Noble}`` as a single author, and splitting it would invent two.

    Parameters
    ----------
    raw : str
        The field value as the file wrote it.

    Returns
    -------
    list of dict
        One CSL name per author. ``Family, Given`` becomes ``family`` and ``given``; a
        name without a comma becomes ``literal``, because guessing which part is the
        family name would sometimes guess wrong.
    """
    value = raw.strip()
    if value.startswith("{") and value.endswith("}"):
        return [{"literal": value[1:-1].strip()}]

    names = []
    for chunk in _PEOPLE.split(value):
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
    """Convert one entry's fields to ``(csl_type, csl_fields, warnings)``.

    Field names arrive in whatever case the file used; BibTeX treats them as
    case-insensitive, so we do too.

    Parameters
    ----------
    fields : dict
        The entry's fields as the parser read them.
    entry_type : str
        The type after the ``@``, used to pick the CSL type.

    Returns
    -------
    type : str
        The CSL item type.
    fields : dict
        CSL fields. Mapped names are renamed, ``author`` and ``editor`` become name
        objects, and ``year`` becomes ``issued``. Fields with no CSL counterpart are
        dropped rather than renamed to something invented.
    warnings : list of str
        What was guessed, empty when nothing was.
    """
    csl, warning = csl_type(entry_type)
    warnings = [warning] if warning else []
    lowered = {name.lower(): value for name, value in fields.items()}

    converted: dict[str, Any] = {}
    for name, value in lowered.items():
        target = FIELD_MAP.get(name)
        if target is not None:
            converted[target] = value

    for role in ("author", "editor"):
        if role in lowered:
            converted[role] = people(lowered[role])

    year = lowered.get("year")
    if year:
        converted["issued"] = {"date-parts": [[_int_or_raw(year)]]}

    return csl, converted, warnings


def _int_or_raw(year: str) -> int | str:
    try:
        return int(year.strip())
    except ValueError:
        return year.strip()
