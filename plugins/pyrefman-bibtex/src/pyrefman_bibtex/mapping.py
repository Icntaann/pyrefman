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
    "report": "report",
    "software": "software",
    "techreport": "report",
    "thesis": "thesis",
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

#: Where a BibTeX or BibLaTeX field lands when the value is already the shape CSL wants.
#: Anything absent here is dropped: CSL has no slot for it, and inventing one would put
#: foreign data in the record. Fields whose value needs reshaping (``title``,
#: ``subtitle``, ``date``, ``urldate``, ``eprint``, ``author`` and ``editor``) are handled
#: in :func:`to_csl` instead.
FIELD_MAP = {
    "edition": "edition",
    "series": "collection-title",
    "doi": "DOI",
    "isbn": "ISBN",
    "issn": "ISSN",
    "volume": "volume",
    "number": "issue",
    "pages": "page",
    "pagetotal": "number-of-pages",
    "url": "URL",
    "abstract": "abstract",
    "keywords": "keyword",
    "language": "language",
    "note": "note",
    "version": "version",
    "shorttitle": "title-short",
}

#: Slots the two dialects spell differently. The first name that is present wins, so a
#: file carrying both an ``address`` and a ``location`` keeps the BibTeX field.
FIELD_ALIASES = {
    "container-title": ("journal", "journaltitle", "booktitle"),
    "publisher": ("publisher", "institution"),
    "publisher-place": ("address", "location"),
}

_PEOPLE = re.compile(r"\s+and\s+", re.IGNORECASE)
_YEAR_MONTH_DAY = re.compile(r"^(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?")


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
        objects, ``date`` or ``year`` becomes ``issued``, ``urldate`` becomes
        ``accessed`` and an ``eprint`` adds a URL or a note. Fields with no CSL
        counterpart are dropped rather than renamed to something invented.
    warnings : list of str
        What was guessed, empty when nothing was.
    """
    csl, warning = csl_type(entry_type)
    warnings = [warning] if warning else []
    lowered = {name.lower(): value for name, value in fields.items()}

    converted: dict[str, Any] = {}
    for name, target in FIELD_MAP.items():
        if name in lowered:
            converted[target] = lowered[name]

    for target, names in FIELD_ALIASES.items():
        value = _first(lowered, *names)
        if value is not None:
            converted[target] = value

    title = _joined_title(lowered.get("title"), lowered.get("subtitle"))
    if title is not None:
        converted["title"] = title

    for role in ("author", "editor"):
        if role in lowered:
            converted[role] = people(lowered[role])

    issued = _date_parts(lowered.get("date")) or _year_parts(lowered.get("year"))
    if issued is not None:
        converted["issued"] = {"date-parts": [issued]}

    accessed = _date_parts(lowered.get("urldate"))
    if accessed is not None:
        converted["accessed"] = {"date-parts": [accessed]}

    _apply_eprint(lowered, converted)

    return csl, converted, warnings


def _first(fields: dict[str, str], *names: str) -> str | None:
    for name in names:
        value = fields.get(name)
        if value is not None and value != "":
            return value
    return None


def _joined_title(title: str | None, subtitle: str | None) -> str | None:
    """BibLaTeX's two title fields as the one string CSL records."""
    if title and subtitle:
        return f"{title}: {subtitle}"
    return title or subtitle


def _date_parts(raw: str | None) -> list[int] | None:
    """``YYYY``, ``YYYY-MM`` or ``YYYY-MM-DD`` as CSL date parts."""
    if not raw:
        return None
    match = _YEAR_MONTH_DAY.match(raw.strip())
    if match is None:
        return None
    return [int(part) for part in match.groups() if part is not None]


def _year_parts(raw: str | None) -> list[int | str] | None:
    """The BibTeX ``year`` field as CSL date parts, keeping a range or a word as text."""
    if not raw:
        return None
    return [_int_or_raw(raw)]


def _apply_eprint(fields: dict[str, str], converted: dict[str, Any]) -> None:
    """BibLaTeX's ``eprint`` and ``eprinttype`` as a URL and a note.

    An arXiv identifier names a page on arxiv.org; another archive has no address we
    can build, so its name goes into the note instead.
    """
    eprint = fields.get("eprint")
    if not eprint:
        return
    kind = (fields.get("eprinttype") or "").strip()
    identifier = eprint.strip()
    if kind.lower() == "arxiv":
        converted.setdefault("URL", f"https://arxiv.org/abs/{identifier}")
        label = "arXiv"
    else:
        label = kind or "eprint"
    note = f"{label} eprint: {identifier}"
    existing = converted.get("note")
    converted["note"] = f"{existing}; {note}" if existing else note


def _int_or_raw(year: str) -> int | str:
    try:
        return int(year.strip())
    except ValueError:
        return year.strip()
